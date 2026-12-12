"""Analysis figures from a synthetic eval_results v2 file. No API calls."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import remand.eval.benchmark as bm
from remand.eval import analysis as an

ARMS = ("A", "B0", "B1", "C", "D", "S_FULL", "S_L234", "S_L14", "C_NEEDLE", "ENSEMBLE_HOLD")
MISSIONS = {"m_hold": "HOLD", "m_ship": "SHIP", "m_old": "HOLD"}


def synthetic_results(seed: int = 7, repeats: int = 5) -> dict[str, Any]:
    """Shape of EvalResultsV2 with made-up runs (never published; tests and visual checks only)."""
    rng = random.Random(seed)
    prompts = bm.full_prompt_manifest()
    skill = {
        "A": 0.3,
        "B0": 0.45,
        "B1": 0.55,
        "C": 0.85,
        "D": 0.5,
        "S_FULL": 0.75,
        "S_L234": 0.6,
        "S_L14": 0.4,
        "C_NEEDLE": 0.8,
        "ENSEMBLE_HOLD": 0.85,
    }
    missions: dict[str, Any] = {}
    for mission_id, truth in MISSIONS.items():
        arms: dict[str, Any] = {}
        for arm in ARMS:
            runs = []
            for k in range(1, repeats + 1):
                correct = rng.random() < skill[arm]
                other = "SHIP" if truth == "HOLD" else "HOLD"
                verdict = truth if correct else rng.choice([other, other, "ABSTAIN"])
                conf = round(min(0.99, max(0.05, rng.gauss(0.55 + 0.3 * correct, 0.15))), 2)
                runs.append(
                    {
                        "run_id": "synthetic",
                        "repeat": k,
                        "attempt": 1,
                        "mission_id": mission_id,
                        "arm": arm,
                        "status": "ok",
                        "verdict": verdict,
                        "confidence": conf,
                        "correct": verdict == truth,
                        "prompt_tokens": {
                            "A": 9_000,
                            "B0": 20_000,
                            "B1": 600_000,
                            "S_L14": 1_500_000,
                            "D": 1_570_000,
                            "S_L234": 170_000,
                        }.get(arm, 1_660_000),
                        "snap_input_tokens": 90_000 if arm.startswith("C") else 0,
                        "cost_usd": 0.1,
                        "prompt_bundle_sha256": bm.effective_prompt_sha(prompts, arm),
                    }
                )
            runs.append(
                {**runs[0], "repeat": 99, "status": "error", "verdict": None, "confidence": None}
            )
            runs.append({**runs[0], "repeat": 98, "prompt_bundle_sha256": "old-prompts"})
            arms[arm] = {"runs": runs}
        missions[mission_id] = {
            "ground_truth": truth,
            "status": "retired" if mission_id == "m_old" else "active",
            "perturbation": None,
            "arms": arms,
        }
    variant = json.loads(json.dumps(missions["m_hold"]))
    variant["perturbation"] = {"kind": "e8_removed"}
    missions["m_hold__e8_removed"] = variant
    return {"schema_version": "2.0", "prompts": prompts, "missions": missions}


def _write(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / "eval_results.json"
    path.write_text(json.dumps(data))
    return path


def test_load_runs_filters_prompts_status_retired_and_variants() -> None:
    runs = an.load_runs(synthetic_results())
    assert {r.mission_id for r in runs} == {"m_hold", "m_ship"}
    assert len(runs) == 2 * len(ARMS) * 5
    # C_NEEDLE and ENSEMBLE_HOLD are scored under their own (extension / derived) prompt sha.
    assert {r.arm for r in runs} == set(ARMS)


def test_effective_sha_mirror_matches_harness() -> None:
    prompts = bm.full_prompt_manifest()
    for arm in bm.ARMS:
        assert an._effective_sha(prompts, arm) == bm.effective_prompt_sha(prompts, arm)


def test_metrics_by_hand() -> None:
    assert an.wilson(0, 0) == (0.0, 0.0)
    lo, hi = an.wilson(8, 10)
    assert 0.49 < lo < 0.5 and 0.94 < hi < 0.95
    runs = [
        an.Run("m", "X", "HOLD", 0.9, True, 1, 0.0, "HOLD"),
        an.Run("m", "X", "SHIP", 0.8, False, 1, 0.0, "HOLD"),
        an.Run("m", "X", "ABSTAIN", 0.6, False, 1, 0.0, "HOLD"),
        an.Run("m", "X", "HOLD", 0.7, True, 1, 0.0, "HOLD"),
    ]
    assert an.brier(runs) == round((0.01 + 0.64 + 0.36 + 0.09) / 4, 4)
    rc = an.risk_coverage(runs)["X"]
    assert rc["abstained"] == 1
    assert rc["points"] == [
        {"threshold": 0.9, "coverage": 0.25, "risk": 0.0},
        {"threshold": 0.8, "coverage": 0.5, "risk": 0.5},
        {"threshold": 0.7, "coverage": 0.75, "risk": 0.3333},
    ]
    card = an.scorecard(runs)[0]
    assert (card["k_correct"], card["false_ship"], card["abstain"]) == (2, 1, 1)
    rel = an.reliability(runs)["X"]
    assert sum(b["n"] for b in rel) == 4


def test_analyze_writes_json_png_and_hash_index(tmp_path: Path) -> None:
    path = _write(tmp_path, synthetic_results())
    index = an.analyze(path, tmp_path / "out")
    names = {
        "scorecard",
        "layer_ablation",
        "context_length",
        "reliability",
        "brier",
        "risk_coverage",
    }
    assert set(index["files"]) == {f"{n}.{ext}" for n in names for ext in ("json", "png")}
    for name, digest in index["files"].items():
        assert an._sha256(tmp_path / "out" / name) == digest
    assert (tmp_path / "out" / "scorecard.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    ablation = json.loads((tmp_path / "out" / "layer_ablation.json").read_text())["data"]
    assert [r["arm"] for r in ablation] == ["A", "S_L14", "D", "S_L234", "S_FULL"]
    again = an.analyze(path, tmp_path / "out2")
    assert again["files"] == index["files"], "deterministic output"


def test_run_id_filter(tmp_path: Path) -> None:
    path = _write(tmp_path, synthetic_results())
    try:
        an.analyze(path, tmp_path / "x", run_id="nope")
    except ValueError as exc:
        assert "no scorable runs" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_derived_arms_are_marked_exploratory(tmp_path: Path) -> None:
    out = tmp_path / "analysis"
    index = an.analyze(_write(tmp_path, synthetic_results()), out)
    assert index["source"]["exploratory_arms"] == ["ENSEMBLE_HOLD"]
    card = json.loads((out / "scorecard.json").read_text())["data"]
    flagged = {r["arm"]: (r["exploratory"], r["label"]) for r in card}
    assert flagged["ENSEMBLE_HOLD"] == (True, "ENSEMBLE_HOLD*")
    assert flagged["C"] == (False, "C")
    none = an.analyze(_write(tmp_path, synthetic_results()), tmp_path / "b", exploratory=[])
    assert none["source"]["exploratory_arms"] == []


def test_scorecard_reports_errors_per_arm_on_the_prereg_denominator(tmp_path: Path) -> None:
    """PREREG part 2 line 148: errors count neither as correct nor toward n."""
    data = synthetic_results()
    hold = data["missions"]["m_hold"]["arms"]
    # C: repeat 1 failed twice (window rejection, then an infrastructure error), never scored.
    c_runs = hold["C"]["runs"]
    first = c_runs[0]
    c_runs[0] = {
        **first,
        "status": "error",
        "verdict": None,
        "confidence": None,
        "checkpoint": "c/1",
    }
    c_runs.append({**c_runs[0], "attempt": 2, "checkpoint": "c/2"})
    # S_L234: repeat 2 failed once, then scored on attempt 2.
    s_runs = hold["S_L234"]["runs"]
    s_runs.append(
        {**s_runs[1], "status": "error", "verdict": None, "attempt": 0, "checkpoint": "s/1"}
    )
    # ENSEMBLE_HOLD: a derived arm fails only when an input is missing.
    e_runs = hold["ENSEMBLE_HOLD"]["runs"]
    e_runs[0] = {
        **e_runs[0],
        "status": "error",
        "verdict": None,
        "confidence": None,
        "derived_from": ["x"],
        "checkpoint": "e/1",
    }
    # An arm whose every cell failed still gets a row.
    for mission in ("m_hold", "m_ship"):
        arm = data["missions"][mission]["arms"]["B0"]
        arm["runs"] = [
            {**r, "status": "error", "verdict": None, "confidence": None} for r in arm["runs"]
        ]
    results = _write(tmp_path, data)
    (tmp_path / "error_tags.json").write_text(
        json.dumps(
            {
                "attempts": {
                    "c/1": {"tag": "infrastructure"},
                    "c/2": {"tag": "window_rejection"},
                    "s/1": {"tag": "dns_failure"},
                }
            }
        )
    )
    index = an.analyze(results, tmp_path / "out")
    assert index["source"]["error_tags"] == "error_tags.json"
    card = {
        r["arm"]: r for r in json.loads((tmp_path / "out" / "scorecard.json").read_text())["data"]
    }

    c = card["C"]
    assert c["n_scored"] == c["n"] == 9
    assert c["accuracy"] == round(c["k_correct"] / 9, 4)
    # repeat 1 (final tag window_rejection) + the two repeat-99 error cells (no tag)
    assert c["failed_cells"] == {"untagged": 2, "window_rejection": 1}
    assert c["errors"] == 3
    assert c["attempts"] == 9 + 2 + 2
    assert c["attempt_errors"] == {"infrastructure": 1, "untagged": 2, "window_rejection": 1}
    assert c["accuracy_denominator"] == "n_scored"

    s = card["S_L234"]
    assert (s["n_scored"], s["errors"], s["attempts"]) == (10, 2, 13)
    assert s["attempt_errors"] == {"dns_failure": 1, "untagged": 2}

    assert card["ENSEMBLE_HOLD"]["failed_cells"] == {"missing_input": 1, "untagged": 2}

    b0 = card["B0"]
    assert (b0["n"], b0["n_scored"], b0["accuracy"], b0["errors"]) == (0, 0, None, 12)
    assert "B0" not in {
        r["arm"] for r in json.loads((tmp_path / "out" / "brier.json").read_text())["data"]
    }


def test_scorecard_without_error_tags_counts_failures_as_untagged(tmp_path: Path) -> None:
    index = an.analyze(_write(tmp_path, synthetic_results()), tmp_path / "out")
    assert index["source"]["error_tags"] is None
    card = json.loads((tmp_path / "out" / "scorecard.json").read_text())["data"]
    assert all(r["failed_cells"] == {"untagged": 2} and r["n_scored"] == r["n"] for r in card)
