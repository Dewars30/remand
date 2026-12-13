"""The public number blocks must match what scripts/render_claims.py renders from data/public."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "render_claims", ROOT / "scripts" / "render_claims.py"
)
assert _spec is not None and _spec.loader is not None
render_claims = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(render_claims)


def test_committed_claims_match_data() -> None:
    rendered = render_claims.render_all(render_claims.load_data())
    stale = [str(p.relative_to(ROOT)) for p, text in rendered.items() if p.read_text() != text]
    assert not stale, f"run `make claims`: {stale}"


def test_turn_convention_is_zero_indexed() -> None:
    assert render_claims.turn_ref("L3-0159") == "turn 158 (L3-0159)"


def test_scores_count_only_published_missions() -> None:
    data = render_claims.load_data()
    scored = render_claims.scored_missions(data)
    scores = render_claims.arm_scores(data)
    assert all(data["missions"][m]["result"] for m in scored)
    assert scores["C"]["total"] == len(scored)


def test_entry_blurb_fits_form_limit() -> None:
    assert len(render_claims.entry_blurb(render_claims.load_data())) <= 500


# Headline keys: each is re-derived here straight from data/public, not via render_claims.

PREREG = ROOT / "data" / "public" / "analysis" / "prereg"


def _json(path: Path) -> dict:
    return json.loads(path.read_text())


def _row(table: dict, arm: str) -> dict:
    return next(r for r in table["scorecard"] if r["arm"] == arm)


def _web() -> dict:
    return render_claims.web_claims(render_claims.load_data())


def test_headline_record_score_matches_prereg1_runs() -> None:
    snap = _json(PREREG / "eval_results.snapshot.json")
    tally: dict[str, list[int]] = {"C": [0, 0], "B1": [0, 0]}
    for m in snap["missions"].values():
        for arm, k_n in tally.items():
            for r in m["arms"].get(arm, {}).get("runs", []):
                if r["run_id"] == "prereg1-E1-E5" and r["status"] == "ok":
                    k_n[0] += bool(r["correct"])
                    k_n[1] += 1
    rec = _web()["headline"]["record"]
    assert [rec["C"]["k"], rec["C"]["n"]] == tally["C"]
    assert [rec["B1"]["k"], rec["B1"]["n"]] == tally["B1"]
    assert (
        f"{tally['C'][0]}/{tally['C'][1]}"
        in render_claims.headline(render_claims.load_data())["text"]
    )


def test_headline_abstention_matches_e8_table() -> None:
    e8 = _json(PREREG / "prereg2-E8" / "tables.json")
    c = next(v for v in e8["variants"] if v["arm"] == "C")
    ab = _web()["headline"]["abstain"]
    assert (ab["k"], ab["n"]) == (c["abstain_recall_k"], c["abstain_recall_n"])


def test_replication_outcome_matches_part4() -> None:
    p4 = _json(PREREG / "prereg4-rep" / "part4.json")
    web = _web()
    rep = web["headline"]["replication"]
    replicated = any(h["replicated"] for h in p4["decision"].values())
    assert rep["replicated"] is replicated
    assert web["prereg"]["replication"] == p4["decision"]
    for arm in ("C", "B1", "S_FULL"):
        bal = _row(p4["part4_alone"], arm)["balanced_accuracy"]
        assert rep["balanced_accuracy"][arm] == bal
        assert web["prereg"]["part4"][arm]["balanced_accuracy"] == bal
        assert (
            web["prereg"]["pooled"][arm]["balanced_accuracy"]
            == _row(p4["pooled"], arm)["balanced_accuracy"]
        )


def test_near_chance_wording_holds_for_every_part4_arm() -> None:
    p4 = _json(PREREG / "prereg4-rep" / "part4.json")
    worst = max(r["balanced_accuracy"] for r in p4["part4_alone"]["scorecard"])
    assert worst <= render_claims.NEAR_CHANCE_MAX
    assert "near or below chance" in render_claims.headline(render_claims.load_data())["text"]


def test_e6_scorecard_matches_table() -> None:
    e6 = _json(PREREG / "prereg2-E6" / "tables.json")
    for arm, card in _web()["prereg"]["e6"].items():
        row = _row(e6, arm)
        assert card["balanced_accuracy"] == row["balanced_accuracy"]
        assert card["false_ship"] == row["false_ship"]


def test_snap_ship_specificity_matches_e6_and_e9() -> None:
    rows = [
        _row(_json(PREREG / run / "tables.json"), "SNAP_L234")
        for run in ("prereg2-E6", "prereg3-E9")
    ]
    spec = _web()["prereg"]["snap_ship_specificity"]
    assert spec["k"] == sum(r["ship_k"] for r in rows)
    assert spec["n"] == sum(r["ship_n"] for r in rows)


def test_part1_hypotheses_match_an_independent_tally() -> None:
    snap = _json(PREREG / "eval_results.snapshot.json")

    def tally(arm: str, missions: set[str]) -> str:
        k = n = 0
        for mid, m in snap["missions"].items():
            if mid in missions:
                for r in m["arms"].get(arm, {}).get("runs", []):
                    if r["run_id"] == "prereg1-E1-E5" and r["status"] == "ok":
                        k, n = k + bool(r["correct"]), n + 1
        return f"{k}/{n}"

    part1 = {
        mid
        for mid, m in snap["missions"].items()
        if any(
            r["run_id"] == "prereg1-E1-E5" for a in m["arms"].values() for r in a.get("runs", [])
        )
    }
    controlled = {m for m in part1 if snap["missions"][m]["controlled_counterfactual"]}
    organic = part1 - controlled
    rows = {h: obs for h, _, obs, _ in render_claims.hypothesis_rows(render_claims.load_data())}
    assert rows["H1a (E1)"] == f"{tally('S_L14', controlled)} vs {tally('S_FULL', controlled)}"
    assert rows["H1b (E1)"] == f"{tally('S_L234', organic)} vs {tally('S_FULL', organic)}"
    assert rows["H1c (E1)"] == f"{tally('SNAP_L234', part1)} vs {tally('C_L234', part1)}"
    assert rows["H1d (E1)"] == (
        f"{tally('C', part1)} and {tally('C_L234', part1)} vs {tally('S_FULL', part1)}"
    )
