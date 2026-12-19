"""Check available registered checkpoint prompt hashes for Parts 1–5.

Each checkpoint in data/raw/eval_checkpoints/<run_id>/ records `prompt_effective_sha256`, the
hash of the prompt the harness actually sent. This compares it with the registered value in
data/public/eval_results.json (`prompts.effective_sha256[arm]`). Part-1 checkpoints predate that
field; for them the recorded `prompt_bundle_sha256` is compared with `prompts.bundle_sha256` (part 1
used the v2 bundle unchanged for every arm, PREREG.md). It prints a table by run, arm
and harness commit, so cells whose `harness_commit` ends in `+dirty` can be checked directly.

Part 6 has no complete registered checkpoint-hash mapping and is outside this check. Part 7
uses verify_part7.py. data/raw is gitignored; without it this script reports a skip and exits 0.
Within the stated scope any mismatch or missing hash exits 1.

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
REGISTERED_PREFIXES = tuple(f"prereg{part}-" for part in range(1, 6))


def arm_checkpoints(run_dir: Path) -> list[dict]:
    """Meta of every arm checkpoint in a run (Snap stage files carry no arm prompt)."""
    metas = []
    for path in sorted(run_dir.glob("*.json")):
        if path.name in {"run.json", "spend_ledger.json"} or "__stage_" in path.name:
            continue
        meta = json.loads(path.read_text(encoding="utf-8")).get("meta", {})
        metas.append(meta | {"_file": path.name})
    return metas


def check(runs: list[str] | None) -> int:
    if runs and any(not run.startswith(REGISTERED_PREFIXES) for run in runs):
        print("Cannot verify requested run: registered checkpoint hashes cover Parts 1–5 only.")
        return 2
    if not CHECKPOINTS.is_dir():
        print(f"skipped: {CHECKPOINTS.relative_to(ROOT)} is not present (it is gitignored)")
        return 0
    prompts = json.loads(EVAL_RESULTS.read_text(encoding="utf-8"))["prompts"]
    registered = prompts["effective_sha256"]
    run_dirs = sorted(
        d
        for d in CHECKPOINTS.iterdir()
        if d.is_dir() and d.name.startswith(REGISTERED_PREFIXES) and (not runs or d.name in runs)
    )
    if not run_dirs:
        print("No in-scope checkpoint runs found.")
        return 2
    if runs and set(runs) != {d.name for d in run_dirs}:
        print("One or more requested checkpoint runs are missing.")
        return 2
    print("Scope: Parts 1–5 registered checkpoint hashes only. Part 6 is unverified here.")
    tally: Counter[tuple[str, str, str, str]] = Counter()
    bad = []
    for run_dir in run_dirs:
        metas = arm_checkpoints(run_dir)
        if not metas:
            bad.append(f"{run_dir.name}: no arm checkpoints found")
        for meta in metas:
            arm = meta.get("arm", "?")
            if run_dir.name.startswith("prereg1-") and "prompt_effective_sha256" not in meta:
                field, got, want = (
                    "bundle",
                    meta.get("prompt_bundle_sha256"),
                    prompts["bundle_sha256"],
                )
            else:
                field, got, want = (
                    "effective",
                    meta.get("prompt_effective_sha256"),
                    registered.get(arm),
                )
            ok = arm in registered and got is not None and got == want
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
    print(
        f"{sum(k for (_, _, _, verdict), k in tally.items() if verdict.endswith(' match'))}"
        f"/{sum(tally.values())} available in-scope checkpoint hashes match."
    )
    return 1 if bad or not tally else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--run", action="append", help="limit to this run_id (repeatable)")
    return check(ap.parse_args().run)


if __name__ == "__main__":
    raise SystemExit(main())
