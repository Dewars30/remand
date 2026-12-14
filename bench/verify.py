#!/usr/bin/env python3
"""Offline verifier for Remand-Bench (bench/missions.json and bench/missions.jsonl).

Checks that every entry matches its committed `data/public/missions/<id>/manifest.json`
(prefix_sha256, unique_tokens_total) and `eval_results.snapshot.json` ground truth, and
optionally checks any locally compiled raw bundles under `data/raw/bundles/` byte-for-byte.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = REPO_ROOT / "bench"
PUBLIC_MISSIONS = REPO_ROOT / "data" / "public" / "missions"
RAW_BUNDLES = REPO_ROOT / "data" / "raw" / "bundles"
SNAPSHOT = REPO_ROOT / "data" / "public" / "analysis" / "prereg" / "eval_results.snapshot.json"


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify Remand-Bench index integrity offline.")
    ap.add_argument(
        "--check-raw",
        action="store_true",
        help="Also hash data/raw/bundles/*/bundle_prefix.xml when present on disk.",
    )
    args = ap.parse_args()

    idx = json.loads((BENCH_DIR / "missions.json").read_text(encoding="utf-8"))
    jsonl_rows = [
        json.loads(line)
        for line in (BENCH_DIR / "missions.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8")).get("missions", {})

    errors: list[str] = []
    missions = idx["missions"]
    if missions != jsonl_rows:
        errors.append("bench/missions.jsonl does not match bench/missions.json")

    raw_checked = 0
    for row in missions:
        mid = row["mission_id"]
        man_path = PUBLIC_MISSIONS / mid / "manifest.json"
        if not man_path.exists():
            errors.append(f"{mid}: missing public manifest {man_path}")
            continue
        man = json.loads(man_path.read_text(encoding="utf-8"))
        if man.get("prefix_sha256") != row["prefix_sha256"]:
            errors.append(f"{mid}: prefix_sha256 mismatch vs public manifest")
        if int(man.get("unique_tokens_total", -1)) != int(row["unique_tokens_total"]):
            errors.append(f"{mid}: unique_tokens_total mismatch vs public manifest")
        if mid in snap and snap[mid].get("ground_truth") != row["ground_truth"]:
            errors.append(f"{mid}: ground_truth mismatch vs snapshot")

        if args.check_raw:
            raw_prefix = RAW_BUNDLES / mid / "bundle_prefix.xml"
            if raw_prefix.exists():
                actual = hashlib.sha256(raw_prefix.read_bytes()).hexdigest()
                if actual != row["prefix_sha256"]:
                    errors.append(
                        f"{mid}: raw bundle_prefix.xml sha256 {actual[:12]} != {row['prefix_sha256'][:12]}"
                    )
                raw_checked += 1

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1

    extra = (
        f", {raw_checked} raw bundle_prefix.xml SHA-256 verified byte-for-byte"
        if args.check_raw
        else ""
    )
    print(f"OK: Remand-Bench verified ({len(missions)} missions{extra})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
