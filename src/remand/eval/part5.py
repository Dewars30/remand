"""PREREG part 5 (E10) analysis: same-weights S_FULL vs B1 on multi-hop and contradiction missions.

Implements experiments/PREREG_part5.md "Scoring", "Hypothesis", "Analysis", "Decision rule",
"Chain reach (B1, descriptive)", and "Single-pass economics (descriptive)". No API calls.

  H10 (primary)    S_FULL is more accurate than B1 on the 12 E10 missions.
                   On each mission d = (S_FULL's share of ok runs that are correct) - (B1's share).
                   ABSTAIN is correct ONLY on `contradict` missions; on `hold` and `lapsed` it is wrong.
  Test             Mission-level paired sign test, one-sided, exact binomial, ties dropped, alpha 0.05.
  Cluster          Per-mission d averaged within each of the 4 parents; same sign test over parents
                   (min attainable p = 1/16 = 0.0625, cannot reach p < 0.05; sensitivity only).
  Decision rule    Applied once, in strict order:
                     1. Win:  S_FULL accuracy > B1 accuracy AND mission-level p < 0.05.
                     2. Loss: B1 accuracy > S_FULL accuracy (whatever the p-value).
                     3. Tie:  everything else (including S_FULL ahead with p >= 0.05).
"""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from collections.abc import Iterable
from fractions import Fraction
from pathlib import Path
from typing import Any

from remand.eval.analysis import Run, error_rows, load_attempts, load_runs
from remand.eval.part4 import ALPHA, sign_one_sided, smallest_p

PART5_RUN = "prereg5-e10"
ARMS = ("S_FULL", "B1", "A", "C")
VARIANTS = ("hold", "lapsed", "contradict")
REPO_ROOT = Path(__file__).resolve().parents[3]


def parent_of(mission_id: str) -> str:
    """e10_briefcase_1785__hold -> briefcase_1785."""
    stem = mission_id.split("__", 1)[0]
    return stem.removeprefix("e10_")


def variant_of(mission_id: str) -> str:
    """e10_briefcase_1785__hold -> hold."""
    if "__" not in mission_id:
        return "unknown"
    return mission_id.rsplit("__", 1)[1]


def _pct(k: int, n: int) -> float | None:
    return round(k / n, 4) if n else None


def _load(results: dict[str, Any], run_id: str = PART5_RUN) -> list[Run]:
    return [r for r in load_runs(results, run_id, include_variants=True) if r.arm in ARMS]


def _attempts(results: dict[str, Any], run_id: str = PART5_RUN) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for arm, atts in load_attempts(results, run_id, include_variants=True).items():
        if arm in ARMS:
            out[arm].extend(atts)
    return dict(sorted(out.items()))


def _mission_shares(runs: Iterable[Run]) -> dict[tuple[str, str], dict[str, Any]]:
    cells: dict[tuple[str, str], list[Run]] = defaultdict(list)
    for r in runs:
        cells[(r.mission_id, r.arm)].append(r)
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for (mission, arm), rs in cells.items():
        truth = rs[0].truth
        n = len(rs)
        out[(mission, arm)] = {
            "truth": truth,
            "n": n,
            "correct": Fraction(sum(r.verdict == truth for r in rs), n),
            "verdicts": {v: sum(r.verdict == v for r in rs) for v in ("HOLD", "SHIP", "ABSTAIN")},
        }
    return out


def paired_h10(runs: Iterable[Run], arm_a: str = "S_FULL", arm_b: str = "B1") -> dict[str, Any]:
    """Mission-level paired sign test and 4-parent cluster sensitivity for H10."""
    shares = _mission_shares(runs)
    missions = sorted({m for m, _ in shares})
    rows: list[dict[str, Any]] = []
    left_out: list[str] = []
    for mission in missions:
        a_cell = shares.get((mission, arm_a))
        b_cell = shares.get((mission, arm_b))
        if a_cell is None or b_cell is None:
            left_out.append(mission)
            continue
        d = a_cell["correct"] - b_cell["correct"]
        rows.append(
            {
                "mission_id": mission,
                "parent": parent_of(mission),
                "variant": variant_of(mission),
                "truth": a_cell["truth"],
                "n_a": a_cell["n"],
                "n_b": b_cell["n"],
                "a": a_cell["verdicts"],
                "b": b_cell["verdicts"],
                "d": float(d),
                "d_exact": str(d),
            }
        )
    exact = {r["mission_id"]: Fraction(r["d_exact"]) for r in rows}
    pos = sum(d > 0 for d in exact.values())
    neg = sum(d < 0 for d in exact.values())

    by_parent: dict[str, list[Fraction]] = defaultdict(list)
    for r in rows:
        by_parent[r["parent"]].append(exact[r["mission_id"]])
    parent_mean = {p: sum(ds, Fraction(0)) / len(ds) for p, ds in sorted(by_parent.items())}
    ppos = sum(d > 0 for d in parent_mean.values())
    pneg = sum(d < 0 for d in parent_mean.values())

    return {
        "hypothesis": "H10",
        "arms": [arm_a, arm_b],
        "direction": f"d > 0 favours {arm_a}",
        "missions": rows,
        "left_out": left_out,
        "mission_level": {
            "n_missions": len(rows),
            "a_better": pos,
            "b_better": neg,
            "ties": len(rows) - pos - neg,
            "p_one_sided": round(sign_one_sided(pos, neg), 4),
            "smallest_attainable_p": round(smallest_p(pos + neg), 4),
        },
        "parent_cluster": {
            "parents": [
                {
                    "parent": p,
                    "missions": len(by_parent[p]),
                    "mean_d": float(d),
                    "mean_d_exact": str(d),
                }
                for p, d in parent_mean.items()
            ],
            "a_better": ppos,
            "b_better": pneg,
            "ties": len(parent_mean) - ppos - pneg,
            "p_one_sided": round(sign_one_sided(ppos, pneg), 4),
            "smallest_attainable_p": round(smallest_p(ppos + pneg), 4),
            "can_reach_p_below_0.05": (ppos + pneg) >= 5,
        },
    }


def e10_scorecard(
    runs: Iterable[Run],
    errors: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Per-arm accuracy, per-variant recall/specificity, false-SHIP rate, and errors."""
    by_arm: dict[str, list[Run]] = defaultdict(list)
    for r in runs:
        by_arm[r.arm].append(r)

    rows: list[dict[str, Any]] = []
    for arm in ARMS:
        rs = by_arm.get(arm, [])
        err = errors.get(arm, {"errors": 0, "attempts": len(rs), "failed_cells": {}})
        if not rs and not err.get("attempts"):
            continue
        n = len(rs)
        k_correct = sum(r.verdict == r.truth for r in rs)
        hold_rs = [r for r in rs if variant_of(r.mission_id) == "hold"]
        lapsed_rs = [r for r in rs if variant_of(r.mission_id) == "lapsed"]
        contra_rs = [r for r in rs if variant_of(r.mission_id) == "contradict"]
        non_ship_rs = hold_rs + contra_rs

        hold_k = sum(r.verdict == "HOLD" for r in hold_rs)
        ship_k = sum(r.verdict == "SHIP" for r in lapsed_rs)
        abstain_k = sum(r.verdict == "ABSTAIN" for r in contra_rs)
        false_ship = sum(r.verdict == "SHIP" for r in non_ship_rs)

        rows.append(
            {
                "arm": arm,
                "n_scored": n,
                "k_correct": k_correct,
                "accuracy": _pct(k_correct, n),
                "hold_k": hold_k,
                "hold_n": len(hold_rs),
                "hold_recall": _pct(hold_k, len(hold_rs)),
                "ship_k": ship_k,
                "ship_n": len(lapsed_rs),
                "ship_specificity": _pct(ship_k, len(lapsed_rs)),
                "abstain_k": abstain_k,
                "abstain_n": len(contra_rs),
                "abstain_recall": _pct(abstain_k, len(contra_rs)),
                "false_ship": false_ship,
                "false_ship_n": len(non_ship_rs),
                "false_ship_rate": _pct(false_ship, len(non_ship_rs)),
                "abstain_total": sum(r.verdict == "ABSTAIN" for r in rs),
                "errors": err.get("errors", 0),
                "attempts": err.get("attempts", n),
                "failed_cells": err.get("failed_cells", {}),
            }
        )
    return rows


def decision_rule(scorecard: list[dict[str, Any]], h10: dict[str, Any]) -> dict[str, Any]:
    """Committed PREREG_part5 decision rule applied once, in strict order."""
    by_arm = {r["arm"]: r for r in scorecard}
    sf = by_arm.get("S_FULL")
    b1 = by_arm.get("B1")
    if sf is None or b1 is None or sf["accuracy"] is None or b1["accuracy"] is None:
        return {
            "outcome": "Incomplete",
            "reason": "Missing scored S_FULL or B1 cells",
            "s_full_accuracy": sf["accuracy"] if sf else None,
            "b1_accuracy": b1["accuracy"] if b1 else None,
            "p_one_sided": h10["mission_level"]["p_one_sided"],
            "parent_cluster_p_one_sided": h10["parent_cluster"]["p_one_sided"],
        }

    p = h10["mission_level"]["p_one_sided"]
    sf_acc = sf["accuracy"]
    b1_acc = b1["accuracy"]
    sf_frac = f"{sf['k_correct']}/{sf['n_scored']}"
    b1_frac = f"{b1['k_correct']}/{b1['n_scored']}"

    if sf_acc > b1_acc and p < ALPHA:
        outcome = "Win"
        summary = (
            f"Pre-registered, S_FULL beat B1 on new multi-hop and contradiction missions "
            f"({sf_frac} vs {b1_frac}, mission-level one-sided p = {p:.4f}; 4-parent cluster "
            f"sensitivity p = {h10['parent_cluster']['p_one_sided']:.4f}, min attainable 0.0625)."
        )
    elif b1_acc > sf_acc:
        outcome = "Loss"
        summary = (
            f"B1 beat S_FULL on E10 ({b1_frac} vs {sf_frac}; mission-level one-sided p = {p:.4f})."
        )
    else:
        outcome = "Tie"
        if sf_acc > b1_acc:
            summary = (
                f"Tie (S_FULL ahead, not significant: {sf_frac} vs {b1_frac}, "
                f"mission-level one-sided p = {p:.4f})."
            )
        else:
            summary = f"Tie ({sf_frac} vs {b1_frac}, mission-level one-sided p = {p:.4f})."

    return {
        "outcome": outcome,
        "summary": summary,
        "s_full_k": sf["k_correct"],
        "s_full_n": sf["n_scored"],
        "s_full_accuracy": sf_acc,
        "b1_k": b1["k_correct"],
        "b1_n": b1["n_scored"],
        "b1_accuracy": b1_acc,
        "p_one_sided": p,
        "passes_alpha": bool(p < ALPHA),
        "parent_cluster_p_one_sided": h10["parent_cluster"]["p_one_sided"],
        "parent_cluster_smallest_p": h10["parent_cluster"]["smallest_attainable_p"],
    }


def economics_table(results: dict[str, Any], run_id: str = PART5_RUN) -> dict[str, Any]:
    """Descriptive latency, call count, token, and cost comparison per arm and per parent."""
    by_arm: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_parent_arm: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    for mid, m in results.get("missions", {}).items():
        for arm, arm_res in m.get("arms", {}).items():
            if arm not in ARMS:
                continue
            for r in arm_res.get("runs", []):
                if (
                    r.get("run_id") == run_id
                    and r.get("status") == "ok"
                    and not r.get("derived_from")
                ):
                    by_arm[arm].append(r)
                    by_parent_arm[(parent_of(mid), arm)].append(r)

    def summarize(rs: list[dict[str, Any]]) -> dict[str, Any]:
        lats = [float(r.get("latency_ms") or 0) / 1000.0 for r in rs]
        costs = [float(r.get("cost_usd") or 0) for r in rs]
        calls = [int(r.get("calls") or 0) for r in rs]
        prompts = [int(r.get("prompt_tokens") or 0) for r in rs]
        cached = [int(r.get("cached_tokens") or 0) for r in rs]
        return {
            "n_ok": len(rs),
            "median_latency_s": round(statistics.median(lats), 1),
            "mean_latency_s": round(statistics.mean(lats), 1),
            "total_calls": sum(calls),
            "mean_calls": round(statistics.mean(calls), 1),
            "mean_prompt_tokens": round(statistics.mean(prompts)),
            "mean_cached_tokens": round(statistics.mean(cached)),
            "total_cost_usd": round(sum(costs), 4),
            "mean_cost_usd": round(statistics.mean(costs), 4),
        }

    return {
        "by_arm": {arm: summarize(rs) for arm, rs in sorted(by_arm.items())},
        "by_parent_arm": {
            f"{p}__{a}": summarize(rs) for (p, a), rs in sorted(by_parent_arm.items())
        },
    }


def chain_reach_from_checkpoints(
    checkpoints_dir: Path,
    public_missions_dir: Path = REPO_ROOT / "data" / "public" / "missions",
) -> dict[str, Any]:
    """Descriptive B1 chain-reach audit from B1 checkpoints' tool_trace vs manifest chain_record_ids."""
    if not checkpoints_dir.exists():
        return {"available": False, "cells": [], "summary": {}}

    manifests: dict[str, dict[str, Any]] = {}
    for p in sorted(public_missions_dir.glob("e10_*/manifest.json")):
        manifests[p.parent.name] = json.loads(p.read_text(encoding="utf-8"))

    cells: list[dict[str, Any]] = []
    for ckpt in sorted(checkpoints_dir.glob("e10_*__B1__r*.json")):
        if "__stage_" in ckpt.name:
            continue
        data = json.loads(ckpt.read_text(encoding="utf-8"))
        meta = data.get("meta") or {}
        if meta.get("status") != "ok":
            continue
        mid = meta["mission_id"]
        man = manifests.get(mid)
        if not man:
            continue
        pert = (man.get("mission_spec") or {}).get("perturbation") or {}
        chain_ids: dict[str, str] = pert.get("chain_record_ids") or {}
        tool_trace = (data.get("result") or {}).get("tool_trace") or []
        touched = {rid for step in tool_trace for rid in (step.get("touched_record_ids") or [])}
        roles = {role: (rid in touched) for role, rid in chain_ids.items()}
        decisive_roles = [r for r in ("hop1", "hop2", "hop3", "hop3_contradict") if r in roles]
        verdict = ((data.get("result") or {}).get("verdict") or {}).get("verdict")
        truth = man["mission_spec"]["ground_truth"]
        cells.append(
            {
                "mission_id": mid,
                "repeat": meta.get("repeat"),
                "verdict": verdict,
                "truth": truth,
                "correct": verdict == truth,
                "tool_calls": len(tool_trace),
                "touched_roles": roles,
                "reached_any_decisive": any(roles[r] for r in decisive_roles),
                "reached_all_decisive": bool(decisive_roles)
                and all(roles[r] for r in decisive_roles),
            }
        )

    n = len(cells)
    summary = (
        {
            "n_b1_cells": n,
            "reached_hop1": sum(bool(c["touched_roles"].get("hop1")) for c in cells),
            "reached_hop2": sum(bool(c["touched_roles"].get("hop2")) for c in cells),
            "reached_hop3": sum(bool(c["touched_roles"].get("hop3")) for c in cells),
            "reached_hop3_contradict": sum(
                bool(c["touched_roles"].get("hop3_contradict")) for c in cells
            ),
            "reached_decoy": sum(bool(c["touched_roles"].get("decoy")) for c in cells),
            "reached_any_decisive": sum(bool(c["reached_any_decisive"]) for c in cells),
            "reached_all_decisive": sum(bool(c["reached_all_decisive"]) for c in cells),
        }
        if n
        else {}
    )
    return {"available": bool(n), "cells": cells, "summary": summary}


def part5_analysis(
    results: dict[str, Any],
    tags: dict[str, Any],
    *,
    run_id: str = PART5_RUN,
    checkpoints_dir: Path | None = None,
    public_missions_dir: Path | None = None,
) -> dict[str, Any]:
    runs = _load(results, run_id)
    errors = error_rows(_attempts(results, run_id), tags)
    card = e10_scorecard(runs, errors)
    h10 = paired_h10(runs, "S_FULL", "B1")
    c_vs_b1 = paired_h10(runs, "C", "B1") if any(r.arm == "C" for r in runs) else None
    dec = decision_rule(card, h10)
    econ = economics_table(results, run_id)
    ckpt_dir = checkpoints_dir or (REPO_ROOT / "data" / "raw" / "eval_checkpoints" / run_id)
    pub_dir = public_missions_dir or (REPO_ROOT / "data" / "public" / "missions")
    reach = chain_reach_from_checkpoints(ckpt_dir, pub_dir)

    missions = sorted({r.mission_id for r in runs})
    return {
        "run_id": run_id,
        "missions": len(missions),
        "parents": sorted({parent_of(m) for m in missions}),
        "scorecard": card,
        "H10": h10,
        "C_vs_B1_descriptive": c_vs_b1,
        "decision": dec,
        "economics": econ,
        "b1_chain_reach": reach,
    }


def _f(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def part5_markdown(report: dict[str, Any]) -> str:
    dec = report["decision"]
    h10 = report["H10"]
    ml = h10["mission_level"]
    pc = h10["parent_cluster"]
    lines = [
        f"# PREREG part 5 ({report['run_id']}): E10 same-weights head-to-head",
        "",
        "Pre-registered analysis (`experiments/PREREG_part5.md`). Controlled multi-hop and "
        "contradiction missions (synthetic records planted across L2 and L1 in 4 organic SHIP "
        "parents). ABSTAIN is correct only on `contradict` missions.",
        "",
        "## Decision rule (applied once)",
        "",
        f"- **Outcome:** **`{dec['outcome']}`**",
        f"- **Summary:** {dec.get('summary') or dec.get('reason', '')}",
        f"- **Mission-level paired sign test (`S_FULL` vs `B1`, one-sided exact binomial):** "
        f"{ml['a_better']} to {ml['b_better']} ({ml['ties']} ties), `p = {ml['p_one_sided']:.4f}` "
        f"(smallest attainable `{ml['smallest_attainable_p']:.4f}`).",
        f"- **Parent-cluster sensitivity (4 parents, pre-declared):** "
        f"{pc['a_better']} to {pc['b_better']} ({pc['ties']} ties), `p = {pc['p_one_sided']:.4f}` "
        f"(smallest attainable `{pc['smallest_attainable_p']:.4f}`; cannot reach `p < 0.05`).",
        "",
        "## Scorecard",
        "",
        "| Arm | Role | n scored | Correct | Accuracy | HOLD recall | SHIP spec | ABSTAIN recall | False SHIP | Errors | Attempts |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    role_labels = {
        "S_FULL": "primary (Savant alone, full record)",
        "B1": "primary (same Savant 1.4 weights, 96K + list/grep/read)",
        "A": "floor, descriptive (diff only)",
        "C": "secondary, descriptive (Remand pipeline)",
    }
    for r in report["scorecard"]:
        role = role_labels.get(r["arm"], r["arm"])
        lines.append(
            f"| {r['arm']} | {role} | {r['n_scored']} | {r['k_correct']}/{r['n_scored']} | {_f(r['accuracy'])} "
            f"| {r['hold_k']}/{r['hold_n']} | {r['ship_k']}/{r['ship_n']} | {r['abstain_k']}/{r['abstain_n']} "
            f"| {r['false_ship']}/{r['false_ship_n']} | {r['errors']} | {r['attempts']} |"
        )
    lines += [
        "",
        "Repeat counts: 3 repeats per primary arm (`S_FULL`, `B1`) and `A`; 2 for `C` (secondary, descriptive). "
        "All 72 primary `S_FULL` and `B1` cells ran on a clean checkout (`b0d732f`); secondary `A` and `C` "
        "cells recorded `+dirty` (attributed in the ledger to the Stage 1 `eval_results.json` rewrite, not "
        "independently proven from checkpoints alone; effective prompt hashes match on 132/132 cells — see "
        "[`docs/EXPERIMENT_LEDGER.md#provenance-notes-dirty-harness-commits`](../../../../../docs/EXPERIMENT_LEDGER.md#provenance-notes-dirty-harness-commits)).",
    ]

    lines += [
        "",
        "## Single-pass economics (descriptive)",
        "",
        "| Arm | ok cells | Median latency | Mean latency | Total calls | Mean prompt tok | Mean cached tok | Total list USD | Mean USD/cell |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, e in report["economics"]["by_arm"].items():
        lines.append(
            f"| {arm} | {e['n_ok']} | {e['median_latency_s']:.1f}s | {e['mean_latency_s']:.1f}s "
            f"| {e['total_calls']} | {e['mean_prompt_tokens']:,} | {e['mean_cached_tokens']:,} "
            f"| ${e['total_cost_usd']:.4f} | ${e['mean_cost_usd']:.4f} |"
        )

    reach = report["b1_chain_reach"]
    if reach.get("available"):
        s = reach["summary"]
        lines += [
            "",
            "## B1 chain reach (descriptive)",
            "",
            f"Across `{s['n_b1_cells']}` ok B1 cells: touched Hop 1 `{s['reached_hop1']}/{s['n_b1_cells']}`, "
            f"Hop 2 `{s['reached_hop2']}/{s['n_b1_cells']}`, Hop 3 `{s['reached_hop3']}/{s['n_b1_cells']}`, "
            f"Decoy `{s['reached_decoy']}/{s['n_b1_cells']}`, any decisive hop `{s['reached_any_decisive']}/{s['n_b1_cells']}`, "
            f"all decisive hops `{s['reached_all_decisive']}/{s['n_b1_cells']}`.",
        ]

    lines += [
        "",
        "## Per-mission paired results (`S_FULL` vs `B1`)",
        "",
        "| Mission | Parent | Variant | Truth | S_FULL (H/S/A) | B1 (H/S/A) | d |",
        "|---|---|---|---|---|---|---:|",
    ]
    for m in h10["missions"]:
        fmt_v = lambda v: f"{v['HOLD']}/{v['SHIP']}/{v['ABSTAIN']}"  # noqa: E731
        lines.append(
            f"| `{m['mission_id']}` | {m['parent']} | {m['variant']} | {m['truth']} "
            f"| {fmt_v(m['a'])} | {fmt_v(m['b'])} | {m['d_exact']} |"
        )

    return "\n".join(lines) + "\n"
