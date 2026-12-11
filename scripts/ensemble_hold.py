"""ENSEMBLE_HOLD, the derived arm pre-registered in experiments/PREREG_part2.md (no API calls).

Per mission and repeat r, take the final ok attempt of SNAP_L234 r and of C r:
- HOLD if either says HOLD;
- SHIP only if both say SHIP;
- ABSTAIN otherwise (one abstains and neither holds).
If either constituent has no ok attempt for r, the ensemble cell for r is an error.

Usage: uv run python scripts/ensemble_hold.py [--results data/public/eval_results.json] [--run-id ID]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

CONSTITUENTS = ("SNAP_L234", "C")


def combine(snap: str | None, c: str | None) -> str | None:
    if snap is None or c is None:
        return None
    if "HOLD" in (snap, c):
        return "HOLD"
    if snap == c == "SHIP":
        return "SHIP"
    return "ABSTAIN"


def _final_ok(runs: list[dict[str, Any]], run_id: str | None) -> dict[int, str]:
    out: dict[int, tuple[int, str]] = {}
    for r in runs:
        if r.get("status") != "ok" or (run_id and r.get("run_id") != run_id):
            continue
        prev = out.get(r["repeat"])
        if prev is None or r["attempt"] > prev[0]:
            out[r["repeat"]] = (r["attempt"], r["verdict"])
    return {k: v for k, (_, v) in out.items()}


def ensemble(results: dict[str, Any], run_id: str | None = None) -> list[dict[str, Any]]:
    missions = results["missions"]
    rows = []
    for m in missions if isinstance(missions, list) else missions.values():
        arms = m.get("arms", {})
        if not all(a in arms for a in CONSTITUENTS):
            continue
        snap = _final_ok(arms["SNAP_L234"]["runs"], run_id)
        c = _final_ok(arms["C"]["runs"], run_id)
        for r in sorted(set(snap) | set(c)):
            verdict = combine(snap.get(r), c.get(r))
            rows.append(
                {
                    "mission_id": m["mission_id"],
                    "ground_truth": m["ground_truth"],
                    "repeat": r,
                    "snap_l234": snap.get(r),
                    "c": c.get(r),
                    "verdict": verdict,
                    "status": "ok" if verdict else "error",
                    "correct": verdict == m["ground_truth"] if verdict else None,
                }
            )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=Path("data/public/eval_results.json"))
    ap.add_argument("--run-id", default=None)
    a = ap.parse_args()
    rows = ensemble(json.loads(a.results.read_text(encoding="utf-8")), a.run_id)
    for row in rows:
        print(json.dumps(row))
    ok = [r for r in rows if r["status"] == "ok"]
    print(
        f"ENSEMBLE_HOLD: {sum(r['correct'] for r in ok)}/{len(ok)} correct, {len(rows) - len(ok)} errors"
    )


if __name__ == "__main__":
    main()
