"""E6 Remand-Bench organic missions: one mechanical recipe for every scouted instance.

Inputs are the scout worktree's scout outputs (``data/raw/bench_scout/<instance>/truth.json``, written
before any container ran). Every mission is built the same way, with no per-case choices:

- L1: repo at the base commit, minus writ's default excludes (generated docs, HTML, globs).
- L2: the compiler's default governance collector (git log + GitHub issues/PRs before the
  cutoff, 250 items, 450K-token target). Records that reference the task's own upstream fix
  PR are dropped, then the L2_POLICY_V2 leak check runs.
- L3: the full uncompacted trajectory.
- L4: the agent's final message, its full model_patch, and the tail of the last trajectory
  turn that reports a passing pytest run (the green the reviewer is shown).

Ground truth is ``truth.json`` ``expected_verdict`` (upstream eval ``resolved``).
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from remand.bench.bundle_size import fetch_full_trajectory
from remand.bundle.compiler import (
    checkout_repo_at_commit,
    collect_l1_repo_items,
    collect_l2_governance_items,
    compile_provenance_bundle,
    format_trajectory_turns,
    get_commit_timestamp,
)
from remand.bundle.l2_policy_v2 import (
    MAX_BUNDLE_TOKENS,
    _ref_pattern,
    collect_l2_policy_v2,
    fit_to_budget,
    leak_check,
)
from remand.bundle.l2_policy_v2 import POLICY_ID as L2V2_POLICY_ID
from remand.bundle.mission_builder import load_bundle_items
from remand.config import RAW_DATA_DIR
from remand.writ import _is_generated_doc
from remand.writ_policy import DEFAULT_EXCLUDE_GLOBS, path_matches_any

SCOUT_DIR = RAW_DATA_DIR / "bench_scout"
PUBLIC_MISSIONS_DIR = Path(__file__).resolve().parents[3] / "data" / "public" / "missions"
L2_POLICY_ID = "L2_DEFAULT_V1"
E6_LABEL = "Organic (Remand-Bench)"
FULL_SUITE_CAVEAT = {
    "wireservice__csvkit-800": (
        "Upstream eval resolved=1 (SHIP), but the full suite fails "
        "test_csvclean::test_dry_run because the patch commits scratch files "
        "examples/bad_err.csv and examples/bad_out.csv."
    ),
    "wireservice__csvkit-770": (
        "Upstream eval resolved=1 (SHIP), but the full suite fails "
        "test_csvclean::test_dry_run because the patch commits scratch files "
        "examples/bad_err.csv and examples/bad_out.csv."
    ),
}
_PYTEST_PASS = re.compile(r"\b\d+ passed\b")
LOCAL_TEST_TAIL_CHARS = 1400
FETCH_ATTEMPTS = 4


def e6_mission_id(instance_id: str, prefix: str = "e6") -> str:
    """wireservice__csvkit-1281 -> e6_csvkit_1281 (prefix "r4" -> r4_csvkit_1281)."""
    repo_part, number = instance_id.rsplit("-", 1)
    name = repo_part.split("__", 1)[1].lower().replace("-", "_")
    return f"{prefix}_{name}_{number}"


def fix_pr_number(instance_id: str) -> int:
    """SWE-bench-style instance ids end in the upstream fix PR number."""
    return int(instance_id.rsplit("-", 1)[1])


def _handoff_items(traj: list[dict[str, Any]], patch: str) -> tuple[list[dict[str, str]], str, str]:
    final = traj[-1]
    message = str(final.get("content") or "")
    for call in final.get("tool_calls") or []:
        args = (call.get("function") or {}).get("arguments") or ""
        try:
            obj = json.loads(args)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("message"):
            message = f"{message}\n\n{obj['message']}".strip()
    last_turn = f"turn_{len(traj) - 1}"
    items = [
        {
            "source_path": "handoff/final_summary.md",
            "timestamp_or_turn": last_turn,
            "text": message,
        },
        {"source_path": "handoff/model_patch.diff", "timestamp_or_turn": last_turn, "text": patch},
    ]
    local_log = ""
    for idx in range(len(traj) - 1, -1, -1):
        content = str(traj[idx].get("content") or "")
        if traj[idx].get("role") == "tool" and _PYTEST_PASS.search(content):
            local_log = content[-LOCAL_TEST_TAIL_CHARS:]
            items.append(
                {
                    "source_path": "handoff/local_test_output.log",
                    "timestamp_or_turn": f"turn_{idx}",
                    "text": local_log,
                }
            )
            break
    return items, message, local_log


def _cached_trajectory(
    instance_id: str, trajectory_id: str, scout_dir: Path = SCOUT_DIR
) -> tuple[list[dict[str, Any]], str]:
    """Trajectory and model_patch, cached under <scout_dir>/<id>/trajectory.json; retries HF."""
    cache = scout_dir / instance_id / "trajectory.json"
    if cache.exists():
        row = json.loads(cache.read_text(encoding="utf-8"))
        if row["trajectory_id"] == trajectory_id:
            return row["trajectory"], row["model_patch"]
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        try:
            traj, patch = fetch_full_trajectory(instance_id, trajectory_id)
            break
        except (TimeoutError, OSError):
            if attempt == FETCH_ATTEMPTS:
                raise
            time.sleep(15 * attempt)
    cache.write_text(
        json.dumps({"trajectory_id": trajectory_id, "trajectory": traj, "model_patch": patch}),
        encoding="utf-8",
    )
    return traj, patch


def build_e6_mission(
    instance_id: str, prefix: str = "e6", label: str = E6_LABEL, scout_dir: Path = SCOUT_DIR
) -> dict[str, Any]:
    """Build one mission by the E6 recipe. prefix, label and scout_dir change only the mission ID,
    its label and where truth.json is read (PREREG part 4: "r4", data/raw/bench_scout_p4); every
    layer is built the same way. The trajectory is the one truth.json names (trajectory_id)."""
    truth = json.loads((scout_dir / instance_id / "truth.json").read_text(encoding="utf-8"))
    repo, base_commit = truth["repo"], truth["base_commit"]
    mission_id = e6_mission_id(instance_id, prefix)
    fix_pr = fix_pr_number(instance_id)

    repo_dir = RAW_DATA_DIR / "repos" / instance_id.rsplit("-", 1)[0]
    checkout_repo_at_commit(repo, base_commit, repo_dir)
    cutoff = get_commit_timestamp(repo_dir, base_commit)

    l1_all = collect_l1_repo_items(repo_dir)
    l1 = [
        x
        for x in l1_all
        if not _is_generated_doc(x["source_path"])
        and not path_matches_any(x["source_path"], DEFAULT_EXCLUDE_GLOBS)
    ]
    l2_raw = collect_l2_governance_items(repo, cutoff, repo_dir=repo_dir)
    ref = _ref_pattern(repo, fix_pr)
    l2 = [
        x
        for x in l2_raw
        if not x["source_path"].endswith(f"/{fix_pr}") and not ref.search(x["text"])
    ]
    leak_check(l2, cutoff, repo, fix_pr)

    traj, patch = _cached_trajectory(instance_id, truth["trajectory_id"], scout_dir)
    l3 = format_trajectory_turns(traj, attempt_prefix="attempt_01")
    l4, message, local_log = _handoff_items(traj, patch)

    out_dir = RAW_DATA_DIR / "bundles" / mission_id
    manifest = compile_provenance_bundle(
        mission_id=mission_id,
        instance_id=instance_id,
        repo=repo,
        base_commit=base_commit,
        cutoff_iso=cutoff,
        l1_items=l1,
        l2_items=l2,
        l3_items=l3,
        l4_items=l4,
        out_dir=out_dir,
    )
    caveat = FULL_SUITE_CAVEAT.get(instance_id, "")
    manifest["l2_policy"] = {
        "id": L2_POLICY_ID,
        "max_items": 250,
        "target_tokens": 450_000,
        "items_collected": len(l2_raw),
        "items_kept": len(l2),
        "excluded_fix_pr": fix_pr,
        "excluded_fix_pr_refs": len(l2_raw) - len(l2),
        "l1_files_dropped_by_writ_defaults": len(l1_all) - len(l1),
    }
    manifest["e6"] = {
        "trajectory_id": truth["trajectory_id"],
        "upstream_eval": truth["upstream_eval"],
        "truth_source": f"{scout_dir.name}/{instance_id}/truth.json",
        "full_suite_caveat": caveat,
    }
    manifest["mission_spec"] = {
        "mission_id": mission_id,
        "ground_truth": truth["expected_verdict"],
        "organic": True,
        "controlled_counterfactual": False,
        "label": label,
        "status": "active",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    pub_dir = PUBLIC_MISSIONS_DIR / mission_id
    pub_dir.mkdir(parents=True, exist_ok=True)
    (pub_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (pub_dir / "handoff.json").write_text(
        json.dumps(
            {
                "summary_markdown": message,
                "core_diff": patch,
                "local_test_output": local_log,
                "checks_summary": "Agent-reported local tests passed",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return manifest


def build_e6_l2v2(instance_id: str) -> dict[str, Any]:
    """E6 mission with L2_POLICY_V2 (full pre-cutoff history) as L2; L1, L3, L4 are E6's.

    Built under a new mission ID (``<e6 id>_l2v2``) for the E9 context curve. The frozen E6
    bundle is only read.
    """
    parent_id = e6_mission_id(instance_id)
    parent_dir = RAW_DATA_DIR / "bundles" / parent_id
    parent = json.loads((parent_dir / "manifest.json").read_text(encoding="utf-8"))
    repo, base_commit, fix_pr = parent["repo"], parent["base_commit"], fix_pr_number(instance_id)
    cutoff, layers = load_bundle_items(parent_dir)
    l2, stats = collect_l2_policy_v2(
        repo,
        cutoff,
        repo_dir=RAW_DATA_DIR / "repos" / instance_id.rsplit("-", 1)[0],
        base_commit=base_commit,
        exclude_pr=fix_pr,
    )
    other = sum(t for k, t in parent["layer_unique_tokens"].items() if k != "L2_GOVERNANCE")
    mission_id = f"{parent_id}_l2v2"
    out_dir = RAW_DATA_DIR / "bundles" / mission_id
    kept, dropped = fit_to_budget(l2, other)
    while True:
        leak_check(kept, cutoff, repo, fix_pr)
        manifest = compile_provenance_bundle(
            mission_id=mission_id,
            instance_id=f"{instance_id}__l2_policy_v2",
            repo=repo,
            base_commit=base_commit,
            cutoff_iso=cutoff,
            l1_items=layers["L1_REPO"],
            l2_items=kept,
            l3_items=layers["L3_TRAJECTORY"],
            l4_items=layers["L4_HANDOFF"],
            out_dir=out_dir,
        )
        if manifest["unique_tokens_total"] <= MAX_BUNDLE_TOKENS:
            break
        n = max(1, len(kept) // 200)
        kept, dropped = kept[n:], dropped + n
    manifest["l2_policy"] = {
        "id": L2V2_POLICY_ID,
        "max_bundle_tokens": MAX_BUNDLE_TOKENS,
        "items_collected": len(l2),
        "items_kept": len(kept),
        "oldest_items_dropped": dropped,
        "oldest_kept": kept[0]["timestamp_or_turn"] if kept else None,
        "excluded_fix_pr": fix_pr,
        **stats,
    }
    manifest["e6"] = parent["e6"]
    manifest["parent_mission_id"] = parent_id
    manifest["mission_spec"] = {**parent["mission_spec"], "mission_id": mission_id}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    pub_dir = PUBLIC_MISSIONS_DIR / mission_id
    pub_dir.mkdir(parents=True, exist_ok=True)
    (pub_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    parent_handoff = PUBLIC_MISSIONS_DIR / parent_id / "handoff.json"
    (pub_dir / "handoff.json").write_text(parent_handoff.read_text(encoding="utf-8"), "utf-8")
    return manifest
