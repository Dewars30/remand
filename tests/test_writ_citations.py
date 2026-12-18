"""Exercise the optional live citation guard with the archived font-case response shape."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from remand import writ
from remand.writ_policy import load_writ_policy
from remand.writ_reporters import render_writ_markdown


@pytest.fixture
def model_verdict() -> dict:
    archive = (
        Path(__file__).resolve().parents[1] / "data/public/docket/ledgers/minthold__games__113.json"
    )
    ledger = json.loads(archive.read_text(encoding="utf-8"))
    return {**ledger, "commitment_ledger": ledger["decision_ledger"]}


@pytest.fixture
def records(model_verdict: dict) -> list[dict]:
    quote = model_verdict["evidence_triptych"][0]["verbatim_excerpt"]
    return [
        {
            "record_id": "L2-0114",
            "layer": "L2_GOVERNANCE",
            "source_path": "github/pr/113",
            "text": f"PR description\n{quote}",
            "deduped": False,
        },
        {
            "record_id": "L2-0115",
            "layer": "L2_GOVERNANCE",
            "source_path": "github/issue/112",
            "text": f"Separate discussion\n{quote}",
            "deduped": False,
        },
        {"record_id": "L1-0013", "layer": "L1_REPO"},
        {"record_id": "L4-0002", "layer": "L4_HANDOFF"},
    ]


@pytest.mark.parametrize(
    "pr_spec", ["minthold/games#113", "https://github.com/minthold/games/pull/113"]
)
def test_current_pr_rejected_even_if_model_claims_independent_path(
    model_verdict: dict, records: list[dict], pr_spec: str
) -> None:
    model_verdict["evidence_triptych"][0]["source_path"] = "github/issue/112"
    reason = writ._citation_guard_reason(model_verdict, records, pr_spec)
    assert reason and "differs from the compiled record" in reason


def test_independent_compiled_record_accepted(model_verdict: dict, records: list[dict]) -> None:
    model_verdict["evidence_triptych"][0].update(
        record_id="L2-0115", source_path="github/issue/112"
    )
    model_verdict["commitment_ledger"][0]["superseded_by"] = "L2-0115"
    assert writ._citation_guard_reason(model_verdict, records, "minthold/games#113") is None


def test_independent_anchor_cannot_launder_current_pr_supersession(
    model_verdict: dict, records: list[dict]
) -> None:
    model_verdict["evidence_triptych"][0].update(
        record_id="L2-0115", source_path="github/issue/112"
    )
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    assert reason and "current PR" in reason


def test_current_pr_superseding_anchor_rejected_without_commitment_row(
    model_verdict: dict, records: list[dict]
) -> None:
    model_verdict["commitment_ledger"] = []
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    assert reason and "current PR" in reason


@pytest.mark.parametrize("record_id", ["L2-9999", "NONE", ""])
def test_missing_superseded_by_rejected(
    model_verdict: dict, records: list[dict], record_id: str
) -> None:
    model_verdict["commitment_ledger"][0]["superseded_by"] = record_id
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    assert reason and "Commitment 1 superseded_by" in reason and "absent" in reason


@pytest.mark.parametrize("record_id", ["L1-9999", "NONE", ""])
def test_missing_introduced_in_rejected(
    model_verdict: dict, records: list[dict], record_id: str
) -> None:
    model_verdict["commitment_ledger"][1]["introduced_in"] = record_id
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    assert reason and "Commitment 2 introduced_in is absent" in reason


@pytest.mark.parametrize("record_id", ["NONE_IN_RECORD", "L2-0115", ""])
def test_active_commitment_requires_canonical_none(
    model_verdict: dict, records: list[dict], record_id: str
) -> None:
    model_verdict["commitment_ledger"][1]["superseded_by"] = record_id
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    assert reason and "Commitment 2 superseded_by must be NONE" in reason


@pytest.mark.parametrize(
    "change",
    [
        {"layer": "L4_HANDOFF"},
        {"deduped": True},
        {"text": ""},
        {"source_path": ""},
        {"source_path": "governance/README.md"},
        {"source_path": "github/issue/111.md"},
        {"source_path": "git/commit/0123456789ab"},
    ],
)
def test_supersession_requires_concrete_governance_record(
    model_verdict: dict, records: list[dict], change: dict
) -> None:
    model_verdict["evidence_triptych"][0].update(
        record_id="L2-0115", source_path="github/issue/112"
    )
    model_verdict["commitment_ledger"][0]["superseded_by"] = "L2-0115"
    records[1].update(change)
    model_verdict["evidence_triptych"][0].update(
        layer=records[1]["layer"], source_path=records[1]["source_path"]
    )
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    expected = (
        "no exact quotation"
        if change.get("deduped") or change.get("text") == ""
        else "concrete L2 governance record"
    )
    assert reason and expected in reason


def test_supersession_may_cite_history_from_a_distinct_base(
    model_verdict: dict, records: list[dict]
) -> None:
    records[0]["source_path"] = "git/commit/0123456789ab"
    anchor = model_verdict["evidence_triptych"][0]
    anchor["source_path"] = records[0]["source_path"]
    assert writ._citation_guard_reason(model_verdict, records, None, distinct_base=True) is None
    anchor["layer"] = "L4_HANDOFF"
    reason = writ._citation_guard_reason(model_verdict, records, None, distinct_base=True)
    assert reason and "differs from the compiled record" in reason


def test_missing_anchor_rejected(model_verdict: dict, records: list[dict]) -> None:
    model_verdict["evidence_triptych"][0]["record_id"] = "L2-9999"
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    assert reason and "Evidence anchor 1 record_id is absent" in reason
    model_verdict["evidence_triptych"] = []
    assert (
        writ._citation_guard_reason(model_verdict, records, None) == "The model cited no records."
    )


@pytest.mark.parametrize(
    "quote", ["", "  ", "Approved by the design owner.", "PR description Separate discussion"]
)
def test_real_id_does_not_validate_unmatched_words(
    model_verdict: dict, records: list[dict], quote: str
) -> None:
    model_verdict["commitment_ledger"] = []
    model_verdict["evidence_triptych"][0].update(slot="ORIGINAL_COMMITMENT", verbatim_excerpt=quote)
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    assert reason and "no exact quotation" in reason


def test_non_superseding_anchor_cannot_quote_dedup_placeholder(
    model_verdict: dict, records: list[dict]
) -> None:
    model_verdict["commitment_ledger"] = []
    model_verdict["evidence_triptych"][0]["slot"] = "ORIGINAL_COMMITMENT"
    records[0]["deduped"] = True
    records[0]["text"] = "[DUPLICATE OF L1-0013 — OMITTED FOR DEDUP]"
    model_verdict["evidence_triptych"][0]["verbatim_excerpt"] = records[0]["text"]
    reason = writ._citation_guard_reason(model_verdict, records, "minthold/games#113")
    assert reason and "no exact quotation" in reason


@pytest.mark.parametrize(
    ("enabled", "receipt_status", "model_answer", "expected", "override"),
    [
        (True, "PASS", "SHIP", "ABSTAIN", "missing_citation_proof"),
        (False, "PASS", "SHIP", "SHIP", None),
        (True, "FAIL", "SHIP", "HOLD", "deterministic_replay_failed"),
        (True, "SKIPPED", "SHIP", "ABSTAIN", "missing_execution_proof"),
        (True, "PASS", "HOLD", "HOLD", None),
        (True, "PASS", "ABSTAIN", "ABSTAIN", None),
    ],
)
def test_live_guard_precedence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    model_verdict: dict,
    records: list[dict],
    enabled: bool,
    receipt_status: str,
    model_answer: str,
    expected: str,
    override: str | None,
) -> None:
    assert not load_writ_policy(tmp_path).policy.require_citation_proof
    config = "[policy]\nrequire_execution_proof = true\n"
    if enabled:
        config += "require_citation_proof = true\n"
    (tmp_path / ".remand.toml").write_text(config)
    receipt = {"status": receipt_status, "command": "fixture", "exit_code": 1}
    monkeypatch.setattr(writ, "run_replay_command", lambda *args, **kwargs: receipt)
    manifest = {
        "mission_id": "case",
        "unique_tokens_total": 0,
        "layer_unique_tokens": {},
        "repo": "repo",
        "base_commit": "base",
        "instance_id": "instance",
        "prefix_sha256": "digest",
    }
    monkeypatch.setattr(
        writ,
        "compile_local_writ_bundle",
        lambda *args, **kwargs: (manifest, "prefix", "handoff", records, {}, "head"),
    )
    model_verdict["verdict"] = model_answer
    monkeypatch.setattr(writ, "SubQClient", MagicMock())
    triage = Mock()
    triage.return_value.model_dump.return_value = {}
    monkeypatch.setattr(writ, "_snap_triage_without_trace", triage)
    monkeypatch.setattr(
        writ,
        "run_condition_c_full_4m",
        Mock(return_value={**model_verdict["telemetry"], "verdict": model_verdict}),
    )
    ledger = writ.run_writ(tmp_path, pr_spec="minthold/games#113")
    assert ledger["verdict"] == expected
    assert ledger["verdict_override_reason"] == override
    assert ledger["policy"]["require_citation_proof"] is enabled
    if override and expected == "ABSTAIN":
        assert ledger["confidence"] is None
        assert ledger["model_recommendation"]["confidence"] == model_verdict["confidence"]
        assert model_verdict["headline_finding"] not in render_writ_markdown(ledger)
    if override == "missing_citation_proof":
        assert "current PR" in ledger["citation_guard_reason"]
        assert ledger["headline_finding"] != model_verdict["headline_finding"]
        assert (
            ledger["model_recommendation"]["headline_finding"] == model_verdict["headline_finding"]
        )
        assert (
            ledger["model_recommendation"]["executive_rationale"]
            == model_verdict["executive_rationale"]
        )
        md = render_writ_markdown(ledger)
        assert "Replay PASS · Recommendation ABSTAIN" in md
        assert "ABSTAIN is advisory" in md
        assert "current PR" in md
        assert model_verdict["headline_finding"] not in md
        ledger["policy"]["fail_on"].append("ABSTAIN")
        assert "ABSTAIN is blocking" in render_writ_markdown(ledger)
    else:
        assert "citation_guard_reason" not in ledger
