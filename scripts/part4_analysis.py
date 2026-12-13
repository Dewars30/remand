"""PREREG part 4 analysis (prereg4-rep, replication of E6). No API calls.

    uv run python scripts/part4_analysis.py [--out DIR]

Reads DIR/eval_results.snapshot.json and DIR/error_tags.json (default DIR =
data/public/analysis/prereg; refresh them as in scripts/prereg_tables.py) and writes
DIR/prereg4-rep/part4.json, part4.md and the standard figures for part 4 alone.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from remand.config import PUBLIC_DATA_DIR
from remand.eval.analysis import analyze
from remand.eval.part4 import PART4_RUN, part4_analysis, part4_markdown

DEFAULT_OUT = PUBLIC_DATA_DIR / "analysis" / "prereg"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    snap = args.out / "eval_results.snapshot.json"
    tags_path = args.out / "error_tags.json"
    results = json.loads(snap.read_text())
    tags = json.loads(tags_path.read_text()).get("attempts", {})
    out_dir = args.out / PART4_RUN
    analyze(snap, out_dir, run_id=PART4_RUN, error_tags_path=tags_path)
    table = part4_analysis(results, tags)
    table["source"] = {
        "eval_results_snapshot": snap.name,
        "eval_results_sha256": hashlib.sha256(snap.read_bytes()).hexdigest(),
        "error_tags_sha256": hashlib.sha256(tags_path.read_bytes()).hexdigest(),
        "prereg": "experiments/PREREG_part4.md",
    }
    (out_dir / "part4.json").write_text(json.dumps(table, indent=2) + "\n", encoding="utf-8")
    (out_dir / "part4.md").write_text(part4_markdown(table), encoding="utf-8")
    print(json.dumps(table["decision"], indent=2))


if __name__ == "__main__":
    main()
