"""Pre-registered tables: class metrics, mission majority, paired sign test, size groups. No API calls."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from remand.eval import analysis as an
from remand.eval import prereg_tables as pt


def run(mission: str, arm: str, verdict: str, truth: str, repeat: int = 0) -> an.Run:
    return an.Run(mission, arm, verdict, 0.8, verdict == truth, 1, 0.0, truth)


def test_class_metrics_by_hand() -> None:
    runs = [
        run("h1", "X", "HOLD", "HOLD"),
        run("h1", "X", "SHIP", "HOLD"),  # false SHIP
        run("h2", "X", "ABSTAIN", "HOLD"),  # false abstain, never correct
        run("s1", "X", "SHIP", "SHIP"),
        run("s1", "X", "HOLD", "SHIP"),  # false HOLD
    ]
    m = pt.class_metrics(runs)
    assert (m["hold_k"], m["hold_n"], m["ship_k"], m["ship_n"]) == (1, 3, 1, 2)
    assert m["balanced_accuracy"] == round((1 / 3 + 1 / 2) / 2, 4)
    assert (m["false_ship"], m["false_hold"], m["abstain"], m["false_abstain"]) == (1, 1, 1, 1)
    assert m["k_correct"] == 2
    only_hold = pt.class_metrics([run("h", "X", "HOLD", "HOLD")])
    assert only_hold["balanced_accuracy"] is None, "no SHIP-truth runs: undefined, not 0"


def test_sensitivity_override_rescoring_csvkit_as_hold() -> None:
    runs = [run("e6_csvkit_800", "X", "SHIP", "SHIP"), run("m", "X", "SHIP", "SHIP")]
    m = pt.class_metrics(runs, {"e6_csvkit_800": "HOLD"})
    assert (m["false_ship"], m["ship_n"], m["hold_n"]) == (1, 1, 1)
    assert {"e6_csvkit_770", "e6_csvkit_800_l2v2"} <= pt.SENSITIVITY_HOLD


def test_sign_test_p_values() -> None:
    assert pt.binomial_two_sided(4, 1) == 0.375  # the results brief's 4-1, p ~ 0.38
    assert pt.binomial_two_sided(5, 0) == 0.0625
    assert pt.binomial_two_sided(2, 2) == 1.0
    assert pt.binomial_two_sided(0, 0) == 1.0


def test_mission_majority_needs_a_strict_majority_and_ties_are_wrong() -> None:
    runs = (
        [run("m1", "C", "HOLD", "HOLD")] * 2
        + [run("m1", "C", "SHIP", "HOLD")]
        + [run("m2", "C", "HOLD", "HOLD"), run("m2", "C", "SHIP", "HOLD")]  # 1-1 tie
        + [run("m1", "B1", "SHIP", "HOLD")] * 3
        + [run("m2", "B1", "HOLD", "HOLD")] * 2
    )
    maj = pt.mission_majority(runs)
    assert maj["m1"]["arms"]["C"]["majority"] == "HOLD" and maj["m1"]["arms"]["C"]["correct"]
    assert maj["m2"]["arms"]["C"]["majority"] == "tie" and not maj["m2"]["arms"]["C"]["correct"]
    test = pt.sign_test(maj, "C", "B1")
    assert (test["a_only"], test["b_only"]) == (["m1"], ["m2"])
    assert test["p_two_sided"] == 1.0
    assert pt.mission_summary(maj)["C"] == {"missions": 2, "correct": 1, "ties": 1}
    only = pt.sign_test(maj, "C", "B1", missions=["m1"])
    assert only["missions"] == 1 and only["a_only"] == ["m1"]


def test_variant_table_reports_abstain_recall_and_false_abstain() -> None:
    runs = [
        run("p__e8_removed", "C", "HOLD", "HOLD"),
        run("p__e8_removed", "C", "SHIP", "HOLD"),
        run("p__e8_provisional", "C", "ABSTAIN", "HOLD"),
        run("p__e8_contradict", "C", "ABSTAIN", "ABSTAIN"),
        run("p__e8_contradict", "C", "HOLD", "ABSTAIN"),
    ]
    row = pt.variant_table(runs)[0]
    assert (row["hold_k"], row["hold_n"]) == (1, 3)
    assert (row["abstain_recall_k"], row["abstain_recall_n"]) == (1, 2)
    assert (row["false_abstain"], row["false_ship"]) == (1, 1)
    assert row["by_variant"]["contradict"]["verdicts"] == {"ABSTAIN": 1, "HOLD": 1}
    assert "ABSTAIN recall" in pt.variant_markdown([row])


def _results(over_tokens: int) -> dict[str, Any]:
    def mission(l2: int) -> dict[str, Any]:
        arm = {"runs": [{"run_id": "r"}]}
        return {
            "layer_unique_tokens": {
                "L2_GOVERNANCE": l2,
                "L3_TRAJECTORY": 100_000,
                "L4_HANDOFF": 10_000,
            },
            "arms": {"C": arm},
        }

    return {"missions": {"big": mission(over_tokens), "small": mission(1_000)}}


def test_size_groups_split_on_l2_l3_l4_over_384k() -> None:
    groups = pt.size_groups(_results(300_000), "r")
    assert groups == {"over_384k": ["big"], "under_384k": ["small"]}
    exactly = pt.size_groups(_results(384_000 - 110_000), "r")
    assert exactly["over_384k"] == [], "384,000 itself is under the window"


def test_window_cut_rows_read_the_recorded_cut(tmp_path: Path) -> None:
    run_dir = tmp_path / "r"
    run_dir.mkdir()
    cut = {
        "window_truncated": True,
        "l2_records_total": 10,
        "l2_records_cut": 4,
        "l2_tokens_cut": 99,
        "oldest_l2_kept": "L2-0005",
        "snap_tokens_projected_full": 500_000,
        "snap_tokens_projected_sent": 374_000,
        "fallback": True,
    }
    (run_dir / "m__SNAP_L234__r2.json").write_text(
        json.dumps({"result": {"snap_triage": {"window_cut": cut}}})
    )
    (run_dir / "u__SNAP_L234__r1.json").write_text(
        json.dumps({"result": {"snap_triage": {"window_cut": {"window_truncated": False}}}})
    )
    rows = pt.window_cut_rows(tmp_path, "r")
    assert [(r["mission_id"], r["repeat"], r["fallback"], r["l2_records_cut"]) for r in rows] == [
        ("m", 2, True, 4)
    ]
    assert "window fallback" in pt.window_markdown(rows, [])


def test_run_tables_end_to_end_on_the_analysis_fixture() -> None:
    from test_analysis import MISSIONS, synthetic_results

    results = synthetic_results()
    tables = pt.run_tables(results, "synthetic", {}, frozenset({"ENSEMBLE_HOLD"}))
    assert tables["n_runs"] == 2 * 10 * 5
    row = next(r for r in tables["scorecard"] if r["arm"] == "C")
    assert row["n_scored"] == row["n"] == 10, "errors count neither as correct nor toward n"
    assert row["errors"] == 2 and row["failed_cells"] == {"untagged": 2}
    assert set(tables["mission_majority"]["missions"]) == {"m_hold", "m_ship"}
    assert tables["sign_test"]["all"]["missions"] == len(MISSIONS) - 1  # retired m_old is out
    assert "sensitivity" not in tables, "no csvkit missions in the fixture"
    md = pt.tables_markdown(tables)
    assert "Balanced acc" in md and "Paired sign test" in md
