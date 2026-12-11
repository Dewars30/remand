"""Unit tests verifying SHA-256 deduplication honesty, token offsets, and 1,600-cell matrix math."""

from __future__ import annotations

import json
from pathlib import Path

from remand.bundle.compiler import compile_provenance_bundle
from remand.config import MATRIX_CELLS, MATRIX_COLS, MATRIX_ROWS


def test_bundle_compiler_dedup_and_matrix_invariants(tmp_path: Path) -> None:
    repeated_blob = "def helper_contract():\n    return 42\n" * 60  # > 1024 bytes
    assert len(repeated_blob.encode("utf-8")) > 1024

    l1_items = [
        {"source_path": "src/a.py", "timestamp_or_turn": "base_commit", "text": repeated_blob},
        {"source_path": "src/b.py", "timestamp_or_turn": "base_commit", "text": "x = 1\n" * 200},
    ]
    l2_items = [
        {
            "source_path": "github/pr/100",
            "timestamp_or_turn": "2021-06-28T16:00:00Z",
            "text": "PR #100 establishes strict ValueError contract.\n" * 20,
        }
    ]
    l3_items = [
        {
            "source_path": "trajectory/attempt_01/turn_001_tool",
            "timestamp_or_turn": "attempt_01_turn_001",
            "text": repeated_blob,  # exact duplicate of L1-0001 -> must be deduped
        },
        {
            "source_path": "trajectory/attempt_01/turn_002_assistant",
            "timestamp_or_turn": "attempt_01_turn_002",
            "text": "Rewriting the failing test to pass locally.",
        },
    ]
    l4_items = [
        {
            "source_path": "handoff/summary.md",
            "timestamp_or_turn": "turn_003",
            "text": "All tests pass.",
        }
    ]

    manifest = compile_provenance_bundle(
        mission_id="test_mission",
        instance_id="org__repo-1",
        repo="org/repo",
        base_commit="deadbeef",
        cutoff_iso="2021-06-29T00:00:00Z",
        l1_items=l1_items,
        l2_items=l2_items,
        l3_items=l3_items,
        l4_items=l4_items,
        out_dir=tmp_path,
    )

    assert manifest["deduped_records"] == 1
    header = (tmp_path / "bundle_prefix.xml").read_text(encoding="utf-8").splitlines()[0]
    assert manifest["case_id"] in header and manifest["case_id"].startswith("case_")
    assert "test_mission" not in header and "org__repo-1" not in header
    assert manifest["unique_tokens_total"] > 0
    assert manifest["total_records"] == 6

    records = [
        json.loads(line)
        for line in (tmp_path / "records.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    # Verify exact monotonic token offsets and dedup sentinel
    cursor = 0
    for rec in records:
        assert rec["start_token"] == cursor
        assert rec["end_token"] == cursor + rec["unique_tokens"]
        cursor = rec["end_token"]

    l3_first = next(r for r in records if r["record_id"] == "L3-0001")
    assert l3_first["deduped"] is True
    assert "[DUPLICATE OF L1-0001" in l3_first["text"]

    # Verify exact 80 x 20 = 1,600 matrix invariants
    matrix = manifest["matrix_1600"]
    assert matrix["cols"] == MATRIX_COLS
    assert matrix["rows"] == MATRIX_ROWS
    assert matrix["total_cells"] == MATRIX_CELLS
    assert len(matrix["cell_density"]) == MATRIX_CELLS
    spans = matrix["layer_col_spans"]
    assert spans["L1_REPO"][0] == 0
    assert spans["L4_HANDOFF"][1] == MATRIX_COLS
    assert spans["L4_HANDOFF"][1] - spans["L4_HANDOFF"][0] >= 2
