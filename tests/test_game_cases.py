"""Spot the fake green: editorial copy must be traceable to exported records and data.

web/src/game/cases.json is hand-written. Every field names the records that support it.
These checks fail if a record id is not in the case's exported bundle, if a quote, focus
or diff line is not verbatim in that record, if the verdicts, truth or scores disagree
with the trace files and data/public/eval_results.json, or if the copy types a number or
uses research jargon where a first-time player reads it.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TRACES = ROOT / "web" / "public" / "traces"
_spec = importlib.util.spec_from_file_location(
    "export_site_traces", ROOT / "scripts" / "export_site_traces.py"
)
assert _spec is not None and _spec.loader is not None
exporter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exporter)

RESULTS = json.loads((ROOT / "data" / "public" / "eval_results.json").read_text())
INDEX = json.loads((TRACES / "index.json").read_text())
GAME = json.loads((TRACES / "game.json").read_text())
COPY = json.loads((ROOT / "web" / "src" / "game" / "cases.json").read_text())["cases"]
BY_ID = {c["case_id"]: c for c in COPY}
ROUNDS = GAME["rounds"]
IDS = [r["case_id"] for r in ROUNDS]


def _load(name: str) -> dict:
    return json.loads((TRACES / name).read_text())


def _game(case_id: str) -> dict:
    return _load(f"game__{case_id}.json")


def _text(rec: dict) -> str:
    return "\n".join(rec["text"])


def _fields(copy: dict) -> list[dict]:
    out = [copy[k] for k in ("task", "change_caption", "truth_explainer", "diff", "claim")]
    out += copy["evidence"]
    if copy.get("lead"):
        out.append(copy["lead"])
    return out


def test_every_round_has_copy_and_the_order_is_the_rule() -> None:
    assert [c["case_id"] for c in COPY] == IDS
    assert [r["round"] for r in ROUNDS] == [1, 2, 3, 4, 5, None]
    assert [r["mission_id"] for r in ROUNDS] == [BY_ID[i]["mission_id"] for i in IDS]


def test_game_selection_reproduces_index() -> None:
    expected = [c for c in exporter.select(RESULTS) if c["kind"] == "game"]
    got = [c for c in INDEX["cases"] if c["kind"] == "game"]
    keys = ("case_id", "status", "run_id", "mission_id", "repeat", "ground_truth", "round")
    assert [{k: c.get(k) for k in keys} for c in got] == [
        {k: c.get(k) for k in keys} for c in expected
    ]
    assert {c["repeat"] for c in got} == {GAME["repeat"]}


@pytest.mark.parametrize("case_id", IDS)
def test_every_field_names_source_records_in_the_bundle(case_id: str) -> None:
    copy = BY_ID[case_id]
    game = _game(case_id)
    bundle_ids = set(_load(game["bundle_file"])["records"]["record_id"])
    for field in _fields(copy):
        assert field["source_record_ids"], field
        for rid in field["source_record_ids"]:
            assert rid in bundle_ids, (case_id, rid)
            assert rid in game["records"], (case_id, rid)


@pytest.mark.parametrize("case_id", IDS)
def test_quotes_focuses_and_diff_lines_are_verbatim(case_id: str) -> None:
    copy = BY_ID[case_id]
    records = _game(case_id)["records"]
    for q in copy["claim"]["quotes"]:
        assert q["quote"] in _text(records[q["record_id"]]), q
    diff = _text(records[copy["diff"]["record_id"]])
    for line in copy["diff"]["lines"]:
        assert any(row == line for row in diff.splitlines()), line
    for ev in [*copy["evidence"], *([copy["lead"]] if copy.get("lead") else [])]:
        assert ev["focus"] in _text(records[ev["record_id"]]), ev["focus"]


@pytest.mark.parametrize("case_id", IDS)
def test_record_excerpts_match_their_hashes_when_whole(case_id: str) -> None:
    raw = exporter.default_raw()
    if not (raw / "bundles").is_dir():
        pytest.skip("data/raw is not available in this checkout")
    game = _game(case_id)
    source = exporter.raw_records(raw, game["mission_id"])
    for rid, rec in game["records"].items():
        full = source[rid]["text"]
        assert rec["sha256"] == source[rid]["sha256"]
        assert rec["chars_total"] == len(full)
        for (a, b), text in zip(rec["windows"], rec["text"], strict=True):
            redacted, _ = exporter.redact_window(full, a, b)
            assert redacted == text
            if not (rec["redacted_home_paths"] or rec["redacted_other"]):
                assert full[a:b] == text


@pytest.mark.parametrize("case_id", IDS)
def test_verdicts_match_trace_cells_and_eval_results(case_id: str) -> None:
    game = _game(case_id)
    mission = RESULTS["missions"][game["mission_id"]]
    assert game["ground_truth"] == mission["ground_truth"]
    for arm, summary in game["arms"].items():
        runs = mission["arms"].get(arm, {}).get("runs", [])
        rows = [r for r in runs if r["run_id"] == game["run_id"] and r["repeat"] == game["repeat"]]
        if summary is None:
            assert not [r for r in rows if r["status"] == "ok"], (case_id, arm)
            continue
        (row,) = rows
        cell = _load(summary["file"])
        assert summary["verdict"] == row["verdict"] == cell["result"]["verdict"]["verdict"]
        assert summary["confidence"] == row["confidence"]
        assert summary["correct"] == row["correct"]
        assert summary["headline_finding"] == cell["result"]["verdict"]["headline_finding"]
        assert (cell["meta"]["run_id"], cell["meta"]["repeat"]) == (game["run_id"], game["repeat"])


def test_scores_are_computed_from_the_rounds() -> None:
    scored = [_game(i) for i in IDS[:5]]

    def correct(g: dict, arm: str) -> bool:
        return bool(g["arms"][arm]) and g["arms"][arm]["verdict"] == g["ground_truth"]

    assert GAME["scores"] == {
        "rounds": 5,
        "remand": sum(correct(g, "C") for g in scored),
        "grep_agent": sum(correct(g, "B1") for g in scored),
        "always_hold": sum(g["ground_truth"] == "HOLD" for g in scored),
        "always_merge": sum(g["ground_truth"] == "SHIP" for g in scored),
    }
    # The curated set must include approvals and at least one of Remand's losses.
    assert any(g["ground_truth"] == "SHIP" for g in scored)
    assert any(not correct(g, "C") for g in scored)


@pytest.mark.parametrize("case_id", IDS)
def test_truth_agrees_with_ground_truth(case_id: str) -> None:
    game = _game(case_id)
    truth, gt = game["truth"], game["ground_truth"]
    if truth["kind"] == "upstream_tests":
        assert truth["expected_verdict"] == gt
        assert truth["agent_local_tests_pass"] is True
        assert truth["upstream_tests_fail"] is (gt == "HOLD")
        assert bool(truth["upstream_tests_failing"]) is (gt == "HOLD")
    elif truth["kind"] == "replay":
        statuses = [s["status"] for s in truth["steps"]]
        assert gt == "HOLD" and statuses[0] == "PASS" and "FAIL" in statuses[1:]
    elif truth["kind"] == "controlled_record":
        assert gt == "SHIP"
        # The note names the one added record (e.g. SYN-RFC-0042); the lead is that record.
        doc = re.search(r"SYN-RFC-\d+", truth["note"])
        lead = game["records"][BY_ID[case_id]["lead"]["record_id"]]
        assert doc and f"Document ID: {doc.group()}" in _text(lead)
    else:
        assert truth["kind"] == "contradiction" and gt == "ABSTAIN"
        for ev in BY_ID[case_id]["evidence"]:
            path = game["records"][ev["record_id"]]["source_path"]
            assert (
                path in truth["inserted_source_paths"]
                or ev["record_id"] in truth["decisive_record_ids"]
            )


PROSE_KEYS = ("text", "gloss")
JARGON = re.compile(
    r"\b(SHIP|HOLD|ABSTAIN|L[1-4]|arm|arms|tokens?|balanced accuracy|grep|Savant|Snap)\b"
)


@pytest.mark.parametrize("case_id", IDS)
def test_copy_types_no_numbers_and_no_jargon(case_id: str) -> None:
    copy = BY_ID[case_id]
    prose = [copy["title"], copy["project"], copy.get("constructed", "")]
    for field in _fields(copy):
        prose += [field[k] for k in PROSE_KEYS if k in field]
    for line in prose:
        assert not re.search(r"\d", line), line
        assert not JARGON.search(line), line


def test_round_two_leads_with_the_governing_record() -> None:
    copy = BY_ID["g2_pillow_authorized"]
    game = _game("g2_pillow_authorized")
    assert copy["lead"]["record_id"] == "L2-0410"
    assert game["records"]["L2-0410"]["layer"] == "L2_GOVERNANCE"
