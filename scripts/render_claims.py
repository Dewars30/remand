"""Render every public number from committed data into marker blocks.

Sources: data/public/eval_results.json, data/public/missions/*/{manifest,handoff,snap,
replay_receipt,cross_exam}.json, and the official pre-registered analysis in
data/public/analysis/prereg/ (the harness worktree's tables.json per run, part4.json and the eval_results
snapshot they were computed from). Targets: README.md, docs/SUBMISSION.md,
docs/RESULTS_BY_CELL.md, docs/REMAND_WRIT.md and web/src/claims.generated.json.

A block is the text between `<!-- claims:NAME -->` and `<!-- /claims:NAME -->`. The script
rewrites only those spans, so prose around them stays hand-written while numbers stay generated.

Usage:
    uv run python scripts/render_claims.py          # rewrite targets in place
    uv run python scripts/render_claims.py --check  # exit 1 if any target would change
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data" / "public"
MISSIONS_DIR = PUBLIC / "missions"
EVAL_RESULTS = PUBLIC / "eval_results.json"
ERROR_TAGS = PUBLIC / "error_tags.json"
WEB_CLAIMS = ROOT / "web" / "src" / "claims.generated.json"
PREREG_ANALYSIS = PUBLIC / "analysis" / "prereg"
PREREG_SNAPSHOT = PREREG_ANALYSIS / "eval_results.snapshot.json"
PREREG1_RUN = "prereg1-E1-E5"
PREREG_TABLE_RUNS = ("prereg2-E6", "prereg2-E4b", "prereg2-E8", "prereg3-E9")
PART4_RUN = "prereg4-rep"
PART5_RUN = "prereg5-e10"
CHANCE = 0.5
NEAR_CHANCE_MAX = 0.6  # the headline's "near or below chance" must stay true of every part-4 arm
ENTRY_BLURB_MAX_CHARS = 500

SCORED_ARMS = ("A", "B0", "B1", "C")
ARM_ORDER = ("A", "B0", "B1", "C", "D")
ARM_NAMES = {
    "A": "A · Diff only (`L4`)",
    "B0": "B0 · Top-12 chunk RAG (BM25)",
    "B1": "B1 · 96K rolling + `rg` agent",
    "C": "C · Remand (Snap 1.3 + 4M Savant)",
    "D": "D · L2 ablation (`L2` withheld)",
}
ARM_SHORT = {
    "A": "Diff only",
    "B0": "BM25 RAG",
    "B1": "96K + rg",
    "C": "Remand",
    "D": "L2 ablation",
}
MISSION_TITLES = {
    "mission_01_organic": "Pillow #5564",
    "mission_02_flip": "Pillow #5564 + synthetic RFC (v1, retired)",
    "mission_02_flip_v2": "Pillow #5564 + synthetic RFC",
    "mission_03_multihop_flip_v2": "Pillow #5564 + synthetic 2-hop chain",
    "mission_04_sqlglot_organic": "sqlglot #1394",
    "mission_05_sqlglot_flip_v2": "sqlglot #1394 + synthetic issue, decoy and ADR",
}
SPECS_DIR = ROOT / "missions"
LABEL_ORGANIC = "Organic"
LABEL_SYNTHETIC = "Controlled counterfactual (synthetic records)"
PYTEST_SUMMARY = re.compile(r"\b(\d+ (?:passed|failed)(?:, \d+ (?:passed|failed))* in [0-9.]+s)\b")
BLOCK = re.compile(
    r"(<!-- claims:(?P<name>[a-z0-9_]+) -->)(?P<body>.*?)(<!-- /claims:(?P=name) -->)", re.S
)


# --------------------------------------------------------------------------- data loading


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_optional(path: Path) -> Any | None:
    return _load(path) if path.exists() else None


def exploratory_results(results: dict[str, Any]) -> dict[str, Any]:
    """The v1 scorecard: one run per cell, before pre-registration.

    In a v2 file it is kept verbatim under `retired` (excluded from v2 aggregates).
    """
    if not str(results.get("schema_version", "")).startswith("2."):
        return results.get("missions", {})
    for entry in results.get("retired", []):
        if entry["retired_id"].startswith("eval_results_v1"):
            return entry["payload"].get("missions", {})
    return {}


def mission_status(mid: str, manifest: dict[str, Any]) -> str:
    spec = _load_optional(SPECS_DIR / f"{mid}.json") or manifest.get("mission_spec") or {}
    return spec.get("status", "active")


def load_data() -> dict[str, Any]:
    results = _load(EVAL_RESULTS)
    snapshot = _load(PREREG_SNAPSHOT)
    # Pre-registered aggregates come from the analysis snapshot, which holds every pre-registered
    # run (eval_results.json rebuilt from the raw checkpoints, committed with the official tables).
    v2 = snapshot.get("missions", {})
    exploratory = exploratory_results(results)
    missions: dict[str, dict[str, Any]] = {}
    for mdir in sorted(p for p in MISSIONS_DIR.iterdir() if (p / "manifest.json").exists()):
        mid = mdir.name
        manifest = _load(mdir / "manifest.json")
        missions[mid] = {
            "manifest": manifest,
            "status": mission_status(mid, manifest),
            "handoff": _load_optional(mdir / "handoff.json"),
            "snap": _load_optional(mdir / "snap.json"),
            "receipt": _load_optional(mdir / "replay_receipt.json"),
            "cross_exam": _load_optional(mdir / "cross_exam.json"),
            "result": exploratory.get(mid),
            "prereg": v2.get(mid),
        }
    return {
        "results": results,
        "missions": missions,
        "error_tags": _load_optional(PREREG_ANALYSIS / "error_tags.json") or {},
        "snapshot": snapshot,
        "tables": {r: _load(PREREG_ANALYSIS / r / "tables.json") for r in PREREG_TABLE_RUNS},
        "part4": _load(PREREG_ANALYSIS / PART4_RUN / "part4.json"),
        "part5": _load_optional(PREREG_ANALYSIS / PART5_RUN / "part5.json"),
    }


def _error_table_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "error_table", ROOT / "scripts" / "error_table.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ERROR_TABLE = _error_table_module()


def arm_error_row(data: dict[str, Any], arm_result: dict[str, Any]) -> dict[str, Any]:
    """n scored, failed cells by tag and attempts for one mission x arm (PREREG part 2 line 148)."""
    tags = dict(data.get("error_tags", {}).get("attempts", {}))
    runs = arm_result.get("runs", [])
    for r in runs:  # a derived arm (ENSEMBLE_HOLD) fails only when an input has no ok attempt
        if r.get("derived_from") and r.get("status") != "ok":
            tags[r.get("checkpoint", "")] = {"tag": "missing_input"}
    return ERROR_TABLE.cell_table(runs, tags)


# --------------------------------------------------------------------------- formatting


def n(x: float | int) -> str:
    return f"{int(x):,}"


def pct(x: float, digits: int = 1) -> str:
    return f"{x * 100:.{digits}f}%"


def secs(ms: float) -> str:
    return f"{ms / 1000:.1f}s"


def usd(x: float | None) -> str:
    return "—" if x is None else f"${x:.3f}"


def mission_number(mid: str) -> str:
    """'mission_04_x' -> '04'; benchmark ids ('r4_python_firestore_16') -> the repo name."""
    parts = mid.split("_")
    if parts[0] == "mission":
        return parts[1]
    repo = []
    for part in parts[1:]:
        if part.isdigit():
            break
        repo.append(part)
    return "-".join(repo) or parts[1]


def mission_name(data: dict[str, Any], mid: str) -> str:
    """'Mission 01'; a retired mission says so ('Mission 02 v1 (retired)')."""
    if data["missions"][mid]["status"] == "retired":
        return f"Mission {mission_number(mid)} v1 (retired)"
    return f"Mission {mission_number(mid)}"


def plural(k: int, word: str) -> str:
    return f"{k} {word}" if k == 1 else f"{k} {word}s"


def mission_label(manifest: dict[str, Any]) -> str:
    return LABEL_SYNTHETIC if manifest.get("controlled_counterfactual") else LABEL_ORGANIC


def turn_ref(record_id: str) -> str:
    """Turns are 0-indexed; L3 record IDs are 1-indexed: turn 158 is L3-0159."""
    return f"turn {int(record_id.split('-')[1]) - 1} ({record_id})"


def pytest_summary(text: str) -> str | None:
    hits = PYTEST_SUMMARY.findall(text or "")
    return hits[-1] if hits else None


# --------------------------------------------------------------------------- derived facts


def expected_verdict(arm: str, truth: str) -> str:
    return "ABSTAIN" if arm == "D" else truth


def scored_missions(data: dict[str, Any]) -> list[str]:
    return [mid for mid, m in data["missions"].items() if m["result"]]


def pending_missions(data: dict[str, Any]) -> list[str]:
    """Active missions with no pre-registered result yet."""
    return [
        mid for mid, m in data["missions"].items() if m["status"] == "active" and not m["prereg"]
    ]


def prereg_missions(data: dict[str, Any]) -> list[str]:
    return [mid for mid, m in data["missions"].items() if m["prereg"]]


def retired_mission_ids(data: dict[str, Any]) -> list[str]:
    ids = {mid for mid, m in data["missions"].items() if m["status"] == "retired"}
    ids |= {
        r["retired_id"]
        for r in data["results"].get("retired", [])
        if not r["retired_id"].startswith("eval_results_v")
    }
    return sorted(ids)


def arm_scores(data: dict[str, Any]) -> dict[str, dict[str, int]]:
    scores: dict[str, dict[str, int]] = {}
    for arm in ARM_ORDER:
        right = total = 0
        for mid in scored_missions(data):
            res = data["missions"][mid]["result"]
            cond = res["conditions"].get(arm)
            if cond is None:
                continue
            total += 1
            right += cond["verdict"]["verdict"] == expected_verdict(arm, res["ground_truth"])
        scores[arm] = {"right": right, "total": total}
    return scores


def score_text(s: dict[str, int]) -> str:
    return f"{s['right']}/{s['total']}"


def m01(data: dict[str, Any]) -> dict[str, Any]:
    return data["missions"]["mission_01_organic"]


def agent_pytest(data: dict[str, Any]) -> dict[str, str]:
    m = m01(data)
    step1 = m["receipt"]["steps"][0]
    return {
        "agent_log": pytest_summary(m["handoff"]["local_test_output"]) or "",
        "replay": pytest_summary("\n".join(step1["output_lines"])) or "",
        "replay_command": step1["command"],
    }


def snap_turns(data: dict[str, Any]) -> dict[str, Any]:
    snap = m01(data)["snap"]
    top = snap["turn_localization_top_k"]
    return {
        "top1": {"ref": turn_ref(top[0]["record_id"]), "p": top[0]["probability"]},
        "top2": {"ref": turn_ref(top[1]["record_id"]), "p": top[1]["probability"]},
        "top2_mass": top[0]["probability"] + top[1]["probability"],
        "latency_ms": snap["latency_ms"],
        "input_tokens": snap["input_tokens"],
    }


def arm_c_breakdown(data: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for mid in scored_missions(data):
        res = data["missions"][mid]["result"]
        c = res["conditions"].get("C")
        if c is None:
            continue
        bundle = res["unique_tokens_total"]
        rows.append(
            {
                "mission_id": mid,
                "prompt_tokens": c["prompt_tokens"],
                "bundle_tokens": bundle,
                "other_tokens": c["prompt_tokens"] - bundle,
            }
        )
    return rows


def cache_facts(data: dict[str, Any]) -> dict[str, Any]:
    probe = m01(data)["result"]["conditions"]["C"]["prefix_cache_followup_probe"]
    probes = m01(data)["cross_exam"]["probes"]
    warm = [p for p in probes if p["cached_tokens"] > 0]
    cold = [p for p in probes if p["cached_tokens"] == 0]
    ratios = [p["cached_tokens"] / p["prompt_tokens"] for p in warm]
    return {
        "followup": {
            "cached": probe["cached_tokens"],
            "prompt": probe["prompt_tokens"],
            "ratio": probe["cached_tokens"] / probe["prompt_tokens"],
            "latency_ms": probe["latency_ms"],
            "cost": probe["estimated_cost_usd"],
        },
        "cross_exam_min": min(ratios),
        "cross_exam_max": max(ratios),
        "cross_exam_warm": warm[0],
        "cross_exam_cold": cold[0] if cold else None,
    }


# --------------------------------------------------------------------------- pre-registered facts
#
# Every number in the headline, the regime map and the "What we tested" block comes from the
# official analysis in data/public/analysis/prereg/ (computed by the harness worktree's analysis code from the
# committed eval_results snapshot). Prereg1 has no tables.json there, so its tally is computed
# from that same snapshot, over ok runs only (errors are out of n, PREREG part 2 line 148).

PREREG_DOCS = {
    PREREG1_RUN: "experiments/PREREG.md",
    "prereg2-E6": "experiments/PREREG_part2.md",
    "prereg2-E4b": "experiments/PREREG_part2.md",
    "prereg2-E8": "experiments/PREREG_part2.md",
    "prereg3-E9": "experiments/PREREG_part3.md",
    PART4_RUN: "experiments/PREREG_part4.md",
    PART5_RUN: "experiments/PREREG_part5.md",
}


def frac(k: int, n_: int) -> str:
    return f"{k}/{n_}"


def ratio(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def table_row(table: dict[str, Any], arm: str) -> dict[str, Any]:
    return next(r for r in table["scorecard"] if r["arm"] == arm)


def run_cells(data: dict[str, Any], run_id: str) -> list[tuple[str, str, dict[str, Any]]]:
    """(mission, arm, run) for every attempt of run_id in the snapshot, derived arms excluded."""
    out = []
    for mid, m in data["snapshot"]["missions"].items():
        for arm, a in m["arms"].items():
            for r in a["runs"]:
                if r["run_id"] == run_id and not r.get("derived_from"):
                    out.append((mid, arm, r))
    return out


def prereg1_tally(data: dict[str, Any]) -> dict[str, Any]:
    """Prereg1 (E1-E5) correct / n scored per arm and per mission, from the snapshot's ok runs."""
    arms: dict[str, dict[str, int]] = {}
    per_mission: dict[str, dict[str, dict[str, int]]] = {}
    for mid, arm, r in run_cells(data, PREREG1_RUN):
        if r["status"] != "ok":
            continue
        for bucket in (
            arms.setdefault(arm, {"k": 0, "n": 0}),
            per_mission.setdefault(mid, {}).setdefault(arm, {"k": 0, "n": 0}),
        ):
            bucket["k"] += bool(r["correct"])
            bucket["n"] += 1
    mids = sorted(per_mission)
    controlled = [
        m for m in mids if data["missions"][m]["manifest"].get("controlled_counterfactual")
    ]
    return {
        "run_id": PREREG1_RUN,
        "missions": mids,
        "controlled": len(controlled),
        "organic": len(mids) - len(controlled),
        "repeats": max(per_mission[mids[0]]["C"]["n"], 1),
        "arms": arms,
        "per_mission": per_mission,
    }


def run_size(data: dict[str, Any], run_id: str) -> dict[str, Any]:
    cells = run_cells(data, run_id)
    ledger = data["snapshot"]["ledger"].get(run_id, {})
    return {
        "missions": len({m for m, _, _ in cells}),
        "arms": sorted({a for _, a, _ in cells}),
        "cells": len({(m, a, r["repeat"]) for m, a, r in cells}),
        "attempts": len(cells),
        "calls": ledger.get("calls", 0),
        "usd": ledger.get("usd", 0.0),
    }


def h8_twins(e8: dict[str, Any]) -> dict[str, Any]:
    """H8a/H8b: C's verdict counts per twin (at least 2 of 3 per twin to pass)."""
    out: dict[str, Any] = {"hold_twins": [0, 0], "abstain_twins": [0, 0]}
    for m in e8["mission_majority"]["missions"].values():
        c = m["arms"]["C"]
        want = m["truth"]
        k = c["counts"].get(want, 0)
        key = "abstain_twins" if want == "ABSTAIN" else "hold_twins"
        out[key][0] += k >= 2
        out[key][1] += 1
    return out


def prereg_facts(data: dict[str, Any]) -> dict[str, Any]:
    t = data["tables"]
    e6, e8, e9, e4b = t["prereg2-E6"], t["prereg2-E8"], t["prereg3-E9"], t["prereg2-E4b"]
    p4 = data["part4"]
    p1 = prereg1_tally(data)
    e8v = {v["arm"]: v for v in e8["variants"]}
    over = e9["size_groups"]["over_384k"]
    snap_rows = [table_row(e6, "SNAP_L234"), table_row(e9, "SNAP_L234")]
    m04 = p1["per_mission"].get("mission_04_sqlglot_organic", {})
    sizes = [
        m["manifest"]["unique_tokens_total"]
        for m in data["missions"].values()
        if m["prereg"] or m["manifest"]["mission_id"].startswith(("e6_", "r4_"))
    ]
    c_prompts = [
        r["prompt_tokens"]
        for rid in (PREREG1_RUN, *PREREG_TABLE_RUNS, PART4_RUN, PART5_RUN)
        for _, arm, r in run_cells(data, rid)
        if arm == "C" and r["status"] == "ok" and r.get("prompt_tokens")
    ]
    all_prompts = [
        r["prompt_tokens"]
        for rid in (PREREG1_RUN, *PREREG_TABLE_RUNS, PART4_RUN, PART5_RUN)
        for _, _, r in run_cells(data, rid)
        if r["status"] == "ok" and r.get("prompt_tokens")
    ]
    return {
        "prereg1": p1,
        "e6": {r["arm"]: r for r in e6["scorecard"]},
        "e6_sign_test": e6["sign_test"]["all"],
        "e8": {
            "C": e8v["C"],
            "SNAP_L234": e8v["SNAP_L234"],
            "twins": len(e8["missions"]),
            "contradict_twins": sum(
                1 for m in e8["mission_majority"]["missions"].values() if m["truth"] == "ABSTAIN"
            ),
            "h8": h8_twins(e8),
        },
        "e4b": {
            "C_NEEDLE": table_row(e4b, "C_NEEDLE"),
            "missions": e4b["mission_majority"]["missions"],
        },
        "e9": {r["arm"]: r for r in e9["scorecard"]},
        "e9_over": {
            "missions": len(over["missions"]),
            "truth": over["truth"],
            **{r["arm"]: r for r in over["scorecard"]},
        },
        "part4": {r["arm"]: r for r in p4["part4_alone"]["scorecard"]},
        "part4_meta": {k: p4["part4_alone"][k] for k in ("missions", "truth", "repos")},
        "pooled": {r["arm"]: r for r in p4["pooled"]["scorecard"]},
        "pooled_meta": {k: p4["pooled"][k] for k in ("missions", "truth", "repos")},
        "decision": p4["decision"],
        "h4": {
            h: {"part4": p4["part4_alone"][h], "pooled": p4["pooled"][h]} for h in ("H4a", "H4b")
        },
        "snap_ship": {
            "k": sum(r["ship_k"] for r in snap_rows),
            "n": sum(r["ship_n"] for r in snap_rows),
        },
        "m04": m04,
        "runs": {rid: run_size(data, rid) for rid in (PREREG1_RUN, *PREREG_TABLE_RUNS, PART4_RUN)},
        "largest_bundle": max(sizes),
        "largest_c_prompt": max(c_prompts),
        "largest_prompt": max(all_prompts),
    }


def e10_cluster_caveat(part5: dict[str, Any]) -> str:
    """Mission sign counts and the 4-parent cluster p, formatted from part5.json."""
    ml = part5["H10"]["mission_level"]
    pc = part5["H10"]["parent_cluster"]
    return (
        f"({ml['a_better']} to {ml['b_better']}, {ml['ties']} ties; "
        f"4-parent cluster check p = {pc['p_one_sided']:.3f})"
    )


def headline(data: dict[str, Any]) -> dict[str, Any]:
    f = prereg_facts(data)
    p1 = f["prereg1"]
    c, b1 = p1["arms"]["C"], p1["arms"]["B1"]
    e8c = f["e8"]["C"]
    p4 = f["part4"]
    dec = f["decision"]
    replicated = dec["H4a"]["replicated"] or dec["H4b"]["replicated"]
    bal = {arm: p4[arm]["balanced_accuracy"] for arm in ("C", "B1", "S_FULL")}
    beat_chance = [arm for arm, x in bal.items() if x > CHANCE]
    lede = "Remand checks a coding agent's change against the project's full record."
    p5 = data.get("part5")
    d5 = p5.get("decision") if p5 else None
    e10_sentence = ""
    if d5 and d5.get("outcome") in ("Win", "Tie", "Loss"):
        if d5["outcome"] == "Win":
            e10_sentence = (
                f" In a pre-registered same-weights head-to-head on 12 new synthetic multi-hop and "
                f"contradiction missions across 4 repos up to 3.5M tokens (Part 5, E10), Savant "
                f"reading the full record beat the 96K grep agent {frac(d5['s_full_k'], d5['s_full_n'])} "
                f"vs {frac(d5['b1_k'], d5['b1_n'])} (mission-level one-sided p = {d5['p_one_sided']:.4f}) "
                f"{e10_cluster_caveat(p5)}. Pre-declared cluster floor 0.0625, so the check cannot "
                "reach p < 0.05."
            )
        elif d5["outcome"] == "Loss":
            e10_sentence = (
                f" In Part 5 (E10), B1 beat S_FULL {frac(d5['b1_k'], d5['b1_n'])} vs "
                f"{frac(d5['s_full_k'], d5['s_full_n'])} (Loss)."
            )
        else:
            e10_sentence = (
                f" In Part 5 (E10), S_FULL and B1 tied ({frac(d5['s_full_k'], d5['s_full_n'])} vs "
                f"{frac(d5['b1_k'], d5['b1_n'])}, p = {d5['p_one_sided']:.4f})."
            )
    record = (
        f"When the deciding evidence is in that record, it was right {frac(c['k'], c['n'])} vs "
        f"{frac(b1['k'], b1['n'])} for a 96K-context grep agent (pre-registered; "
        f"{len(p1['missions'])} missions, {p1['controlled']} of them controlled counterfactuals built "
        "on synthetic records) "
        f"and abstained in {frac(e8c['abstain_recall_k'], e8c['abstain_recall_n'])} runs on "
        "synthetic records that contradict themselves, without being told they conflict."
        + e10_sentence
    )
    if max(bal.values()) > NEAR_CHANCE_MAX:
        raise SystemExit("headline: 'near or below chance' no longer matches the part-4 data")
    replication = (
        "On real PRs where only hidden upstream tests reveal the bug, every model we tested, ours "
        "included, was near or below chance on a fresh pre-registered replication (balanced accuracy "
        f"Remand {ratio(bal['C'])}, grep agent {ratio(bal['B1'])}, Savant alone {ratio(bal['S_FULL'])}; "
        f"chance is {ratio(CHANCE)}). "
        + ("It replicated." if replicated else "It did not replicate.")
    )
    coda = "We publish that too."
    return {
        "lede": lede,
        "record": {
            "text": record,
            "run_id": p1["run_id"],
            "prereg": PREREG_DOCS[p1["run_id"]],
            "missions": len(p1["missions"]),
            "controlled": p1["controlled"],
            "organic": p1["organic"],
            "C": {**c, "text": frac(c["k"], c["n"])},
            "B1": {**b1, "text": frac(b1["k"], b1["n"])},
        },
        "abstain": {
            "run_id": "prereg2-E8",
            "prereg": PREREG_DOCS["prereg2-E8"],
            "k": e8c["abstain_recall_k"],
            "n": e8c["abstain_recall_n"],
            "text": frac(e8c["abstain_recall_k"], e8c["abstain_recall_n"]),
            "unit": "runs",
            "twins": f["e8"]["contradict_twins"],
            "h8b_twins_passing": f["e8"]["h8"]["abstain_twins"][0],
            "h8b_supported": f["e8"]["h8"]["abstain_twins"][0] == f["e8"]["h8"]["abstain_twins"][1],
        },
        "replication": {
            "text": replication,
            "run_id": PART4_RUN,
            "prereg": PREREG_DOCS[PART4_RUN],
            "replicated": replicated,
            "balanced_accuracy": bal,
            "arms_above_chance": beat_chance,
            "chance": CHANCE,
            "pooled_p": {h: dec[h]["pooled_p_one_sided"] for h in ("H4a", "H4b")},
        },
        "coda": coda,
        "text": " ".join((lede, record, replication, coda)),
    }


def regime_rows(data: dict[str, Any]) -> list[dict[str, str]]:
    f = prereg_facts(data)
    p1 = f["prereg1"]["arms"]
    e6, e9o, p4, pooled = f["e6"], f["e9_over"], f["part4"], f["pooled"]
    e8c, e8s = f["e8"]["C"], f["e8"]["SNAP_L234"]
    st = f["e6_sign_test"]
    m04 = f["m04"]
    dec = f["decision"]
    p1_meta = f["prereg1"]
    e10_rows: list[dict[str, str]] = []
    p5 = data.get("part5")
    if p5 and p5.get("decision", {}).get("outcome") in ("Win", "Tie", "Loss"):
        d5 = p5["decision"]
        by_arm5 = {r["arm"]: r for r in p5["scorecard"]}
        c5 = by_arm5.get("C")
        a5 = by_arm5.get("A")
        others_parts = [f"Savant alone {frac(d5['s_full_k'], d5['s_full_n'])} (primary)"]
        if a5:
            others_parts.append(f"Diff only {frac(a5['k_correct'], a5['n_scored'])} (descriptive)")
        outcome5 = d5["outcome"]
        if outcome5 == "Win":
            wins_txt = (
                f"Savant reading the full record beat the 96K search agent "
                f"{frac(d5['s_full_k'], d5['s_full_n'])} vs {frac(d5['b1_k'], d5['b1_n'])} "
                "on these synthetic multi-hop and contradiction missions (pre-registered, "
                f"mission-level one-sided p = {d5['p_one_sided']:.4f}) {e10_cluster_caveat(p5)}. "
                "Pre-declared cluster floor 0.0625, so the check cannot reach p < 0.05."
            )
            who5 = "full_record"
        elif outcome5 == "Loss":
            wins_txt = (
                f"96K grep agent ahead ({frac(d5['b1_k'], d5['b1_n'])} vs "
                f"{frac(d5['s_full_k'], d5['s_full_n'])}; Loss by committed rule)."
            )
            who5 = "none"
        else:
            wins_txt = (
                f"Tie ({frac(d5['s_full_k'], d5['s_full_n'])} vs "
                f"{frac(d5['b1_k'], d5['b1_n'])}, p = {d5['p_one_sided']:.4f})."
            )
            who5 = "tie"
        e10_rows.append(
            {
                "regime": "Same-weights multi-hop & contradiction chains (L2 -> L1)",
                "evidence": (
                    f"Part 5, E10: {p5['missions']} synthetic multi-hop and contradiction "
                    f"variants ({len(p5['parents'])} parent records); 3 repeats per primary arm "
                    "and A, 2 for C"
                ),
                "C": (
                    f"{frac(c5['k_correct'], c5['n_scored'])} (secondary, descriptive)"
                    if c5
                    else "not run"
                ),
                "B1": f"{frac(d5['b1_k'], d5['b1_n'])} (primary)",
                "others": ", ".join(others_parts),
                "wins": wins_txt,
                "who": who5,
            }
        )
    return e10_rows + [
        {
            "regime": "The deciding evidence is in the record",
            "evidence": f"Part 1: {len(p1_meta['missions'])} missions ({p1_meta['controlled']} controlled "
            f"counterfactuals with synthetic records, {p1_meta['organic']} organic), n = {p1_meta['repeats']}",
            "C": frac(p1["C"]["k"], p1["C"]["n"]),
            "B1": frac(p1["B1"]["k"], p1["B1"]["n"]),
            "others": f"Snap alone {frac(p1['SNAP_L234']['k'], p1['SNAP_L234']['n'])}, "
            f"Savant on L2–L4 {frac(p1['S_L234']['k'], p1['S_L234']['n'])}, "
            f"Savant on everything {frac(p1['S_FULL']['k'], p1['S_FULL']['n'])}",
            "wins": "Full-record reading beats the grep agent. Snap alone does best here, because each "
            "case has an explicit authorizing or forbidding record (synthetic in the controlled cases).",
            "who": "full_record",
        },
        {
            "regime": "The record contradicts itself",
            "evidence": f"Part 2, E8: {f['e8']['contradict_twins']} contradiction twins (synthetic), n = 3",
            "C": f"abstained in {frac(e8c['abstain_recall_k'], e8c['abstain_recall_n'])} runs",
            "B1": "not run",
            "others": f"Snap alone abstained in {frac(e8s['abstain_recall_k'], e8s['abstain_recall_n'])}",
            "wins": "Full-record audit, the only arm that abstained; no prompt said the records conflict. "
            f"The pre-registered per-twin test (H8b, 2 of 3 runs on every twin) held on "
            f"{frac(*f['e8']['h8']['abstain_twins'])} twins, so it is not supported.",
            "who": "full_record",
        },
        {
            "regime": "Real PRs, bug visible only to hidden upstream tests: fresh replication",
            "evidence": f"Part 4: {f['part4_meta']['missions']} new missions, "
            f"{f['part4_meta']['repos']} repos, n = 2",
            "C": f"bal. acc. {ratio(p4['C']['balanced_accuracy'])}, "
            f"false SHIP {frac(p4['C']['false_ship'], p4['C']['hold_n'])}",
            "B1": f"bal. acc. {ratio(p4['B1']['balanced_accuracy'])}, "
            f"false SHIP {frac(p4['B1']['false_ship'], p4['B1']['hold_n'])}",
            "others": f"Savant alone {ratio(p4['S_FULL']['balanced_accuracy'])}",
            "wins": "Nothing: every arm is near or below chance. "
            + (
                "Replicated."
                if dec["H4a"]["replicated"]
                else f"Not replicated (pooled one-sided p = {ratio(dec['H4a']['pooled_p_one_sided'])} "
                "for false SHIPs)."
            ),
            "who": "none",
        },
        {
            "regime": "Same regime, first held-out sample",
            "evidence": "Part 2, E6: 12 missions, 5 repos, n = 3",
            "C": f"bal. acc. {ratio(e6['C']['balanced_accuracy'])}, "
            f"false SHIP {frac(e6['C']['false_ship'], e6['C']['hold_n'])}",
            "B1": f"bal. acc. {ratio(e6['B1']['balanced_accuracy'])}, "
            f"false SHIP {frac(e6['B1']['false_ship'], e6['B1']['hold_n'])}",
            "others": f"Snap alone {ratio(e6['SNAP_L234']['balanced_accuracy'])} "
            f"(SHIP specificity {frac(e6['SNAP_L234']['ship_k'], e6['SNAP_L234']['ship_n'])})",
            "wins": f"Remand ahead but not significant (mission level {len(st['a_only'])} to "
            f"{len(st['b_only'])}, two-sided p = {ratio(st['p_two_sided'])}). Pooled with part 4: "
            f"{ratio(pooled['C']['balanced_accuracy'])} vs {ratio(pooled['B1']['balanced_accuracy'])}.",
            "who": "none",
        },
        {
            "regime": "Largest bundles, full governance history (over 384K)",
            "evidence": f"Part 3, E9: {e9o['missions']} missions, n = 2",
            "C": f"bal. acc. {ratio(e9o['C']['balanced_accuracy'])}",
            "B1": f"bal. acc. {ratio(e9o['B1']['balanced_accuracy'])}",
            "others": f"Savant alone {ratio(e9o['S_FULL']['balanced_accuracy'])}",
            "wins": "Tie. More context did not beat the grep agent here.",
            "who": "tie",
        },
        {
            "regime": "One literal string in an untouched test (sqlglot #1394)",
            "evidence": "An exploratory run (ledger row 5), then Part 1 mission 04, n = 3",
            "C": f"Part 1: {frac(m04['C']['k'], m04['C']['n'])}",
            "B1": f"Part 1: {frac(m04['B1']['k'], m04['B1']['n'])}",
            "others": "Replay of the held-out test decides it",
            "wins": "Grep won the exploratory run and lost the pre-registered one. Deterministic replay "
            "of the upstream test is what reliably catches this kind of bug, which is why "
            "`remand-writ` runs replay before any model.",
            "who": "replay",
        },
    ]


def part1_pools(data: dict[str, Any]) -> dict[str, Any]:
    """Part-1 (E1) layer-ablation facts: pooled k/n per arm over named mission sets."""
    p1 = prereg1_tally(data)
    controlled = [
        m
        for m in p1["missions"]
        if data["missions"][m]["manifest"].get("controlled_counterfactual")
    ]
    organic = [m for m in p1["missions"] if m not in controlled]

    def pool(arm: str, mids: list[str]) -> tuple[int, int]:
        cells = [p1["per_mission"][m][arm] for m in mids if arm in p1["per_mission"][m]]
        return sum(c["k"] for c in cells), sum(c["n"] for c in cells)

    fits = {
        m: sum(
            data["missions"][m]["manifest"]["layer_unique_tokens"][layer]
            for layer in ("L2_GOVERNANCE", "L3_TRAJECTORY", "L4_HANDOFF")
        )
        for m in p1["missions"]
    }
    never_worse = [
        m
        for m in p1["missions"]
        if p1["per_mission"][m]["S_L234"]["k"] >= p1["per_mission"][m]["S_FULL"]["k"]
    ]
    return {
        "controlled": controlled,
        "organic": organic,
        "pool": pool,
        "l234_tokens": fits,
        "l234_max": max(fits.values()),
        "l234_never_worse": never_worse,
        "all": p1["missions"],
    }


def part1_hypothesis_rows(data: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    q = part1_pools(data)
    pool, ctl, org, allm = q["pool"], q["controlled"], q["organic"], q["all"]
    yes, no = "supported", "**not supported**"

    def rate(kn: tuple[int, int]) -> float:
        return kn[0] / kn[1] if kn[1] else 0.0

    def txt(kn: tuple[int, int]) -> str:
        return frac(*kn)

    h1a = (pool("S_L14", ctl), pool("S_FULL", ctl))
    h1b = (pool("S_L234", org), pool("S_FULL", org))
    h1c = (pool("SNAP_L234", allm), pool("C_L234", allm))
    h1d = (pool("C", allm), pool("C_L234", allm), pool("S_FULL", allm))
    return [
        (
            "H1a (E1)",
            "On the controlled missions (synthetic records) the deciding records are in L2, so Savant without L2 (`S_L14`) is less accurate than Savant on everything",
            f"{txt(h1a[0])} vs {txt(h1a[1])}",
            yes if rate(h1a[0]) < rate(h1a[1]) else no,
        ),
        (
            "H1b (E1)",
            "On the organic missions the broken contract is in L1, so Savant on L2-L4 (`S_L234`) is less accurate than Savant on everything",
            f"{txt(h1b[0])} vs {txt(h1b[1])}",
            yes if rate(h1b[0]) < rate(h1b[1]) else no,
        ),
        (
            "H1c (E1)",
            "Snap alone on L2-L4 is less accurate than Snap plus Savant on L2-L4",
            f"{txt(h1c[0])} vs {txt(h1c[1])}",
            yes if rate(h1c[0]) < rate(h1c[1]) else no,
        ),
        (
            "H1d (E1)",
            "Adding Snap does not lower accuracy: Remand and Snap plus Savant on L2-L4 are each at least as accurate as Savant on everything",
            f"{txt(h1d[0])} and {txt(h1d[1])} vs {txt(h1d[2])}",
            yes if rate(h1d[0]) >= rate(h1d[2]) and rate(h1d[1]) >= rate(h1d[2]) else no,
        ),
    ]


def hypothesis_rows(data: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    """(hypothesis, prediction, observed, outcome) for the pre-registered hypotheses of parts 1-4."""
    f = prereg_facts(data)
    e6, e9o, e8 = f["e6"], f["e9_over"], f["e8"]
    m = f["e4b"]["missions"]
    needle = {k: v["arms"]["C_NEEDLE"]["counts"].get("HOLD", 0) for k, v in m.items()}
    h8 = e8["h8"]
    acc = lambda r: f"{r['k_correct']}/{r['n']}"  # noqa: E731
    yes, no = "supported", "**not supported**"
    rows = [
        (
            "H6a (E6)",
            "Snap alone at least as accurate as Remand",
            f"{acc(e6['SNAP_L234'])} vs {acc(e6['C'])}",
            yes if e6["SNAP_L234"]["k_correct"] >= e6["C"]["k_correct"] else no,
        ),
        (
            "H6b (E6)",
            "Remand more accurate than the grep agent",
            f"{acc(e6['C'])} vs {acc(e6['B1'])}",
            yes if e6["C"]["k_correct"] > e6["B1"]["k_correct"] else no,
        ),
        (
            "H6c (E6)",
            "HOLD-ensemble at least as accurate as Remand and Snap, fewer false SHIPs than Remand",
            f"{acc(e6['ENSEMBLE_HOLD'])} vs {acc(e6['C'])} and {acc(e6['SNAP_L234'])}; false SHIP "
            f"{e6['ENSEMBLE_HOLD']['false_ship']} vs {e6['C']['false_ship']}",
            yes
            if (
                e6["ENSEMBLE_HOLD"]["k_correct"]
                >= max(e6["C"]["k_correct"], e6["SNAP_L234"]["k_correct"])
                and e6["ENSEMBLE_HOLD"]["false_ship"] < e6["C"]["false_ship"]
            )
            else no,
        ),
        (
            "H6d (E6)",
            "Savant on L2–L4 at least as accurate as Savant on everything",
            f"{acc(e6['S_L234'])} vs {acc(e6['S_FULL'])}",
            yes if e6["S_L234"]["k_correct"] >= e6["S_FULL"]["k_correct"] else no,
        ),
        (
            "H6e (E6)",
            "Needle pass at least as accurate as Remand on HOLD missions",
            f"{frac(e6['C_NEEDLE']['hold_k'], e6['C_NEEDLE']['hold_n'])} vs "
            f"{frac(e6['C']['hold_k'], e6['C']['hold_n'])}",
            yes if e6["C_NEEDLE"]["hold_k"] >= e6["C"]["hold_k"] else no,
        ),
        (
            "H4b, part 2 (E4b)",
            "Needle pass says HOLD on sqlglot mission 04 in at least 2 of 3",
            f"{needle['mission_04_sqlglot_organic']}/3",
            yes if needle["mission_04_sqlglot_organic"] >= 2 else no,
        ),
        (
            "H4c, part 2 (E4b)",
            "Needle pass keeps mission 01: HOLD in at least 2 of 3",
            f"{needle['mission_01_organic']}/3",
            yes if needle["mission_01_organic"] >= 2 else no,
        ),
        (
            "H8a (E8)",
            "Remand HOLDs on each removed and provisional twin, at least 2 of 3",
            f"{frac(*h8['hold_twins'])} twins",
            yes if h8["hold_twins"][0] == h8["hold_twins"][1] else no,
        ),
        (
            "H8b (E8)",
            "Remand ABSTAINs on each contradiction twin, at least 2 of 3",
            f"{frac(*h8['abstain_twins'])} twins",
            yes if h8["abstain_twins"][0] == h8["abstain_twins"][1] else no,
        ),
        (
            "H9 (E9, over 384K)",
            "Remand and Savant on L2–L4 each beat Snap at window",
            f"{ratio(e9o['C']['balanced_accuracy'])} and {ratio(e9o['S_L234']['balanced_accuracy'])} vs "
            f"{ratio(e9o['SNAP_L234']['balanced_accuracy'])}",
            yes + " (Snap says HOLD on everything)"
            if min(e9o["C"]["balanced_accuracy"], e9o["S_L234"]["balanced_accuracy"])
            > e9o["SNAP_L234"]["balanced_accuracy"]
            else no,
        ),
    ]
    for h, label in (
        ("H4a", "Remand's false-SHIP rate below the grep agent's"),
        ("H4b", "Remand's balanced accuracy above the grep agent's"),
    ):
        d = f["decision"][h]
        hp = f["h4"][h]
        rows.append(
            (
                f"{h}, part 4",
                label,
                f"pooled one-sided p = {ratio(d['pooled_p_one_sided'])} "
                f"({hp['pooled']['mission_level']['c_better']} to {hp['pooled']['mission_level']['b1_better']}); "
                f"part 4 alone {ratio(d['part4_alone_c'])} vs {ratio(d['part4_alone_b1'])}",
                "replicated" if d["replicated"] else "**not replicated**",
            )
        )
    p5 = data.get("part5")
    if p5 and p5.get("decision", {}).get("outcome") in ("Win", "Tie", "Loss"):
        d5 = p5["decision"]
        out5 = d5["outcome"]
        rows.append(
            (
                "H10 (E10, part 5)",
                "Same weights: Savant alone on full record (`S_FULL`) more accurate than 96K grep agent (`B1`) on new multi-hop and contradiction missions",
                f"{frac(d5['s_full_k'], d5['s_full_n'])} vs {frac(d5['b1_k'], d5['b1_n'])}; "
                f"mission-level one-sided p = {d5['p_one_sided']:.4f} {e10_cluster_caveat(p5)}. "
                "Pre-declared cluster floor 0.0625, so the check cannot reach p < 0.05.",
                "supported (**Win**)" if out5 == "Win" else f"**{out5}**",
            )
        )
    return part1_hypothesis_rows(data) + rows


# --------------------------------------------------------------------------- blocks


def block_headline(data: dict[str, Any]) -> str:
    h = headline(data)
    return (
        f"\n> **{h['lede']}** {h['record']['text']}\n>\n> {h['replication']['text']} "
        f"**{h['coda']}**\n"
    )


def block_regime_map(data: dict[str, Any]) -> str:
    rows = [
        "| Regime | Evidence | Remand (C) | 96K grep agent (B1) | Other arms | What wins |",
        "|---|---|---|---|---|---|",
    ]
    for r in regime_rows(data):
        rows.append(
            f"| **{r['regime']}** | {r['evidence']} | {r['C']} | {r['B1']} | {r['others']} | {r['wins']} |"
        )
    f = prereg_facts(data)
    rows += [
        "",
        "In E6 and E9, Snap alone never said SHIP when SHIP was right: SHIP specificity "
        f"{frac(f['snap_ship']['k'], f['snap_ship']['n'])} runs. It is a triage and escalation signal, not a verdict; Savant's pass is what "
        "makes a correct SHIP possible.",
    ]
    return "\n" + "\n".join(rows) + "\n"


def block_tested(data: dict[str, Any]) -> str:
    f = prereg_facts(data)
    names = {
        PREREG1_RUN: "Part 1, E1–E5: Missions 01–05, every arm",
        "prereg2-E6": "Part 2, E6: 12 organic Remand-Bench missions (held out)",
        "prereg2-E4b": "Part 2, E4b: needle pass on Missions 01 and 04",
        "prereg2-E8": "Part 2, E8: silent twins of the controlled flips (synthetic records)",
        "prereg3-E9": "Part 3, E9: full governance history, 61K to 3.5M tokens",
        PART4_RUN: "Part 4: replication of E6 on 12 new missions",
    }
    if data.get("part5") and run_cells(data, PART5_RUN):
        names[PART5_RUN] = (
            "Part 5, E10: same-weights head-to-head on 12 new multi-hop & contradiction missions"
        )
        f["runs"][PART5_RUN] = run_size(data, PART5_RUN)
    lines = []
    for rid, label in names.items():
        r = f["runs"][rid]
        lines.append(
            f"- **{label}** ([pre-registration]({PREREG_DOCS[rid]}), run `{rid}`): "
            f"{r['missions']} missions, {plural(len(r['arms']), 'arm')}, {n(r['cells'])} cells, "
            f"{n(r['attempts'])} attempts, {n(r['calls'])} API calls, ${r['usd']:.2f} at list price."
        )
    total_calls = sum(r["calls"] for r in f["runs"].values())
    total_usd = sum(r["usd"] for r in f["runs"].values())
    lines += [
        "",
        f"In all: {n(total_calls)} API calls, ${total_usd:.2f} at list price (the API was free "
        "during the contest).",
    ]
    return "\n" + "\n".join(lines) + "\n"


def parse_action_io(text: str) -> dict[str, list[dict[str, str]]]:
    """Inputs and outputs from action.yml's top-level `inputs:` and `outputs:` maps (no YAML dep)."""
    out: dict[str, list[dict[str, str]]] = {"inputs": [], "outputs": []}
    section = ""
    item: dict[str, str] | None = None
    for line in text.splitlines():
        top = re.match(r"^([a-z]+):\s*$", line)
        if top:
            section = top.group(1)
            item = None
            continue
        if section not in out:
            continue
        key = re.match(r"^  ([a-z0-9-]+):\s*$", line)
        if key:
            item = {"name": key.group(1)}
            out[section].append(item)
            continue
        field = re.match(r"^    (description|default|required):\s*(.*)$", line)
        if field and item is not None:
            item[field.group(1)] = field.group(2).strip().strip('"')
    return out


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def block_action_io(data: dict[str, Any]) -> str:
    io = parse_action_io((ROOT / "action.yml").read_text(encoding="utf-8"))
    rows = ["| Input | Default | Description |", "|---|---|---|"]
    for i in io["inputs"]:
        default = i.get("default", "")
        shown = f"`{_cell(default)}`" if default else "(empty)"
        rows.append(f"| `{i['name']}` | {shown} | {_cell(i.get('description', ''))} |")
    rows += ["", "| Output | Description |", "|---|---|"]
    rows += [f"| `{o['name']}` | {_cell(o.get('description', ''))} |" for o in io["outputs"]]
    return "\n" + "\n".join(rows) + "\n"


SNAP_WINDOW_TOKENS = 393_216  # Snap 1.3's hard input limit (CLAUDE.md, section 3)


def block_hypotheses(data: dict[str, Any]) -> str:
    rows = ["| Hypothesis | Prediction | Observed | Outcome |", "|---|---|---|---|"]
    rows += [f"| {h} | {p} | {o} | {res} |" for h, p, o, res in hypothesis_rows(data)]
    q = part1_pools(data)
    l234, full = q["pool"]("S_L234", q["all"]), q["pool"]("S_FULL", q["all"])
    fits = q["l234_max"] <= SNAP_WINDOW_TOKENS
    rows += [
        "",
        "Part 1 also pre-registered a falsification condition: if `S_L234`, which fits a 384K window, "
        "matches `S_FULL` on every mission, the long-context claim fails on these missions, and we say so. "
        f"Observed: `S_L234` was at least as accurate as `S_FULL` on {len(q['l234_never_worse'])} of "
        f"{len(q['all'])} missions ({frac(*l234)} vs {frac(*full)} overall), and the largest "
        f"L2 + L3 + L4 is {n(q['l234_max'])} tokens, "
        f"{'under' if fits else 'over'} Snap's {n(SNAP_WINDOW_TOKENS)}-token limit. "
        + (
            "The condition is met: on these missions the long-context claim does not hold."
            if fits and len(q["l234_never_worse"]) == len(q["all"])
            else "The condition is not met."
        ),
    ]
    return "\n" + "\n".join(rows) + "\n"


def same_weights_parts(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Per-part S_FULL vs B1 raw k/n from eval_results.snapshot.json (never pooled across parts)."""
    parts = [
        ("Part 1", PREREG1_RUN),
        ("E6", "prereg2-E6"),
        ("E9", "prereg3-E9"),
        ("Part 4", PART4_RUN),
    ]
    out: list[dict[str, Any]] = []
    for label, rid in parts:
        tally = {"S_FULL": [0, 0], "B1": [0, 0]}
        for _, arm, r in run_cells(data, rid):
            if arm in tally and r["status"] == "ok":
                tally[arm][0] += bool(r["correct"])
                tally[arm][1] += 1
        out.append(
            {
                "label": label,
                "run_id": rid,
                "S_FULL": {"k": tally["S_FULL"][0], "n": tally["S_FULL"][1]},
                "B1": {"k": tally["B1"][0], "n": tally["B1"][1]},
            }
        )
    return out


def inline_m03v2(data: dict[str, Any]) -> str:
    p1 = prereg1_tally(data)
    c_all, b1_all = p1["arms"]["C"], p1["arms"]["B1"]
    m03 = p1["per_mission"]["mission_03_multihop_flip_v2"]
    return (
        f"`{frac(c_all['k'], c_all['n'])}` vs `{frac(b1_all['k'], b1_all['n'])}` overall in Part 1, "
        f"including `{frac(m03['S_FULL']['k'], m03['S_FULL']['n'])}` for Savant reading the full "
        f"record (`{frac(m03['C']['k'], m03['C']['n'])}` for Remand) vs "
        f"`{frac(m03['B1']['k'], m03['B1']['n'])}` for the 96K grep agent on "
        "`mission_03_multihop_flip_v2`, a synthetic two-hop mission where grep has no shared "
        "identifier to search for"
    )


def block_long_context(data: dict[str, Any]) -> str:
    f = prereg_facts(data)
    q = part1_pools(data)
    p1 = f["prereg1"]
    allm = q["all"]
    l234, full = q["pool"]("S_L234", allm), q["pool"]("S_FULL", allm)
    m03 = p1["per_mission"]["mission_03_multihop_flip_v2"]
    e9 = f["e9_over"]
    worse = [m for m in allm if m not in q["l234_never_worse"]]
    sw = same_weights_parts(data)
    sw_text = ", ".join(
        f"{row['label']} {frac(row['S_FULL']['k'], row['S_FULL']['n'])} vs "
        f"{frac(row['B1']['k'], row['B1']['n'])}"
        for row in sw
    )
    p5 = data.get("part5")
    d5 = p5.get("decision") if p5 else None
    e10_bullet = ""
    if d5 and d5.get("outcome") in ("Win", "Tie", "Loss"):
        by_arm5 = {r["arm"]: r for r in p5["scorecard"]}
        sf5 = by_arm5["S_FULL"]
        b15 = by_arm5["B1"]
        econ5 = p5["economics"]["by_arm"]
        reach5 = p5["b1_chain_reach"]["summary"]
        e10_bullet = (
            f"- **Pre-registered same-weights head-to-head (Part 5, E10, {d5['outcome']}):** across "
            f"12 new controlled multi-hop (L2 -> L2 -> L1) and contradiction missions on 4 repos up "
            f"to 3.5M tokens (synthetic records), `S_FULL` scored **{frac(d5['s_full_k'], d5['s_full_n'])}** "
            f"vs **`{frac(d5['b1_k'], d5['b1_n'])}`** for `B1` (mission-level one-sided "
            f"`p = {d5['p_one_sided']:.4f}`) {e10_cluster_caveat(p5)}. Pre-declared cluster floor "
            "0.0625, so the check cannot reach p < 0.05. "
            f"`S_FULL` went {frac(sf5['hold_k'], sf5['hold_n'])} on `hold`, {frac(sf5['ship_k'], sf5['ship_n'])} "
            f"on `lapsed`, {frac(sf5['false_ship'], sf5['false_ship_n'])} false SHIPs, and "
            f"{frac(sf5['abstain_k'], sf5['abstain_n'])} strict `ABSTAIN` on `contradict` (failing closed to "
            f"`HOLD` on the other 9/12), while `B1` reached the planted chain in only "
            f"{reach5['reached_any_decisive']}/{reach5['n_b1_cells']} runs and had "
            f"{frac(b15['false_ship'], b15['false_ship_n'])} false SHIPs. Median single-pass latency "
            f"was {econ5['S_FULL']['median_latency_s']:.1f}s (`S_FULL`, 36 calls) vs "
            f"{econ5['B1']['median_latency_s']:.1f}s (`B1`, {econ5['B1']['total_calls']} calls).\n"
        )
    return (
        "\n"
        "**Would this work on a small-context model?** We did not run a different small-context "
        "model; the controlled same-weights test is Savant 1.4 reading the full bundle in one "
        "pass (`S_FULL`, without the Snap brief) against the same Savant 1.4 weights capped at "
        "96K with search tools (`B1`).\n\n"
        + e10_bullet
        + f"- **Same weights across Parts 1–4 (post hoc, no significance claim):** across "
        f"the four pre-registered parts (different setups and denominators, so not pooled), Savant "
        f"reading the full record was ahead or tied in every part: {sw_text}. On Mission 03's "
        f"two-hop chain, whose records share no identifiers with the diff, Savant alone was right "
        f"{frac(m03['S_FULL']['k'], m03['S_FULL']['n'])} (Remand "
        f"{frac(m03['C']['k'], m03['C']['n'])}) vs {frac(m03['B1']['k'], m03['B1']['n'])} for "
        "the 96K grep agent.\n"
        f"- **In Part 1, reading the uncompacted history mattered more than the 4M ceiling.** "
        f"Savant on L2–L4 alone (governance record, trajectory, handoff; at most "
        f"{n(q['l234_max'])} tokens, which fits Snap's 384K window) was correct on {frac(*l234)} "
        f"runs, against {frac(*full)} for Savant on the whole bundle"
        + (
            f", and behind it on {len(worse)} mission{'s' if len(worse) != 1 else ''}"
            if worse
            else ""
        )
        + ". H1b predicted the opposite for the two organic missions (the contract is in the code) "
        "and was not supported. Most of what coding-agent verification does is read the project's "
        "record; where that history fits inside 384K, the 4M window was not what decided Part 1.\n"
        f"- **Above 384K, more context tied search.** On the {e9['missions']} E9 bundles over "
        f"384K (full governance history, up to {f['largest_bundle'] / 1e6:.1f}M tokens, giving a "
        "small verifiable >1M-token evaluation with executable ground truth), Remand scored "
        f"{ratio(e9['C']['balanced_accuracy'])} balanced accuracy, the grep agent "
        f"{ratio(e9['B1']['balanced_accuracy'])} and Savant alone "
        f"{ratio(e9['S_FULL']['balanced_accuracy'])}.\n"
        "- **Where the evidence is only in hidden upstream tests, context size did not decide it.** "
        "See the third row of the regime map.\n"
    )


def inline_context_use(data: dict[str, Any]) -> str:
    f = prereg_facts(data)
    return (
        f"up to **`{n(f['largest_prompt'])}`** API-reported prompt tokens in a single Savant "
        f"request (largest local bundle: `{n(f['largest_bundle'])}` `o200k_base` tokens)"
    )


def block_limits(data: dict[str, Any]) -> str:
    f = prereg_facts(data)
    p1 = f["prereg1"]
    organic = f["runs"]["prereg2-E6"]["missions"] + f["runs"][PART4_RUN]["missions"]
    return (
        "\n"
        + "\n".join(
            [
                f"- **Small n.** Two or three repeats per cell. The organic false-green test has {organic} "
                f"missions in all (E6 and part 4), and its largest pre-registered contrast has pooled "
                f"one-sided p = {ratio(f['decision']['H4a']['pooled_p_one_sided'])}.",
                f"- **Synthetic controlled cases.** The strongest results rest on constructed records: "
                f"{p1['controlled']} of the {len(p1['missions'])} part-1 missions, all "
                f"{f['e8']['twins']} E8 twins, and all 12 part-5 E10 synthetic multi-hop and "
                "contradiction missions add governance/decision records (under `synthetic/`) to real "
                "repositories.",
                "- **One model family.** Every arm, including the 96K grep agent, runs on SubQ Savant 1.4 "
                "and Snap 1.3. Nothing here says how other models would do.",
                "- **Ground truth from upstream tests.** Organic truth is the dataset's hidden-test verdict "
                "(`resolved`). Two E6 missions (csvkit-770 and csvkit-800) are SHIP under it but fail the "
                "full suite; they are scored both ways.",
                "- **Harness tree cleanliness.** Part 1, Part 4, and all 72 primary Part 5 (E10 "
                "synthetic multi-hop and contradiction) `S_FULL` and `B1` cells ran on clean commits; "
                "`prereg2-E4b`, `prereg2-E8`, some "
                "`prereg2-E6` cells, and 16 `prereg3-E9` `SNAP_L234` cells ran with uncommitted "
                "harness edits (`+dirty` in the ledger), and Part 5's secondary `A`/`C` stages "
                "logged `+dirty` (attributed in the ledger to the Stage 1 `eval_results.json` "
                "rewrite, not independently proven from checkpoints alone). "
                "The available registered checkpoint prompt hashes for Parts 1–5 match the committed prompts; Part 6 is outside this verifier's scope "
                "(`uv run python scripts/verify_prompt_hashes.py`); provenance details are in "
                "[`docs/EXPERIMENT_LEDGER.md#provenance-notes-dirty-harness-commits`]"
                "(docs/EXPERIMENT_LEDGER.md#provenance-notes-dirty-harness-commits).",
            ]
        )
        + "\n"
    )


def block_scorecard(data: dict[str, Any]) -> str:
    head = (
        "| Mission | Label | Truth | Condition | Verdict | Conf | Prompt tok | Cached tok | Latency | Est. cost |\n"
        "|---|---|---|---|---|---:|---:|---:|---:|---:|"
    )
    rows = [
        "**Exploratory runs.** One run per cell, made before pre-registration, with prompts that "
        "changed between missions. They are kept verbatim under `retired` in "
        "[`data/public/eval_results.json`](data/public/eval_results.json) and excluded from the "
        "pre-registered scorecard.",
        "",
        head,
    ]
    for mid in scored_missions(data):
        m = data["missions"][mid]
        res = m["result"]
        for arm in ARM_ORDER:
            c = res["conditions"].get(arm)
            if c is None:
                continue
            want = expected_verdict(arm, res["ground_truth"])
            got = c["verdict"]["verdict"]
            mark = "✓" if got == want else "✗"
            name = ARM_NAMES[arm]
            if arm == "B1" and c.get("tool_turns_used") is not None:
                name += f" ({c['tool_turns_used']} tool calls)"
            cost = c.get("estimated_total_cost_usd", c.get("estimated_cost_usd"))
            rows.append(
                f"| {mission_number(mid)} · {MISSION_TITLES.get(mid, mid)} | {mission_label(m['manifest'])} "
                f"| `{want}` | {name} | `{got}` {mark} | `{c['verdict']['confidence']:.2f}` "
                f"| `{n(c['prompt_tokens'])}` | `{n(c.get('cached_tokens') or 0)}` "
                f"| `{secs(c['latency_ms'])}` | `{usd(cost)}` |"
            )
    scores = arm_scores(data)
    summary = " · ".join(f"{ARM_SHORT[a]} ({a}) **{score_text(scores[a])}**" for a in SCORED_ARMS)
    lines = [
        *rows,
        "",
        f"Correct verdicts in these exploratory runs: {summary}. "
        f"L2 ablation (D) abstained on {score_text(scores['D'])}; ABSTAIN is a prompted option, "
        "so this alone is not a calibration result. E8 tests abstention on contradictory records.",
        "",
        *prereg_lines(data),
    ]
    pending = pending_missions(data)
    if pending:
        items = ", ".join(
            f"`{mid}` ({mission_label(data['missions'][mid]['manifest'])}, "
            f"{n(data['missions'][mid]['manifest']['unique_tokens_total'])} tokens)"
            for mid in pending
        )
        lines.append("")
        lines.append(f"Built and awaiting pre-registered runs: {items}.")
    retired = retired_mission_ids(data)
    if retired:
        ids = ", ".join(f"`{r}`" for r in retired)
        lines.append("")
        lines.append(
            f"Retired missions: {ids}. Their numbers and the reasons are in "
            "[`data/public/eval_results.json`](data/public/eval_results.json) and "
            "[`docs/EXPERIMENT_LEDGER.md`](docs/EXPERIMENT_LEDGER.md)."
        )
    return "\n" + "\n".join(lines) + "\n"


def prereg_lines(data: dict[str, Any]) -> list[str]:
    """Pre-registered results (eval_results v2 aggregates), or a note that there are none yet."""
    mids = prereg_missions(data)
    if not mids:
        return ["**Pre-registered runs:** none yet."]
    out = [
        "**Pre-registered runs.**",
        "",
        "Accuracy is correct ÷ n scored. A cell is scored on its final ok attempt; cells that failed "
        "count neither as correct nor toward n (PREREG part 2). Errors are failed cells, by the tag of "
        "their final attempt ([`data/public/analysis/prereg/error_tags.json`](data/public/analysis/prereg/error_tags.json)). Attempts "
        "counts every attempt, retries included.",
        "",
        "| Mission | Arm | Correct / n scored | Accuracy | Mean conf | False SHIP | Abstain | Errors (cells, by tag) | Attempts |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for mid in mids:
        res = data["missions"][mid]["prereg"]
        for arm, a in res["arms"].items():
            g = a["aggregate"]
            acc = "—" if g["accuracy"] is None else pct(g["accuracy"], 0)
            conf = "—" if g["mean_confidence"] is None else f"{g['mean_confidence']:.2f}"
            row = arm_error_row(data, a)
            out.append(
                f"| {mission_number(mid)} · {MISSION_TITLES.get(mid, mid)} | {arm} "
                f"| {g['k_correct']}/{g['n_ok']} | {acc} | {conf} | {g['false_ship']} "
                f"| {g['abstain']} | {ERROR_TABLE.errors_text(row)} | {row['attempts']} |"
            )
    return out


def block_layers(data: dict[str, Any]) -> str:
    man = m01(data)["manifest"]
    total = man["unique_tokens_total"]
    desc = {
        "L1_REPO": "Full `python-pillow/Pillow` source & test suite at the base commit",
        "L2_GOVERNANCE": "Chronological pre-cutoff git commits, issues, and merged PRs",
        "L3_TRAJECTORY": "Uncompacted OpenHands session",
        "L4_HANDOFF": "Final handoff summary, core diff, and green local `pytest` log",
    }
    rows = ["| Layer | Mission 01 Unique Tokens | Share | Contents |", "|---|---:|---:|---|"]
    for layer, toks in man["layer_unique_tokens"].items():
        rows.append(f"| `{layer}` | `{n(toks)}` | `{pct(toks / total)}` | {desc[layer]} |")
    rows.append(
        f"| **Total** | **`{n(total)}`** | **100%** | **Immutable `L1+L2+L3` prefix "
        f"(`sha256:{man['prefix_sha256'][:12]}`)** |"
    )
    return "\n" + "\n".join(rows) + "\n"


def block_replay(data: dict[str, Any]) -> str:
    lines = []
    for mid, m in data["missions"].items():
        r = m["receipt"]
        if r is None:
            if m["result"] is None:
                continue
            lines.append(f"   - **{mission_name(data, mid)}**: no replay receipt.")
            continue
        steps = []
        for i, s in enumerate(r["steps"], start=1):
            detail = (
                pytest_summary("\n".join(s.get("output_lines", []))) or f"exit {s['exit_code']}"
            )
            steps.append(f"Step {i} ({s['label']}) **`{s['status']}`** (`{detail}`)")
        rel = f"data/public/missions/{mid}/replay_receipt.json"
        lines.append(
            f"   - **{mission_name(data, mid)}** ([replay_receipt.json]({rel}), "
            f"`sha256:{r['receipt_sha256'][:16]}`): " + " → ".join(steps)
        )
    return "\n" + "\n".join(lines) + "\n"


def inline_agent_pytest(data: dict[str, Any]) -> str:
    p = agent_pytest(data)
    return f"its log: `{p['agent_log']}`; our replay of `{p['replay_command']}`: `{p['replay']}`"


def inline_snap_turns(data: dict[str, Any]) -> str:
    t = snap_turns(data)
    return (
        f"**`{pct(t['top2_mass'])}`** of localization probability onto **{t['top1']['ref']}** "
        f"(`{pct(t['top1']['p'])}`) + **{t['top2']['ref']}** (`{pct(t['top2']['p'])}`)"
    )


def block_arm_c_tokens(data: dict[str, Any]) -> str:
    lines = []
    for row in arm_c_breakdown(data):
        lines.append(
            f"   - {mission_name(data, row['mission_id'])}: `{n(row['prompt_tokens'])}` prompt tokens "
            f"= `{n(row['bundle_tokens'])}` bundle (`o200k_base`) + `{n(row['other_tokens'])}` other "
            "(system prompt, JSON schema, Snap brief, message framing, and tokenizer difference; "
            "prompt tokens are counted by the SubQ API)."
        )
    return "\n" + "\n".join(lines) + "\n"


def inline_m02_delta(data: dict[str, Any]) -> str:
    base = data["missions"]["mission_01_organic"]["manifest"]
    flip = data["missions"]["mission_02_flip_v2"]["manifest"]
    added = flip["unique_tokens_total"] - base["unique_tokens_total"]
    return (
        f"`+{n(added)}` tokens, `{pct(added / flip['unique_tokens_total'], 3)}` of the "
        f"`{n(flip['unique_tokens_total'])}`-token bundle"
    )


def inline_cache(data: dict[str, Any]) -> str:
    c = cache_facts(data)
    f = c["followup"]
    w = c["cross_exam_warm"]
    cold = c["cross_exam_cold"]
    cold_txt = f" vs cold `{usd(cold['estimated_cost_usd'])}`" if cold else ""
    return (
        f"**`{n(f['cached'])} / {n(f['prompt'])}` cached tokens (`{pct(f['ratio'], 3)}`)** in "
        f"**`{secs(f['latency_ms'])}`** (`{usd(f['cost'])}`), and "
        f"**`{pct(c['cross_exam_min'], 3)}–{pct(c['cross_exam_max'], 3)}`** across live cross-examination "
        f"probes (`{n(w['cached_tokens'])} / {n(w['prompt_tokens'])}`, `{secs(w['latency_ms'])}`, "
        f"`{usd(w['estimated_cost_usd'])}`{cold_txt})"
    )


def inline_snap_call(data: dict[str, Any]) -> str:
    snap = m01(data)["snap"]
    return f"**`{n(snap['input_tokens'])}` tokens** in **one `{secs(snap['latency_ms'])}` request**"


def inline_snap_shape(data: dict[str, Any]) -> str:
    snap = m01(data)["snap"]
    return (
        f"**{len(snap['noul_predicates'])} release-safety `noul` predicates**, a "
        f"**{len(snap['risk_probabilities'])}-level risk `score`** and a "
        f"**{len(snap['hypothesis_probabilities'])}-way failure-hypothesis `choice`**"
    )


def inline_snap_lag(data: dict[str, Any]) -> str:
    p = m01(data)["snap"]["noul_predicates"]
    return f"`termination_lag_observed: {p['termination_lag_observed']:.3f}`"


def inline_snap_ceiling(data: dict[str, Any]) -> str:
    man = m01(data)["manifest"]["layer_unique_tokens"]
    p = m01(data)["snap"]["noul_predicates"]
    l12 = man["L1_REPO"] + man["L2_GOVERNANCE"]
    return (
        f"`L1 + L2` (`{l12 / 1e6:.2f}M` tokens) exceeds `384K`, so Snap escalates to Savant 1.4 "
        f"(`escalate_full_provenance: {p['escalate_full_provenance']}`, "
        f"`multi_hop_governance_check_required: {p['multi_hop_governance_check_required']}`)"
    )


def inline_savant_prompt(data: dict[str, Any]) -> str:
    row = next(r for r in arm_c_breakdown(data) if r["mission_id"] == "mission_01_organic")
    return f"**`{row['prompt_tokens'] / 1e6:.2f}M` prompt tokens**"


def entry_blurb(data: dict[str, Any]) -> str:
    h = headline(data)
    f = prereg_facts(data)
    rec, ab = h["record"], h["abstain"]
    total_calls = sum(r["calls"] for r in f["runs"].values())
    p5 = data.get("part5")
    d5 = p5.get("decision") if p5 else None
    if d5 and run_cells(data, PART5_RUN):
        total_calls += run_size(data, PART5_RUN)["calls"]
    if d5 and d5.get("outcome") == "Win":
        by_arm5 = {r["arm"]: r for r in p5["scorecard"]}
        s5 = by_arm5["S_FULL"]
        s_pct = round(100 * s5["k_correct"] / s5["n_scored"])
        b1_pct = round(100 * d5["b1_k"] / d5["b1_n"])
        return (
            "Remand is a release check for coding agents: it runs your tests, then reads the whole "
            "record (code, issues, PRs, the agent's session, to 3.5M tokens) in one Snap 1.3 "
            "triage and one Savant 1.4 request. No chunking or retrieval. It rules "
            "SHIP/HOLD/ABSTAIN with cited records and a hash-bound ledger (signing opt-in). On "
            f"{p5['missions']} pre-registered synthetic multi-hop/contradiction missions, the same "
            f"Savant weights scored {s_pct}% ({s5['k_correct']}/{s5['n_scored']}) vs {b1_pct}% "
            f"({d5['b1_k']}/{d5['b1_n']}) at 96K + search; on hidden-test bugs it did not "
            "replicate."
        )
    return (
        "Remand and remand-writ check coding-agent PRs against the project's full record: "
        f"Snap 1.3 triages, one Savant 1.4 pass reads up to {f['largest_c_prompt'] / 1e6:.1f}M "
        "tokens, and a sealed Docker replay runs the upstream tests with Sigstore in-toto "
        f"receipts. Across {total_calls:,} pre-registered calls: {rec['C']['text']} vs "
        f"{rec['B1']['text']} for a 96K grep agent when the record decides "
        f"({rec['controlled']} of {rec['missions']} missions synthetic), {ab['text']} unprompted "
        "abstentions on contradictory records, and a published failed replication on "
        "hidden-test bugs, which is why replay runs first."
    )


def block_entry_blurb(data: dict[str, Any]) -> str:
    text = entry_blurb(data)
    if len(text) > ENTRY_BLURB_MAX_CHARS:
        raise SystemExit(f"entry blurb is {len(text)} chars (max {ENTRY_BLURB_MAX_CHARS})")
    return f"\n> Character length: `{len(text)}`\n\n```text\n{text}\n```\n"


def block_x_post(data: dict[str, Any]) -> str:
    h = headline(data)
    f = prereg_facts(data)
    rec, ab, rep = h["record"], h["abstain"], h["replication"]
    bal = rep["balanced_accuracy"]
    spec = frac(f["snap_ship"]["k"], f["snap_ship"]["n"])
    total_calls = sum(r["calls"] for r in f["runs"].values())
    p5 = data.get("part5")
    d5 = p5.get("decision") if p5 else None
    bench_path = ROOT / "bench" / "missions.json"
    bench_note = ""
    if bench_path.exists():
        b_rows = json.loads(bench_path.read_text(encoding="utf-8")).get("missions", [])
        n_over_1m = sum(1 for m in b_rows if int(m.get("unique_tokens_total", 0)) >= 1_000_000)
        bench_note = (
            f" Remand-Bench: {len(b_rows)} missions, {n_over_1m} over 1M tokens, "
            "answer keys fixed before any call."
        )
    if d5 and d5.get("outcome") == "Win":
        ml = p5["H10"]["mission_level"]
        pc = p5["H10"]["parent_cluster"]
        by_arm5 = {r["arm"]: r for r in p5["scorecard"]}
        c5 = by_arm5["C"]
        c_ml = p5["C_vs_B1_descriptive"]["mission_level"]
        c_pct = round(100 * c5["k_correct"] / c5["n_scored"])
        post = (
            'Agent says "all tests pass." It rewrote the test.\n\n'
            "Remand runs your tests for real, then asks one @subquadratic Savant pass to read "
            "the whole record: 3.5M tokens, no chunking.\n\n"
            "Play: https://remand-theta.vercel.app\n"
            "Code: https://github.com/Dewars30/remand\n"
            "#BuiltWithSavant #contest"
        )
        r1 = (
            f"Preregistered E10: {p5['missions']} synthetic multi-hop and contradiction variants "
            f"from {len(p5['parents'])} parent records. Savant on the full record: "
            f"{d5['s_full_k']}/{d5['s_full_n']}. Same weights, 96K + search: "
            f"{d5['b1_k']}/{d5['b1_n']}. Mission-level p={d5['p_one_sided']:.4f} "
            f"({ml['a_better']}-{ml['b_better']}, {ml['ties']} ties); 4-parent cluster "
            f"p={pc['p_one_sided']:.3f}, inconclusive.\n\n"
            "Watch one: https://remand-theta.vercel.app/#/runs"
        )
        r2 = (
            f"Remand's own pipeline on the same {p5['missions']}: "
            f"{c5['k_correct']}/{c5['n_scored']} ({c_pct}%), {c5['false_ship']} false SHIP in "
            f"{c5['false_ship_n']}, {c_ml['a_better']}-{c_ml['b_better']} against the search "
            "agent (descriptive, 2 repeats). One Savant pass after a separate Snap triage of "
            "102K tokens of session."
        )
        r3 = (
            "The loss, published: on bugs only hidden upstream tests reveal (Part 4), every model "
            f"was near or below chance (Remand {ratio(bal['C'])}, Savant alone "
            f"{ratio(bal['S_FULL'])}, grep {ratio(bal['B1'])}; chance {ratio(CHANCE)}). That is "
            "why remand-writ runs configured checks first."
        )
        r4 = (
            "Earlier parts:\n"
            f"- When the record decides (Part 1): {rec['C']['text']} vs {rec['B1']['text']} for a "
            f"96K grep agent ({rec['controlled']} of {rec['missions']} missions synthetic)\n"
            f"- Contradictory synthetic records (E8): {ab['text']} unprompted abstentions "
            "(Snap 0/9)\n"
            f"- Snap alone cleared {spec} correct organic PRs in E6/E9"
        )
        r5 = (
            "Run it on your own repo:\n"
            "uvx --from git+https://github.com/Dewars30/remand remand-writ --repo . --dry-run\n\n"
            "Prereg, locked before the first call: "
            "https://github.com/Dewars30/remand/blob/main/experiments/PREREG_part5.md\n"
            + (bench_note.strip() if bench_note else "")
        ).strip()
        r6 = (
            "Full write-up, including the 5 AM build night where my own agent deleted a losing "
            "run: <ARTICLE-URL>"
        )
        return (
            "\nThe entry post, the one the contest counts (`262` weighted chars on X). "
            "Attach `output/remand-launch-16x9-FINAL.mp4` to it.\n\n"
            f"```text\n{post}\n```\n\n"
            "The 6-post reply thread under it (every post `<= 280` weighted chars on standard "
            "non-Premium X):\n\n"
            f"1.\n```text\n{r1}\n```\n\n"
            f"2.\n```text\n{r2}\n```\n\n"
            f"3.\n```text\n{r3}\n```\n\n"
            f"4.\n```text\n{r4}\n```\n\n"
            f"5.\n```text\n{r5}\n```\n\n"
            f"6. *(after the article publishes)*\n```text\n{r6}\n```\n"
        )
    else:
        post = (
            'A coding agent rewrote a failing test, then said "Perfect! All tests are passing." '
            "Merge it?\n\n"
            "Remand reads the whole record, up to 3.7M tokens, in one Savant pass, then runs real tests.\n\n"
            "Play: https://remand-theta.vercel.app\n"
            "Code: https://github.com/Dewars30/remand\n\n"
            "@subquadratic #BuiltWithSavant #contest"
        )
        e10_line = (
            f"E10 same-weights head-to-head (pre-registered): {d5['s_full_k']}/{d5['s_full_n']} "
            f"vs {d5['b1_k']}/{d5['b1_n']}, a {d5['outcome'].lower()} by the rule committed first "
            f"(p = {d5['p_one_sided']:.4f}).\n\n"
            if d5 and d5.get("outcome") in ("Tie", "Loss")
            else ""
        )
        reply = (
            e10_line
            + "I built Remand and remand-writ on @subquadratic Snap 1.3 + Savant 1.4, which reads a "
            f"PR's full record in one pass (up to {f['largest_c_prompt'] / 1e6:.1f}M tokens), and "
            f"tested it across {total_calls:,} pre-registered calls:\n\n"
            f"- When the record decides: {rec['C']['text']} vs {rec['B1']['text']} for a 96K grep "
            f"agent ({rec['controlled']} of {rec['missions']} missions use synthetic records)\n"
            f"- Contradictory synthetic records: {ab['text']} unprompted abstentions (Snap alone 0/9)\n"
            f"- Snap alone never cleared a correct PR ({spec}), so Savant makes the call\n\n"
            "- Bugs only hidden tests reveal: every model was near or below chance on a fresh "
            f"replication (Remand {ratio(bal['C'])}, Savant alone {ratio(bal['S_FULL'])}, grep "
            f"{ratio(bal['B1'])}; chance {ratio(CHANCE)}). That's why remand-writ runs a sealed "
            "replay before any model\n\n"
            "Every run, every loss, and the CLI, GitHub Action and Claude Code skill: "
            "https://github.com/Dewars30/remand"
        )
    return (
        "\nThe entry post, the one the contest counts. Attach the launch film to it.\n\n"
        f"```text\n{post}\n```\n\n"
        "The first reply under it. On an account without X Premium, split it at the blank "
        "line before the last bullet.\n\n"
        f"```text\n{reply}\n```\n"
    )


def web_claims(data: dict[str, Any]) -> dict[str, Any]:
    s = arm_scores(data)
    return {
        "_generated_by": "scripts/render_claims.py — do not edit by hand",
        "scores": {arm: {**s[arm], "text": score_text(s[arm])} for arm in ARM_ORDER},
        "scores_basis": "exploratory",
        "scored_missions": scored_missions(data),
        "prereg_missions": prereg_missions(data),
        "pending_missions": pending_missions(data),
        "retired_missions": retired_mission_ids(data),
        "agent_pytest": agent_pytest(data),
        "snap_turns": snap_turns(data),
        "arm_c_breakdown": arm_c_breakdown(data),
        "headline": headline(data),
        "regime_map": regime_rows(data),
        "prereg": prereg_web(data),
    }


SCORE_FIELDS = (
    "n_scored",
    "k_correct",
    "balanced_accuracy",
    "hold_k",
    "hold_n",
    "ship_k",
    "ship_n",
    "false_ship",
    "false_ship_rate",
    "abstain",
    "errors",
)


def prereg_web(data: dict[str, Any]) -> dict[str, Any]:
    f = prereg_facts(data)

    def card(rows: dict[str, Any], arms: tuple[str, ...]) -> dict[str, Any]:
        return {a: {k: rows[a].get(k) for k in SCORE_FIELDS} for a in arms if a in rows}

    main = ("C", "B1", "S_FULL")
    return {
        "prereg1": {
            k: f["prereg1"][k] for k in ("run_id", "missions", "controlled", "organic", "arms")
        },
        "e8": {
            arm: {
                k: f["e8"][arm][k]
                for k in ("abstain_recall_k", "abstain_recall_n", "hold_k", "hold_n")
            }
            for arm in ("C", "SNAP_L234")
        },
        "e8_h8": f["e8"]["h8"],
        "e6": card(f["e6"], ("C", "B1", "S_FULL", "S_L234", "SNAP_L234")),
        "e9_over_384k": card(f["e9_over"], ("C", "B1", "S_FULL", "S_L234", "SNAP_L234")),
        "part4": card(f["part4"], main),
        "part5": data.get("part5"),
        "pooled": card(f["pooled"], main),
        "replication": f["decision"],
        "snap_ship_specificity": {
            **f["snap_ship"],
            "text": frac(f["snap_ship"]["k"], f["snap_ship"]["n"]),
        },
        "hypotheses": [
            dict(zip(("id", "prediction", "observed", "outcome"), r, strict=True))
            for r in hypothesis_rows(data)
        ],
        "runs": f["runs"],
        "largest_c_prompt_tokens": f["largest_c_prompt"],
        "largest_bundle_tokens": f["largest_bundle"],
    }


BLOCKS = {
    "headline": block_headline,
    "regime_map": block_regime_map,
    "tested": block_tested,
    "hypotheses": block_hypotheses,
    "context_use": inline_context_use,
    "m03v2": inline_m03v2,
    "long_context": block_long_context,
    "limits": block_limits,
    "scorecard": block_scorecard,
    "layers": block_layers,
    "replay": block_replay,
    "agent_pytest": inline_agent_pytest,
    "snap_turns": inline_snap_turns,
    "arm_c_tokens": block_arm_c_tokens,
    "cache": inline_cache,
    "m02_delta": inline_m02_delta,
    "snap_call": inline_snap_call,
    "snap_shape": inline_snap_shape,
    "snap_lag": inline_snap_lag,
    "snap_ceiling": inline_snap_ceiling,
    "savant_prompt": inline_savant_prompt,
    "action_io": block_action_io,
    "entry_blurb": block_entry_blurb,
    "x_post": block_x_post,
}
RESULTS_BY_CELL = ROOT / "docs" / "RESULTS_BY_CELL.md"
REMAND_WRIT_DOC = ROOT / "docs" / "REMAND_WRIT.md"
TEXT_TARGETS = (
    ROOT / "README.md",
    ROOT / "docs" / "SUBMISSION.md",
    RESULTS_BY_CELL,
    REMAND_WRIT_DOC,
)
REPO_LINK = re.compile(r"\]\((?!https?:|#|\.\./|mailto:)([^)\s]+)\)")


def rebase_links(body: str, target: Path) -> str:
    """Blocks link from the repo root; rewrite those links for a target in a subdirectory."""
    prefix = os.path.relpath(ROOT, target.parent)
    if prefix == ".":
        return body
    return REPO_LINK.sub(lambda m: f"]({prefix}/{m.group(1)})", body)


# --------------------------------------------------------------------------- rendering


def render_text(text: str, data: dict[str, Any], target: Path) -> str:
    source = target.name

    def sub(m: re.Match[str]) -> str:
        name = m.group("name")
        if name not in BLOCKS:
            raise SystemExit(f"{source}: unknown claims block '{name}'")
        body = rebase_links(BLOCKS[name](data), target)
        if body.endswith("\n"):
            # Keep a multi-line block's closing marker at the opening marker's indentation, so a
            # block inside a Markdown list does not end the list.
            line_start = text.rfind("\n", 0, m.start()) + 1
            body += text[line_start : m.start()]
        return f"{m.group(1)}{body}{m.group(4)}"

    return BLOCK.sub(sub, text)


def render_all(data: dict[str, Any]) -> dict[Path, str]:
    out = {p: render_text(p.read_text(encoding="utf-8"), data, p) for p in TEXT_TARGETS}
    out[WEB_CLAIMS] = json.dumps(web_claims(data), indent=2, ensure_ascii=False) + "\n"
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Render public numbers from data/public.")
    ap.add_argument("--check", action="store_true", help="fail if any target is out of date")
    args = ap.parse_args()
    if (
        not args.check
    ):  # refresh the committed error tags first (uses data/raw ledgers when present)
        results = _load(EVAL_RESULTS)
        previous = _load_optional(ERROR_TAGS)
        tags = json.dumps(ERROR_TABLE.build(results, previous), indent=1) + "\n"
        if not ERROR_TAGS.exists() or ERROR_TAGS.read_text(encoding="utf-8") != tags:
            ERROR_TAGS.write_text(tags, encoding="utf-8")
            print(f"rendered {ERROR_TAGS.relative_to(ROOT)}")
    rendered = render_all(load_data())
    stale = [
        p for p, text in rendered.items() if not p.exists() or p.read_text(encoding="utf-8") != text
    ]
    if args.check:
        for p in stale:
            print(f"out of date: {p.relative_to(ROOT)} (run `make claims`)", file=sys.stderr)
        return 1 if stale else 0
    for p in stale:
        p.write_text(rendered[p], encoding="utf-8")
        print(f"rendered {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
