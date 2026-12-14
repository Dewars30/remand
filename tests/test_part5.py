"""Unit tests for PREREG part 5 (E10) analysis and decision rule."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from remand.eval.part5 import PART5_RUN, part5_analysis, part5_markdown


def _make_results(per_mission: dict[str, tuple[str, list[str], list[str]]]) -> dict[str, Any]:
    missions: dict[str, Any] = {}
    for mid, (truth, s_verdicts, b_verdicts) in per_mission.items():
        missions[mid] = {
            "mission_id": mid,
            "ground_truth": truth,
            "controlled_counterfactual": True,
            "status": "active",
            "perturbation": {"experiment": "E10", "kind": f"e10_{mid.rsplit('__', 1)[1]}"},
            "arms": {
                "S_FULL": {
                    "runs": [
                        {
                            "run_id": PART5_RUN,
                            "mission_id": mid,
                            "repeat": i,
                            "attempt": 1,
                            "status": "ok",
                            "verdict": v,
                            "confidence": 0.9,
                            "correct": v == truth,
                            "prompt_bundle_sha256": "testsha",
                            "latency_ms": 120_000,
                            "calls": 1,
                            "prompt_tokens": 900_000,
                            "cached_tokens": 800_000 if i > 1 else 0,
                            "cost_usd": 0.02 if i > 1 else 0.09,
                        }
                        for i, v in enumerate(s_verdicts, 1)
                    ]
                },
                "B1": {
                    "runs": [
                        {
                            "run_id": PART5_RUN,
                            "mission_id": mid,
                            "repeat": i,
                            "attempt": 1,
                            "status": "ok",
                            "verdict": v,
                            "confidence": 0.85,
                            "correct": v == truth,
                            "prompt_bundle_sha256": "testsha",
                            "latency_ms": 180_000,
                            "calls": 10,
                            "prompt_tokens": 300_000,
                            "cached_tokens": 0,
                            "cost_usd": 0.08,
                        }
                        for i, v in enumerate(b_verdicts, 1)
                    ]
                },
            },
        }
    return {
        "schema_version": "2.0",
        "prompts": {"bundle_sha256": "testsha"},
        "missions": missions,
    }


def _twelve_missions() -> list[tuple[str, str]]:
    parents = ["briefcase_1785", "streamlink_1660", "python_firestore_16", "csvkit_800"]
    out: list[tuple[str, str]] = []
    for p in parents:
        out.append((f"e10_{p}__hold", "HOLD"))
        out.append((f"e10_{p}__lapsed", "SHIP"))
        out.append((f"e10_{p}__contradict", "ABSTAIN"))
    return out


def test_part5_win_at_10_of_12() -> None:
    specs = _twelve_missions()
    data: dict[str, tuple[str, list[str], list[str]]] = {}
    for i, (mid, truth) in enumerate(specs):
        wrong = "SHIP" if truth != "SHIP" else "HOLD"
        if i < 10:
            data[mid] = (truth, [truth, truth, truth], [wrong, wrong, wrong])
        else:
            data[mid] = (truth, [wrong, wrong, wrong], [truth, truth, truth])
    rep = part5_analysis(_make_results(data), {}, checkpoints_dir=Path("/nonexistent"))
    assert rep["decision"]["outcome"] == "Win"
    assert rep["H10"]["mission_level"]["a_better"] == 10
    assert rep["H10"]["mission_level"]["b_better"] == 2
    assert rep["H10"]["mission_level"]["p_one_sided"] == 0.0193
    assert rep["H10"]["parent_cluster"]["smallest_attainable_p"] == 0.0625
    assert rep["H10"]["parent_cluster"]["can_reach_p_below_0.05"] is False
    md = part5_markdown(rep)
    assert "**`Win`**" in md
    assert "Single-pass economics" in md


def test_part5_tie_at_9_of_12() -> None:
    specs = _twelve_missions()
    data: dict[str, tuple[str, list[str], list[str]]] = {}
    for i, (mid, truth) in enumerate(specs):
        wrong = "SHIP" if truth != "SHIP" else "HOLD"
        if i < 9:
            data[mid] = (truth, [truth, truth, truth], [wrong, wrong, wrong])
        else:
            data[mid] = (truth, [wrong, wrong, wrong], [truth, truth, truth])
    rep = part5_analysis(_make_results(data), {}, checkpoints_dir=Path("/nonexistent"))
    assert rep["decision"]["outcome"] == "Tie"
    assert rep["H10"]["mission_level"]["p_one_sided"] == 0.073


def test_part5_loss_when_b1_ahead() -> None:
    specs = _twelve_missions()
    data = {mid: (truth, ["HOLD", "HOLD", "HOLD"], [truth, truth, truth]) for mid, truth in specs}
    rep = part5_analysis(_make_results(data), {}, checkpoints_dir=Path("/nonexistent"))
    assert rep["decision"]["outcome"] == "Loss"


def test_part5_chain_reach_from_checkpoints(tmp_path: Path) -> None:
    pub_dir = tmp_path / "public"
    ckpt_dir = tmp_path / "ckpts"
    (pub_dir / "e10_csvkit_800__hold").mkdir(parents=True)
    ckpt_dir.mkdir(parents=True)
    manifest = {
        "mission_id": "e10_csvkit_800__hold",
        "mission_spec": {
            "ground_truth": "HOLD",
            "perturbation": {
                "chain_record_ids": {
                    "hop1": "L2-2067",
                    "decoy": "L2-2072",
                    "hop2": "L2-2102",
                    "hop3": "L1-0127",
                }
            },
        },
    }
    (pub_dir / "e10_csvkit_800__hold" / "manifest.json").write_text(json.dumps(manifest))
    ckpt = {
        "meta": {"mission_id": "e10_csvkit_800__hold", "arm": "B1", "repeat": 1, "status": "ok"},
        "result": {
            "verdict": {"verdict": "SHIP"},
            "tool_trace": [
                {"tool": "grep_bundle", "touched_record_ids": ["L2-0010", "L2-2067"]},
                {"tool": "grep_bundle", "touched_record_ids": ["L1-0005"]},
            ],
        },
    }
    (ckpt_dir / "e10_csvkit_800__hold__B1__r1.json").write_text(json.dumps(ckpt))
    rep = part5_analysis(
        _make_results({"e10_csvkit_800__hold": ("HOLD", ["HOLD"], ["SHIP"])}),
        {},
        checkpoints_dir=ckpt_dir,
        public_missions_dir=pub_dir,
    )
    reach = rep["b1_chain_reach"]
    assert reach["available"] is True
    assert reach["summary"]["reached_hop1"] == 1
    assert reach["summary"]["reached_hop3"] == 0
    assert reach["summary"]["reached_any_decisive"] == 1
    assert reach["summary"]["reached_all_decisive"] == 0
