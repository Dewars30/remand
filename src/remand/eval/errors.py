"""Errors per arm: n scored, failed cells by tag, attempts (PREREG part 2 line 148). No API calls.

A cell (run_id, mission, repeat) is scored on its final ok attempt. Errors and aborted attempts
count neither as correct nor toward n. Failed cells (no ok attempt) are counted by the tag of
their final attempt; tags come from data/public/error_tags.json, written by
scripts/error_table.py. A derived arm (ENSEMBLE_HOLD) fails only when an input has no ok
attempt, so its failed attempts are tagged missing_input.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

MISSING_INPUT = "missing_input"
UNTAGGED = "untagged"


def with_derived_tags(runs: list[dict[str, Any]], tags: dict[str, Any]) -> dict[str, Any]:
    """`tags` plus missing_input for every failed attempt of a derived arm."""
    out = dict(tags)
    for r in runs:
        if r.get("derived_from") and r.get("status") != "ok":
            out[r.get("checkpoint", "")] = {"tag": MISSING_INPUT}
    return out


def cell_table(runs: list[dict[str, Any]], tags: dict[str, Any]) -> dict[str, Any]:
    """n scored, failed cells by final-attempt tag, attempts, attempt errors by tag."""
    cells: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for r in runs:
        cells[(r["run_id"], r["mission_id"], r["repeat"])].append(r)
    failed: dict[str, int] = defaultdict(int)
    attempt_errors: dict[str, int] = defaultdict(int)
    n_scored = 0
    for atts in cells.values():
        atts.sort(key=lambda r: r["attempt"])
        if any(a["status"] == "ok" for a in atts):
            n_scored += 1
        else:
            last = atts[-1]
            failed[tags.get(last.get("checkpoint", ""), {}).get("tag", UNTAGGED)] += 1
        for a in atts:
            if a["status"] != "ok":
                attempt_errors[tags.get(a.get("checkpoint", ""), {}).get("tag", UNTAGGED)] += 1
    return {
        "cells": len(cells),
        "n_scored": n_scored,
        "failed_cells": dict(sorted(failed.items())),
        "attempts": len(runs),
        "attempt_errors": dict(sorted(attempt_errors.items())),
    }


def errors_text(row: dict[str, Any]) -> str:
    """'2 (window_rejection 1, output_cap_truncation 1)' or '0'."""
    total = sum(row["failed_cells"].values())
    if not total:
        return "0"
    parts = ", ".join(f"{t} {k}" for t, k in row["failed_cells"].items())
    return f"{total} ({parts})"
