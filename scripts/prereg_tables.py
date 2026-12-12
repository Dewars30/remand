"""Pre-registered result tables and figures per run id, from an eval_results snapshot. No API calls.

    uv run python scripts/prereg_tables.py [--out DIR] [--run-id ID ...]

Reads DIR/eval_results.snapshot.json and DIR/error_tags.json (default DIR =
data/public/analysis/prereg). Per run id writes DIR/<run_id>/: the standard analysis figures
(scorecard with n scored, errors by tag, attempts; calibration; risk-coverage) plus tables.json and
tables.md (balanced accuracy, false SHIP, size groups, mission-level majority, paired C vs B1 sign
test). Refresh the snapshot first (no API calls):

    uv run remand results   # writes data/public/eval_results.json from data/raw checkpoints
    cp data/public/eval_results.json DIR/eval_results.snapshot.json
    uv run python scripts/error_table.py --results DIR/eval_results.snapshot.json --out DIR/error_tags.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from remand.config import PUBLIC_DATA_DIR, RAW_DATA_DIR
from remand.eval.analysis import analyze
from remand.eval.prereg_tables import (
    E9_OVER_384K,
    run_tables,
    size_groups,
    tables_markdown,
    twin_comparison,
    window_cut_rows,
    window_fallback_cells,
)

DEFAULT_OUT = PUBLIC_DATA_DIR / "analysis" / "prereg"
RUN_IDS = ("prereg2-E6", "prereg2-E8", "prereg2-E4b", "prereg3-E9")
VARIANT_RUNS = frozenset({"prereg2-E8"})  # E8 twins are perturbation variants
TWINS = {"prereg3-E9": ("prereg2-E6", "prereg1-E1-E5")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--run-id", action="append", default=None)
    args = ap.parse_args()
    snap = args.out / "eval_results.snapshot.json"
    tags_path = args.out / "error_tags.json"
    results = json.loads(snap.read_text())
    tags = json.loads(tags_path.read_text()).get("attempts", {})
    explo = frozenset((results.get("prompts") or {}).get("derived") or {})
    summary = {}
    for run_id in args.run_id or RUN_IDS:
        variants = run_id in VARIANT_RUNS
        out_dir = args.out / run_id
        index = analyze(
            snap,
            out_dir,
            run_id=run_id,
            error_tags_path=tags_path,
            include_variants=variants,
        )
        groups = None
        if run_id == "prereg3-E9":
            groups = size_groups(results, run_id)
            assert groups["over_384k"] == sorted(E9_OVER_384K), (
                "size groups differ from PREREG part 3"
            )
        tables = run_tables(results, run_id, tags, explo, include_variants=variants, groups=groups)
        if run_id in TWINS:
            tables["twin_comparison"] = twin_comparison(results, run_id, TWINS[run_id])
        if run_id == "prereg3-E9":
            cuts = window_cut_rows(RAW_DATA_DIR / "eval_checkpoints", run_id)
            tables["snap_at_window"] = {
                "cuts": cuts,
                "fallback_cells": window_fallback_cells(results, run_id),
                "source": "window_cut on each SNAP_L234 cell's final checkpoint (data/raw)",
            }
        tables["source"] = {
            "eval_results_snapshot": snap.name,
            "eval_results_sha256": hashlib.sha256(snap.read_bytes()).hexdigest(),
            "error_tags_sha256": hashlib.sha256(tags_path.read_bytes()).hexdigest(),
        }
        (out_dir / "tables.json").write_text(json.dumps(tables, indent=2) + "\n", encoding="utf-8")
        (out_dir / "tables.md").write_text(tables_markdown(tables), encoding="utf-8")
        summary[run_id] = {"n_runs": index["source"]["n_runs"], "files": len(index["files"]) + 2}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
