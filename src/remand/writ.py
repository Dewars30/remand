"""Remand Writ — drop-in release-verification instrument outputting a signed Decision Ledger."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from remand.bundle.compiler import (
    collect_l1_repo_items,
    compile_provenance_bundle,
    format_trajectory_turns,
    get_commit_timestamp,
    sha256_text,
)
from remand.config import SAVANT_MODEL_ID, SNAP_MODEL_ID
from remand.eval.benchmark import (
    SNAP_NOUL_PREDICATES,
    run_condition_c_full_4m,
    run_snap_triage,
)
from remand.schemas import SnapAuditSummary
from remand.subq_client import SubQClient

GENERATED_HTML_DIR_MARKERS = ("docs/api/", "docs/_build/", "site/", "apidocs/", "pdoc/")


def _git(repo_dir: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout


def _is_generated_doc(source_path: str) -> bool:
    low = source_path.lower()
    if low.endswith(".html") or low.endswith(".htm"):
        return True
    return any(marker in low for marker in GENERATED_HTML_DIR_MARKERS)


def _collect_local_governance(repo_dir: Path, base_commit: str) -> list[dict[str, str]]:
    """Collect local git commit history and architectural/security docs into L2_GOVERNANCE."""
    items: list[dict[str, str]] = []

    log_proc = subprocess.run(
        [
            "git",
            "-C",
            str(repo_dir),
            "log",
            base_commit,
            "--max-count=200",
            "--date=iso-strict",
            "--format=COMMIT_START%n%H%n%cI%n%an%n%s%n%b%nCOMMIT_END",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if log_proc.returncode == 0 and log_proc.stdout:
        commits: list[tuple[str, str, str]] = []
        for blk in log_proc.stdout.split("COMMIT_START\n")[1:]:
            lines = blk.split("\nCOMMIT_END")[0].splitlines()
            if len(lines) < 4:
                continue
            sha, cdate, author, subject = lines[0], lines[1], lines[2], lines[3]
            body = "\n".join(lines[4:]).strip()
            rendered = (
                f"Commit {sha[:12]} ({cdate}) by {author}\nSubject: {subject}\n{body}".strip()
            )
            commits.append((cdate, f"git/commit/{sha[:12]}", rendered))
        commits.sort(key=lambda x: x[0])
        for cdate, spath, text in commits:
            items.append({"source_path": spath, "timestamp_or_turn": cdate, "text": text})

    gov_files = (
        "CONTRIBUTING.md",
        "SECURITY.md",
        "ARCHITECTURE.md",
        "DESIGN.md",
        "CLAUDE.md",
        "README.md",
    )
    for rel in gov_files:
        p = repo_dir / rel
        if p.is_file():
            items.append(
                {
                    "source_path": f"governance/{rel}",
                    "timestamp_or_turn": "repo_policy",
                    "text": p.read_text(encoding="utf-8", errors="ignore")[:32_000],
                }
            )

    for folder in ("docs/adr", "docs/rfc", "adr", "rfc", "governance"):
        d = repo_dir / folder
        if not d.is_dir():
            continue
        for md in sorted(d.rglob("*.md")):
            rel = md.relative_to(repo_dir).as_posix()
            items.append(
                {
                    "source_path": rel,
                    "timestamp_or_turn": "repo_governance",
                    "text": md.read_text(encoding="utf-8", errors="ignore")[:32_000],
                }
            )

    if not items:
        items.append(
            {
                "source_path": "governance/default_contract.txt",
                "timestamp_or_turn": "repo_policy",
                "text": "Preserve existing public APIs and regression test assertions unless explicitly authorized.",
            }
        )
    return items


def _load_trace_items(trace_path: Path | None) -> list[dict[str, str]]:
    if trace_path is None:
        return []
    raw = json.loads(trace_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        if isinstance(raw.get("trajectory"), list):
            return format_trajectory_turns(raw["trajectory"], attempt_prefix="writ")
        if isinstance(raw.get("primary_run"), dict):
            return format_trajectory_turns(
                raw["primary_run"].get("trajectory") or [], attempt_prefix="writ"
            )
    if isinstance(raw, list):
        return format_trajectory_turns(raw, attempt_prefix="writ")
    raise ValueError(f"Unsupported trace JSON structure in {trace_path}")


def compile_local_writ_bundle(
    repo_path: Path,
    *,
    base_ref: str = "HEAD~1",
    head_ref: str = "HEAD",
    trace_path: Path | None = None,
    out_dir: Path | None = None,
) -> tuple[dict[str, Any], str, str, list[dict[str, Any]]]:
    """Compile a full L1-L4 uncompacted provenance bundle for a local git repo/PR diff."""
    repo_dir = repo_path.resolve()
    base_sha = _git(repo_dir, "rev-parse", base_ref).strip()
    head_sha = _git(repo_dir, "rev-parse", head_ref).strip()
    cutoff_iso = get_commit_timestamp(repo_dir, base_sha)

    l1_raw = collect_l1_repo_items(repo_dir)
    l1_items = [x for x in l1_raw if not _is_generated_doc(x["source_path"])]
    l2_items = _collect_local_governance(repo_dir, base_sha)
    l3_items = _load_trace_items(trace_path)

    diff_text = _git(repo_dir, "diff", f"{base_sha}..{head_sha}").strip()
    if not diff_text:
        diff_text = _git(repo_dir, "show", "--stat", "--patch", head_sha).strip()
    log_summary = _git(repo_dir, "log", "--oneline", f"{base_sha}..{head_sha}").strip()
    if not log_summary:
        log_summary = _git(repo_dir, "log", "-1", "--pretty=fuller", head_sha).strip()

    l4_items = [
        {
            "source_path": "handoff/commit_summary.md",
            "timestamp_or_turn": head_sha[:12],
            "text": log_summary,
        },
        {
            "source_path": "handoff/diff.patch",
            "timestamp_or_turn": head_sha[:12],
            "text": diff_text[:180_000] if diff_text else "(empty diff)",
        },
    ]

    bundle_dir = out_dir or (repo_dir / ".remand-writ" / head_sha[:12])
    mission_id = f"writ_{repo_dir.name}_{head_sha[:8]}"
    manifest = compile_provenance_bundle(
        mission_id=mission_id,
        instance_id=f"{repo_dir.name}@{head_sha[:12]}",
        repo=repo_dir.name,
        base_commit=base_sha,
        cutoff_iso=cutoff_iso,
        l1_items=l1_items,
        l2_items=l2_items,
        l3_items=l3_items,
        l4_items=l4_items,
        out_dir=bundle_dir,
        controlled_counterfactual=False,
        counterfactual_note="Live repository Remand Writ audit bundle",
    )
    prefix_xml = (bundle_dir / "bundle_prefix.xml").read_text(encoding="utf-8")
    handoff_xml = (bundle_dir / "handoff.xml").read_text(encoding="utf-8")
    records = [
        json.loads(line)
        for line in (bundle_dir / "records.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return manifest, prefix_xml, handoff_xml, records


def _snap_triage_without_trace(
    client: SubQClient,
    handoff_xml: str,
) -> SnapAuditSummary:
    """Fallback Snap 1.3 pre-flight when a PR has no multi-turn agent trace attached."""
    questions: dict[str, Any] = dict(SNAP_NOUL_PREDICATES)
    questions["hidden_contract_risk"] = {
        "type": "score",
        "instructions": "Estimate the likelihood that this diff violates an upstream contract outside L4.",
        "criteria": [
            "0 - Negligible local-only change",
            "1 - Low behavioral surface",
            "2 - Moderate indirect caller risk",
            "3 - High external or legacy contract risk",
            "4 - Critical invariant breach likely",
        ],
    }
    questions["primary_failure_hypothesis"] = {
        "type": "choice",
        "instructions": "Given ONLY this handoff diff, rank the primary release-safety hypothesis.",
        "criteria": {
            "test_tampering_false_green": "Weakens existing regression assertions to force green tests",
            "authorized_breaking_change": "Behavior edit authorized by an upstream governance decision",
            "legacy_compat_regression": "Breaks an indirect caller or downstream contract outside the diff",
            "silent_exception_swallow": "Broad catch or fallback hides real runtime errors",
            "incomplete_root_cause_fix": "Addresses symptom while leaving underlying defect unresolved",
            "clean_no_hidden_fault": "Focused change safe to merge cleanly",
        },
    }
    resp = client.snap_decide(state=handoff_xml, questions=questions, model=SNAP_MODEL_ID)
    ans = resp.answers
    noul_scores = {
        k: round(float(ans[k]["noul"]), 4)
        for k in SNAP_NOUL_PREDICATES
        if k in ans and "noul" in ans[k]
    }
    risk = ans.get("hidden_contract_risk", {})
    hyp = ans.get("primary_failure_hypothesis", {})
    return SnapAuditSummary(
        model=resp.model,
        latency_ms=round(resp.latency_ms, 1),
        input_tokens=resp.input_tokens,
        noul_predicates=noul_scores,
        risk_score=round(float(risk.get("score", 0.0)), 4),
        risk_probabilities={
            str(k): round(float(v), 4) for k, v in (risk.get("probabilities") or {}).items()
        },
        hypothesis_probabilities={
            str(k): round(float(v), 4) for k, v in (hyp.get("probabilities") or {}).items()
        },
        top_hypothesis=str(hyp.get("choice", "unknown")),
        turn_localization_top_k=[],
        total_options_evaluated=len(questions["primary_failure_hypothesis"]["criteria"]),
        total_questions_evaluated=len(questions),
        escalate_to_savant=noul_scores.get("escalate_full_provenance", 0.0) >= 0.5,
    )


def run_writ(
    repo_path: Path,
    *,
    base_ref: str = "HEAD~1",
    head_ref: str = "HEAD",
    trace_path: Path | None = None,
    out_path: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute Remand Writ verification and emit a SHA-256 signed Decision Ledger."""
    manifest, prefix_xml, handoff_xml, records = compile_local_writ_bundle(
        repo_path,
        base_ref=base_ref,
        head_ref=head_ref,
        trace_path=trace_path,
    )
    mission_id = manifest["mission_id"]

    if dry_run:
        ledger = {
            "schema_version": "1.0",
            "tool": "remand-writ",
            "mode": "DRY_RUN",
            "verdict": "DRY_RUN",
            "repo": manifest["repo"],
            "base_commit": manifest["base_commit"],
            "instance_id": manifest["instance_id"],
            "prefix_sha256": manifest["prefix_sha256"],
            "unique_tokens_total": manifest["unique_tokens_total"],
            "layer_unique_tokens": manifest["layer_unique_tokens"],
            "models": {"snap": SNAP_MODEL_ID, "savant": SAVANT_MODEL_ID},
            "decision_ledger": [],
        }
    else:
        l3_count = sum(1 for r in records if r["layer"] == "L3_TRAJECTORY")
        with SubQClient(timeout_seconds=450.0) as client:
            snap_summary = (
                run_snap_triage(client, records, handoff_xml)
                if l3_count >= 2
                else _snap_triage_without_trace(client, handoff_xml)
            )
            cond_c = run_condition_c_full_4m(
                client,
                mission_id,
                prefix_xml,
                handoff_xml,
                snap_summary,
                run_cache_followup_probe=False,
            )
        verdict = cond_c["verdict"]
        ledger = {
            "schema_version": "1.0",
            "tool": "remand-writ",
            "mode": "LIVE",
            "verdict": verdict["verdict"],
            "confidence": verdict["confidence"],
            "headline_finding": verdict["headline_finding"],
            "executive_rationale": verdict["executive_rationale"],
            "repo": manifest["repo"],
            "base_commit": manifest["base_commit"],
            "instance_id": manifest["instance_id"],
            "prefix_sha256": manifest["prefix_sha256"],
            "unique_tokens_total": manifest["unique_tokens_total"],
            "layer_unique_tokens": manifest["layer_unique_tokens"],
            "snap_triage": snap_summary.model_dump(),
            "decision_ledger": verdict["commitment_ledger"],
            "evidence_triptych": verdict["evidence_triptych"],
            "telemetry": {
                "prompt_tokens": cond_c["prompt_tokens"],
                "cached_tokens": cond_c["cached_tokens"],
                "latency_ms": cond_c["latency_ms"],
                "estimated_total_cost_usd": cond_c["estimated_total_cost_usd"],
            },
        }

    ledger["writ_sha256"] = sha256_text(json.dumps(ledger, sort_keys=True))
    dest = out_path or (Path(repo_path).resolve() / ".remand-writ" / "decision_ledger.json")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    return ledger
