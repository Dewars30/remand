"""Render every request a run's arms would send (no API calls) and hash each one.

Used to show that a harness change leaves already-run requests byte-identical: run it once with
the code that made the run (PYTHONPATH=<old tree>/src) and once with the new code, then diff.

    uv run python scripts/request_hashes.py --out new.json \
        --run prereg1-E1-E5:mission_01_organic,mission_02_flip_v2:A,B0,C

Each request is hashed as sha256 of json.dumps(request, sort_keys=True, ensure_ascii=False).
Output: {"code": <remand package path>, "runs": {run: {mission: {arm: [sha, ...]}}}}.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

import remand
from remand.eval import benchmark as bm


def _sha(obj: object) -> str:
    text = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def render(mission_id: str, arms: list[str]) -> dict[str, list[str]]:
    ctx = bm._load_context(mission_id)
    out: dict[str, list[str]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for arm in arms:
            capture = bm._CaptureClient()
            try:
                bm._run_arm(
                    capture, ctx, Path(tmp) / arm, arm, 1, bm.RunOptions(run_id="request-hashes")
                )
                out[arm] = [_sha(r) for r in capture.requests]
            except Exception as exc:  # noqa: BLE001 - recorded, compared like a hash
                out[arm] = [f"ERROR {type(exc).__name__}: {exc}"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument(
        "--run",
        action="append",
        required=True,
        help="run_id:mission,mission:arm,arm (repeatable)",
    )
    args = ap.parse_args()
    bm._LOG_ENABLED = False
    runs: dict[str, dict[str, dict[str, list[str]]]] = {}
    for spec in args.run:
        run_id, missions, arms = spec.split(":")
        for mission_id in missions.split(","):
            print(f"{run_id} {mission_id}", flush=True)
            runs.setdefault(run_id, {})[mission_id] = render(mission_id, arms.split(","))
    Path(args.out).write_text(
        json.dumps({"code": str(Path(remand.__file__).parent), "runs": runs}, indent=1) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
