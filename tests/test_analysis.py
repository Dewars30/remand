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
