"""Calibrate Snap's token count against ours from completed calls (no API calls).

For every Snap call checkpointed in the given runs (snap_trace and snap_l234 stage files, and the
Snap step of C_NEEDLE), re-render the exact request with the capture client and compare Snap's
reported `input_tokens` with our o200k_base count of the same request
(`benchmark.snap_request_o200k`: state + JSON questions). Re-rendering is exact for these runs:
experiments/request_hashes_snap_window.json shows the current harness renders every part-1 and
part-2 request byte-identically to the code that sent it.

    uv run python scripts/snap_token_ratio.py --out experiments/snap_token_ratio.json \
        prereg1-E1-E5 prereg2-E6
"""

from __future__ import annotations

import argparse
import json
import statistics
import tempfile
from pathlib import Path
from typing import Any

from remand.eval import benchmark as bm


def _rendered(ctx: Any, kind: str) -> dict[str, Any]:
    capture = bm._CaptureClient()
    if kind == "snap_trace":
        bm.run_snap_triage(capture, ctx.records, ctx.handoff_xml)
    elif kind == "snap_l234":
        bm.run_snap_l234(capture, ctx.records, ctx.handoff_xml)
    else:  # needle: the Snap step of C_NEEDLE
        with tempfile.TemporaryDirectory() as tmp:
            bm._run_arm(capture, ctx, Path(tmp), "C_NEEDLE", 1, bm.RunOptions(run_id="ratio"))
    (req,) = [r for r in capture.requests if r["endpoint"] == "snap"]
    return req


def _calls(run_dir: Path) -> list[tuple[str, str, int, int]]:
    """(mission_id, kind, repeat, snap_input_tokens) for every completed Snap call."""
    out = []
    for p in sorted(run_dir.glob("*__stage_*__r*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        meta, res = d["meta"], d["result"]
        if res.get("input_tokens"):
            out.append((meta["mission_id"], meta["stage"], meta["repeat"], res["input_tokens"]))
    for p in sorted(run_dir.glob("*__C_NEEDLE__r*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        res = d.get("result") or {}
        if (res.get("snap_needle") or {}).get("called") and res.get("snap_input_tokens"):
            mission_id = p.name.split("__C_NEEDLE__")[0]
            repeat = int(p.stem.rsplit("__r", 1)[1])
            out.append((mission_id, "needle", repeat, res["snap_input_tokens"]))
    return out


def _stats(xs: list[float]) -> dict[str, Any]:
    return {
        "n": len(xs),
        "min": round(min(xs), 4),
        "median": round(statistics.median(xs), 4),
        "max": round(max(xs), 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("runs", nargs="+")
    args = ap.parse_args()
    bm._LOG_ENABLED = False
    rows: list[dict[str, Any]] = []
    cache: dict[tuple[str, str], tuple[int, int]] = {}
    for run_id in args.runs:
        for mission_id, kind, repeat, snap_tokens in _calls(bm.CHECKPOINT_ROOT / run_id):
            if (mission_id, kind) not in cache:
                print(f"{run_id} {mission_id} {kind}", flush=True)
                req = _rendered(bm._load_context(mission_id), kind)
                cache[(mission_id, kind)] = (
                    bm.count_tokens(req["state"]),
                    bm.count_tokens(json.dumps(req["questions"], ensure_ascii=False)),
                )
            state, questions = cache[(mission_id, kind)]
            rows.append(
                {
                    "run_id": run_id,
                    "mission_id": mission_id,
                    "snap_call": kind,
                    "repeat": repeat,
                    "snap_input_tokens": snap_tokens,
                    "o200k_state": state,
                    "o200k_questions": questions,
                    "ratio": round(snap_tokens / (state + questions), 6),
                }
            )
    ratios = [r["ratio"] for r in rows]
    by_call = {
        k: _stats([r["ratio"] for r in rows if r["snap_call"] == k])
        for k in sorted({r["snap_call"] for r in rows})
    }
    report = {
        "what": (
            "Snap's reported input_tokens / our o200k_base count of the same request "
            "(state + json.dumps(questions, ensure_ascii=False)), for every completed Snap call."
        ),
        "script": "scripts/snap_token_ratio.py",
        "runs": args.runs,
        "ratio": _stats(ratios),
        "ratio_by_snap_call": by_call,
        "calls": rows,
    }
    Path(args.out).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ratio": report["ratio"], "by_call": by_call}, indent=1))


if __name__ == "__main__":
    main()
