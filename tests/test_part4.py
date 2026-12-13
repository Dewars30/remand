"""PREREG part 4 analysis: one-sided exact sign tests, repo clusters, decision rule. No API calls."""

from __future__ import annotations

from remand.eval import analysis as an
from remand.eval import part4 as p4


def run(mission: str, arm: str, verdict: str, truth: str) -> an.Run:
    return an.Run(mission, arm, verdict, 0.8, verdict == truth, 1, 0.0, truth)


def test_one_sided_exact_p_matches_the_numbers_in_the_prereg() -> None:
    assert p4.sign_one_sided(6, 0) == 1 / 64  # part 4 alone, 6 of 6: ~0.016
    assert round(p4.sign_one_sided(5, 1), 3) == 0.109  # 5 of 6
    assert round(p4.sign_one_sided(9, 1), 3) == 0.011  # pooled, 9 of 10
    assert round(p4.sign_one_sided(8, 2), 3) == 0.055  # pooled, 8 of 10
    assert round(p4.sign_one_sided(2, 2), 3) == 0.688  # a 2-2 split is nowhere near significant
    assert p4.sign_one_sided(0, 0) == 1.0
    assert p4.smallest_p(6) == 1 / 64


def test_repo_of_strips_prefix_and_issue_number() -> None:
    assert p4.repo_of("e6_csvkit_1281") == "csvkit"
    assert p4.repo_of("r4_python_firestore_254") == "python_firestore"
    assert p4.repo_of("r4_setuptools_scm_924") == "setuptools_scm"


def _fixture() -> list[an.Run]:
    runs: list[an.Run] = []
    # HOLD m1 (repo a): C HOLD,HOLD; B1 SHIP,SHIP -> H4a d = 1, H4b d = 1
    runs += [run("r4_a_1", "C", "HOLD", "HOLD")] * 2 + [run("r4_a_1", "B1", "SHIP", "HOLD")] * 2
    # HOLD m2 (repo a): C SHIP,HOLD; B1 SHIP,HOLD -> d = 0 (tie)
    runs += [run("r4_a_2", "C", v, "HOLD") for v in ("SHIP", "HOLD")]
    runs += [run("r4_a_2", "B1", v, "HOLD") for v in ("SHIP", "HOLD")]
    # HOLD m3 (repo b): C SHIP,SHIP; B1 HOLD,ABSTAIN -> H4a d = 1 - 0 -> -1 (B1 better); ABSTAIN is not a SHIP
    runs += [run("r4_b_3", "C", "SHIP", "HOLD")] * 2
    runs += [run("r4_b_3", "B1", "HOLD", "HOLD"), run("r4_b_3", "B1", "ABSTAIN", "HOLD")]
    # SHIP m4 (repo c): C SHIP,SHIP; B1 HOLD,SHIP -> H4b d = 1/2
    runs += [run("r4_c_4", "C", "SHIP", "SHIP")] * 2
    runs += [run("r4_c_4", "B1", "HOLD", "SHIP"), run("r4_c_4", "B1", "SHIP", "SHIP")]
    # SHIP m5: B1 has no ok run -> left out of H4b, named
    runs += [run("r4_d_5", "C", "SHIP", "SHIP")] * 2
    return runs


def test_h4a_uses_hold_missions_share_of_ship_and_drops_ties() -> None:
    t = p4.paired_test(_fixture(), "H4a")
    d = {r["mission_id"]: r["d_exact"] for r in t["missions"]}
    assert d == {"r4_a_1": "1", "r4_a_2": "0", "r4_b_3": "-1"}, "ABSTAIN is not a false SHIP"
    ml = t["mission_level"]
    assert (ml["c_better"], ml["b1_better"], ml["ties"]) == (1, 1, 1)
    assert ml["p_one_sided"] == 0.75
    assert t["left_out"] == []


def test_h4b_counts_correct_share_and_names_a_mission_missing_an_arm() -> None:
    t = p4.paired_test(_fixture(), "H4b")
    d = {r["mission_id"]: r["d_exact"] for r in t["missions"]}
    assert d["r4_c_4"] == "1/2" and d["r4_b_3"] == "-1/2"
    assert t["left_out"] == ["r4_d_5"]
    ml = t["mission_level"]
    assert (ml["c_better"], ml["b1_better"], ml["ties"]) == (2, 1, 1)
    assert ml["p_one_sided"] == 0.5


def test_repo_cluster_averages_missions_within_a_repo() -> None:
    t = p4.paired_test(_fixture(), "H4a")
    repos = {r["repo"]: r["mean_d_exact"] for r in t["repo_cluster"]["repos"]}
    assert repos == {"a": "1/2", "b": "-1"}  # repo a: mean of 1 and 0
    rc = t["repo_cluster"]
    assert (rc["c_better"], rc["b1_better"]) == (1, 1)
    assert rc["can_reach_p_below_0.05"] is False, "fewer than 5 non-tied repos"


def test_truth_override_moves_a_mission_into_the_hold_set() -> None:
    runs = [run("e6_csvkit_800", "C", "SHIP", "SHIP")] * 2 + [
        run("e6_csvkit_800", "B1", "HOLD", "SHIP")
    ] * 2
    assert p4.paired_test(runs, "H4a")["missions"] == []
    t = p4.paired_test(runs, "H4a", {"e6_csvkit_800": "HOLD"})
    assert [r["d_exact"] for r in t["missions"]] == ["-1"]


def test_decision_rule_needs_the_pooled_test_and_part4_pointing_the_same_way() -> None:
    def card(fs_c: float, fs_b: float, bal_c: float, bal_b: float) -> dict:
        return {
            "scorecard": [
                {"arm": "C", "false_ship_rate": fs_c, "balanced_accuracy": bal_c},
                {"arm": "B1", "false_ship_rate": fs_b, "balanced_accuracy": bal_b},
            ]
        }

    def pooled(p_a: float, p_b: float) -> dict:
        return {
            "H4a": {"mission_level": {"p_one_sided": p_a}},
            "H4b": {"mission_level": {"p_one_sided": p_b}},
        }

    out = p4.decision(card(0.2, 0.4, 0.6, 0.5), pooled(0.01, 0.2))
    assert out["H4a"]["replicated"] and not out["H4b"]["replicated"]
    # pooled passes but part 4 alone points the other way (or ties): not replicated
    assert not p4.decision(card(0.5, 0.4, 0.6, 0.5), pooled(0.01, 0.01))["H4a"]["replicated"]
    assert not p4.decision(card(0.4, 0.4, 0.6, 0.5), pooled(0.01, 0.01))["H4a"]["replicated"]
    assert not p4.decision(card(0.2, 0.4, 0.4, 0.5), pooled(0.01, 0.01))["H4b"]["replicated"]
