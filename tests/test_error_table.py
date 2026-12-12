"""Error tags and the errors-per-arm table (PREREG part 2 line 148: errors are out of n)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("error_table", ROOT / "scripts" / "error_table.py")
assert _spec is not None and _spec.loader is not None
error_table = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(error_table)


def _run(status: str, error: str = "", repeat: int = 1, attempt: int = 1, **kw: object) -> dict:
    return {
        "run_id": "r",
        "mission_id": "m",
        "arm": "C",
        "repeat": repeat,
        "attempt": attempt,
        "status": status,
        "error": error or None,
        "checkpoint": f"ck/{repeat}/{attempt}",
        **kw,
    }


def test_classify_tags() -> None:
    c = error_table.classify
    win = (
        "SubQAPIError: SubQ API HTTP 400: {'detail': {'message': 'Input exceeds the token limit.'}}"
    )
    dns = "SubQAPIError: SubQ API HTTP 0: Transport error: [Errno 8] nodename nor servname provided, or not known"
    trunc = "JSONDecodeError: Unterminated string starting at: line 2622 column 7 (char 76806)"
    assert c(_run("error", win), None)[0] == "window_rejection"
    assert c(_run("error", dns), None)[0] == "dns_failure"
    assert c(_run("error", "SubQAPIError: HTTP 529 overloaded"), None)[0] == "infrastructure"
    assert (
        c(_run("error", "JSONDecodeError: Expecting value: line 1 column 1 (char 0)"), None)[0]
        == "infrastructure"
    )
    assert c(_run("error", trunc), 32_768) == (
        "output_cap_truncation",
        {"completion_tokens": 32_768, "cap": 32_768},
    )
    assert c(_run("error", trunc), 12_000)[0] == "response_parse_error"
    assert c(_run("aborted", "budget"), None)[0] == "budget_abort"


def test_cell_table_scores_final_ok_and_keeps_errors_out_of_n() -> None:
    runs = [
        _run("error", "x", repeat=1, attempt=1),
        _run("ok", repeat=1, attempt=2),  # retried to ok: scored
        _run("error", "y", repeat=2, attempt=1),  # never ok: failed cell, not in n
        _run("ok", repeat=3, attempt=1),
    ]
    tags = {"ck/1/1": {"tag": "dns_failure"}, "ck/2/1": {"tag": "output_cap_truncation"}}
    row = error_table.cell_table(runs, tags)
    assert row == {
        "cells": 3,
        "n_scored": 2,
        "failed_cells": {"output_cap_truncation": 1},
        "attempts": 4,
        "attempt_errors": {"dns_failure": 1, "output_cap_truncation": 1},
    }
    assert error_table.errors_text(row) == "1 (output_cap_truncation 1)"
