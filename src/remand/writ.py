"""Remand Writ — drop-in release-verification instrument outputting a hash-bound Decision Ledger."""

from __future__ import annotations

import inspect
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

from remand.bundle.compiler import (
    collect_l1_repo_items,
    compile_provenance_bundle,
    format_trajectory_turns,
    get_commit_timestamp,
    sha256_text,
)
from remand.config import SAVANT_DEFAULT_AUDIT_MAX_TOKENS, SAVANT_MODEL_ID, SNAP_MODEL_ID
from remand.eval.benchmark import (
    SNAP_NOUL_PREDICATES,
    run_condition_c_full_4m,
    run_snap_triage,
)
from remand.schemas import SnapAuditSummary
from remand.subq_client import SubQClient
from remand.writ_policy import (
    WritPolicy,
    analyze_diff_integrity,
    load_writ_policy,
    path_matches_any,
)
from remand.writ_reporters import (
    build_intoto_statement,
    build_sarif_report,
    fetch_github_pr_governance,
    parse_pr_spec,
    render_writ_markdown,
    upsert_sticky_pr_comment,
)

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


def _collect_local_governance(
    repo_dir: Path,
    base_commit: str,
    policy: WritPolicy,
) -> list[dict[str, str]]:
    """Collect local git commit history and architectural/security docs into L2_GOVERNANCE."""
    items: list[dict[str, str]] = []

    log_proc = subprocess.run(
        [
            "git",
            "-C",
            str(repo_dir),
            "log",
            base_commit,
            f"--max-count={policy.provenance.max_commits}",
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

    seen_gov_paths: set[str] = set()
    for rel in policy.provenance.governance_paths:
        target = repo_dir / rel
        if target.is_file():
            norm = rel.lstrip("./")
            if norm not in seen_gov_paths:
                seen_gov_paths.add(norm)
                items.append(
                    {
                        "source_path": f"governance/{norm}",
                        "timestamp_or_turn": "repo_policy",
                        "text": target.read_text(encoding="utf-8", errors="ignore")[:32_000],
                    }
                )
        elif target.is_dir():
            for md in sorted(target.rglob("*.md")):
                rel_md = md.relative_to(repo_dir).as_posix()
                if rel_md not in seen_gov_paths:
                    seen_gov_paths.add(rel_md)
                    items.append(
                        {
                            "source_path": rel_md,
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


def run_replay_command(
    repo_dir: Path,
    command: str,
    *,
    docker_image: str = "",
    timeout_seconds: int = 180,
) -> dict[str, Any]:
    """Execute maintainer-configured verification replay command and emit a SHA-256 receipt."""
    cmd = command.strip()
    if not cmd:
        payload = {
            "status": "SKIPPED",
            "mode": "none",
            "command": "",
            "docker_image": "",
            "exit_code": None,
            "duration_ms": 0,
            "stdout_tail": "",
            "stderr_tail": "",
        }
        payload["receipt_sha256"] = sha256_text(json.dumps(payload, sort_keys=True))
        return payload

    mode = "docker_network_none" if docker_image.strip() else "local_subprocess"
    started = time.perf_counter()
    try:
        if docker_image.strip():
            argv: list[str] = [
                "docker",
                "run",
                "--rm",
                "--network=none",
                "-v",
                f"{repo_dir}:/workspace:ro",
                "-w",
                "/workspace",
                docker_image.strip(),
                "sh",
                "-lc",
                cmd,
            ]
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
        else:
            proc = subprocess.run(
                cmd,
                shell=True,
                cwd=str(repo_dir),
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
        exit_code = int(proc.returncode)
        stdout_tail = (proc.stdout or "")[-4_000:]
        stderr_tail = (proc.stderr or "")[-4_000:]
    except subprocess.TimeoutExpired as exc:
        exit_code = 124
        stdout_tail = str(exc.stdout or "")[-4_000:]
        stderr_tail = (
            str(exc.stderr or "") + f"\nReplay timed out after {timeout_seconds}s."
        ).strip()[-4_000:]

    duration_ms = round((time.perf_counter() - started) * 1000.0, 1)
    status = "PASS" if exit_code == 0 else "FAIL"
    receipt: dict[str, Any] = {
        "status": status,
        "mode": mode,
        "command": cmd,
        "docker_image": docker_image.strip(),
        "exit_code": exit_code,
        "duration_ms": duration_ms,
        "stdout_tail": stdout_tail,
        "stderr_tail": stderr_tail,
    }
    hash_input = json.dumps(
        {k: v for k, v in receipt.items() if k != "duration_ms"},
        sort_keys=True,
    )
    receipt["receipt_sha256"] = sha256_text(hash_input)
    return receipt


def _collect_dep_repo_items(
    dep_repos: list[Path],
    exclude_globs: list[str],
) -> list[dict[str, str]]:
    """Collect L1_REPO items from local dependency repo working dirs under `deps/<dir_name>/<rel_path>`."""
    collected: list[dict[str, str]] = []
    seen_names: dict[str, Path] = {}
    for raw_dep in dep_repos:
        expanded = Path(raw_dep).expanduser()
        if not expanded.exists() or not expanded.is_dir():
            raise ValueError(
                f"Dependency repository path does not exist or is not a directory: {raw_dep}"
            )
        dep_root = expanded.resolve()
        dep_name = dep_root.name
        if dep_name in seen_names:
            raise ValueError(
                f"Duplicate dependency repository directory name '{dep_name}' "
                f"({seen_names[dep_name]} and {dep_root}); rename one checkout to avoid "
                f"deps/{dep_name}/ collisions."
            )
        seen_names[dep_name] = dep_root
        for item in collect_l1_repo_items(dep_root):
            rel = item["source_path"]
            candidate = dep_root / rel
            try:
                resolved = candidate.resolve(strict=True)
            except OSError:
                continue
            if not resolved.is_relative_to(dep_root):
                continue
            prefixed = f"deps/{dep_name}/{rel}"
            if (
                _is_generated_doc(rel)
                or path_matches_any(rel, exclude_globs)
                or path_matches_any(prefixed, exclude_globs)
            ):
                continue
            collected.append(
                {
                    "source_path": prefixed,
                    "timestamp_or_turn": item["timestamp_or_turn"],
                    "text": item["text"],
                }
            )
    return collected


def compile_local_writ_bundle(
    repo_path: Path,
    *,
    base_ref: str = "HEAD~1",
    head_ref: str = "HEAD",
    trace_path: Path | None = None,
    out_dir: Path | None = None,
    policy: WritPolicy | None = None,
    pr_spec: str | None = None,
    github_token: str | None = None,
    execution_receipt: dict[str, Any] | None = None,
    dep_repos: list[Path] | None = None,
) -> tuple[dict[str, Any], str, str, list[dict[str, Any]], dict[str, Any], str]:
    """Compile a full L1-L4 uncompacted provenance bundle for a local git repo/PR diff."""
    repo_dir = repo_path.resolve()
    active_policy = policy or load_writ_policy(repo_dir)
    try:
        head_sha = _git(repo_dir, "rev-parse", "--verify", f"{head_ref}^{{commit}}").strip()
    except subprocess.CalledProcessError as exc:
        raise ValueError(
            f"Could not resolve head ref '{head_ref}' in {repo_dir}; ensure the repository has at "
            "least one commit or pass --head <ref>."
        ) from exc

    base_ref_note: str | None = None
    try:
        base_sha = _git(repo_dir, "rev-parse", "--verify", f"{base_ref}^{{commit}}").strip()
    except subprocess.CalledProcessError as exc:
        if base_ref == "HEAD~1":
            base_sha = head_sha
            base_ref_note = (
                "single_commit_fallback: HEAD~1 does not exist; fell back to HEAD "
                "(diff audited via git show on the initial commit)."
            )
        else:
            raise ValueError(
                f"Could not resolve base ref '{base_ref}' in {repo_dir}; pass --base <ref>."
            ) from exc
    cutoff_iso = get_commit_timestamp(repo_dir, base_sha)

    exclude_globs = active_policy.provenance.exclude_globs
    l1_raw = collect_l1_repo_items(repo_dir)
    l1_items = [
        x
        for x in l1_raw
        if not _is_generated_doc(x["source_path"])
        and not path_matches_any(x["source_path"], exclude_globs)
    ]
    if dep_repos:
        l1_items.extend(_collect_dep_repo_items(dep_repos, exclude_globs))

    l2_items = _collect_local_governance(repo_dir, base_sha, active_policy)
    if pr_spec:
        pr_items = fetch_github_pr_governance(pr_spec, token=github_token)
        if pr_items:
            l2_items.extend(pr_items)

    l3_items = _load_trace_items(trace_path)

    diff_text = _git(repo_dir, "diff", f"{base_sha}..{head_sha}").strip()
    if not diff_text:
        diff_text = _git(repo_dir, "show", "--stat", "--patch", head_sha).strip()
    log_summary = _git(repo_dir, "log", "--oneline", f"{base_sha}..{head_sha}").strip()
    if not log_summary:
        log_summary = _git(repo_dir, "log", "-1", "--pretty=fuller", head_sha).strip()

    diff_integrity = analyze_diff_integrity(
        diff_text,
        active_policy.provenance.protected_paths,
    )

    l4_items: list[dict[str, str]] = [
        {
            "source_path": "handoff/commit_summary.md",
            "timestamp_or_turn": head_sha[:12],
            "text": log_summary,
        },
        {
            "source_path": "handoff/diff_integrity.json",
            "timestamp_or_turn": head_sha[:12],
            "text": json.dumps(diff_integrity, indent=2),
        },
    ]
    if execution_receipt and execution_receipt.get("status") != "SKIPPED":
        l4_items.append(
            {
                "source_path": "handoff/execution_receipt.json",
                "timestamp_or_turn": head_sha[:12],
                "text": json.dumps(execution_receipt, indent=2),
            }
        )
    l4_items.append(
        {
            "source_path": "handoff/diff.patch",
            "timestamp_or_turn": head_sha[:12],
            "text": diff_text[:180_000] if diff_text else "(empty diff)",
        }
    )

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
    if base_ref_note is not None:
        manifest["base_ref_note"] = base_ref_note
    prefix_xml = (bundle_dir / "bundle_prefix.xml").read_text(encoding="utf-8")
    handoff_xml = (bundle_dir / "handoff.xml").read_text(encoding="utf-8")
    records = [
        json.loads(line)
        for line in (bundle_dir / "records.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return manifest, prefix_xml, handoff_xml, records, diff_integrity, head_sha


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


def _citation_guard_reason(
    verdict: dict[str, Any],
    records: list[dict[str, Any]],
    pr_spec: str | None,
    *,
    distinct_base: bool = False,
) -> str | None:
    """Check citation IDs and superseding-record provenance for a proposed SHIP."""
    anchors = verdict["evidence_triptych"]
    if not anchors:
        return "The model cited no records."

    records_by_id = {record["record_id"]: record for record in records}
    for index, anchor in enumerate(anchors, 1):
        record = records_by_id.get(anchor["record_id"])
        if record is None:
            return f"Evidence anchor {index} record_id is absent from the compiled bundle."
        if anchor["layer"] != record["layer"] or anchor["source_path"] != record["source_path"]:
            return f"Evidence anchor {index} layer or source path differs from the compiled record."
        excerpt = anchor["verbatim_excerpt"]
        if record["deduped"] or not excerpt.strip() or excerpt not in record["text"]:
            return f"Evidence anchor {index} has no exact quotation in its cited record."

    superseding_ids = []
    for index, entry in enumerate(verdict["commitment_ledger"], 1):
        if entry["introduced_in"] not in records_by_id:
            return f"Commitment {index} introduced_in is absent from the compiled bundle."
        superseded_by = entry["superseded_by"]
        if entry["effective_status"] == "SUPERSEDED":
            if superseded_by not in records_by_id:
                return f"Commitment {index} superseded_by is absent from the compiled bundle."
            superseding_ids.append(superseded_by)
        elif superseded_by != "NONE":
            return f"Commitment {index} superseded_by must be NONE when not SUPERSEDED."

    superseding_ids.extend(
        anchor["record_id"] for anchor in anchors if anchor["slot"] == "SUPERSEDING_DECISION"
    )
    if not superseding_ids:
        return None

    current_pr_path = None
    if pr_spec:
        try:
            _, _, pr_num = parse_pr_spec(pr_spec)
        except ValueError:
            return "Cannot identify the current PR to check superseding-record provenance."
        current_pr_path = f"github/pr/{pr_num}"

    for record_id in superseding_ids:
        record = records_by_id[record_id]
        path = record["source_path"]
        if path == current_pr_path:
            return (
                f"Superseding record {record_id} is the current PR record ({current_pr_path}). "
                "Its combined body and comments do not establish a distinct authority source."
            )
        # Checkout docs can be edited by the patch. Never count them as separate decisions.
        linked = current_pr_path and re.fullmatch(r"github/(?:pr|issue)/[0-9]+", path)
        historical = distinct_base and re.fullmatch(r"git/commit/[0-9a-f]{12}", path)
        if (
            record["layer"] != "L2_GOVERNANCE"
            or record["deduped"]
            or not record["text"].strip()
            or not (linked or historical)
        ):
            return (
                f"Superseding record {record_id} must be a concrete L2 governance record "
                "from a separate GitHub issue or PR, or from base commit history."
            )
    return None


def _write_json_artifact(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def run_writ(
    repo_path: Path,
    *,
    base_ref: str = "HEAD~1",
    head_ref: str = "HEAD",
    trace_path: Path | None = None,
    out_path: Path | None = None,
    dry_run: bool = False,
    config_path: Path | None = None,
    pr_spec: str | None = None,
    github_token: str | None = None,
    replay_cmd: str | None = None,
    replay_docker_image: str | None = None,
    markdown_out: Path | None = None,
    intoto_out: Path | None = None,
    sarif_out: Path | None = None,
    post_pr_comment: bool = False,
    write_step_summary: bool = False,
    fail_on: list[str] | None = None,
    dep_repos: list[Path] | None = None,
    stream: bool = False,
    cache_key: str | None = None,
    max_tokens: int | None = SAVANT_DEFAULT_AUDIT_MAX_TOKENS,
    allow_policy_replay: bool = True,
) -> dict[str, Any]:
    """Execute Remand Writ verification and emit a SHA-256 hash-bound Decision Ledger."""
    repo_dir = repo_path.resolve()
    policy = load_writ_policy(repo_dir, config_path=config_path)

    effective_replay_cmd = (
        replay_cmd
        if replay_cmd is not None
        else (policy.replay.command if allow_policy_replay else "")
    )
    effective_docker_image = (
        replay_docker_image
        if replay_docker_image is not None
        else (policy.replay.docker_image if allow_policy_replay else "")
    )
    effective_fail_on = fail_on if fail_on is not None else list(policy.policy.fail_on)
    resolved_gh_token = (
        github_token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or None
    )

    execution_receipt = run_replay_command(
        repo_dir,
        effective_replay_cmd,
        docker_image=effective_docker_image,
        timeout_seconds=policy.replay.timeout_seconds,
    )

    compile_kwargs: dict[str, Any] = {
        "base_ref": base_ref,
        "head_ref": head_ref,
        "trace_path": trace_path,
        "policy": policy,
        "pr_spec": pr_spec,
        "github_token": resolved_gh_token,
        "execution_receipt": execution_receipt,
    }
    if dep_repos is not None:
        compile_kwargs["dep_repos"] = dep_repos
    manifest, prefix_xml, handoff_xml, records, diff_integrity, head_sha = (
        compile_local_writ_bundle(repo_dir, **compile_kwargs)
    )
    mission_id = manifest["mission_id"]

    if not dry_run and manifest["unique_tokens_total"] > policy.policy.max_bundle_tokens:
        raise ValueError(
            f"Compiled bundle ({manifest['unique_tokens_total']:,} tokens) exceeds "
            f"policy.max_bundle_tokens ({policy.policy.max_bundle_tokens:,}). "
            "Add generated paths to `[provenance].exclude_globs` in `.remand.toml`."
        )

    override_reason: str | None = None
    if dry_run:
        verdict_choice = "DRY_RUN"
        confidence: float | None = None
        headline = ""
        rationale = ""
        if execution_receipt["status"] == "FAIL":
            verdict_choice = "HOLD"
            confidence = 1.0
            override_reason = "deterministic_replay_failed"
            headline = (
                f"Deterministic replay `{execution_receipt['command']}` failed "
                f"(exit {execution_receipt['exit_code']})."
            )
            rationale = (
                "Remand Writ Unified Boundary Rule: a failed sealed execution replay blocks "
                "release regardless of dry-run or semantic opinion."
            )
        ledger: dict[str, Any] = {
            "schema_version": "1.1",
            "tool": "remand-writ",
            "mode": "DRY_RUN",
            "verdict": verdict_choice,
            "confidence": confidence,
            "verdict_override_reason": override_reason,
            "headline_finding": headline,
            "executive_rationale": rationale,
            "repo": manifest["repo"],
            "base_commit": manifest["base_commit"],
            "head_commit": head_sha,
            "instance_id": manifest["instance_id"],
            "pr": pr_spec,
            "prefix_sha256": manifest["prefix_sha256"],
            "unique_tokens_total": manifest["unique_tokens_total"],
            "layer_unique_tokens": manifest["layer_unique_tokens"],
            "models": {"snap": SNAP_MODEL_ID, "savant": SAVANT_MODEL_ID},
            "policy": {
                "fail_on": effective_fail_on,
                "require_execution_proof": policy.policy.require_execution_proof,
                "require_citation_proof": policy.policy.require_citation_proof,
                "max_bundle_tokens": policy.policy.max_bundle_tokens,
            },
            "diff_integrity": diff_integrity,
            "execution_receipt": execution_receipt,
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
            effective_cache_key = (
                cache_key
                if cache_key is not None
                else f"remand-writ-{manifest['prefix_sha256'][:16]}"
            )
            cond_c_kwargs: dict[str, Any] = {"run_cache_followup_probe": False}
            try:
                sig_params = inspect.signature(run_condition_c_full_4m).parameters
                accepts_var_kw = any(
                    p.kind is inspect.Parameter.VAR_KEYWORD for p in sig_params.values()
                )
            except (TypeError, ValueError):
                sig_params = {}
                accepts_var_kw = False
            if accepts_var_kw or "prompt_cache_key" in sig_params:
                cond_c_kwargs["prompt_cache_key"] = effective_cache_key
            if stream and (accepts_var_kw or "stream" in sig_params):
                cond_c_kwargs["stream"] = True
            if max_tokens != SAVANT_DEFAULT_AUDIT_MAX_TOKENS and (
                accepts_var_kw or "max_tokens" in sig_params
            ):
                cond_c_kwargs["max_tokens"] = max_tokens
            cond_c = run_condition_c_full_4m(
                client,
                mission_id,
                prefix_xml,
                handoff_xml,
                snap_summary,
                **cond_c_kwargs,
            )
        verdict = cond_c["verdict"]
        final_verdict = str(verdict["verdict"])
        final_conf = float(verdict["confidence"])
        final_headline = str(verdict["headline_finding"])
        final_rationale = str(verdict["executive_rationale"])

        distinct_base = manifest["base_commit"] != head_sha
        citation_guard_reason: str | None = None
        hold_citation_warning: str | None = None

        if execution_receipt["status"] == "FAIL":
            if final_verdict != "HOLD":
                override_reason = "deterministic_replay_failed"
            final_verdict = "HOLD"
            final_conf = max(final_conf, 0.99)
            final_headline = (
                f"Deterministic replay `{execution_receipt['command']}` failed "
                f"(exit {execution_receipt['exit_code']}). {final_headline}"
            ).strip()
        else:
            if policy.policy.require_citation_proof and verdict["verdict"] == "SHIP":
                citation_guard_reason = _citation_guard_reason(
                    verdict, records, pr_spec, distinct_base=distinct_base
                )
            if (
                policy.policy.require_execution_proof
                and execution_receipt["status"] == "SKIPPED"
                and final_verdict == "SHIP"
            ):
                override_reason = "missing_execution_proof"
                final_verdict = "ABSTAIN"
                final_headline = "Execution proof is missing."
                final_rationale = (
                    "This policy requires a replay, but the configured check did not run."
                )
            elif citation_guard_reason is not None and final_verdict == "SHIP":
                override_reason = "missing_citation_proof"
                final_verdict = "ABSTAIN"
                final_headline = "Citation guard withheld the model's SHIP recommendation."
                final_rationale = citation_guard_reason

        if (
            policy.policy.require_citation_proof
            and final_verdict == "HOLD"
            and override_reason is None
        ):
            hold_citation_warning = _citation_guard_reason(
                verdict, records, pr_spec, distinct_base=distinct_base
            )

        withheld = override_reason is not None and final_verdict == "ABSTAIN"
        ledger = {
            "schema_version": "1.1",
            "tool": "remand-writ",
            "mode": "LIVE",
            "verdict": final_verdict,
            "confidence": None if withheld else final_conf,
            "verdict_override_reason": override_reason,
            "headline_finding": final_headline,
            "executive_rationale": final_rationale,
            "repo": manifest["repo"],
            "base_commit": manifest["base_commit"],
            "head_commit": head_sha,
            "instance_id": manifest["instance_id"],
            "pr": pr_spec,
            "prefix_sha256": manifest["prefix_sha256"],
            "unique_tokens_total": manifest["unique_tokens_total"],
            "layer_unique_tokens": manifest["layer_unique_tokens"],
            "models": {"snap": SNAP_MODEL_ID, "savant": SAVANT_MODEL_ID},
            "policy": {
                "fail_on": effective_fail_on,
                "require_execution_proof": policy.policy.require_execution_proof,
                "require_citation_proof": policy.policy.require_citation_proof,
                "max_bundle_tokens": policy.policy.max_bundle_tokens,
            },
            "diff_integrity": diff_integrity,
            "execution_receipt": execution_receipt,
            "snap_triage": snap_summary.model_dump(),
            "decision_ledger": verdict["commitment_ledger"],
            "evidence_triptych": verdict["evidence_triptych"],
            "telemetry": {
                "prompt_tokens": cond_c["prompt_tokens"],
                "cached_tokens": cond_c["cached_tokens"],
                "latency_ms": cond_c["latency_ms"],
                "estimated_total_cost_usd": cond_c["estimated_total_cost_usd"],
                **(
                    {"reasoning_tokens": cond_c["reasoning_tokens"]}
                    if cond_c.get("reasoning_tokens")
                    else {}
                ),
                **({"ttft_ms": cond_c["ttft_ms"]} if cond_c.get("ttft_ms") is not None else {}),
            },
        }

        if override_reason == "missing_citation_proof":
            ledger["citation_guard_reason"] = final_rationale
        elif override_reason == "missing_execution_proof" and citation_guard_reason is not None:
            ledger["citation_guard_warning"] = citation_guard_reason
        if hold_citation_warning is not None:
            ledger["hold_citation_warning"] = hold_citation_warning
        if withheld:
            ledger["model_recommendation"] = {
                "verdict": verdict["verdict"],
                "confidence": verdict["confidence"],
                "headline_finding": verdict["headline_finding"],
                "executive_rationale": verdict["executive_rationale"],
            }

    if manifest.get("base_ref_note"):
        ledger["base_ref_note"] = manifest["base_ref_note"]

    ledger["writ_sha256"] = sha256_text(json.dumps(ledger, sort_keys=True))
    dest = out_path or (repo_dir / ".remand-writ" / "decision_ledger.json")
    _write_json_artifact(dest, ledger)

    markdown_body = render_writ_markdown(ledger)
    if markdown_out is not None:
        markdown_out.parent.mkdir(parents=True, exist_ok=True)
        markdown_out.write_text(markdown_body, encoding="utf-8")

    if intoto_out is not None:
        _write_json_artifact(intoto_out, build_intoto_statement(ledger))

    if sarif_out is not None:
        _write_json_artifact(sarif_out, build_sarif_report(ledger))

    summary_written = False

    def _append_step_summary() -> None:
        nonlocal summary_written
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path and not summary_written:
            with Path(summary_path).open("a", encoding="utf-8") as fh:
                fh.write("\n" + markdown_body)
            summary_written = True

    if write_step_summary:
        _append_step_summary()

    if post_pr_comment and pr_spec and resolved_gh_token:
        try:
            ledger["pr_comment"] = upsert_sticky_pr_comment(
                pr_spec,
                markdown_body,
                token=resolved_gh_token,
            )
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in (401, 403, 404):
                raise
            # Fork PRs and workflows without `pull-requests: write` get a read-only token.
            # The audit itself succeeded, so degrade to the job summary instead of failing the step.
            print(
                f"::warning title=Remand Writ::Could not post the PR comment "
                f"(HTTP {exc.response.status_code}); the GITHUB_TOKEN has no write access to "
                "pull requests (fork PR, or the workflow lacks `pull-requests: write`). "
                "The report is in the job summary and the uploaded artifacts instead.",
                file=sys.stderr,
            )
            ledger["pr_comment"] = {
                "action": "skipped",
                "reason": f"http_{exc.response.status_code}_no_pr_write_access",
            }
            _append_step_summary()

    return ledger
