#!/usr/bin/env python3
"""Run PREREG part 5 (E10) analysis and write data/public/analysis/prereg/prereg5-e10/part5.{json,md}."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from remand.eval.part5 import PART5_RUN, part5_analysis, part5_markdown

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SNAPSHOT = (
    REPO_ROOT / "data" / "public" / "analysis" / "prereg" / "eval_results.snapshot.json"
)
DEFAULT_TAGS = REPO_ROOT / "data" / "public" / "analysis" / "prereg" / "error_tags.json"
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "public" / "analysis" / "prereg" / PART5_RUN


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Generate PREREG part 5 (E10) JSON and Markdown reports."
    )
    ap.add_argument("--results", type=Path, default=DEFAULT_SNAPSHOT)
    ap.add_argument("--tags", type=Path, default=DEFAULT_TAGS)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--run-id", default=PART5_RUN)
    args = ap.parse_args()

    results = json.loads(args.results.read_text(encoding="utf-8"))
    tags = json.loads(args.tags.read_text(encoding="utf-8")) if args.tags.exists() else {}
    report = part5_analysis(results, tags, run_id=args.run_id)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "part5.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (args.out_dir / "part5.md").write_text(part5_markdown(report), encoding="utf-8")
    print(f"Wrote {args.out_dir / 'part5.json'} and {args.out_dir / 'part5.md'}")
    print(f"Outcome: {report['decision']['outcome']} — {report['decision'].get('summary', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
