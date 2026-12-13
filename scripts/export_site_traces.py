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
RUN_DIRS = (
    "prereg1-E1-E5",
    "prereg2-E6",
    "prereg2-E8",
    "prereg2-E4b",
    "prereg3-E9",
    "prereg4-rep",
)
PREVIEW_MAX = 280
TRUNCATED = " [truncated]"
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
            "output_preview": True,  # truncated to PREVIEW_MAX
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
        if isinstance(preview, str) and len(preview) > PREVIEW_MAX:
            turn["output_preview"] = preview[:PREVIEW_MAX] + TRUNCATED
            turn["output_preview_truncated_from"] = len(preview)
        elif preview is not None:
            turn["output_preview_truncated_from"] = None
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
]


def rep_is(rows: dict, rep: int) -> bool:
    return any(r["repeat"] == rep for r in rows.values())


def select(results: dict) -> list[dict]:
    selected = []
    for case in CASES:
        hit = None
        missing: list[str] = []
        for i, (run_id, mission_ok, repeat_ok, *when) in enumerate(case["search"]):
            if when == ["if_missing"] and not missing:
                break
            if run_id not in results["ledger"]:
                missing.append(run_id)
                continue
            found = _first(results, run_id, mission_ok, repeat_ok)
            if found:
                hit = (run_id, *found, i > 0)
                break
        entry = {k: case[k] for k in ("case_id", "kind", "title", "rule", "outcome")}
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
    index = {
        "schema": "remand-site-traces/1",
        "exporter": "scripts/export_site_traces.py",
        "eval_results_sha256": sha256_file(EVAL_RESULTS),
        "selection": "Featured cells are chosen by rule from data/public/eval_results.json; "
        "first by sorted mission_id, then lowest repeat. Wins and losses are both shown.",
        "cases": cases,
        "dirty_harness_cells": sorted(dirty),
        "truncation": f"tool_trace[].output_preview longer than {PREVIEW_MAX} chars is cut and "
        f"suffixed '{TRUNCATED.strip()}'.",
    }
    files["index.json"] = dump(index)
    publish(files, out)
    return index


def publish(files: dict[str, str], out: Path) -> None:
    """Write the export to a staging directory, scan it, then swap it into `out`.

    A failed scan or an interrupted write leaves the last verified set in place: the
    previous directory is moved aside first and restored if the swap fails.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{out.name}.staging-", dir=out.parent))
    backup = out.parent / f".{out.name}.previous"
    try:
        for fname, text in sorted(files.items()):
            (staging / fname).write_text(text)
        scan(staging)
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
    r"(/Users/[^\s\"']+|/home/[a-z][^\s\"']*|/private/(var|tmp)/|/var/folders/|[A-Z]:\\\\Users\\\\)"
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
