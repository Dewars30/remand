#!/usr/bin/env python3
"""Run or analyze the E11b Functional Context & Calibration Ladder."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from remand.config import PUBLIC_DATA_DIR, RAW_DATA_DIR
from remand.eval.ladder import (
    LADDER_RUN_DEFAULT,
    analyze_ladder_checkpoints,
    ladder_markdown,
    run_ladder,
)


def main() -> int:
    ap = argparse.ArgumentParser(description="Run E11b Functional Context & Calibration Ladder.")
    ap.add_argument("--run-id", default=LADDER_RUN_DEFAULT)
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--budget-usd", type=float, default=20.0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--analyze-only", action="store_true")
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=PUBLIC_DATA_DIR / "analysis" / "prereg" / LADDER_RUN_DEFAULT,
    )
    args = ap.parse_args()

    if not args.analyze_only:
        summary = run_ladder(
            run_id=args.run_id,
            repeats=args.repeats,
            budget_usd=args.budget_usd,
            dry_run=args.dry_run,
        )
        print(json.dumps(summary, indent=2))
        if args.dry_run:
            return 0

    run_dir = RAW_DATA_DIR / "eval_checkpoints" / args.run_id
    report = analyze_ladder_checkpoints(run_dir, repeats=args.repeats)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "ladder.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (args.out_dir / "ladder.md").write_text(ladder_markdown(report), encoding="utf-8")
    print(f"Wrote {args.out_dir / 'ladder.json'} and {args.out_dir / 'ladder.md'}")
    print(json.dumps(report["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
