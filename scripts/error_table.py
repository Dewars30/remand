"""Tag every failed attempt in eval_results.json and build the errors-per-arm table. No API calls.

    uv run python scripts/error_table.py [--results PATH] [--out PATH] [--run-id ID ...] [--markdown]

Writes data/public/error_tags.json: one tag per failed attempt (keyed by its checkpoint path),
with the evidence used, plus a per run_id x arm summary. The README tables read the committed
file, so CI never needs data/raw. Run it (via `make claims`) whenever eval_results.json changes.

Scoring follows PREREG part 2 line 148: a cell is scored on its final ok attempt; errors and
aborted attempts count neither as correct nor toward n. Per arm the table reports n scored,
failed cells (no ok attempt) by the tag of their final attempt, and attempts.

Tags (first rule that matches):
  window_rejection       Snap HTTP 400 "Input exceeds the token limit" (rejected before processing)
  dns_failure            "Transport error: [Errno 8] nodename nor servname provided, or not known"
  infrastructure         the retry policy's other infrastructure errors (408/409/429/5xx, timeouts,
                         dropped connections, empty body)
  output_cap_truncation  a returned Savant response that stopped at its max_tokens cap
                         (completion_tokens >= cap in the run ledger), so the JSON is cut off
  response_parse_error   any other returned response that failed to parse or validate
  budget_abort           a spend or call-limit stop (status "aborted")
  other                  anything else
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from remand.eval.errors import cell_table, errors_text

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "public" / "eval_results.json"
OUT = ROOT / "data" / "public" / "error_tags.json"
CHECKPOINTS = ROOT / "data" / "raw"  # eval_results "checkpoint" paths are relative to data/raw
SAVANT_MAX_TOKENS = 32_768

INFRA = re.compile(
    r"JSONDecodeError: Expecting value: line 1 column 1 \(char 0\)|Timeout|timed out|"
    r"ConnectError|RemoteProtocolError|ReadError|WriteError|PoolTimeout|"
    r"HTTP(Status)?Error.*\b(408|409|429|5\d\d)\b|\b(500|502|503|504|529)\b|Connection (reset|aborted|refused)"
)
DNS = "Transport error: [Errno 8] nodename nor servname provided, or not known"
WINDOW = "exceeds the token limit"
PARSE = re.compile(r"JSONDecodeError|ValidationError|schema|KeyError|TypeError: .*verdict", re.I)
TAGS = (
    "window_rejection",
    "dns_failure",
    "infrastructure",
    "output_cap_truncation",
    "response_parse_error",
    "budget_abort",
    "other",
)


def _ledger_completion(run: dict[str, Any], cache: dict[str, list[dict[str, Any]]]) -> int | None:
    """Largest Savant completion_tokens the run ledger recorded for this attempt, if available."""
    run_id = run["run_id"]
    if run_id not in cache:
        path = CHECKPOINTS / "eval_checkpoints" / run_id / "ledger.jsonl"
        cache[run_id] = (
            [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
            if path.exists()
            else []
        )
    vals = [
        e.get("completion_tokens") or 0
        for e in cache[run_id]
        if e.get("kind") == "savant"
        and e.get("mission_id") == run["mission_id"]
        and e.get("arm") == run["arm"]
        and e.get("repeat") == run["repeat"]
        and e.get("attempt", 1) == run["attempt"]
    ]
    return max(vals) if vals else None


def classify(run: dict[str, Any], completion_tokens: int | None) -> tuple[str, dict[str, Any]]:
    err = run.get("error") or ""
    if run.get("status") == "aborted":
        return "budget_abort", {}
    if WINDOW in err:
        return "window_rejection", {}
    if DNS in err:
        return "dns_failure", {}
    if INFRA.search(err):
        return "infrastructure", {}
    if completion_tokens is not None and completion_tokens >= SAVANT_MAX_TOKENS:
        return "output_cap_truncation", {
            "completion_tokens": completion_tokens,
            "cap": SAVANT_MAX_TOKENS,
        }
    if PARSE.search(err):
        ev = {"completion_tokens": completion_tokens} if completion_tokens is not None else {}
        return "response_parse_error", ev
    return "other", {}


def _runs(results: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for mission in results["missions"].values():
        for arm in mission.get("arms", {}).values():
            out.extend(arm.get("runs", []))
    return out


def build(results: dict[str, Any], previous: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tag failed attempts. Keeps a previous tag when the raw ledger is not available."""
    prev = (previous or {}).get("attempts", {})
    cache: dict[str, list[dict[str, Any]]] = {}
    attempts: dict[str, Any] = {}
    for run in _runs(results):
        if run.get("status") == "ok" or run.get("derived_from"):
            continue
        key = run["checkpoint"]
        comp = _ledger_completion(run, cache)
        if comp is None and key in prev:
            attempts[key] = prev[key]
            continue
        tag, evidence = classify(run, comp)
        attempts[key] = {
            "run_id": run["run_id"],
            "mission_id": run["mission_id"],
            "arm": run["arm"],
            "repeat": run["repeat"],
            "attempt": run["attempt"],
            "tag": tag,
            "error": (run.get("error") or "")[:300],
            **({"evidence": evidence} if evidence else {}),
        }
    return {
        "tags": list(TAGS),
        "attempts": dict(sorted(attempts.items())),
        "summary": summarize(results, attempts),
    }


def summarize(
    results: dict[str, Any], tags: dict[str, Any], first_attempt_only: set[str] | None = None
) -> dict[str, dict[str, Any]]:
    """Per run_id x arm table. first_attempt_only holds "run_id/mission_id/arm" keys whose later
    attempts are left out, giving the as-pre-registered view of a post-hoc re-send."""
    drop = first_attempt_only or set()
    by: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in _runs(results):
        if r.get("derived_from"):
            continue
        if f"{r['run_id']}/{r['mission_id']}/{r['arm']}" in drop and r["attempt"] > 1:
            continue
        by[(r["run_id"], r["arm"])].append(r)
    out: dict[str, dict[str, Any]] = defaultdict(dict)
    for (run_id, arm), runs in sorted(by.items()):
        out[run_id][arm] = cell_table(runs, tags)
    return dict(out)


def markdown(summary: dict[str, dict[str, Any]], run_ids: list[str] | None = None) -> str:
    lines = []
    for run_id, arms in summary.items():
        if run_ids and run_id not in run_ids:
            continue
        lines += [
            f"**{run_id}**",
            "",
            "| Arm | Cells | n scored | Errors (cells, by tag) | Attempts | Failed attempts, by tag |",
            "|---|---:|---:|---|---:|---|",
        ]
        for arm, row in arms.items():
            att = ", ".join(f"{t} {k}" for t, k in row["attempt_errors"].items()) or "0"
            lines.append(
                f"| {arm} | {row['cells']} | {row['n_scored']} | {errors_text(row)} | {row['attempts']} | {att} |"
            )
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--run-id", action="append", default=None)
    ap.add_argument("--markdown", action="store_true", help="also print the table")
    ap.add_argument(
        "--as-preregistered",
        action="append",
        default=[],
        metavar="RUN/MISSION/ARM",
        help="with --markdown, add a table that leaves out this cell's attempts after the first",
    )
    args = ap.parse_args()
    results = json.loads(args.results.read_text())
    previous = json.loads(args.out.read_text()) if args.out.exists() else None
    data = build(results, previous)
    args.out.write_text(json.dumps(data, indent=1) + "\n")
    print(f"wrote {args.out}: {len(data['attempts'])} failed attempts tagged", file=sys.stderr)
    if args.markdown:
        print(markdown(data["summary"], args.run_id))
        if args.as_preregistered:
            keys = set(args.as_preregistered)
            runs = sorted({k.split("/")[0] for k in keys})
            view = summarize(results, data["attempts"], keys)
            print("As pre-registered (first attempt only for: " + ", ".join(sorted(keys)) + ")\n")
            print(markdown(view, runs))


if __name__ == "__main__":
    main()
