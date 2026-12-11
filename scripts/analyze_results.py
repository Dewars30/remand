"""Write the site's analysis figures (JSON + PNG) from data/public/eval_results.json (v2).

    uv run python scripts/analyze_results.py [--results PATH] [--out DIR] [--run-id ID]

No API calls. Every number in a PNG is in the JSON beside it; index.json lists SHA-256 hashes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from remand.config import PUBLIC_DATA_DIR
from remand.eval.analysis import analyze


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=Path, default=PUBLIC_DATA_DIR / "eval_results.json")
    parser.add_argument("--out", type=Path, default=PUBLIC_DATA_DIR / "analysis")
    parser.add_argument(
        "--run-id", default=None, help="Only runs from this run_id (e.g. a PREREG run)."
    )
    parser.add_argument(
        "--exploratory",
        default=None,
        help="Comma list of arms to mark exploratory (default: the results file's derived arms).",
    )
    args = parser.parse_args()
    exploratory = (
        [a.strip() for a in args.exploratory.split(",") if a.strip()]
        if args.exploratory is not None
        else None
    )
    index = analyze(args.results, args.out, run_id=args.run_id, exploratory=exploratory)
    print(json.dumps(index, indent=2))


if __name__ == "__main__":
    main()
