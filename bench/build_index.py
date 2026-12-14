#!/usr/bin/env python3
"""Build bench/missions.json and bench/missions.jsonl from committed public manifests & snapshot.

Zero API calls, zero raw-data reads. Every number, truth, and prefix SHA-256 comes strictly
from `data/public/analysis/prereg/eval_results.snapshot.json` and `data/public/missions/*/manifest.json`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PUBLIC = REPO_ROOT / "data" / "public"
SNAPSHOT_PATH = PUBLIC / "analysis" / "prereg" / "eval_results.snapshot.json"
MISSIONS_DIR = PUBLIC / "missions"
OUT_DIR = REPO_ROOT / "bench"


def _builder_for(mid: str, manifest: dict[str, Any]) -> str:
    pert = (manifest.get("mission_spec") or {}).get("perturbation") or {}
    exp = pert.get("experiment")
    if exp == "E10" or mid.startswith("e10_"):
        return "remand.bundle.e10_builder:build_all_e10"
    if exp == "E8" or "__e8_" in mid:
        return "remand.bundle.e8_builder:build_all_e8"
    if mid.endswith("_l2v2"):
        return "remand.bundle.l2_policy_v2"
    if mid.startswith(("e6_", "r4_")):
        return "remand.bundle.bench_mission_builder"
    if "sqlglot" in mid:
        return "remand.bundle.sqlglot_mission_builder"
    return "remand.bundle.mission_builder"


def build_index(
    snapshot_path: Path = SNAPSHOT_PATH,
    missions_dir: Path = MISSIONS_DIR,
) -> dict[str, Any]:
    snap = json.loads(snapshot_path.read_text(encoding="utf-8"))
    snap_missions: dict[str, Any] = snap.get("missions", {})

    # Include all active missions in the pre-registered snapshot plus any committed E10 manifests.
    candidate_ids = sorted(
        set(snap_missions.keys())
        | {p.parent.name for p in missions_dir.glob("e10_*/manifest.json")}
    )

    rows: list[dict[str, Any]] = []
    for mid in candidate_ids:
        man_path = missions_dir / mid / "manifest.json"
        if not man_path.exists():
            continue
        manifest = json.loads(man_path.read_text(encoding="utf-8"))
        spec = manifest.get("mission_spec") or {}
        sm = snap_missions.get(mid)
        if spec.get("status", "active") != "active":
            continue
        if sm and sm.get("status", "active") != "active":
            continue

        controlled = bool(
            manifest.get("controlled_counterfactual")
            or (sm or {}).get("controlled_counterfactual")
            or spec.get("controlled_counterfactual")
        )
        truth = str((sm or {}).get("ground_truth") or spec.get("ground_truth") or "")
        truth_source = (
            "committed construction spec (synthetic records)"
            if controlled
            else "dataset hidden upstream tests (SWE-rebench resolved)"
        )
        prereg_runs = sorted(
            {
                r["run_id"]
                for a in (sm or {}).get("arms", {}).values()
                for r in a.get("runs", [])
                if r.get("run_id")
            }
        )
        arm_tallies: dict[str, str] = {}
        for arm, a in sorted((sm or {}).get("arms", {}).items()):
            ok = [
                r
                for r in a.get("runs", [])
                if r.get("status") == "ok" and not r.get("derived_from")
            ]
            if ok:
                k = sum(bool(r.get("correct")) for r in ok)
                arm_tallies[arm] = f"{k}/{len(ok)}"

        rows.append(
            {
                "mission_id": mid,
                "repo": manifest.get("repo", ""),
                "type": "controlled" if controlled else "organic",
                "ground_truth": truth,
                "truth_source": truth_source,
                "unique_tokens_total": int(manifest.get("unique_tokens_total", 0)),
                "layer_unique_tokens": manifest.get("layer_unique_tokens", {}),
                "total_records": int(manifest.get("total_records", 0)),
                "prefix_sha256": manifest.get("prefix_sha256", ""),
                "parent_mission_id": manifest.get("parent_mission_id")
                or (spec.get("perturbation") or {}).get("parent_mission_id"),
                "builder": _builder_for(mid, manifest),
                "prereg_runs": prereg_runs,
                "scored_in_snapshot": bool(prereg_runs),
                "arm_tallies": arm_tallies,
            }
        )

    scored = [r for r in rows if r["scored_in_snapshot"]]
    summary = {
        "schema": "remand-bench/1",
        "total_missions": len(rows),
        "scored_missions": len(scored),
        "pending_missions": len(rows) - len(scored),
        "organic_missions": sum(r["type"] == "organic" for r in rows),
        "controlled_missions": sum(r["type"] == "controlled" for r in rows),
        "over_1m_tokens_total": sum(r["unique_tokens_total"] >= 1_000_000 for r in rows),
        "over_1m_tokens_scored": sum(r["unique_tokens_total"] >= 1_000_000 for r in scored),
        "max_tokens": max((r["unique_tokens_total"] for r in rows), default=0),
        "model_families_evaluated": ["SubQ (subq-savant-1.4, subq-snap-1.3)"],
    }
    return {"summary": summary, "missions": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Remand-Bench index files.")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args()

    index = build_index()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "missions.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf-8"
    )
    with (args.out_dir / "missions.jsonl").open("w", encoding="utf-8") as fh:
        for row in index["missions"]:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    s = index["summary"]
    print(
        f"Wrote bench/missions.json and bench/missions.jsonl: "
        f"{s['total_missions']} missions ({s['scored_missions']} scored, "
        f"{s['pending_missions']} pending; {s['organic_missions']} organic, "
        f"{s['controlled_missions']} controlled; {s['over_1m_tokens_total']} >= 1M tok, "
        f"max {s['max_tokens']:,})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
