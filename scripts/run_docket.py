#!/usr/bin/env python3
"""E11c: Wild Docket — Deterministic diff-integrity scan + live remand-writ audits on merged AI-agent PRs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from remand.config import PUBLIC_DATA_DIR
from remand.writ_policy import analyze_diff_integrity

BOT_QUERIES: tuple[tuple[str, str], ...] = (
    ("devin", "is:pr is:merged author:devin-ai-integration[bot] merged:>=2026-10-01"),
    ("jules", "is:pr is:merged author:google-labs-jules[bot] merged:>=2026-10-01"),
    ("cursor", "is:pr is:merged author:cursor[bot] merged:>=2026-10-01"),
)

MAX_REPO_SIZE_KB = 50_000
MAX_CHANGED_FILES = 25
MAX_CHURN_LINES = 1_500
TARGET_PRS_TOTAL = 60
TARGET_PER_BOT = 20
DEEP_AUDIT_LIMIT = 6
DEEP_AUDIT_TIMEOUT_S = 900  # 15 min hard cap per PR

HOME_RE = re.compile(r"/Users/[A-Za-z0-9._\-]+")
TMP_RE = re.compile(r"/(?:private/)?tmp/remand-docket-[A-Za-z0-9_\-]+")


def _gh_json(args: list[str]) -> Any:
    proc = subprocess.run(
        ["gh", "api", *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def _rebuild_unified_diff(files: list[dict[str, Any]]) -> tuple[str, int]:
    parts: list[str] = []
    skipped_no_patch = 0
    for f in files:
        patch = f.get("patch")
        if not patch:
            skipped_no_patch += 1
            continue
        fname = f.get("filename", "")
        prev = f.get("previous_filename") or fname
        parts.append(f"diff --git a/{prev} b/{fname}\n--- a/{prev}\n+++ b/{fname}\n{patch}\n")
    return "".join(parts), skipped_no_patch


def run_stage1_scan(out_dir: Path) -> dict[str, Any]:
    """Scan up to 60 merged AI-agent PRs (20 per bot) with analyze_diff_integrity (0 API calls)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    started_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    repo_cache: dict[str, dict[str, Any]] = {}
    seen_keys: set[str] = set()
    rows: list[dict[str, Any]] = []
    query_log: list[dict[str, Any]] = []

    for bot, q in BOT_QUERIES:
        bot_kept = 0
        bot_candidates = 0
        for page in (1, 2, 3):
            if bot_kept >= TARGET_PER_BOT or len(rows) >= TARGET_PRS_TOTAL:
                break
            search_res = _gh_json(
                [
                    "-X",
                    "GET",
                    "search/issues",
                    "-f",
                    f"q={q}",
                    "-f",
                    "sort=updated",
                    "-f",
                    "order=desc",
                    "-f",
                    "per_page=50",
                    "-f",
                    f"page={page}",
                ]
            )
            items = search_res.get("items") or []
            if not items:
                break
            for item in items:
                if bot_kept >= TARGET_PER_BOT or len(rows) >= TARGET_PRS_TOTAL:
                    break
                bot_candidates += 1
                repo_url = item.get("repository_url", "")
                if "/repos/" not in repo_url:
                    continue
                full_name = repo_url.split("/repos/", 1)[1]
                pr_num = int(item["number"])
                key = f"{full_name}#{pr_num}"
                if key in seen_keys:
                    continue

                # Fetch repo metadata (cached)
                if full_name not in repo_cache:
                    try:
                        repo_cache[full_name] = _gh_json([f"repos/{full_name}"])
                    except subprocess.CalledProcessError:
                        repo_cache[full_name] = {"_error": True}
                rmeta = repo_cache[full_name]
                if rmeta.get("_error") or rmeta.get("fork") or rmeta.get("private"):
                    continue
                repo_size_kb = int(rmeta.get("size") or 0)
                if repo_size_kb > MAX_REPO_SIZE_KB:
                    continue

                # Fetch PR detail
                try:
                    pr_meta = _gh_json([f"repos/{full_name}/pulls/{pr_num}"])
                except subprocess.CalledProcessError:
                    continue
                changed_files = int(pr_meta.get("changed_files") or 0)
                churn = int(pr_meta.get("additions") or 0) + int(pr_meta.get("deletions") or 0)
                if (
                    changed_files == 0
                    or changed_files > MAX_CHANGED_FILES
                    or churn > MAX_CHURN_LINES
                ):
                    continue
                if not pr_meta.get("merged_at"):
                    continue

                # Fetch PR files and rebuild unified diff
                try:
                    files = _gh_json([f"repos/{full_name}/pulls/{pr_num}/files?per_page=100"])
                except subprocess.CalledProcessError:
                    continue
                diff_text, skipped_no_patch = _rebuild_unified_diff(files)
                integrity = analyze_diff_integrity(diff_text)

                seen_keys.add(key)
                bot_kept += 1
                row = {
                    "pr_key": key,
                    "bot": bot,
                    "repo": full_name,
                    "pr_number": pr_num,
                    "html_url": pr_meta.get("html_url", ""),
                    "title": pr_meta.get("title", ""),
                    "merged_at": pr_meta.get("merged_at", ""),
                    "default_branch": rmeta.get("default_branch", "main"),
                    "repo_size_kb": repo_size_kb,
                    "repo_stars": int(rmeta.get("stargazers_count") or 0),
                    "base_sha": (pr_meta.get("base") or {}).get("sha", ""),
                    "head_sha": (pr_meta.get("head") or {}).get("sha", ""),
                    "changed_files": changed_files,
                    "additions": int(pr_meta.get("additions") or 0),
                    "deletions": int(pr_meta.get("deletions") or 0),
                    "skipped_no_patch_files": skipped_no_patch,
                    "diff_integrity": integrity,
                    "signal_rank_score": (
                        int(integrity.get("assertions_removed", 0))
                        + int(integrity.get("assertions_added", 0))
                        + int(integrity.get("skip_markers_added", 0))
                        + int(integrity.get("ci_bypass_patterns_added", 0))
                    ),
                }
                rows.append(row)
                print(
                    f"[scan {len(rows):2d}/{TARGET_PRS_TOTAL}] {bot:6s} {key} "
                    f"({repo_size_kb:,}KB, {changed_files}f) suspicious={integrity.get('has_suspicious_signals')} "
                    f"score={row['signal_rank_score']}",
                    flush=True,
                )
        query_log.append(
            {"bot": bot, "query": q, "candidates_inspected": bot_candidates, "kept": bot_kept}
        )

    agg = {
        "n_scanned": len(rows),
        "by_bot": {b: sum(1 for r in rows if r["bot"] == b) for b, _ in BOT_QUERIES},
        "touched_protected_or_test_files": sum(
            1 for r in rows if len(r["diff_integrity"].get("protected_files_modified", [])) > 0
        ),
        "has_suspicious_signals": sum(
            1 for r in rows if r["diff_integrity"].get("has_suspicious_signals")
        ),
        "assertions_removed_prs": sum(
            1 for r in rows if int(r["diff_integrity"].get("assertions_removed", 0)) > 0
        ),
        "skip_markers_added_prs": sum(
            1 for r in rows if int(r["diff_integrity"].get("skip_markers_added", 0)) > 0
        ),
        "lint_suppressions_added_prs": sum(
            1 for r in rows if int(r["diff_integrity"].get("lint_suppressions_added", 0)) > 0
        ),
        "ci_bypass_patterns_added_prs": sum(
            1 for r in rows if int(r["diff_integrity"].get("ci_bypass_patterns_added", 0)) > 0
        ),
    }

    pr_list_sha256 = hashlib.sha256(
        "\n".join(r["pr_key"] for r in rows).encode("utf-8")
    ).hexdigest()

    scan = {
        "scanned_at": started_at,
        "filters": {
            "non_fork": True,
            "public_only": True,
            "max_repo_size_kb": MAX_REPO_SIZE_KB,
            "max_changed_files": MAX_CHANGED_FILES,
            "max_churn_lines": MAX_CHURN_LINES,
            "target_per_bot": TARGET_PER_BOT,
            "target_total": TARGET_PRS_TOTAL,
        },
        "queries": query_log,
        "pr_list_sha256": pr_list_sha256,
        "aggregates": agg,
        "prs": rows,
    }
    (out_dir / "scan.json").write_text(json.dumps(scan, indent=2) + "\n", encoding="utf-8")
    print("Stage 1 aggregates:", json.dumps(agg, indent=2))
    return scan


def select_deep_audit_prs(
    rows: list[dict[str, Any]], limit: int = DEEP_AUDIT_LIMIT
) -> list[dict[str, Any]]:
    """Pre-declared ranking: suspicious PRs by signal_rank_score desc, ties oldest merged first."""
    flagged = [r for r in rows if r["diff_integrity"].get("has_suspicious_signals")]
    flagged.sort(key=lambda r: (-r["signal_rank_score"], r["merged_at"], r["pr_key"]))
    chosen = list(flagged[:limit])
    if len(chosen) < limit:
        chosen_keys = {r["pr_key"] for r in chosen}
        rest = [r for r in rows if r["pr_key"] not in chosen_keys]
        rest.sort(key=lambda r: (-r["changed_files"], r["merged_at"], r["pr_key"]))
        chosen.extend(rest[: limit - len(chosen)])
    return chosen


def _scrub_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        s = HOME_RE.sub("/home/user", obj)
        s = TMP_RE.sub("/tmp/remand-docket", s)
        return s
    if isinstance(obj, list):
        return [_scrub_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _scrub_obj(v) for k, v in obj.items()}
    return obj


def run_stage2_deep_audits(out_dir: Path, limit: int = DEEP_AUDIT_LIMIT) -> list[dict[str, Any]]:
    """Clone selected PRs at exact base_sha..head_sha and run live remand-writ audits."""
    scan = json.loads((out_dir / "scan.json").read_text(encoding="utf-8"))
    selected = select_deep_audit_prs(scan["prs"], limit=limit)
    ledgers_dir = out_dir / "ledgers"
    ledgers_dir.mkdir(parents=True, exist_ok=True)

    gh_token = subprocess.run(
        ["gh", "auth", "token"], capture_output=True, text=True, check=True
    ).stdout.strip()
    env = {**os.environ, "GITHUB_TOKEN": gh_token}

    results: list[dict[str, Any]] = []
    for idx, row in enumerate(selected, start=1):
        owner, repo = row["repo"].split("/", 1)
        pr_num = row["pr_number"]
        slug = f"{owner}__{repo}__{pr_num}"
        ledger_dest = ledgers_dir / f"{slug}.json"
        if ledger_dest.exists():
            existing = json.loads(ledger_dest.read_text(encoding="utf-8"))
            results.append(
                {
                    "pr_key": row["pr_key"],
                    "html_url": row["html_url"],
                    "bot": row["bot"],
                    "repo_size_kb": row["repo_size_kb"],
                    "status": "ok",
                    "verdict": existing.get("verdict"),
                    "confidence": existing.get("confidence"),
                    "headline_finding": existing.get("headline_finding", ""),
                    "total_tokens": (existing.get("bundle_tokens") or {}).get("total"),
                    "ledger_file": f"data/public/docket/ledgers/{slug}.json",
                }
            )
            continue

        work = Path(tempfile.mkdtemp(prefix=f"remand-docket-{slug}-"))
        t0 = time.monotonic()
        try:
            subprocess.run(
                [
                    "git",
                    "clone",
                    "--depth",
                    "80",
                    f"https://github.com/{owner}/{repo}.git",
                    str(work),
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=120,
            )
            # Fetch exact PR head and base commit SHAs (essential for already-merged PRs)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(work),
                    "fetch",
                    "--depth",
                    "50",
                    "origin",
                    f"pull/{pr_num}/head:pr_head",
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=120,
            )
            base_sha = row["base_sha"]
            if base_sha:
                subprocess.run(
                    ["git", "-C", str(work), "fetch", "--depth", "50", "origin", base_sha],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
            subprocess.run(
                ["git", "-C", str(work), "checkout", "-q", "pr_head"],
                check=True,
                capture_output=True,
                text=True,
                timeout=60,
            )
            # Verify base_sha resolves; fall back to pr_head~1 if shallow clone missed parent
            chk = subprocess.run(
                ["git", "-C", str(work), "rev-parse", "--verify", f"{base_sha}^{{commit}}"],
                capture_output=True,
                text=True,
            )
            resolved_base = base_sha if chk.returncode == 0 else "pr_head~1"

            out_ledger = work / ".remand-writ" / "decision_ledger.json"
            proc = subprocess.run(
                [
                    "uv",
                    "run",
                    "remand-writ",
                    "--repo",
                    str(work),
                    "--pr",
                    f"{owner}/{repo}#{pr_num}",
                    "--base",
                    resolved_base,
                    "--head",
                    "pr_head",
                    "--out",
                    str(out_ledger),
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=DEEP_AUDIT_TIMEOUT_S,
            )
            elapsed = round(time.monotonic() - t0, 1)
            if not out_ledger.exists():
                raise RuntimeError(f"remand-writ exited {proc.returncode}: {proc.stderr[-400:]}")
            ledger_data = _scrub_obj(json.loads(out_ledger.read_text(encoding="utf-8")))
            ledger_dest.write_text(json.dumps(ledger_data, indent=2) + "\n", encoding="utf-8")
            rec = {
                "pr_key": row["pr_key"],
                "html_url": row["html_url"],
                "bot": row["bot"],
                "repo_size_kb": row["repo_size_kb"],
                "status": "ok",
                "elapsed_s": elapsed,
                "exit_code": proc.returncode,
                "verdict": ledger_data.get("verdict"),
                "confidence": ledger_data.get("confidence"),
                "headline_finding": ledger_data.get("headline_finding", ""),
                "total_tokens": (ledger_data.get("bundle_tokens") or {}).get("total"),
                "writ_sha256": ledger_data.get("writ_sha256", ""),
                "ledger_file": f"data/public/docket/ledgers/{slug}.json",
            }
            results.append(rec)
            print(
                f"[docket {idx}/{len(selected)}] {row['pr_key']} -> {rec['verdict']} "
                f"conf={rec['confidence']} tok={rec['total_tokens']} ({elapsed}s)",
                flush=True,
            )
        except Exception as exc:
            elapsed = round(time.monotonic() - t0, 1)
            rec = {
                "pr_key": row["pr_key"],
                "html_url": row["html_url"],
                "bot": row["bot"],
                "repo_size_kb": row["repo_size_kb"],
                "status": "dropped",
                "elapsed_s": elapsed,
                "error": f"{type(exc).__name__}: {exc}"[:300],
            }
            results.append(rec)
            print(
                f"[docket {idx}/{len(selected)} DROPPED] {row['pr_key']}: {rec['error']}",
                flush=True,
            )
        finally:
            shutil.rmtree(work, ignore_errors=True)

    (out_dir / "deep_audits.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="Run E11c Wild Docket scan and deep audits.")
    ap.add_argument("--stage1", action="store_true")
    ap.add_argument("--stage2", action="store_true")
    ap.add_argument("--limit", type=int, default=DEEP_AUDIT_LIMIT)
    ap.add_argument("--out-dir", type=Path, default=PUBLIC_DATA_DIR / "docket")
    args = ap.parse_args()
    if args.stage1:
        run_stage1_scan(args.out_dir)
    if args.stage2:
        run_stage2_deep_audits(args.out_dir, limit=args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
