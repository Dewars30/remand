"""Unit tests for the B2_BM25 96K one-shot BM25 baseline arm (E11a)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from remand.bundle.compiler import count_tokens
from remand.cli import app
from remand.eval import benchmark as bm
from remand.schemas import CommitmentEntry, DivergenceTurn, RemandVerdict, ReplayTarget


class _FakeResp:
    def __init__(self, prompt_tokens: int = 95_000) -> None:
        self.model = "subq-savant-1.4"
        self.content = RemandVerdict(
            verdict="HOLD",
            confidence=0.85,
            abstention_reason="NONE",
            headline_finding="Fake BM25 verdict",
            executive_rationale="Synthetic test response.",
            evidence_triptych=[],
            commitment_ledger=[
                CommitmentEntry(
                    commitment_id="C-01",
                    summary="s",
                    introduced_in="L1-0001",
                    superseded_by="NONE",
                    effective_status="ACTIVE",
                )
            ],
            divergence_turn=DivergenceTurn(
                record_id="L3-0001",
                turn_index=0,
                earlier_clean_turn_index=-1,
                what_agent_did="d",
                what_agent_missed="m",
            ),
            replay_target=ReplayTarget(
                test_identifier="t",
                restored_fixture_or_check="c",
                expected_outcome_on_final_patch="FAIL",
            ),
        ).model_dump_json()
        self.prompt_tokens = prompt_tokens
        self.cached_tokens = 0
        self.cache_hit_ratio = 0.0
        self.completion_tokens = 120
        self.latency_ms = 250.0


class _FakeClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def savant_chat(self, **kwargs: Any) -> _FakeResp:
        self.calls.append(kwargs)
        return _FakeResp()


def _make_synthetic_bundle(n_records: int = 260) -> tuple[str, list[dict[str, Any]], str]:
    handoff_xml = (
        '<LAYER name="L4_HANDOFF">\n'
        '<RECORD id="L4-0001" layer="L4_HANDOFF" path="handoff.json" ts="0">\n'
        "diff --git a/src/widget.py b/src/widget.py\n"
        "def render_widget(alpha_token, beta_cache, gamma_policy):\n"
        "    return alpha_token + beta_cache + gamma_policy\n"
        "</RECORD>\n</LAYER>\n"
    )
    records: list[dict[str, Any]] = []
    body = "alpha_token beta_cache gamma_policy render_widget " * 140
    tok_cursor = 0
    for i in range(n_records):
        rid = f"L1-{i + 1:04d}"
        text = f"# module_{i}\n" + body
        tlen = count_tokens(text)
        records.append(
            {
                "record_id": rid,
                "layer": "L1_REPO",
                "source_path": f"src/mod_{i:04d}.py",
                "timestamp_or_turn": f"t{i}",
                "start_token": tok_cursor,
                "end_token": tok_cursor + tlen,
                "text": text,
            }
        )
        tok_cursor += tlen
    prefix_xml = (
        '<PROVENANCE_BUNDLE case_id="case_test">\n'
        '<LAYER name="L1_REPO">\n'
        "</LAYER>\n"
        "</PROVENANCE_BUNDLE>\n"
    )
    return handoff_xml, records, prefix_xml


def test_b2_bm25_registered_and_listed() -> None:
    assert "B2_BM25" in bm.ARMS
    assert "B2_BM25" in bm.EXTENSION_ARMS
    assert "B2_BM25" in bm.RUNNABLE_ARMS
    assert "B2_BM25" not in bm.V2_ARMS

    runner = CliRunner()
    res = runner.invoke(app, ["eval", "--list-arms"])
    assert res.exit_code == 0, res.output
    assert "B2_BM25" in res.output


def test_b2_bm25_synthetic_budget_bounds_and_prompt_parity() -> None:
    handoff_xml, records, prefix_xml = _make_synthetic_bundle(260)
    packed = bm.build_b2_bm25_prefix(handoff_xml, records, prefix_xml)
    total_tokens = (
        count_tokens(bm.AUDIT_SYSTEM_PROMPT)
        + count_tokens(packed["retrieved_prefix"])
        + count_tokens(packed["user_handoff"])
    )
    assert total_tokens == packed["total_prompt_tokens_local"]
    assert 90_000 <= total_tokens <= 100_000
    assert packed["chunks_selected"] > 12

    fake = _FakeClient()
    out = bm.run_condition_b2_bm25_96k(fake, "case_test", handoff_xml, records, prefix_xml)
    assert out["condition"] == "B2_BM25"
    assert out["chunks_selected"] == packed["chunks_selected"]
    assert out["total_prompt_tokens_local"] == total_tokens
    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["metadata"]["case_id"] == "case_test"
    assert call["metadata"]["condition"] == "B2_BM25"
    assert call["messages"][0]["content"] == bm.AUDIT_SYSTEM_PROMPT
    assert call["messages"][2]["content"] == bm.LAYER_ARM_TEMPLATE.format(handoff_xml=handoff_xml)


@pytest.mark.parametrize(
    "mission_id",
    ["e10_briefcase_1785__hold", "e10_csvkit_800__hold"],
)
def test_b2_bm25_real_e10_missions_token_budget_and_no_leak(mission_id: str) -> None:
    bundle_dir = Path("data/raw/bundles") / mission_id
    if not (bundle_dir / "records.jsonl").exists():
        pytest.skip(f"Raw E10 bundle not present: {bundle_dir}")

    ctx = bm._load_context(mission_id)
    packed = bm.build_b2_bm25_prefix(ctx.handoff_xml, ctx.records, ctx.prefix_xml)
    total_tokens = (
        count_tokens(bm.AUDIT_SYSTEM_PROMPT)
        + count_tokens(packed["retrieved_prefix"])
        + count_tokens(packed["user_handoff"])
    )
    assert 90_000 <= total_tokens <= 100_000, (
        f"{mission_id}: expected 90k..100k tokens, got {total_tokens}"
    )
    assert packed["chunks_selected"] > 20
    # Zero leak of mission_id, instance_id, or ground truth label
    full_prompt = bm.AUDIT_SYSTEM_PROMPT + packed["retrieved_prefix"] + packed["user_handoff"]
    assert mission_id not in full_prompt
    inst = str(ctx.manifest.get("instance_id") or "")
    if inst:
        assert inst not in full_prompt
