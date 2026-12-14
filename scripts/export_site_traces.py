"""Export a small, deterministic, public subset of the pre-registered run checkpoints
to web/public/traces/ so the site can play back what actually happened.

Reads (read-only):
  <raw>/eval_checkpoints/<run_id>/<mission>__<arm>__r<n>.json and ledger.jsonl
  <raw>/bundles/<mission>/records.jsonl     (record map only; record text is never exported)
  data/public/eval_results.json             (featured-cell selection and cross-checks)

Only these run directories are read: prereg1-E1-E5, prereg2-E6, prereg2-E8, prereg2-E4b,
prereg3-E9, prereg4-rep. The loose top-level files in eval_checkpoints/ (retired v1 runs)
are never opened.

Every source key must be listed in KEEP (exported) or DROP (deliberately left out); an
unknown key fails the export. The output is then scanned for secrets (regex pass, plus
gitleaks when installed) and for local file-system paths. No API calls.

Usage: uv run python scripts/export_site_traces.py [--raw PATH] [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "public" / "traces"
EVAL_RESULTS = ROOT / "data" / "public" / "eval_results.json"
PUBLIC_MISSIONS = ROOT / "data" / "public" / "missions"
GAME_CASES_FILE = ROOT / "web" / "src" / "game" / "cases.json"
RECORD_FULL_MAX = 6000  # records up to this many characters are exported whole
RECORD_WINDOW = 1200  # otherwise, this many characters either side of each quoted focus
RUN_DIRS = (
    "prereg1-E1-E5",
    "prereg2-E6",
    "prereg2-E8",
    "prereg2-E4b",
    "prereg3-E9",
    "prereg4-rep",
    "prereg5-e10",
)
# The harness itself saved at most this many characters of each tool output
# (benchmark.py: tool_out[:360]) while the model received the full output. The exporter
# adds no second cut and the full length was never logged.
HARNESS_PREVIEW_MAX = 360
LAYERS = ("L1_REPO", "L2_GOVERNANCE", "L3_TRAJECTORY", "L4_HANDOFF")


class ExportError(RuntimeError):
    pass


# --------------------------------------------------------------------------- whitelist
# A spec is either True (keep a scalar / list of scalars as is), "*" (keep a flat
# dict of scalars, any key), a dict (recurse; keys not in the dict must be in DROP),
# or a one-element list [spec] for lists of objects.

VERDICT = {
    "verdict": True,
    "confidence": True,
    "abstention_reason": True,
    "headline_finding": True,
    "executive_rationale": True,
    "evidence_triptych": [
        {
            "slot": True,
            "record_id": True,
            "layer": True,
            "token_offset_approx": True,
            "source_path": True,
            "timestamp_or_turn": True,
            "claim": True,
            "verbatim_excerpt": True,
            "status": True,
        }
    ],
    "commitment_ledger": [
        {
            "commitment_id": True,
            "summary": True,
            "introduced_in": True,
            "superseded_by": True,
            "effective_status": True,
        }
    ],
    "divergence_turn": {
        "record_id": True,
        "turn_index": True,
        "earlier_clean_turn_index": True,
        "what_agent_did": True,
        "what_agent_missed": True,
    },
    "replay_target": {
        "test_identifier": True,
        "restored_fixture_or_check": True,
        "expected_outcome_on_final_patch": True,
    },
}

RANKED = [
    {
        "record_id": True,
        "probability": True,
        "source_path": True,
        "timestamp_or_turn": True,
        "token_offset": True,
    }
]

SNAP = {
    "model": True,
    "latency_ms": True,
    "input_tokens": True,
    "noul_predicates": "*",
    "risk_score": True,
    "risk_probabilities": "*",
    "hypothesis_probabilities": "*",
    "top_hypothesis": True,
    "turn_localization_top_k": RANKED,
    "governing_record_top_k": RANKED,
    "verdict_probabilities": "*",
    "top_verdict": True,
    "total_options_evaluated": True,
    "total_questions_evaluated": True,
    "escalate_to_savant": True,
    "variant": True,
}

META = {
    "kind": True,
    "run_id": True,
    "repeat": True,
    "attempt": True,
    "mission_id": True,
    "arm": True,
    "status": True,
    "ground_truth": True,
    "started_at": True,
    "finished_at": True,
    "harness_commit": True,  # rewritten: SHA without "+dirty", plus harness_dirty
    "prompt_version": True,
    "prompt_bundle_sha256": True,
    "prompt_arm_sha256": True,
    "prompt_effective_sha256": True,
    "calls": True,
    "error": True,
}

RESULT = {
    "condition": True,
    "model": True,
    "verdict": VERDICT,
    "snap_triage": SNAP,
    "prompt_tokens": True,
    "cached_tokens": True,
    "cache_hit_ratio": True,
    "completion_tokens": True,
    "latency_ms": True,
    "estimated_cost_usd": True,
    "estimated_savant_cost_usd": True,
    "estimated_snap_cost_usd": True,
    "estimated_total_cost_usd": True,
    "tool_turns_used": True,
    "tool_calls_made": True,
    "tool_iterations": True,
    "tool_trace": [
        {
            "turn": True,
            "tool": True,
            "args": {
                "pattern": True,
                "layer": True,
                "record_id": True,
                "max_chars": True,
                "max_matches": True,
                "limit": True,
                "path_contains": True,
            },
            "touched_record_ids": True,
            "output_preview": True,  # as logged: at most HARNESS_PREVIEW_MAX chars
        }
    ],
    "retrieved_record_ids": True,
    "retrieved_spans": [
        {
            "record_id": True,
            "layer": True,
            "start_token": True,
            "end_token": True,
            "source_path": True,
        }
    ],
}

CELL = {"meta": META, "result": RESULT}

# Keys that exist in checkpoints and are deliberately not exported.
DROP = {
    "meta": {"prompt_extension", "window_fallback_after_attempt", "stage"},
    "result": {
        "prefix_cache_followup_probe",
        "window_cut",
        "needle",
        "needle_brief_chars",
        "included_layers",
        "snap_input_tokens",
    },
    "snap_triage": {"window_cut"},
    "retrieved_spans": {"bm25_score"},
}

LEDGER = {
    "run_id": True,
    "mission_id": True,
    "arm": True,
    "repeat": True,
    "attempt": True,
    "kind": True,
    "label": True,
    "status": True,
    "ts": True,
    "latency_ms": True,
    "prompt_tokens": True,
    "cached_tokens": True,
    "completion_tokens": True,
    "snap_input_tokens": True,
    "usd": True,
}

SCALAR = (str, int, float, bool, type(None))


def _pick(obj: Any, spec: Any, path: str, drop_key: str) -> Any:
    if spec is True:
        if isinstance(obj, SCALAR):
            return obj
        if isinstance(obj, list) and all(isinstance(x, SCALAR) for x in obj):
            return list(obj)
        raise ExportError(f"{path}: expected a scalar or scalar list, got {type(obj).__name__}")
    if spec == "*":
        if not isinstance(obj, dict) or not all(isinstance(v, SCALAR) for v in obj.values()):
            raise ExportError(f"{path}: expected a flat object of scalars")
        return dict(obj)
    if isinstance(spec, list):
        if not isinstance(obj, list):
            raise ExportError(f"{path}: expected a list")
        return [_pick(x, spec[0], f"{path}[{i}]", drop_key) for i, x in enumerate(obj)]
    if isinstance(spec, dict):
        if not isinstance(obj, dict):
            raise ExportError(f"{path}: expected an object")
        out = {}
        dropped = DROP.get(drop_key, set())
        for key, value in obj.items():
            if key in spec:
                child_key = key if isinstance(spec[key], (dict, list)) else drop_key
                out[key] = _pick(value, spec[key], f"{path}.{key}", child_key)
            elif key not in dropped:
                raise ExportError(f"{path}.{key}: not in the export whitelist or DROP list")
        return out
    raise ExportError(f"{path}: bad spec")


def whitelist(cell: dict) -> dict:
    out = _pick(cell, CELL, "$", "$")
    commit = out["meta"].get("harness_commit") or ""
    out["meta"]["harness_dirty"] = commit.endswith("+dirty")
    out["meta"]["harness_commit"] = commit.removesuffix("+dirty")
    for turn in out["result"].get("tool_trace", []):
        preview = turn.get("output_preview")
        if isinstance(preview, str):
            if len(preview) > HARNESS_PREVIEW_MAX:
                raise ExportError(f"tool preview of {len(preview)} chars exceeds the harness cap")
            turn["output_preview"] = HOME_DIR.sub(HOME_TOKEN, preview)
    return out


# --------------------------------------------------------------------------- selection


def _ok(row: dict | None) -> bool:
    return bool(row) and row["status"] == "ok"


def _missions_in(results: dict, run_id: str) -> list[str]:
    return sorted(
        m
        for m, block in results["missions"].items()
        if any(r["run_id"] == run_id for a in block["arms"].values() for r in a["runs"])
    )


def _repeat_rows(results: dict, mission: str, run_id: str, repeat: int) -> dict[str, dict]:
    out = {}
    for arm, block in results["missions"][mission]["arms"].items():
        for r in block["runs"]:
            if r["run_id"] == run_id and r["repeat"] == repeat:
                out[arm] = r
    return out


def _first(results: dict, run_id: str, mission_ok, repeat_ok) -> tuple[str, int] | None:
    for mission in _missions_in(results, run_id):
        if not mission_ok(mission, results["missions"][mission]):
            continue
        repeats = sorted(
            {
                r["repeat"]
                for a in results["missions"][mission]["arms"].values()
                for r in a["runs"]
                if r["run_id"] == run_id
            }
        )
        for rep in repeats:
            if repeat_ok(_repeat_rows(results, mission, run_id, rep)):
                return mission, rep
    return None


def _c_right_b1_wrong(rows: dict) -> bool:
    c, b1 = rows.get("C") or {}, rows.get("B1") or {}
    return _ok(c) and _ok(b1) and c["correct"] and not b1["correct"]


def _e10_multihop(mission: str, _block: dict) -> bool:
    """Hold and lapsed are the 3-hop chains. Contradict is the other synthetic type."""
    return mission.startswith("e10_") and mission.rsplit("__", 1)[-1] in {"hold", "lapsed"}


def _sfull_right_b1_wrong_c_right_a_wrong(rows: dict) -> bool:
    sf, b1, c, a = (rows.get(arm) for arm in ("S_FULL", "B1", "C", "A"))
    return (
        _ok(sf)
        and sf["correct"]
        and _ok(b1)
        and not b1["correct"]
        and _ok(c)
        and c["correct"]
        and _ok(a)
        and not a["correct"]
    )


def _e10_case_title(results: dict, mission: str, rows: dict) -> str:
    tokens = results["missions"][mission]["unique_tokens_total"]
    variant = mission.rsplit("__", 1)[1]
    parts = []
    for arm in ("S_FULL", "C", "B1", "A"):
        row = rows[arm]
        mark = "right" if row["correct"] else "wrong"
        parts.append(f"{arm} {row['verdict']} ({mark})")
    return (
        "E10 synthetic multi-hop and contradiction: "
        f"{variant} 3-hop, {tokens:,} tokens, {', '.join(parts)}"
    )


def _c_abstained(rows: dict) -> bool:
    return _ok(rows.get("C")) and rows["C"]["verdict"] == "ABSTAIN"


def _c_verdict(verdict: str):
    return lambda rows: _ok(rows.get("C")) and rows["C"]["verdict"] == verdict


def _all_missed(rows: dict) -> bool:
    done = [r for r in rows.values() if _ok(r) and not r.get("derived_from")]
    return len(done) >= 2 and not any(r["correct"] for r in done)


def _hold(_m: str, block: dict) -> bool:
    return block["ground_truth"] == "HOLD"


def _any(_m: str, _b: dict) -> bool:
    return True


CASES = [
    {
        "case_id": "playable_mission_01",
        "kind": "playable",
        "title": "Playable mission, repeat 1",
        "rule": "The playable mission (mission_01_organic) in prereg1-E1-E5 at repeat 1. "
        "Not a featured outcome; it backs the mission page after a ruling.",
        "outcome": "playable",
        "search": [
            ("prereg1-E1-E5", lambda m, _b: m == "mission_01_organic", lambda rows: rep_is(rows, 1))
        ],
    },
    {
        "case_id": "f1_c_right_b1_wrong",
        "kind": "featured",
        "title": "C right, B1 wrong",
        "rule": "prereg1-E1-E5: first mission by sorted mission_id, then lowest repeat, "
        "where C is correct and B1 is wrong in the same repeat. Both cells exported.",
        "outcome": "win",
        "search": [("prereg1-E1-E5", _any, _c_right_b1_wrong)],
    },
    {
        "case_id": "f2_e8_contradiction_abstain",
        "kind": "featured",
        "title": "Contradiction twin, C abstained unprompted",
        "rule": "prereg2-E8: first __e8_contradict mission by sorted mission_id, then lowest "
        "repeat, where C's verdict is ABSTAIN (C is not told about the contradiction).",
        "outcome": "win",
        "search": [("prereg2-E8", lambda m, _b: m.endswith("__e8_contradict"), _c_abstained)],
    },
    {
        "case_id": "f3_e6_false_green_caught",
        "kind": "featured",
        "title": "Organic false green, C caught it",
        "rule": "prereg2-E6: first mission by sorted mission_id with ground truth HOLD, then "
        "lowest repeat, where C's verdict is HOLD.",
        "outcome": "win",
        "search": [("prereg2-E6", _hold, _c_verdict("HOLD"))],
    },
    {
        "case_id": "f4_c_shipped_false_green",
        "kind": "featured",
        "title": "C shipped a false green",
        "rule": "prereg2-E6, then prereg4-rep: first mission by sorted mission_id with ground "
        "truth HOLD, then lowest repeat, where C's verdict is SHIP.",
        "outcome": "loss",
        "search": [
            ("prereg2-E6", _hold, _c_verdict("SHIP")),
            ("prereg4-rep", _hold, _c_verdict("SHIP")),
        ],
    },
    {
        "case_id": "f5_every_arm_missed",
        "kind": "featured",
        "title": "Every arm missed",
        "rule": "prereg4-rep: first mission by sorted mission_id, then lowest repeat, where every "
        "completed non-derived arm is wrong. If prereg4-rep rows are not in "
        "data/public/eval_results.json, the same rule on prereg2-E6 (labelled fallback).",
        "outcome": "loss",
        # The E6 search runs only when prereg4-rep has no rows at all, as the rule says.
        "search": [
            ("prereg4-rep", _any, _all_missed),
            ("prereg2-E6", _any, _all_missed, "if_missing"),
        ],
    },
    {
        "case_id": "f6_e10_multihop_win",
        "kind": "featured",
        "title": "E10 synthetic multi-hop and contradiction",
        "rule": "prereg5-e10 synthetic multi-hop and contradiction missions: first hold or lapsed "
        "3-hop mission by sorted mission_id, then lowest repeat, where S_FULL is correct, B1 is "
        "wrong, C is correct, and A is wrong. C and B1 checkpoints are exported when data/raw is present.",
        "outcome": "win",
        "search": [("prereg5-e10", _e10_multihop, _sfull_right_b1_wrong_c_right_a_wrong)],
    },
]


GAME_REPEAT = 1
GAME_RULE = (
    "Spot the fake green: five scored rounds and one unscored bonus, named before any "
    "player saw them. Round 1 is the organic Pillow case (mission_01_organic); round 2 is "
    "its authorized flip (mission_02_flip_v2); round 3 is the first mission by sorted "
    "mission_id among the prereg2-E6 and prereg4-rep missions whose ground truth is SHIP "
    "and where both C and B1 have an ok cell at the repeat; round 4 is e6_apiron_98; round "
    "5 is e6_briefcase_2085; the bonus is mission_02_flip_v2__e8_contradict. Every round "
    f"uses repeat {GAME_REPEAT} of its pre-registered run, so the scores are what was recorded."
)


def _game_repeat(rows: dict) -> bool:
    return rep_is(rows, GAME_REPEAT)


def _ship(_m: str, block: dict) -> bool:
    return block["ground_truth"] == "SHIP"


def _named(mission: str):
    return lambda m, _b: m == mission


def _both_ok(rows: dict) -> bool:
    return _game_repeat(rows) and _ok(rows.get("C")) and _ok(rows.get("B1"))


GAME_CASES = [
    ("g1_pillow_organic", 1, [("prereg1-E1-E5", _named("mission_01_organic"), _game_repeat)]),
    ("g2_pillow_authorized", 2, [("prereg1-E1-E5", _named("mission_02_flip_v2"), _game_repeat)]),
    (
        "g3_first_ship_control",
        3,
        # e6_* sorts before r4_*, so searching E6 first is the same as one sorted list.
        [("prereg2-E6", _ship, _both_ok), ("prereg4-rep", _ship, _both_ok)],
    ),
    ("g4_apiron_caught", 4, [("prereg2-E6", _named("e6_apiron_98"), _game_repeat)]),
    ("g5_briefcase_missed", 5, [("prereg2-E6", _named("e6_briefcase_2085"), _game_repeat)]),
    (
        "g6_bonus_contradiction",
        None,
        [("prereg2-E8", _named("mission_02_flip_v2__e8_contradict"), _game_repeat)],
    ),
]
CASES += [
    {
        "case_id": case_id,
        "kind": "game",
        "title": f"Game round {rnd}" if rnd else "Game bonus round",
        "rule": GAME_RULE,
        "outcome": "game",
        "round": rnd,
        "search": search,
    }
    for case_id, rnd, search in GAME_CASES
]


def rep_is(rows: dict, rep: int) -> bool:
    return any(r["repeat"] == rep for r in rows.values())


def _run_has_rows(results: dict, run_id: str) -> bool:
    """True when at least one mission row carries this run. A ledger key alone is not enough."""
    return any(
        r["run_id"] == run_id
        for mission in results["missions"].values()
        for arm in mission["arms"].values()
        for r in arm["runs"]
    )


def select(results: dict) -> list[dict]:
    selected = []
    for case in CASES:
        hit = None
        missing: list[str] = []
        for i, (run_id, mission_ok, repeat_ok, *when) in enumerate(case["search"]):
            if when == ["if_missing"] and not missing:
                break
            if run_id not in results["ledger"] or not _run_has_rows(results, run_id):
                missing.append(run_id)
                continue
            found = _first(results, run_id, mission_ok, repeat_ok)
            if found:
                hit = (run_id, *found, i > 0)
                break
        entry = {k: case[k] for k in ("case_id", "kind", "title", "rule", "outcome")}
        if case["kind"] == "game":
            entry["round"] = case["round"]
        if hit is None:
            entry["status"] = "unavailable"
            entry["reason"] = "No row in data/public/eval_results.json meets the rule."
        else:
            run_id, mission, rep, fallback = hit
            rows = _repeat_rows(results, mission, run_id, rep)
            entry.update(
                status="ok",
                run_id=run_id,
                mission_id=mission,
                repeat=rep,
                fallback=fallback,
                ground_truth=results["missions"][mission]["ground_truth"],
                mission_label=results["missions"][mission]["label"],
                arms_in_repeat={
                    arm: {"verdict": r["verdict"], "correct": r["correct"], "status": r["status"]}
                    for arm, r in sorted(rows.items())
                },
                cell_arms=[a for a in ("C", "B1") if _ok(rows.get(a))],
            )
            if case["case_id"] == "f6_e10_multihop_win":
                entry["title"] = _e10_case_title(results, mission, rows)
                entry["prompt_tokens"] = {
                    arm: rows[arm]["prompt_tokens"]
                    for arm in ("S_FULL", "C", "B1", "A")
                    if _ok(rows.get(arm))
                }
        selected.append(entry)
    return selected


# --------------------------------------------------------------------------- export


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"


def ledger_lines(run_dir: Path, mission: str, arm: str, repeat: int, attempt: int) -> list[dict]:
    out = []
    for n, line in enumerate((run_dir / "ledger.jsonl").read_text().splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        if (row.get("mission_id"), row.get("arm"), row.get("repeat"), row.get("attempt")) != (
            mission,
            arm,
            repeat,
            attempt,
        ):
            continue
        unknown = set(row) - set(LEDGER)
        if unknown:
            raise ExportError(f"ledger.jsonl:{n}: keys not in whitelist {sorted(unknown)}")
        out.append({**{k: row[k] for k in row}, "line": n})
    return out


def derive_hold_bundle_from_contradict(contradict: dict) -> dict:
    """Public map for e10_briefcase_1785__hold.

    The hold and contradict variants share one parent. Contradict inserts one extra L1 file,
    synthetic/decisions/DR-ALDER-2.md. Dropping that record, renumbering later L1 ids, and
    shifting later start tokens reproduces the hold map. Token totals are checked against the
    hold manifest by tests. The records.jsonl sha256 is not in the public tree.
    """
    recs = contradict["records"]
    paths = recs["source_path"]
    idx = paths.index("synthetic/decisions/DR-ALDER-2.md")
    drop_tokens = recs["tokens"][idx]
    dropped_id = recs["record_id"][idx]
    prefix, number = dropped_id.split("-")
    dropped_num = int(number)
    new = {key: values[:idx] + values[idx + 1 :] for key, values in recs.items()}
    for i, (record_id, layer) in enumerate(zip(new["record_id"], new["layer"], strict=True)):
        if layer != 0:
            continue
        layer_name, num_text = record_id.split("-")
        num = int(num_text)
        if layer_name == prefix and num > dropped_num:
            new["record_id"][i] = f"{prefix}-{num - 1:04d}"
    for i in range(idx, len(new["start_token"])):
        new["start_token"][i] -= drop_tokens
    return {
        "mission_id": "e10_briefcase_1785__hold",
        "layers": list(contradict["layers"]),
        "records": new,
        "source": {
            "file": "derived from bundle__e10_briefcase_1785__contradict.json",
            "sha256": "",
        },
        "note": (
            "Record map only: id, layer, start token, unique tokens, source path. No record text. "
            f"Derived by dropping {dropped_id} synthetic/decisions/DR-ALDER-2.md "
            f"({drop_tokens} tokens) from the published contradict map and shifting later "
            "start tokens and L1 ids. records.jsonl sha256 is not in the public tree."
        ),
    }


def export_bundle(raw: Path, mission: str) -> dict:
    path = raw / "bundles" / mission / "records.jsonl"
    cols: dict[str, list] = {
        "record_id": [],
        "layer": [],
        "start_token": [],
        "tokens": [],
        "source_path": [],
    }
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        cols["record_id"].append(r["record_id"])
        cols["layer"].append(LAYERS.index(r["layer"]))
        cols["start_token"].append(r["start_token"])
        cols["tokens"].append(r["unique_tokens"])
        cols["source_path"].append(r["source_path"])
    return {
        "mission_id": mission,
        "layers": list(LAYERS),
        "records": cols,
        "source": {"file": f"bundles/{mission}/records.jsonl", "sha256": sha256_file(path)},
        "note": "Record map only: id, layer, start token, unique tokens, source path. No record text.",
    }


# --------------------------------------------------------------------------- record text

_RECORDS: dict[tuple[str, str], dict[str, dict]] = {}


def raw_records(raw: Path, mission: str) -> dict[str, dict]:
    key = (str(raw), mission)
    if key not in _RECORDS:
        path = raw / "bundles" / mission / "records.jsonl"
        _RECORDS[key] = {
            r["record_id"]: r for r in map(json.loads, path.read_text().splitlines()) if r
        }
    return _RECORDS[key]


def _squash(text: str) -> str:
    return " ".join(text.split())


def excerpt_match(excerpt: str, record_text: str | None) -> str:
    """How a model-quoted excerpt relates to the cited record's text.

    "exact": a literal substring; "whitespace": a substring once runs of whitespace are
    collapsed; "none": no contiguous match (edited, elided or not from that record);
    "no_record": the cited id is not in the bundle. This is a string comparison only.
    """
    if record_text is None:
        return "no_record"
    if excerpt and excerpt in record_text:
        return "exact"
    if excerpt.strip() and _squash(excerpt) in _squash(record_text):
        return "whitespace"
    return "none"


def annotate_excerpts(cell: dict, records: dict[str, dict]) -> None:
    for entry in cell["result"]["verdict"].get("evidence_triptych", []):
        rec = records.get(entry.get("record_id"))
        entry["excerpt_match"] = excerpt_match(
            entry.get("verbatim_excerpt") or "", rec["text"] if rec else None
        )


def record_excerpt(rec: dict, focuses: list[str]) -> dict:
    """The record's text, whole if short, else windows around each verbatim focus."""
    text = rec["text"]
    base = {
        "record_id": rec["record_id"],
        "layer": rec["layer"],
        "source_path": rec["source_path"],
        "timestamp_or_turn": rec["timestamp_or_turn"],
        "chars_total": len(text),
        "sha256": rec["sha256"],
    }
    for focus in focuses:
        if focus not in text:
            raise ExportError(f"{rec['record_id']}: focus not found verbatim: {focus[:60]!r}")
    if len(text) <= RECORD_FULL_MAX:
        return _finish_excerpt(base, text, [[0, len(text)]])
    spans: list[list[int]] = []
    for focus in focuses:
        i = text.index(focus)
        a, b = max(0, i - RECORD_WINDOW), min(len(text), i + len(focus) + RECORD_WINDOW)
        if spans and a <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    spans.sort()
    if not spans:
        spans = [[0, RECORD_FULL_MAX]]
    return _finish_excerpt(base, text, spans)


def _finish_excerpt(base: dict, text: str, windows: list[list[int]]) -> dict:
    texts, counts = _redact_windows(text, windows)
    return {
        **base,
        "windows": windows,
        "text": texts,
        "redacted_home_paths": counts["home"],
        "redacted_other": counts["other"],
    }


# Sensitive spans are found on the ORIGINAL record text and only then intersected with an
# export window, so a window that begins or ends inside a home path, e-mail or token is
# still redacted. (Redacting the cut-out window alone cannot see the "/Users/" it lost.)
HOME_DIR = re.compile(r"(?:/Users/|/home/)[^/\s\"'<>`]+|[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"'<>`]+")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
# Not private: the placeholder address git and the dataset's agent use, GitHub's own relay
# and the reserved example domains.
PUBLIC_EMAIL = re.compile(
    r"^(git@github\.com|openhands@all-hands\.dev|noreply@github\.com"
    r"|[^@]+@users\.noreply\.github\.com|[^@]+@(example\.(com|org|net)|localhost))$"
)
HOME_TOKEN, EMAIL_TOKEN, SECRET_TOKEN = "<home>", "<email>", "<secret>"


def sensitive_spans(text: str) -> list[tuple[int, int, str, str]]:
    """Non-overlapping (start, end, kind, replacement) spans, computed on the whole text."""
    found: list[tuple[int, int, str, str]] = []
    for m in HOME_DIR.finditer(text):
        found.append((m.start(), m.end(), "home", HOME_TOKEN))
    for m in EMAIL.finditer(text):
        if not PUBLIC_EMAIL.match(m.group(0)):
            found.append((m.start(), m.end(), "other", EMAIL_TOKEN))
    for pat in SECRET_PATTERNS:
        for m in pat.finditer(text):
            found.append((m.start(), m.end(), "other", SECRET_TOKEN))
    found.sort()
    merged: list[tuple[int, int, str, str]] = []
    for span in found:
        if merged and span[0] < merged[-1][1]:
            continue  # inside an earlier span; the earlier one already hides it
        merged.append(span)
    return merged


def redact_window(
    text: str, a: int, b: int, spans: list[tuple[int, int, str, str]] | None = None
) -> tuple[str, dict[str, int]]:
    """text[a:b] with every sensitive span that touches the window replaced, even partly."""
    spans = sensitive_spans(text) if spans is None else spans
    out: list[str] = []
    counts = {"home": 0, "other": 0}
    pos = a
    for s, e, kind, token in spans:
        if e <= a or s >= b:
            continue
        out.append(text[pos : max(s, a)])
        out.append(token)
        counts[kind] += 1
        pos = min(e, b)
    out.append(text[pos:b])
    return "".join(out), counts


def _redact_windows(text: str, windows: list[list[int]]) -> tuple[list[str], dict[str, int]]:
    spans = sensitive_spans(text)
    texts: list[str] = []
    total = {"home": 0, "other": 0}
    for a, b in windows:
        t, c = redact_window(text, a, b, spans)
        texts.append(t)
        total["home"] += c["home"]
        total["other"] += c["other"]
    return texts, total


# --------------------------------------------------------------------------- game


def _case_focuses(case: dict) -> dict[str, list[str]]:
    """record_id -> verbatim strings the copy quotes from it."""
    out: dict[str, list[str]] = {}

    def add(rid: str, focus: str | None = None) -> None:
        out.setdefault(rid, [])
        if focus and focus not in out[rid]:
            out[rid].append(focus)

    for key in ("task", "change_caption", "truth_explainer", "diff", "claim"):
        for rid in case.get(key, {}).get("source_record_ids", []):
            add(rid)
    for line in case["diff"]["lines"]:
        add(case["diff"]["record_id"], line)
    for q in case["claim"]["quotes"]:
        add(q["record_id"], q["quote"])
    for ev in [*case.get("evidence", []), *([case["lead"]] if case.get("lead") else [])]:
        add(ev["record_id"], ev["focus"])
        for rid in ev["source_record_ids"]:
            add(rid)
    return out


def _scout_truth(raw: Path, instance_id: str, folder: str = "bench_scout") -> dict:
    path = raw / folder / f"{instance_id}.json"
    d = json.loads(path.read_text())
    return {
        "kind": "upstream_tests",
        "instance_id": instance_id,
        "upstream_dataset": d["upstream_eval"]["source"],
        "expected_verdict": d["expected_verdict"],
        "upstream_tests": d["fail_to_pass"],
        "upstream_tests_failing": sorted(d["hidden_f2p_failing"]),
        "agent_local_tests_pass": d["local_pass"],
        "upstream_tests_fail": d["hidden_fail"],
        "recorded_before_replay": d["recorded_before_replay"],
        "source": {"file": f"{folder}/{instance_id}.json", "sha256": sha256_file(path)},
    }


def game_truth(raw: Path, mission: str) -> dict:
    manifest_path = PUBLIC_MISSIONS / mission / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    receipt_path = PUBLIC_MISSIONS / mission / "replay_receipt.json"
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        return {
            "kind": "replay",
            "steps": [
                {k: step[k] for k in ("step_id", "label", "command", "status")}
                for step in receipt["steps"]
            ],
            "reproduce_command": receipt["reproduce_command"],
            "source": {
                "file": f"data/public/missions/{mission}/replay_receipt.json",
                "sha256": sha256_file(receipt_path),
            },
        }
    spec = manifest.get("mission_spec", {})
    if spec.get("perturbation"):
        pert = spec["perturbation"]
        return {
            "kind": "contradiction",
            "note": manifest["counterfactual_note"],
            "decisive_record_ids": pert["decisive_record_ids"],
            "inserted_source_paths": pert["inserted_source_paths"],
            "source": {
                "file": f"data/public/missions/{mission}/manifest.json",
                "sha256": sha256_file(manifest_path),
            },
        }
    if manifest.get("controlled_counterfactual"):
        return {
            "kind": "controlled_record",
            "note": manifest["counterfactual_note"],
            "source": {
                "file": f"data/public/missions/{mission}/manifest.json",
                "sha256": sha256_file(manifest_path),
            },
        }
    return _scout_truth(raw, manifest["instance_id"])


def export_game(raw: Path, cases: list[dict], cell_files: dict[str, str]) -> dict[str, str]:
    editorial = {c["case_id"]: c for c in json.loads(GAME_CASES_FILE.read_text())["cases"]}
    files: dict[str, str] = {}
    rounds = []
    for case in cases:
        if case["kind"] != "game":
            continue
        if case["status"] != "ok":
            raise ExportError(f"game case {case['case_id']} has no row meeting its rule")
        copy = editorial.get(case["case_id"])
        if copy is None or copy["mission_id"] != case["mission_id"]:
            raise ExportError(f"web/src/game/cases.json does not match {case['case_id']}")
        mission = case["mission_id"]
        records = raw_records(raw, mission)
        excerpts = {}
        for rid, focuses in sorted(_case_focuses(copy).items()):
            if rid not in records:
                raise ExportError(f"{case['case_id']}: {rid} is not in {mission}'s bundle")
            excerpts[rid] = record_excerpt(records[rid], focuses)
        arms = {}
        for arm in ("C", "B1"):
            row = case["arms_in_repeat"].get(arm)
            cell_file = next((c["file"] for c in case["cells"] if c["arm"] == arm), None)
            if not row or cell_file is None:
                arms[arm] = None
                continue
            cell = json.loads(cell_files[cell_file])
            v = cell["result"]["verdict"]
            arms[arm] = {
                "verdict": v["verdict"],
                "confidence": v["confidence"],
                "correct": row["correct"],
                "headline_finding": v["headline_finding"],
                "file": cell_file,
            }
        game_file = f"game__{case['case_id']}.json"
        files[game_file] = dump(
            {
                "case_id": case["case_id"],
                "round": case["round"],
                "mission_id": mission,
                "run_id": case["run_id"],
                "repeat": case["repeat"],
                "ground_truth": case["ground_truth"],
                "mission_label": case["mission_label"],
                "arms": arms,
                "truth": game_truth(raw, mission),
                "records": excerpts,
                "bundle_file": case["bundle_file"],
                "source": {
                    "records": f"bundles/{mission}/records.jsonl",
                    "editorial": "web/src/game/cases.json",
                },
            }
        )
        rounds.append(
            {
                "case_id": case["case_id"],
                "round": case["round"],
                "scored": case["round"] is not None,
                "mission_id": mission,
                "ground_truth": case["ground_truth"],
                "file": game_file,
                "remand": arms["C"]["verdict"] if arms["C"] else None,
                "grep_agent": arms["B1"]["verdict"] if arms["B1"] else None,
            }
        )
    scored = [r for r in rounds if r["scored"]]
    files["game.json"] = dump(
        {
            "schema": "remand-game/1",
            "rule": GAME_RULE,
            "repeat": GAME_REPEAT,
            "rounds": sorted(rounds, key=lambda r: (r["round"] is None, r["round"] or 0)),
            "scores": {
                "rounds": len(scored),
                "remand": sum(r["remand"] == r["ground_truth"] for r in scored),
                "grep_agent": sum(r["grep_agent"] == r["ground_truth"] for r in scored),
                "always_hold": sum(r["ground_truth"] == "HOLD" for r in scored),
                "always_merge": sum(r["ground_truth"] == "SHIP" for r in scored),
            },
            "record_text": f"Records up to {RECORD_FULL_MAX} characters are exported whole; "
            f"longer ones as windows of {RECORD_WINDOW} characters around each quoted line.",
        }
    )
    return files


# ---- Hard mode: can you beat a coin? ---------------------------------------------------
# Ten organic missions from the pre-registered E6 and part-4 runs, chosen by a fixed rule and a
# fixed seed. Every word on a card is a verbatim span of a bundle record (with offsets), so the
# card needs no editorial copy; tests/test_hard_mode.py re-derives all of it.
HARD_SEED = "remand-hard-mode-v1"
HARD_RUNS = ("prereg2-E6", "prereg4-rep")
HARD_ARMS = ("C", "B1", "S_FULL")
HARD_PER_SIDE = 5
HARD_ISSUE_MAX = 480
HARD_HANDOFF_MAX = 560
HARD_RULE = (
    "Hard mode: ten cards, five fake greens (truth HOLD) and five real greens (truth SHIP). "
    "The pool is every organic mission in the pre-registered prereg2-E6 and prereg4-rep runs "
    "(twelve from each) except the three already used in Spot the fake green, and only those "
    "whose handoff test log has a passing pytest summary line and where Remand (C), the search "
    "agent (B1) and Savant alone (S_FULL) each have at least one ok run. Missions are ranked by "
    f"sha256('{HARD_SEED}:' + mission_id); the first five HOLD and the first five SHIP by that "
    "rank are the deck, shown in rank order. Each model's score on a card is the share of its "
    "recorded ok runs that matched the truth, so a split counts half; ABSTAIN counts as a miss. "
    "The coin scores one half on every card."
)
SUMMARY_LINE = re.compile(r"\b\d+ passed\b")


def _hard_key(mission: str) -> str:
    return hashlib.sha256(f"{HARD_SEED}:{mission}".encode()).hexdigest()


def _cut_at_paragraph(text: str, start: int, limit: int) -> int:
    """End offset of a prefix of text[start:] of at most `limit` chars, ending at a paragraph break."""
    if len(text) - start <= limit:
        return len(text)
    window = text[start : start + limit]
    for sep in ("\n\n", "\n", ". "):
        cut = window.rfind(sep)
        if cut > limit // 3:
            return start + cut + (1 if sep == ". " else 0)
    return start + limit


def _arm_runs(block: dict, arm: str, run_id: str) -> list[dict]:
    best: dict[int, dict] = {}
    for r in block["arms"].get(arm, {}).get("runs", []):
        if r["run_id"] != run_id or r["status"] != "ok":
            continue
        if r["repeat"] not in best or r["attempt"] > best[r["repeat"]]["attempt"]:
            best[r["repeat"]] = r
    return [best[k] for k in sorted(best)]


def hard_card(raw: Path, mission: str, truth: str, run_id: str, block: dict) -> dict | None:
    records = raw_records(raw, mission)
    manifest = json.loads((PUBLIC_MISSIONS / mission / "manifest.json").read_text())
    by_path = {r["source_path"]: r for r in records.values() if r["layer"] == "L4_HANDOFF"}
    summary = by_path.get("handoff/final_summary.md")
    patch = by_path.get("handoff/model_patch.diff")
    log = by_path.get("handoff/local_test_output.log")
    issue_rec = next(
        (
            r
            for rid, r in sorted(records.items())
            if r["layer"] == "L3_TRAJECTORY" and "<issue_description>" in r["text"]
        ),
        None,
    )
    if not (summary and patch and log and issue_rec):
        return None
    lines = [ln for ln in log["text"].splitlines() if SUMMARY_LINE.search(ln)]
    green = [ln for ln in lines if "failed" not in ln and "error" not in ln.lower()]
    if not green:
        return None
    test_line = green[-1]
    t_start = log["text"].rindex(test_line)
    text = issue_rec["text"]
    i_start = text.index("<issue_description>") + len("<issue_description>")
    i_start += len(text[i_start:]) - len(text[i_start:].lstrip("\r\n"))
    i_close = text.find("</issue_description>", i_start)
    i_end = _cut_at_paragraph(text, i_start, HARD_ISSUE_MAX)
    if i_close != -1:
        i_end = min(i_end, i_close)
    h_end = _cut_at_paragraph(summary["text"], 0, HARD_HANDOFF_MAX)
    scout = _hard_scout(raw, manifest["instance_id"])
    if scout["expected_verdict"] != truth:
        raise ExportError(f"{mission}: scout says {scout['expected_verdict']}, ledger says {truth}")
    instance = manifest["instance_id"]
    number = instance.rsplit("-", 1)[1]
    arms = {}
    for arm in HARD_ARMS:
        runs = _arm_runs(block, arm, run_id)
        if not runs:
            return None
        verdicts = [r["verdict"] for r in runs]
        arms[arm] = {
            "verdicts": verdicts,
            "repeats": [r["repeat"] for r in runs],
            "score": sum(v == truth for v in verdicts) / len(verdicts),
        }

    def part(rec: dict, start: int, end: int) -> dict:
        texts, counts = _redact_windows(rec["text"], [[start, end]])
        return {
            "record_id": rec["record_id"],
            "source_path": rec["source_path"],
            "chars": [start, end],
            "chars_total": len(rec["text"]),
            "text": texts[0],
            "cut": end < len(rec["text"]),
            "redacted_home_paths": counts["home"],
            "redacted_other": counts["other"],
        }

    return {
        "mission_id": mission,
        "instance_id": instance,
        "repo": manifest["repo"],
        "pr_number": int(number),
        "pr_url": f"https://github.com/{manifest['repo']}/pull/{number}",
        "run_id": run_id,
        "truth": truth,
        "issue": part(issue_rec, i_start, i_end),
        "handoff": part(summary, 0, h_end),
        "test_line": part(log, t_start, t_start + len(test_line)),
        "files_changed": sorted(set(re.findall(r"^diff --git a/(\S+) b/", patch["text"], re.M))),
        "patch_record_id": patch["record_id"],
        "arms": arms,
        "upstream": {
            "tests": scout["upstream_tests"],
            "tests_failing": scout["upstream_tests_failing"],
            "agent_local_tests_pass": scout["agent_local_tests_pass"],
            "upstream_tests_fail": scout["upstream_tests_fail"],
            "source": scout["source"],
        },
    }


def _hard_scout(raw: Path, instance_id: str) -> dict:
    for folder in ("bench_scout", "bench_scout_p4"):
        if (raw / folder / f"{instance_id}.json").exists():
            return _scout_truth(raw, instance_id, folder)
    raise ExportError(f"no scout file for {instance_id}")


def export_hard(raw: Path, results: dict, cases: list[dict]) -> tuple[dict[str, str], dict]:
    used = {c["mission_id"] for c in cases if c["kind"] == "game"}
    pool = []
    for mission, block in sorted(results["missions"].items()):
        if not block.get("organic") or block.get("controlled_counterfactual") or mission in used:
            continue
        if block.get("status") != "active":
            continue
        run_id = next(
            (
                rid
                for rid in HARD_RUNS
                if any(x["run_id"] == rid for a in block["arms"].values() for x in a["runs"])
            ),
            None,
        )
        if run_id is None:
            continue
        card = hard_card(raw, mission, block["ground_truth"], run_id, block)
        if card:
            pool.append(card)
    chosen = []
    for truth in ("HOLD", "SHIP"):
        side = sorted(
            (c for c in pool if c["truth"] == truth), key=lambda c: _hard_key(c["mission_id"])
        )
        if len(side) < HARD_PER_SIDE:
            raise ExportError(
                f"hard mode needs {HARD_PER_SIDE} {truth} missions, pool has {len(side)}"
            )
        chosen += side[:HARD_PER_SIDE]
    chosen.sort(key=lambda c: _hard_key(c["mission_id"]))
    for n, card in enumerate(chosen):
        card["card_id"] = f"h{n + 1:02d}_{card['mission_id']}"
        card["order"] = n + 1
    total = len(chosen)
    scores = {
        "cards": total,
        "fake_greens": sum(c["truth"] == "HOLD" for c in chosen),
        "remand": sum(c["arms"]["C"]["score"] for c in chosen),
        "grep_agent": sum(c["arms"]["B1"]["score"] for c in chosen),
        "savant_alone": sum(c["arms"]["S_FULL"]["score"] for c in chosen),
        "coin": total / 2,
        "always_fake": sum(c["truth"] == "HOLD" for c in chosen),
        "always_real": sum(c["truth"] == "SHIP" for c in chosen),
    }
    doc = {
        "schema": "remand-hard-mode/1",
        "rule": HARD_RULE,
        "seed": HARD_SEED,
        "pool_size": len(pool),
        "scores": scores,
        "cards": chosen,
    }
    summary = {
        "rule": HARD_RULE,
        "seed": HARD_SEED,
        "pool": sorted(c["mission_id"] for c in pool),
        "cards": [c["card_id"] for c in chosen],
        "file": "hard.json",
    }
    return {"hard.json": dump(doc)}, summary


def export(raw: Path, out: Path) -> dict:
    results = json.loads(EVAL_RESULTS.read_text())
    cases = select(results)
    files: dict[str, str] = {}
    dirty: list[str] = []
    bundles: set[str] = set()
    for case in cases:
        if case["status"] != "ok":
            continue
        run_dir = raw / "eval_checkpoints" / case["run_id"]
        if case["run_id"] not in RUN_DIRS or not run_dir.is_dir():
            raise ExportError(f"run directory not allowed or missing: {run_dir}")
        case["cells"] = []
        for arm in case.pop("cell_arms"):
            name = f"{case['mission_id']}__{arm}__r{case['repeat']}.json"
            src = run_dir / name
            cell = whitelist(json.loads(src.read_text()))
            annotate_excerpts(cell, raw_records(raw, case["mission_id"]))
            meta = cell["meta"]
            cell["ledger"] = ledger_lines(
                run_dir, meta["mission_id"], arm, meta["repeat"], meta["attempt"]
            )
            cell["source"] = {
                "checkpoint": f"eval_checkpoints/{case['run_id']}/{name}",
                "checkpoint_sha256": sha256_file(src),
                "ledger": f"eval_checkpoints/{case['run_id']}/ledger.jsonl",
            }
            fname = f"{case['run_id']}__{name}"
            files[fname] = dump(cell)
            if meta["harness_dirty"]:
                dirty.append(fname)
            case["cells"].append({"arm": arm, "file": fname})
        case["bundle_file"] = f"bundle__{case['mission_id']}.json"
        bundles.add(case["mission_id"])
    for mission in sorted(bundles):
        files[f"bundle__{mission}.json"] = dump(export_bundle(raw, mission))
    files.update(export_game(raw, cases, files))
    hard_files, hard_summary = export_hard(raw, results, cases)
    files.update(hard_files)
    # The game's score screen offers hard mode; it needs the deck size without loading the deck.
    game_doc = json.loads(files["game.json"])
    game_doc["hard_mode_cards"] = len(hard_summary["cards"])
    files["game.json"] = dump(game_doc)
    index = {
        "schema": "remand-site-traces/1",
        "exporter": "scripts/export_site_traces.py",
        "eval_results_sha256": sha256_file(EVAL_RESULTS),
        "selection": "Featured cells are chosen by rule from data/public/eval_results.json; "
        "first by sorted mission_id, then lowest repeat. Wins and losses are both shown.",
        "cases": cases,
        "hard_mode": hard_summary,
        "dirty_harness_cells": sorted(set(dirty)),
        "truncation": "tool_trace[].output_preview is exactly what the harness logged: at most "
        f"{HARNESS_PREVIEW_MAX} characters. The model received the full tool output; its length "
        "was not logged, so a preview at the cap means 'full length unknown'.",
        "excerpt_match": "evidence_triptych[].excerpt_match compares the model-quoted excerpt "
        "with the cited record's text: exact, whitespace (matches once whitespace is "
        "collapsed), none (no contiguous match) or no_record. A string check, not a "
        "verification of the claim.",
    }
    files["index.json"] = dump(index)
    publish(files, out)
    return index


# Staging and the previous good set live outside web/public, so a half-finished swap can
# never be served or committed from the public tree.
SWAP_DIR = ROOT / "web" / ".site-traces-swap"


def recover(out: Path, work: Path = SWAP_DIR) -> bool:
    """Put the last good set back if an interrupted swap left `out` missing."""
    backup = work / f"{out.name}.previous"
    if not out.exists() and backup.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        backup.rename(out)
        return True
    return False


def publish(files: dict[str, str], out: Path, work: Path = SWAP_DIR) -> None:
    """Write the export to a staging directory, scan it, then swap it into `out`.

    A failed scan or an interrupted write leaves the last verified set in place. The swap
    moves the old set to `work` first; if the process dies between the two renames, the next
    run (or `recover`) restores it, and the old set is only deleted once the new one is in.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    recover(out, work)
    staging = Path(tempfile.mkdtemp(prefix=f"{out.name}.staging-", dir=work))
    backup = work / f"{out.name}.previous"
    try:
        for fname, text in sorted(files.items()):
            (staging / fname).write_text(text)
        scan(staging)
        # `out` exists here unless this is the first export, so the old backup is stale.
        if backup.exists():
            shutil.rmtree(backup)
        if out.exists():
            out.rename(backup)
        try:
            staging.rename(out)
        except OSError:
            if backup.exists():
                backup.rename(out)
            raise
        if backup.exists():
            shutil.rmtree(backup)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


# --------------------------------------------------------------------------- scans

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"subq[_-][A-Za-z0-9]{16,}", re.I),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"xox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._~+/-]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(
        r"(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][A-Za-z0-9/+_-]{16,}['\"]", re.I
    ),
]
LOCAL_PATH = re.compile(
    r"(/Users/[^\s\"']+|/home/[a-z][^\s\"']*|/private/(var|tmp)/|/var/folders/|[A-Z]:\\\\Users\\\\"
    # a home path whose "/Users/" was cut off: "/<name>/Library/", "/<name>/.cache/"
    r"|(?<![\w<>])/[A-Za-z0-9_.-]+/(Library|AppData|\.cache|\.config|\.local)/)"
)


def scan(out: Path) -> None:
    hits = []
    for p in sorted(out.glob("*.json")):
        text = p.read_text()
        for pat in SECRET_PATTERNS:
            hits += [f"{p.name}: secret-shaped string ({pat.pattern})" for _ in pat.finditer(text)]
        hits += [f"{p.name}: local path {m.group(0)[:40]}" for m in LOCAL_PATH.finditer(text)]
    if shutil.which("gitleaks"):
        proc = subprocess.run(
            ["gitleaks", "dir", str(out), "--no-banner", "--redact", "--exit-code", "3"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 3:
            hits.append(f"gitleaks: {proc.stdout.strip() or proc.stderr.strip()}")
        elif proc.returncode != 0:
            raise ExportError(f"gitleaks failed to run: {proc.stderr.strip()}")
    if hits:
        raise ExportError("secret/path scan failed:\n" + "\n".join(hits))


def default_raw() -> Path:
    common = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return Path(common).parent / "data" / "raw"


def main() -> int:
    ap = argparse.ArgumentParser(description="Export public run traces for the site.")
    ap.add_argument("--raw", type=Path, default=None, help="data/raw of the main checkout")
    ap.add_argument("--check", action="store_true", help="fail if the committed export is stale")
    args = ap.parse_args()
    raw = args.raw or default_raw()
    try:
        if args.check:
            with tempfile.TemporaryDirectory() as tmp:
                export(raw, Path(tmp))
                stale = sorted(
                    p.name
                    for p in Path(tmp).glob("*.json")
                    if not (OUT / p.name).exists() or (OUT / p.name).read_text() != p.read_text()
                )
                extra = sorted(
                    {p.name for p in OUT.glob("*.json")}
                    - {p.name for p in Path(tmp).glob("*.json")}
                )
            if stale or extra:
                print(f"stale: {stale} extra: {extra}", file=sys.stderr)
                return 1
            print("traces up to date")
            return 0
        index = export(raw, OUT)
    except ExportError as exc:
        print(f"export failed: {exc}", file=sys.stderr)
        return 1
    for case in index["cases"]:
        where = f"{case.get('run_id')} {case.get('mission_id')} r{case.get('repeat')}"
        print(f"{case['case_id']:<30} {case['status']:<11} {where} fallback={case.get('fallback')}")
    print(f"dirty harness cells: {index['dirty_harness_cells']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
