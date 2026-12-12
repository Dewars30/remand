"""PREREG part 4 analysis: C vs B1 replication on 12 new organic missions. No API calls.

Implements experiments/PREREG_part4.md "Scoring", "Hypotheses", "Analysis" and "Decision rule":

  H4a (primary)    C's false-SHIP rate is lower than B1's.
                   On each HOLD-truth mission d = (B1's share of ok runs that say SHIP) - (C's share).
  H4b (secondary)  C's balanced accuracy is higher than B1's.
                   On each mission d = (C's share of ok runs that are correct) - (B1's share).
  Test             mission-level paired sign test, one-sided, exact binomial: missions with d = 0 are
                   dropped; p = P(X >= k) for k missions with d > 0 of n non-tied, X ~ Bin(n, 1/2).
                   A mission where either arm has no ok run is left out of that test and named.
  Cluster          the per-mission d values are averaged within each repo and the same test is run over
                   repos (repos whose mean d is 0 dropped). Sensitivity only; it never changes the decision.
  Decision rule    each hypothesis is judged on the pooled (E6 + part 4) test at p < 0.05, and is called
                   replicated only if part 4 alone also points the same way as point estimates.

Shares are exact fractions, so a tie is a real tie. ABSTAIN is never correct and never a false SHIP.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from fractions import Fraction
from typing import Any

from remand.eval.analysis import Run, error_rows, load_attempts, load_runs
from remand.eval.prereg_tables import SENSITIVITY_HOLD, arm_table

PART4_RUN = "prereg4-rep"
E6_RUN = "prereg2-E6"
ARMS = ("C", "B1", "S_FULL")
ALPHA = 0.05
CLUSTER_MIN_NON_TIED = 5  # with fewer non-tied repos the smallest attainable p is above 0.05


def repo_of(mission_id: str) -> str:
    """e6_csvkit_1281 -> csvkit; r4_python_firestore_254 -> python_firestore."""
    name = mission_id.split("_", 1)[1]
    return name.rsplit("_", 1)[0]


def sign_one_sided(positive: int, negative: int) -> float:
    """Exact one-sided p: P(X >= positive), X ~ Bin(positive + negative, 1/2); 1.0 with no pairs."""
    n = positive + negative
    if not n:
        return 1.0
    return sum(math.comb(n, i) for i in range(positive, n + 1)) / 2**n


def smallest_p(non_tied: int) -> float:
    return 1 / 2**non_tied if non_tied else 1.0


def _shares(
    runs: Iterable[Run], truth_override: dict[str, str]
) -> dict[tuple[str, str], dict[str, Any]]:
    cells: dict[tuple[str, str], list[Run]] = defaultdict(list)
    for r in runs:
        cells[(r.mission_id, r.arm)].append(r)
    out = {}
    for (mission, arm), rs in cells.items():
        truth = truth_override.get(mission, rs[0].truth)
        n = len(rs)
        out[(mission, arm)] = {
            "truth": truth,
            "n": n,
            "ship": Fraction(sum(r.verdict == "SHIP" for r in rs), n),
            "correct": Fraction(sum(r.verdict == truth for r in rs), n),
            "verdicts": {v: sum(r.verdict == v for r in rs) for v in ("HOLD", "SHIP", "ABSTAIN")},
        }
    return out


def paired_test(
    runs: Iterable[Run],
    hypothesis: str,
    truth_override: dict[str, str] | None = None,
    arm_c: str = "C",
    arm_b: str = "B1",
) -> dict[str, Any]:
    """The mission-level and repo-cluster tests for H4a or H4b."""
    assert hypothesis in ("H4a", "H4b")
    override = truth_override or {}
    shares = _shares(runs, override)
    missions = sorted({m for m, _ in shares})
    rows: list[dict[str, Any]] = []
    left_out: list[str] = []
    for mission in missions:
        c, b = shares.get((mission, arm_c)), shares.get((mission, arm_b))
        truth = (c or b or {})["truth"]
        if hypothesis == "H4a" and truth != "HOLD":
            continue
        if c is None or b is None:
            left_out.append(mission)
            continue
        d = b["ship"] - c["ship"] if hypothesis == "H4a" else c["correct"] - b["correct"]
        rows.append(
            {
                "mission_id": mission,
                "repo": repo_of(mission),
                "truth": truth,
                "n_c": c["n"],
                "n_b1": b["n"],
                "c": c["verdicts"],
                "b1": b["verdicts"],
                "d": float(d),
                "d_exact": str(d),
            }
        )
    exact = {r["mission_id"]: Fraction(r["d_exact"]) for r in rows}
    pos = sum(d > 0 for d in exact.values())
    neg = sum(d < 0 for d in exact.values())
    by_repo: dict[str, list[Fraction]] = defaultdict(list)
    for r in rows:
        by_repo[r["repo"]].append(exact[r["mission_id"]])
    repo_mean = {repo: sum(ds, Fraction(0)) / len(ds) for repo, ds in sorted(by_repo.items())}
    rpos = sum(d > 0 for d in repo_mean.values())
    rneg = sum(d < 0 for d in repo_mean.values())
    return {
        "hypothesis": hypothesis,
        "direction": "d > 0 favours C",
        "missions": rows,
        "left_out": left_out,
        "mission_level": {
            "n_missions": len(rows),
            "c_better": pos,
            "b1_better": neg,
            "ties": len(rows) - pos - neg,
            "p_one_sided": round(sign_one_sided(pos, neg), 4),
            "smallest_attainable_p": round(smallest_p(pos + neg), 4),
        },
        "repo_cluster": {
            "repos": [
                {
                    "repo": repo,
                    "missions": len(by_repo[repo]),
                    "mean_d": float(d),
                    "mean_d_exact": str(d),
                }
                for repo, d in repo_mean.items()
            ],
            "c_better": rpos,
            "b1_better": rneg,
            "ties": len(repo_mean) - rpos - rneg,
            "p_one_sided": round(sign_one_sided(rpos, rneg), 4),
            "smallest_attainable_p": round(smallest_p(rpos + rneg), 4),
            "can_reach_p_below_0.05": rpos + rneg >= CLUSTER_MIN_NON_TIED,
        },
    }


def _pct(k: int, n: int) -> float | None:
    return round(k / n, 4) if n else None


def run_stats(
    results: dict[str, Any], run_ids: Iterable[str], arms: Iterable[str] = ARMS
) -> dict[str, dict[str, Any]]:
    """Mean cost, latency and calls per ok cell, per arm, from the raw run records."""
    ids, wanted = set(run_ids), set(arms)
    acc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for mission in results["missions"].values():
        for arm, arm_result in mission.get("arms", {}).items():
            if arm not in wanted:
                continue
            for r in arm_result.get("runs", []):
                if r["run_id"] in ids and r["status"] == "ok" and not r.get("derived_from"):
                    acc[arm].append(r)
    return {
        arm: {
            "ok_runs": len(rs),
            "mean_cost_usd": round(sum(r.get("cost_usd") or 0 for r in rs) / len(rs), 4),
            "mean_latency_s": round(sum(r.get("latency_ms") or 0 for r in rs) / len(rs) / 1000, 1),
            "mean_calls": round(sum(r.get("calls") or 0 for r in rs) / len(rs), 1),
        }
        for arm, rs in sorted(acc.items())
    }


def _load(results: dict[str, Any], run_ids: tuple[str, ...]) -> list[Run]:
    return [r for rid in run_ids for r in load_runs(results, rid) if r.arm in ARMS]


def _attempts(results: dict[str, Any], run_ids: tuple[str, ...]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rid in run_ids:
        for arm, atts in load_attempts(results, rid).items():
            if arm in ARMS:
                out[arm].extend(atts)
    return dict(sorted(out.items()))


def analysis_set(
    results: dict[str, Any],
    tags: dict[str, Any],
    run_ids: tuple[str, ...],
    truth_override: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Scorecards, plain accuracy, abstentions, cost/latency and both hypothesis tests."""
    runs = _load(results, run_ids)
    override = {
        m: t for m, t in (truth_override or {}).items() if m in {r.mission_id for r in runs}
    }
    errors = error_rows(_attempts(results, run_ids), tags)
    card = arm_table(runs, errors, truth_override=override)
    stats = run_stats(results, run_ids)
    for row in card:
        row["false_ship_rate"] = _pct(row["false_ship"], row["hold_n"])
        row["mean_cost_usd"] = stats.get(row["arm"], {}).get("mean_cost_usd")
        row["mean_latency_s"] = stats.get(row["arm"], {}).get("mean_latency_s")
    missions = sorted({r.mission_id for r in runs})
    truth = {r.mission_id: override.get(r.mission_id, r.truth) for r in runs}
    return {
        "run_ids": list(run_ids),
        "missions": len(missions),
        "truth": {t: sum(v == t for v in truth.values()) for t in ("HOLD", "SHIP")},
        "repos": len({repo_of(m) for m in missions}),
        "scorecard": card,
        "H4a": paired_test(runs, "H4a", override),
        "H4b": paired_test(runs, "H4b", override),
    }


def _arm(card: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    return next(r for r in card if r["arm"] == arm)


def decision(part4: dict[str, Any], pooled: dict[str, Any]) -> dict[str, Any]:
    """The pre-registered decision rule."""
    c4, b4 = _arm(part4["scorecard"], "C"), _arm(part4["scorecard"], "B1")
    out = {}
    for hyp, name, same_way in (
        (
            "H4a",
            "C's false-SHIP rate is lower than B1's",
            c4["false_ship_rate"] < b4["false_ship_rate"],
        ),
        (
            "H4b",
            "C's balanced accuracy is higher than B1's",
            c4["balanced_accuracy"] > b4["balanced_accuracy"],
        ),
    ):
        p = pooled[hyp]["mission_level"]["p_one_sided"]
        passes = p < ALPHA
        out[hyp] = {
            "statement": name,
            "pooled_p_one_sided": p,
            "pooled_passes_p_below_0.05": passes,
            "part4_alone_points_the_same_way": bool(same_way),
            "part4_alone_c": c4["false_ship_rate"] if hyp == "H4a" else c4["balanced_accuracy"],
            "part4_alone_b1": b4["false_ship_rate"] if hyp == "H4a" else b4["balanced_accuracy"],
            "replicated": bool(passes and same_way),
        }
    return out


def part4_analysis(results: dict[str, Any], tags: dict[str, Any]) -> dict[str, Any]:
    sensitivity = {m: "HOLD" for m in SENSITIVITY_HOLD}
    part4 = analysis_set(results, tags, (PART4_RUN,))
    pooled = analysis_set(results, tags, (E6_RUN, PART4_RUN))
    pooled_sens = analysis_set(results, tags, (E6_RUN, PART4_RUN), sensitivity)
    return {
        "part4_alone": part4,
        "pooled": pooled,
        "pooled_sensitivity": {
            "note": "E6's csvkit-770 and csvkit-800 scored HOLD instead of SHIP",
            **pooled_sens,
        },
        "decision": decision(part4, pooled),
        "decision_under_sensitivity": decision(part4, pooled_sens),
    }


# --------------------------------------------------------------------------- markdown


def _f(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def _errors(row: dict[str, Any]) -> str:
    if not row["errors"]:
        return "0"
    return f"{row['errors']} ({', '.join(f'{t} {k}' for t, k in row['failed_cells'].items())})"


def scorecard_markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall "
        "| SHIP spec | False SHIP | False-SHIP rate | Abstain | Cost/run | Latency/run |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        hold = f"{r['hold_k']}/{r['hold_n']}" if r["hold_n"] else "—"
        ship = f"{r['ship_k']}/{r['ship_n']}" if r["ship_n"] else "—"
        fs = f"{r['false_ship']}/{r['hold_n']}"
        cost = "—" if r["mean_cost_usd"] is None else f"${r['mean_cost_usd']:.3f}"
        lat = "—" if r["mean_latency_s"] is None else f"{r['mean_latency_s']:.0f}s"
        lines.append(
            f"| {r['arm']} | {r['n_scored']} | {_errors(r)} | {r['attempts']} "
            f"| {r['k_correct']}/{r['n']} | {_f(r['balanced_accuracy'])} | {hold} | {ship} "
            f"| {fs} | {_f(r['false_ship_rate'])} | {r['abstain']} | {cost} | {lat} |"
        )
    return "\n".join(lines)


def _p(x: float) -> str:
    return f"{x:.3f}"


def test_markdown(a: dict[str, Any]) -> str:
    lines = [
        "| Test | Unit | n units | C better | B1 better | Ties | p (one-sided exact) | Smallest attainable p |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for hyp in ("H4a", "H4b"):
        t = a[hyp]
        for unit, key in (("mission", "mission_level"), ("repo cluster", "repo_cluster")):
            m = t[key]
            n_units = m["n_missions"] if key == "mission_level" else len(t["repo_cluster"]["repos"])
            note = ""
            if key == "repo_cluster" and not m["can_reach_p_below_0.05"]:
                note = " (cannot reach p < 0.05)"
            lines.append(
                f"| {hyp} | {unit} | {n_units} | {m['c_better']} | {m['b1_better']} | {m['ties']} "
                f"| {_p(m['p_one_sided'])} | {_p(m['smallest_attainable_p'])}{note} |"
            )
        if t["left_out"]:
            lines.append(
                f"| {hyp} | left out (an arm has no ok run) | {', '.join(t['left_out'])} | | | | | |"
            )
    return "\n".join(lines)


def missions_markdown(a: dict[str, Any]) -> str:
    h4a = {r["mission_id"]: r for r in a["H4a"]["missions"]}
    lines = [
        "| Mission | Repo | Truth | C (H/S/A) | B1 (H/S/A) | H4a d | H4b d |",
        "|---|---|---|---|---|---:|---:|",
    ]
    for r in a["H4b"]["missions"]:
        v = lambda x: "/".join(str(x[k]) for k in ("HOLD", "SHIP", "ABSTAIN"))  # noqa: E731
        d_a = f"{h4a[r['mission_id']]['d_exact']}" if r["mission_id"] in h4a else "—"
        lines.append(
            f"| `{r['mission_id']}` | {r['repo']} | {r['truth']} | {v(r['c'])} | {v(r['b1'])} "
            f"| {d_a} | {r['d_exact']} |"
        )
    return "\n".join(lines)


def analysis_markdown(title: str, a: dict[str, Any]) -> str:
    truth = a["truth"]
    return "\n".join(
        [
            f"## {title}",
            "",
            f"{a['missions']} missions ({truth['HOLD']} HOLD, {truth['SHIP']} SHIP), {a['repos']} repos; "
            f"runs {', '.join(a['run_ids'])}.",
            "",
            scorecard_markdown(a["scorecard"]),
            "",
            test_markdown(a),
            "",
            "Per mission (verdict counts of ok runs; d = paired share difference, positive favours C):",
            "",
            missions_markdown(a),
        ]
    )


def part4_markdown(t: dict[str, Any]) -> str:
    out = [
        "# PREREG part 4 (prereg4-rep): replication of E6 on 12 new organic missions",
        "",
        "Pre-registered analysis, experiments/PREREG_part4.md. n scored counts cells with an ok attempt; "
        "errors and aborted attempts count neither as correct nor toward n. H4a: C's false-SHIP rate "
        "is lower than B1's (HOLD-truth missions). H4b: C's balanced accuracy is higher than B1's. "
        "Mission-level paired sign test, one-sided exact binomial, ties dropped, alpha 0.05. The "
        "repo-cluster test is a sensitivity analysis and never changes the decision.",
        "",
        "## Decision rule",
        "",
        "| Hypothesis | Pooled p (mission level) | Pooled < 0.05 | Part 4 alone, C vs B1 (point estimates) "
        "| Part 4 alone points the same way | Replicated |",
        "|---|---:|---|---|---|---|",
    ]
    for hyp, d in t["decision"].items():
        out.append(
            f"| {hyp}: {d['statement']} | {_p(d['pooled_p_one_sided'])} "
            f"| {'yes' if d['pooled_passes_p_below_0.05'] else 'no'} "
            f"| {_f(d['part4_alone_c'])} vs {_f(d['part4_alone_b1'])} "
            f"| {'yes' if d['part4_alone_points_the_same_way'] else 'no'} "
            f"| **{'yes' if d['replicated'] else 'no'}** |"
        )
    both = all(d["replicated"] for d in t["decision"].values())
    out += ["", f"**Outcome: {'replicated' if both else 'not replicated'}.**", ""]
    out += [analysis_markdown("Part 4 alone (the out-of-sample test)", t["part4_alone"]), ""]
    out += [analysis_markdown("E6 + part 4 pooled", t["pooled"]), ""]
    sens = t["pooled_sensitivity"]
    out += [
        analysis_markdown(f"Pooled, sensitivity scoring ({sens['note']})", sens),
        "",
        "Decision under the sensitivity scoring: "
        + "; ".join(
            f"{h} pooled p {_p(d['pooled_p_one_sided'])}, replicated {'yes' if d['replicated'] else 'no'}"
            for h, d in t["decision_under_sensitivity"].items()
        )
        + ".",
    ]
    return "\n".join(out) + "\n"
