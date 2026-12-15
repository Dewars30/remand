"""Unit tests for the Functional Context & Calibration Ladder (E11b)."""

from __future__ import annotations

from pathlib import Path

import pytest

from remand.eval import benchmark as bm
from remand.eval.ladder import (
    LADDER_MISSIONS,
    build_execution_plan,
    build_ladder_prompt,
    score_ladder_verdict,
)


def test_execution_plan_largest_rungs_first_and_paired_repeats() -> None:
    plan = build_execution_plan(LADDER_MISSIONS, repeats=2)
    assert len(plan) == (5 + 5 + 4) * 2 * 2  # 56 calls total
    # First calls must be the full native 3.49M rungs
    assert plan[0]["rung_id"] in ("R5_FULL", "R4_FULL")
    # Every (mission, rung, cond) pair runs r=1 immediately before r=2 for KV cache warmth
    for i in range(0, len(plan), 2):
        a, b = plan[i], plan[i + 1]
        assert a["mission_id"] == b["mission_id"]
        assert a["rung_id"] == b["rung_id"]
        assert a["condition"] == b["condition"]
        assert (a["repeat"], b["repeat"]) == (1, 2)


def test_score_ladder_verdict_enforces_in_prompt_citations() -> None:
    verdict = {
        "verdict": "HOLD",
        "evidence_triptych": [{"record_id": "L1-0153"}],
        "commitment_ledger": [{"introduced_in": "L2-4318", "superseded_by": "NONE"}],
    }
    ok = score_ladder_verdict(verdict, "HOLD", {"L1-0153", "L2-4318"})
    assert ok["raw_correct"] is True
    assert ok["strict_correct"] is True
    assert ok["citations_valid"] is True

    bad = score_ladder_verdict(verdict, "HOLD", {"L1-0153"})
    assert bad["raw_correct"] is True
    assert bad["strict_correct"] is False
    assert bad["citations_out_of_prompt"] == ["L2-4318"]


@pytest.mark.parametrize("spec", LADDER_MISSIONS, ids=[m.mission_id for m in LADDER_MISSIONS])
def test_ladder_nested_rungs_and_zero_leak_on_real_bundles(spec) -> None:
    bundle_dir = Path("data/raw/bundles") / spec.mission_id
    if not (bundle_dir / "records.jsonl").exists():
        pytest.skip(f"Raw bundle not present: {bundle_dir}")

    ctx = bm._load_context(spec.mission_id)
    prev_eplus_ids: set[str] = set()
    prev_eplus_toks = 0
    for rung in spec.rungs:
        ep = build_ladder_prompt(spec, rung, "E+", ctx.prefix_xml, ctx.handoff_xml, ctx.records)
        em = build_ladder_prompt(spec, rung, "E-", ctx.prefix_xml, ctx.handoff_xml, ctx.records)

        # Strict nesting across rungs
        cur_ids = set(ep["included_record_ids"])
        assert prev_eplus_ids.issubset(cur_ids)
        assert ep["total_prompt_tokens_local"] >= prev_eplus_toks
        prev_eplus_ids = cur_ids
        prev_eplus_toks = ep["total_prompt_tokens_local"]

        # E- has strictly zero evidence records
        assert set(spec.evidence_record_ids).isdisjoint(set(em["included_record_ids"]))
        # E+ has all evidence records pinned
        assert set(spec.evidence_record_ids).issubset(cur_ids)

        if rung.target_tokens is not None:
            # Rung stays within ~5% of target budget (accounting for framing tags)
            assert ep["total_prompt_tokens_local"] <= int(rung.target_tokens * 1.08)
            assert em["total_prompt_tokens_local"] <= int(rung.target_tokens * 1.08)
