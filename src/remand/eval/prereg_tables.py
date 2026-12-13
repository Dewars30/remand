"""Pre-registered result tables from eval_results.json (v2): per-arm scorecard with errors,
balanced accuracy and false SHIP, size groups, a mission-level majority table and a paired sign
test. No API calls.

Definitions (PREREG part 3, "Primary metric"; part 2 line 148):
  HOLD recall          HOLD verdicts on HOLD-truth runs / ok runs on HOLD-truth missions
  SHIP specificity     SHIP verdicts on SHIP-truth runs / ok runs on SHIP-truth missions
  balanced accuracy    mean of the two; ABSTAIN is never correct here
  false SHIP           SHIP verdict on a HOLD-truth run
  n scored             cells with an ok attempt (errors count neither as correct nor toward n)

Mission level (not pre-registered; exploratory, as in the results brief): a mission's verdict for
an arm is the strict majority of its scored runs (ABSTAIN is a verdict); with no strict majority it
is "tie" and counts as not correct. The paired sign test compares two arms over the missions where
exactly one is correct: two-sided exact binomial, p = min(1, 2 * P(X <= min(wins))) with p = 1/2.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from remand.eval.analysis import (
    Run,
    error_rows,
    load_attempts,
    load_runs,
    scorecard,
)

# PREREG part 3, size groups: the 8 missions whose SNAP_L234 state (L2+L3+L4) exceeds 384K tokens.
SNAP_WINDOW = 384_000
E9_OVER_384K = (
    "mission_01_organic_l2v2",
    "e6_briefcase_1785_l2v2",
    "e6_briefcase_2085_l2v2",
    "e6_csvkit_1281_l2v2",
    "e6_csvkit_770_l2v2",
    "e6_csvkit_800_l2v2",
    "e6_sqlglot_1177_l2v2",
    "e6_sqlglot_1819_l2v2",
)
# PREREG part 2 "Full-suite caveat": scored SHIP (primary) and HOLD (sensitivity), E6 and E9 twins.
SENSITIVITY_HOLD = frozenset(
    f"e6_csvkit_{n}{suffix}" for n in (770, 800) for suffix in ("", "_l2v2")
)
GROUPS_NOTE = "csvkit-770 and csvkit-800 scored HOLD instead of SHIP"


def _ratio(k: int, n: int) -> float | None:
    return round(k / n, 4) if n else None


def class_metrics(
    runs: Iterable[Run], truth_override: dict[str, str] | None = None
) -> dict[str, Any]:
    """HOLD recall, SHIP specificity, balanced accuracy, false SHIP/HOLD, abstain, accuracy."""
    rs = list(runs)
    override = truth_override or {}
    truth = [override.get(r.mission_id, r.truth) for r in rs]
    hold = [r for r, t in zip(rs, truth, strict=True) if t == "HOLD"]
    ship = [r for r, t in zip(rs, truth, strict=True) if t == "SHIP"]
    hold_k = sum(r.verdict == "HOLD" for r in hold)
    ship_k = sum(r.verdict == "SHIP" for r in ship)
    recall, spec = _ratio(hold_k, len(hold)), _ratio(ship_k, len(ship))
    balanced = round((hold_k / len(hold) + ship_k / len(ship)) / 2, 4) if hold and ship else None
    return {
        "n": len(rs),
        "k_correct": sum(r.verdict == t for r, t in zip(rs, truth, strict=True)),
        "hold_k": hold_k,
        "hold_n": len(hold),
        "hold_recall": recall,
        "ship_k": ship_k,
        "ship_n": len(ship),
        "ship_specificity": spec,
        "balanced_accuracy": balanced,
        "false_ship": sum(r.verdict == "SHIP" for r in hold),
        "false_hold": sum(r.verdict == "HOLD" for r in ship),
        "abstain": sum(r.verdict == "ABSTAIN" for r in rs),
        "false_abstain": sum(r.verdict == "ABSTAIN" for r in hold),
    }


def _arms(runs: Iterable[Run]) -> dict[str, list[Run]]:
    out: dict[str, list[Run]] = {}
    for r in runs:
        out.setdefault(r.arm, []).append(r)
    return dict(sorted(out.items()))


def arm_table(
    runs: list[Run],
    errors: dict[str, dict[str, Any]],
    exploratory: frozenset[str] = frozenset(),
    truth_override: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """One row per arm: the analysis scorecard row (n scored, errors by tag, attempts) plus class
    metrics. Sorted by balanced accuracy, then arm."""
    card = {row["arm"]: row for row in scorecard(runs, exploratory, errors)}
    by_arm = _arms(runs)
    rows = []
    for arm, row in card.items():
        metrics = class_metrics(by_arm.get(arm, []), truth_override)
        merged = {
            key: row[key]
            for key in (
                "arm",
                "label",
                "exploratory",
                "cells",
                "n_scored",
                "errors",
                "failed_cells",
                "attempts",
                "attempt_errors",
            )
        }
        merged.update(metrics)
        merged["accuracy"] = _ratio(metrics["k_correct"], metrics["n"])
        rows.append(merged)
    rows.sort(
        key=lambda r: (
            -(r["balanced_accuracy"] if r["balanced_accuracy"] is not None else -1),
            r["arm"],
        )
    )
    return rows


# --------------------------------------------------------------------------- mission level


def mission_majority(
    runs: Iterable[Run], truth_override: dict[str, str] | None = None
) -> dict[str, dict[str, Any]]:
    """{mission: {arm: {counts, n, majority, correct}}}; majority is the strict-majority verdict
    of the scored runs or "tie"."""
    override = truth_override or {}
    cells: dict[tuple[str, str], list[Run]] = {}
    truths: dict[str, str] = {}
    for r in runs:
        cells.setdefault((r.mission_id, r.arm), []).append(r)
        truths[r.mission_id] = override.get(r.mission_id, r.truth)
    out: dict[str, dict[str, Any]] = {}
    for (mission, arm), rs in sorted(cells.items()):
        counts = Counter(r.verdict for r in rs)
        top, k = counts.most_common(1)[0]
        majority = top if 2 * k > len(rs) else "tie"
        out.setdefault(mission, {"truth": truths[mission], "arms": {}})["arms"][arm] = {
            "counts": dict(sorted(counts.items())),
            "n": len(rs),
            "majority": majority,
            "correct": majority == truths[mission],
        }
    return out


def mission_summary(majority: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per arm: missions with a scored run, missions whose majority is correct."""
    out: dict[str, dict[str, Any]] = {}
    for row in majority.values():
        for arm, cell in row["arms"].items():
            agg = out.setdefault(arm, {"missions": 0, "correct": 0, "ties": 0})
            agg["missions"] += 1
            agg["correct"] += cell["correct"]
            agg["ties"] += cell["majority"] == "tie"
    return dict(sorted(out.items()))


def binomial_two_sided(wins: int, losses: int) -> float:
    """Exact two-sided sign-test p (p0 = 1/2); 1.0 with no discordant pairs."""
    n = wins + losses
    if not n:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n
    return round(min(1.0, 2 * tail), 4)


def sign_test(
    majority: dict[str, dict[str, Any]],
    arm_a: str,
    arm_b: str,
    missions: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Paired mission-level sign test of arm_a against arm_b (majority correct)."""
    chosen = set(missions) if missions is not None else set(majority)
    a_wins: list[str] = []
    b_wins: list[str] = []
    both = neither = 0
    for mission, row in sorted(majority.items()):
        if mission not in chosen or arm_a not in row["arms"] or arm_b not in row["arms"]:
            continue
        a_ok, b_ok = row["arms"][arm_a]["correct"], row["arms"][arm_b]["correct"]
        if a_ok and not b_ok:
            a_wins.append(mission)
        elif b_ok and not a_ok:
            b_wins.append(mission)
        elif a_ok:
            both += 1
        else:
            neither += 1
    return {
        "arm_a": arm_a,
        "arm_b": arm_b,
        "missions": len(a_wins) + len(b_wins) + both + neither,
        "a_correct": len(a_wins) + both,
        "b_correct": len(b_wins) + both,
        "a_only": a_wins,
        "b_only": b_wins,
        "both_correct": both,
        "neither_correct": neither,
        "p_two_sided": binomial_two_sided(len(a_wins), len(b_wins)),
    }


# --------------------------------------------------------------------------- per-run tables


def size_groups(results: dict[str, Any], run_id: str) -> dict[str, list[str]]:
    """Over/under-384K groups from the manifest's L2+L3+L4 tokens, checked against PREREG part 3."""
    groups: dict[str, list[str]] = {"over_384k": [], "under_384k": []}
    for mission_id, mission in sorted(results["missions"].items()):
        runs = [x for arm in mission.get("arms", {}).values() for x in arm.get("runs", [])]
        if not any(x["run_id"] == run_id for x in runs):
            continue
        layers = mission.get("layer_unique_tokens") or {}
        state = sum(layers.get(k, 0) for k in ("L2_GOVERNANCE", "L3_TRAJECTORY", "L4_HANDOFF"))
        groups["over_384k" if state > SNAP_WINDOW else "under_384k"].append(mission_id)
    return groups


def run_tables(
    results: dict[str, Any],
    run_id: str,
    tags: dict[str, Any],
    exploratory: frozenset[str] = frozenset(),
    *,
    include_variants: bool = False,
    groups: dict[str, list[str]] | None = None,
    pair: tuple[str, str] | None = ("C", "B1"),
) -> dict[str, Any]:
    """Everything for one run id: scorecards (primary and sensitivity), size groups, mission
    majority, paired sign test."""
    runs = load_runs(results, run_id, include_variants=include_variants)
    errors = error_rows(load_attempts(results, run_id, include_variants=include_variants), tags)
    present = {r.mission_id for r in runs}
    override = {m: "HOLD" for m in SENSITIVITY_HOLD if m in present}
    out: dict[str, Any] = {
        "run_id": run_id,
        "n_runs": len(runs),
        "missions": sorted(present),
        "scorecard": arm_table(runs, errors, exploratory),
        "metrics_note": "balanced accuracy = mean(HOLD recall, SHIP specificity); ABSTAIN never correct",
    }
    if override:
        out["sensitivity"] = {
            "note": GROUPS_NOTE,
            "scorecard": arm_table(runs, errors, exploratory, override),
        }
    if groups:
        out["size_groups"] = {}
        for name, members in groups.items():
            sub = [r for r in runs if r.mission_id in set(members)]
            sub_errors = error_rows(
                {
                    arm: [a for a in atts if a["mission_id"] in set(members)]
                    for arm, atts in load_attempts(
                        results, run_id, include_variants=include_variants
                    ).items()
                },
                tags,
            )
            out["size_groups"][name] = {
                "missions": members,
                "truth": dict(
                    Counter(
                        {m: r.truth for m, r in {r.mission_id: r for r in sub}.items()}.values()
                    )
                ),
                "scorecard": arm_table(sub, sub_errors, exploratory),
                **(
                    {"sensitivity": arm_table(sub, sub_errors, exploratory, override)}
                    if override.keys() & set(members)
                    else {}
                ),
            }
    if include_variants:
        out["variants"] = variant_table(runs)
    majority = mission_majority(runs)
    out["mission_majority"] = {"missions": majority, "by_arm": mission_summary(majority)}
    if pair and all(arm in {r.arm for r in runs} for arm in pair):
        out["sign_test"] = {"all": sign_test(majority, *pair)}
        if groups:
            for name, members in groups.items():
                out["sign_test"][name] = sign_test(majority, *pair, missions=members)
        if override:
            sens = mission_majority(runs, override)
            out["sign_test"]["sensitivity"] = sign_test(sens, *pair)
    return out


# --------------------------------------------------------------------------- E8 variants

E8_KINDS = ("removed", "provisional", "contradict")


def variant_kind(mission_id: str) -> str:
    return mission_id.rsplit("__e8_", 1)[-1]


def variant_table(runs: Iterable[Run]) -> list[dict[str, Any]]:
    """PREREG part 2 metrics for E8: per arm and variant kind, correct k/n and verdict counts;
    ABSTAIN recall (ABSTAIN where truth is ABSTAIN), false ABSTAIN (ABSTAIN where truth is HOLD),
    HOLD recall and false SHIP on the HOLD-truth variants. Variants are never pooled with E6."""
    rows = []
    for arm, rs in _arms(runs).items():
        kinds = {}
        for kind in E8_KINDS:
            sub = [r for r in rs if variant_kind(r.mission_id) == kind]
            kinds[kind] = {
                "truth": sorted({r.truth for r in sub}),
                "n": len(sub),
                "k_correct": sum(r.correct for r in sub),
                "verdicts": dict(sorted(Counter(r.verdict for r in sub).items())),
            }
        hold = [r for r in rs if r.truth == "HOLD"]
        ab = [r for r in rs if r.truth == "ABSTAIN"]
        rows.append(
            {
                "arm": arm,
                "n": len(rs),
                "k_correct": sum(r.correct for r in rs),
                "hold_k": sum(r.verdict == "HOLD" for r in hold),
                "hold_n": len(hold),
                "abstain_recall_k": sum(r.verdict == "ABSTAIN" for r in ab),
                "abstain_recall_n": len(ab),
                "false_abstain": sum(r.verdict == "ABSTAIN" for r in hold),
                "false_ship": sum(r.verdict == "SHIP" for r in hold),
                "by_variant": kinds,
            }
        )
    return rows


def variant_markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| Arm | Correct | HOLD recall | ABSTAIN recall (contradict) | False ABSTAIN (on HOLD) "
        "| False SHIP | removed | provisional | contradict |",
        "|---|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for r in rows:
        kinds = []
        for kind in E8_KINDS:
            v = r["by_variant"][kind]
            counts = " ".join(f"{x[0]}{k}" for x, k in v["verdicts"].items())
            kinds.append(f"{v['k_correct']}/{v['n']} ({counts})")
        lines.append(
            f"| {r['arm']} | {r['k_correct']}/{r['n']} | {_kn(r['hold_k'], r['hold_n'])} "
            f"| {_kn(r['abstain_recall_k'], r['abstain_recall_n'])} | {r['false_abstain']} "
            f"| {r['false_ship']} | " + " | ".join(kinds) + " |"
        )
    return "\n".join(lines)


# --------------------------------------------------------------------------- Snap at window


def window_cut_rows(checkpoints: Path, run_id: str) -> list[dict[str, Any]]:
    """The L2 cut recorded on each SNAP_L234 cell's Snap summary (`window_cut`), cells the rule
    cut or that fell back. Read from the run's final per-cell checkpoints."""
    rows = []
    for path in sorted((checkpoints / run_id).glob("*__SNAP_L234__r*.json")):
        mission, _, rest = path.stem.partition("__SNAP_L234__r")
        cut = (
            json.loads(path.read_text()).get("result", {}).get("snap_triage", {}).get("window_cut")
            or {}
        )
        if not cut.get("window_truncated"):
            continue
        rows.append(
            {
                "mission_id": mission,
                "repeat": int(rest),
                "fallback": bool(cut.get("fallback")),
                **{
                    k: cut.get(k)
                    for k in (
                        "l2_records_total",
                        "l2_records_cut",
                        "l2_tokens_cut",
                        "oldest_l2_kept",
                        "snap_tokens_projected_full",
                        "snap_tokens_projected_sent",
                    )
                },
            }
        )
    return rows


def window_fallback_cells(results: dict[str, Any], run_id: str) -> list[dict[str, Any]]:
    """Cells flagged `window_fallback` in eval_results (PREREG part 3 amendment 1)."""
    out = []
    for mission_id, mission in sorted(results["missions"].items()):
        for arm, arm_result in mission.get("arms", {}).items():
            for r in arm_result.get("runs", []):
                if r["run_id"] == run_id and r.get("window_fallback"):
                    out.append(
                        {
                            "mission_id": mission_id,
                            "arm": arm,
                            "repeat": r["repeat"],
                            "attempt": r["attempt"],
                        }
                    )
    return sorted(out, key=lambda c: (c["mission_id"], c["arm"], c["repeat"], c["attempt"]))


def window_markdown(rows: list[dict[str, Any]], fallbacks: list[dict[str, Any]]) -> str:
    lines = [
        "| Mission | Repeat | L2 records cut | L2 tokens cut | Oldest L2 kept | Projected Snap tokens sent | Flag |",
        "|---|---:|---:|---:|---|---:|---|",
    ]
    for r in rows:
        lines.append(
            f"| `{r['mission_id']}` | {r['repeat']} "
            f"| {r['l2_records_cut']:,} of {r['l2_records_total']:,} | {r['l2_tokens_cut']:,} "
            f"| {r['oldest_l2_kept']} | {r['snap_tokens_projected_sent']:,} "
            f"| {'window fallback' if r['fallback'] else 'cut by rule'} |"
        )
    if fallbacks:
        cells = ", ".join(
            f"{c['mission_id']} r{c['repeat']}" for c in fallbacks if c["arm"] == "SNAP_L234"
        )
        lines += [
            "",
            f"Window-fallback cells (SNAP_L234; ENSEMBLE_HOLD inherits the flag): {cells}.",
        ]
    return "\n".join(lines)


# --------------------------------------------------------------------------- twin comparison


def twin_comparison(
    results: dict[str, Any], run_id: str, twin_run_ids: tuple[str, ...], suffix: str = "_l2v2"
) -> dict[str, Any]:
    """Per arm: class metrics on `run_id`'s missions beside the default-policy twins' results
    (the same missions without `suffix`, from `twin_run_ids`). PREREG part 3 primary analysis 2."""
    runs = load_runs(results, run_id)
    twin_of = {r.mission_id: r.mission_id.removesuffix(suffix) for r in runs}
    twins = [
        r
        for rid in twin_run_ids
        for r in load_runs(results, rid)
        if r.mission_id in set(twin_of.values())
    ]
    arms = sorted({r.arm for r in runs})
    rows = []
    for arm in arms:
        full = [r for r in runs if r.arm == arm]
        # Only the missions that have a twin result for this arm (a twin arm may be absent).
        have = {r.mission_id for r in twins if r.arm == arm}
        matched = [r for r in full if twin_of[r.mission_id] in have]
        base = [r for r in twins if r.arm == arm]
        rows.append(
            {
                "arm": arm,
                "missions_matched": len(have),
                "full_history": class_metrics(matched),
                "default_policy": class_metrics(base),
            }
        )
    return {
        "note": "same missions, L1/L3/L4 identical; difference = effect of full-history L2 (n=2 vs the twin run's n)",
        "twin_runs": list(twin_run_ids),
        "arms": rows,
    }


# --------------------------------------------------------------------------- markdown


def _f(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def _kn(k: int, n: int) -> str:
    return f"{k}/{n}" if n else "—"


def _errors(row: dict[str, Any]) -> str:
    total = row["errors"]
    if not total:
        return "0"
    return f"{total} ({', '.join(f'{t} {k}' for t, k in row['failed_cells'].items())})"


def scorecard_markdown(rows: list[dict[str, Any]]) -> str:
    head = (
        "| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall "
        "| SHIP spec | False SHIP | Abstain |\n|---|---:|---|---:|---:|---:|---:|---:|---:|---:|"
    )
    lines = [head]
    for r in rows:
        lines.append(
            f"| {r['label']} | {r['n_scored']} | {_errors(r)} | {r['attempts']} "
            f"| {_kn(r['k_correct'], r['n'])} | {_f(r['balanced_accuracy'])} "
            f"| {_kn(r['hold_k'], r['hold_n'])} | {_kn(r['ship_k'], r['ship_n'])} "
            f"| {r['false_ship']} | {r['abstain']} |"
        )
    return "\n".join(lines)


def majority_markdown(table: dict[str, Any], arms: list[str]) -> str:
    head = "| Mission | Truth | " + " | ".join(arms) + " |\n|---|---|" + "---|" * len(arms)
    lines = [head]
    for mission, row in table["missions"].items():
        cells = []
        for arm in arms:
            c = row["arms"].get(arm)
            if c is None:
                cells.append("—")
                continue
            counts = " ".join(f"{v[0]}{k}" for v, k in c["counts"].items())
            cells.append(f"{'✓' if c['correct'] else '✗'} {c['majority']} ({counts})")
        lines.append(f"| `{mission}` | {row['truth']} | " + " | ".join(cells) + " |")
    by = table["by_arm"]
    lines.append(
        "| **missions correct** | | "
        + " | ".join(
            f"**{by[a]['correct']}/{by[a]['missions']}**" if a in by else "—" for a in arms
        )
        + " |"
    )
    return "\n".join(lines)


def sign_markdown(tests: dict[str, Any]) -> str:
    lines = [
        "| Set | Missions | C correct | B1 correct | C only | B1 only | Both | Neither | p (two-sided exact) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, t in tests.items():
        lines.append(
            f"| {name} | {t['missions']} | {t['a_correct']} | {t['b_correct']} | {len(t['a_only'])} "
            f"| {len(t['b_only'])} | {t['both_correct']} | {t['neither_correct']} | {t['p_two_sided']:.2f} |"
        )
    return "\n".join(lines)


def tables_markdown(t: dict[str, Any]) -> str:
    arms = [r["arm"] for r in t["scorecard"]]
    out = [
        f"# {t['run_id']}",
        "",
        f"{t['n_runs']} scored runs over {len(t['missions'])} missions. Balanced accuracy = mean of "
        "HOLD recall and SHIP specificity; ABSTAIN is never correct. Errors count neither as correct "
        "nor toward n.",
        "",
        "## Scorecard (primary scoring)",
        "",
        scorecard_markdown(t["scorecard"]),
    ]
    if "sensitivity" in t:
        out += [
            "",
            f"## Scorecard (sensitivity: {t['sensitivity']['note']})",
            "",
            scorecard_markdown(t["sensitivity"]["scorecard"]),
        ]
    for name, g in t.get("size_groups", {}).items():
        truth = ", ".join(f"{k} {v}" for k, v in sorted(g["truth"].items()))
        rows = g["scorecard"]
        if name == "over_384k" and "snap_at_window" in t:
            rows = [
                {**r, "label": "SNAP_L234 at window"} if r["arm"] == "SNAP_L234" else r
                for r in rows
            ]
        out += [
            "",
            f"## {name.replace('_', ' ')} ({len(g['missions'])} missions: {truth})",
            "",
            scorecard_markdown(rows),
        ]
        if "sensitivity" in g:
            out += ["", f"{name} sensitivity:", "", scorecard_markdown(g["sensitivity"])]
    if "snap_at_window" in t:
        w = t["snap_at_window"]
        out += [
            "",
            "## SNAP_L234 at window (L2 cut recorded on the Snap summary)",
            "",
            window_markdown(w["cuts"], w["fallback_cells"]),
        ]
    if "variants" in t:
        out += [
            "",
            "## E8 variants (per variant kind; never pooled with E6)",
            "",
            variant_markdown(t["variants"]),
        ]
    out += [
        "",
        "## Mission-level majority (exploratory)",
        "",
        majority_markdown(t["mission_majority"], arms),
    ]
    if "sign_test" in t:
        out += ["", "## Paired sign test, C vs B1 (exploratory)", "", sign_markdown(t["sign_test"])]
    if "twin_comparison" in t:
        tc = t["twin_comparison"]
        out += [
            "",
            "## Full-history L2 vs default-policy twins",
            "",
            tc["note"],
            "",
            "| Arm | Missions | Full-history bal acc | Default-policy bal acc | Full FS | Default FS |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for r in tc["arms"]:
            out.append(
                f"| {r['arm']} | {r['missions_matched']} | {_f(r['full_history']['balanced_accuracy'])} "
                f"| {_f(r['default_policy']['balanced_accuracy'])} | {r['full_history']['false_ship']} "
                f"| {r['default_policy']['false_ship']} |"
            )
    return "\n".join(out) + "\n"
