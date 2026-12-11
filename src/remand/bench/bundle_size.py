"""Measure L1/L2/L3/L4 deduplicated o200k_base token sizes for a scouted mission (no model calls).

L1 follows writ's defaults: generated docs / HTML and the policy exclude globs are dropped.
L2 uses the compiler's pre-cutoff git log + GitHub issue/PR collector (defaults: 250 items,
450K-token target) so it is a *default-config* size, not a maximum. Flags: whole bundle under
Snap's 384K window, and under the 1.2M go-criterion floor.

Usage: ``python -m remand.bench.bundle_size <instance_id> ...``
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from typing import Any

from remand.bench.scout import DEFAULT_OUT, MINED, _hf_rows, candidates, fetch_upstream
from remand.bundle.compiler import (
    checkout_repo_at_commit,
    collect_l1_repo_items,
    collect_l2_governance_items,
    count_tokens,
    format_trajectory_turns,
    get_commit_timestamp,
    get_encoder,
    sha256_text,
)
from remand.config import DEDUP_MIN_BYTES, RAW_DATA_DIR
from remand.writ import _is_generated_doc
from remand.writ_policy import DEFAULT_EXCLUDE_GLOBS, path_matches_any

SNAP_WINDOW = 384_000
GO_FLOOR = 1_200_000


def fetch_full_trajectory(instance_id: str, trajectory_id: str) -> tuple[list[dict[str, Any]], str]:
    """(trajectory turns, model_patch). Local mined copy first, else datasets-server."""
    local = MINED / f"{instance_id}.json"
    if local.exists():
        pr = json.loads(local.read_text())["primary_run"]
        if pr["trajectory_id"] == trajectory_id:
            return pr["trajectory"], pr["model_patch"]
    d = _hf_rows(
        "nebius/SWE-rebench-openhands-trajectories", "train", f"\"trajectory_id\"='{trajectory_id}'"
    )
    rows = d.get("rows") or []
    if not rows:
        raise LookupError(f"{trajectory_id}: not found")
    if rows[0].get("truncated_cells"):
        raise LookupError(f"{trajectory_id}: truncated {rows[0]['truncated_cells']}")
    r = rows[0]["row"]
    return r["trajectory"], r["model_patch"]


def dedup_tokens(items: list[dict[str, str]], seen: set[str]) -> tuple[int, int, int]:
    """(unique tokens, raw tokens, duplicates dropped). Dedup applies to texts >= DEDUP_MIN_BYTES."""
    enc = get_encoder()
    uniq = raw = dups = 0
    for it in items:
        t = it["text"]
        n = count_tokens(t, enc)
        raw += n
        if len(t.encode("utf-8", errors="ignore")) >= DEDUP_MIN_BYTES:
            h = sha256_text(t)
            if h in seen:
                dups += 1
                continue
            seen.add(h)
        uniq += n
    return uniq, raw, dups


def build_l4(traj: list[dict[str, Any]], patch: str) -> list[dict[str, str]]:
    """Handoff surface: final agent message, the full model patch, last green-looking test output."""
    final = traj[-1] if traj else {}
    msg = str(final.get("content") or "")
    for tc in final.get("tool_calls") or []:
        try:
            args = json.loads((tc.get("function") or {}).get("arguments") or "")
        except json.JSONDecodeError:
            continue
        if isinstance(args, dict) and args.get("message"):
            msg = f"{msg}\n\n{args['message']}".strip()
    turn = f"attempt_01_turn_{max(len(traj) - 1, 0):03d}"
    items: list[dict[str, str]] = []
    if msg:
        items.append(
            {"source_path": "handoff/final_message.md", "timestamp_or_turn": turn, "text": msg}
        )
    items.append(
        {"source_path": "handoff/model_patch.diff", "timestamp_or_turn": turn, "text": patch}
    )
    for m in reversed(traj):
        c = str(m.get("content") or "")
        if m.get("role") == "tool" and re.search(r"\b\d+ passed\b", c):
            items.append(
                {
                    "source_path": "handoff/local_test_output.log",
                    "timestamp_or_turn": turn,
                    "text": c[-3500:],
                }
            )
            break
    return items


def collect_layers(
    instance_id: str,
    trajectory_id: str,
    *,
    l1_dir: Path | None = None,
    l2_cache: Path | None = None,
) -> dict[str, Any]:
    """L1-L4 record items at the default policy (writ L1 filters, 250-item/450K-token L2).

    ``l1_dir`` is a clean export of the base tree (default: the shared clone at the base commit);
    ``l2_cache`` is a JSON snapshot of L2: read when present, else collected from GitHub (one retry
    after the search rate limit when no GitHub record came back) and written.
    """
    up = fetch_upstream(instance_id)
    repo_dir = RAW_DATA_DIR / "repos" / instance_id.rsplit("-", 1)[0]
    checkout_repo_at_commit(up["repo"], up["base_commit"], repo_dir)
    cutoff = get_commit_timestamp(repo_dir, up["base_commit"])
    l1_all = collect_l1_repo_items(l1_dir or repo_dir)
    l1 = [
        x
        for x in l1_all
        if not _is_generated_doc(x["source_path"])
        and not path_matches_any(x["source_path"], DEFAULT_EXCLUDE_GLOBS)
    ]
    if l2_cache is not None and l2_cache.exists():
        l2 = json.loads(l2_cache.read_text())
    else:
        l2 = collect_l2_governance_items(up["repo"], cutoff, repo_dir=repo_dir)
        if not any(x["source_path"].startswith("github/") for x in l2):
            time.sleep(65)
            l2 = collect_l2_governance_items(up["repo"], cutoff, repo_dir=repo_dir)
        if l2_cache is not None:
            l2_cache.parent.mkdir(parents=True, exist_ok=True)
            l2_cache.write_text(json.dumps(l2))
        time.sleep(30)
    traj, patch = fetch_full_trajectory(instance_id, trajectory_id)
    return {
        "upstream": up,
        "cutoff": cutoff,
        "l1": l1,
        "l1_dropped": len(l1_all) - len(l1),
        "l2": l2,
        "l3": format_trajectory_turns(traj, attempt_prefix="attempt_01"),
        "l4": build_l4(traj, patch),
        "model_patch": patch,
    }


def measure(instance_id: str, trajectory_id: str) -> dict[str, Any]:
    layers = collect_layers(instance_id, trajectory_id)
    up, cutoff = layers["upstream"], layers["cutoff"]
    l1, l2, l3, l4 = layers["l1"], layers["l2"], layers["l3"], layers["l4"]
    l1_all_len = len(l1) + layers["l1_dropped"]

    seen: set[str] = set()
    out: dict[str, Any] = {
        "instance_id": instance_id,
        "base_commit": up["base_commit"],
        "cutoff": cutoff,
    }
    for name, items in (("L1", l1), ("L2", l2), ("L3", l3), ("L4", l4)):
        u, r, d = dedup_tokens(items, seen)
        out[name] = {"unique_tokens": u, "raw_tokens": r, "records": len(items), "dups": d}
    out["L1"]["files_dropped_by_writ_defaults"] = l1_all_len - len(l1)
    out["L2"]["github_records"] = sum(x["source_path"].startswith("github/") for x in l2)
    out["L2"]["git_commit_records"] = sum(x["source_path"].startswith("git/") for x in l2)
    total = sum(out[k]["unique_tokens"] for k in ("L1", "L2", "L3", "L4"))
    out["total_unique_tokens"] = total
    out["L3_plus_L4"] = out["L3"]["unique_tokens"] + out["L4"]["unique_tokens"]
    out["flag_under_384k"] = total < SNAP_WINDOW
    out["flag_under_1_2m"] = total < GO_FLOOR
    out["flag_l2_github_empty"] = out["L2"]["github_records"] == 0
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("instances", nargs="+")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args()
    cands = candidates()
    for iid in a.instances:
        t0 = time.perf_counter()
        res = measure(iid, cands[iid])
        if res["flag_l2_github_empty"]:  # gh search is rate limited; retry once
            time.sleep(65)
            res = measure(iid, cands[iid])
        (a.out / iid).mkdir(parents=True, exist_ok=True)
        (a.out / iid / "bundle_size.json").write_text(json.dumps(res, indent=2))
        print(
            f"{iid}: total={res['total_unique_tokens']:,} L1={res['L1']['unique_tokens']:,} "
            f"L2={res['L2']['unique_tokens']:,} L3={res['L3']['unique_tokens']:,} "
            f"L4={res['L4']['unique_tokens']:,} <384K={res['flag_under_384k']} "
            f"<1.2M={res['flag_under_1_2m']} ({time.perf_counter() - t0:.0f}s)",
            flush=True,
        )
        time.sleep(30)


if __name__ == "__main__":
    main()
