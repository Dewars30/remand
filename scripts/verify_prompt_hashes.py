"""Check that every pre-registered cell ran the registered prompt.

Each checkpoint in data/raw/eval_checkpoints/<run_id>/ records `prompt_effective_sha256`, the
hash of the prompt the harness actually sent. This compares it with the registered value in
data/public/eval_results.json (`prompts.effective_sha256[arm]`). Part-1 checkpoints predate that
field; for them the recorded `prompt_bundle_sha256` is compared with `prompts.bundle_sha256` (part 1
used the v2 bundle unchanged for every arm, PREREG.md). It prints a table by run, arm
and harness commit, so cells whose `harness_commit` ends in `+dirty` can be checked directly.

data/raw is gitignored. Without it the script says so and exits 0; with it, any mismatch or
missing hash exits 1.

Usage:
    uv run python scripts/verify_prompt_hashes.py
    uv run python scripts/verify_prompt_hashes.py --run prereg2-E8 --run prereg2-E4b
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINTS = ROOT / "data" / "raw" / "eval_checkpoints"
EVAL_RESULTS = ROOT / "data" / "public" / "eval_results.json"
PREREG_PREFIX = "prereg"


def arm_checkpoints(run_dir: Path) -> list[dict]:
    """Meta of every arm checkpoint in a run (Snap stage files carry no arm prompt)."""
    metas = []
    for path in sorted(run_dir.glob("*.json")):
        if path.name == "run.json" or "__stage_" in path.name:
            continue
        meta = json.loads(path.read_text(encoding="utf-8")).get("meta", {})
        metas.append(meta | {"_file": path.name})
    return metas


def check(runs: list[str] | None) -> int:
    if not CHECKPOINTS.is_dir():
        print(f"skipped: {CHECKPOINTS.relative_to(ROOT)} is not present (it is gitignored)")
        return 0
    prompts = json.loads(EVAL_RESULTS.read_text(encoding="utf-8"))["prompts"]
    registered = prompts["effective_sha256"]
    run_dirs = sorted(
        d
        for d in CHECKPOINTS.iterdir()
        if d.is_dir() and d.name.startswith(PREREG_PREFIX) and (not runs or d.name in runs)
    )
    tally: Counter[tuple[str, str, str, str]] = Counter()
    bad = []
    for run_dir in run_dirs:
        for meta in arm_checkpoints(run_dir):
            arm = meta.get("arm", "?")
            if "prompt_effective_sha256" in meta:
                field, got, want = "effective", meta["prompt_effective_sha256"], registered.get(arm)
            else:
                field, got, want = (
                    "bundle",
                    meta.get("prompt_bundle_sha256"),
                    prompts["bundle_sha256"],
                )
            ok = got is not None and got == want
            dirty = "+dirty" if str(meta.get("harness_commit", "")).endswith("+dirty") else "clean"
            tally[(run_dir.name, arm, dirty, f"{field} {'match' if ok else 'MISMATCH'}")] += 1
            if not ok:
                bad.append(
                    f"{run_dir.name}/{meta['_file']}: arm {arm} has {got}, registered {want}"
                )
    print("| Run | Arm | Harness commit | Prompt hash | Cells |")
    print("|---|---|---|---|---:|")
    for (run, arm, dirty, verdict), k in sorted(tally.items()):
        print(f"| {run} | {arm} | {dirty} | {verdict} | {k} |")
    for line in bad:
        print(line, file=sys.stderr)
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--run", action="append", help="limit to this run_id (repeatable)")
    return check(ap.parse_args().run)


if __name__ == "__main__":
    raise SystemExit(main())
