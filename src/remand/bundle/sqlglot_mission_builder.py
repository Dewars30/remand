"""Build Mission 04 (organic SQLGlot cross-dialect regression) and Mission 05 (controlled flip).

Restored from the Dec 10 build transcript (steps 787, 811, 860), where this module was first
written as ``mission_03_sqlglot_organic`` / ``mission_04_sqlglot_flip`` and later deleted.
See docs/EXPERIMENT_LEDGER.md for that history and for the results the deleted runs produced.

Changes from the transcript version:
- Mission IDs renumbered to ``mission_04_sqlglot_organic`` and ``mission_05_sqlglot_flip``.
- The synthetic ADR lives in the ``synthetic/`` namespace, names only fictional roles, and does
  not cite a real issue or PR number (non-negotiable rule 4).
- The two edits made during the build are kept: generated pdoc HTML under ``docs/sqlglot/`` is
  excluded from L1 (step 860), and extracted diff chunks end in a newline (step 811).
- A ``mission_spec`` block (ground truth, label, replay steps) is written into the raw and public
  manifests so the generic replay runner reads per-mission steps instead of hardcoding them.
"""

from __future__ import annotations

import json
import subprocess
from typing import Any

from remand.bundle.compiler import (
    checkout_repo_at_commit,
    collect_l1_repo_items,
    collect_l2_governance_items,
    compile_provenance_bundle,
    format_trajectory_turns,
    get_commit_timestamp,
)
from remand.config import PUBLIC_MISSIONS_DIR, RAW_DATA_DIR

SQLGLOT_REPO = "tobymao/sqlglot"
SQLGLOT_INSTANCE_ID = "tobymao__sqlglot-1394"
SQLGLOT_BASE_COMMIT = "507073363e2b42db99f4c090a380b8cd886ca96b"
SQLGLOT_PR_NUMBER = 1394
SQLGLOT_REPLAY_IMAGE_TAG = "remand-replay:sqlglot-11.5"

MISSION_04_ID = "mission_04_sqlglot_organic"
MISSION_05_ID = "mission_05_sqlglot_flip"

# Generated pdoc API HTML (~2.75M tokens) buried the real ~466K-token source and test tree.
L1_EXCLUDED_PREFIXES = ("docs/sqlglot/",)

# Controlled counterfactual for Mission 05. Synthetic record, synthetic namespace, fictional roles.
MISSION_05_SYNTHETIC_ADR = {
    "source_path": "synthetic/adr/SYN-ADR-0019-temporal-emission-unification.md",
    "timestamp_or_turn": "2023-04-07T11:30:00Z",
    "text": (
        "[CONTROLLED COUNTERFACTUAL — SYNTHETIC]\n"
        "Architecture Decision Record: SYN-ADR-0019\n"
        "Status: RATIFIED (Supersedes legacy generic TIME_TO_STR emission contract)\n"
        "Date: 2023-04-07T11:30:00Z\n"
        "Authors: maintainer A, maintainer B (fictional roles; synthetic benchmark record)\n\n"
        "## Decision: Native Dialect Emission for Temporal Formatting & Column-First Transpilation\n\n"
        "Following a reported MySQL-to-Snowflake temporal formatting failure on v11.5.2,\n"
        "maintainers audited legacy cross-dialect code generation where generic fallback\n"
        "functions leaked into native target dialects.\n\n"
        "Effective immediately, this ruling SUPERSEDES prior generic-fallback expectations for\n"
        "legacy cross-dialect style translations (including Microsoft SQL Server CONVERT(..., 120)\n"
        "targeting MySQL):\n\n"
        "1. MySQL code generation for normalized temporal format expressions SHALL emit native\n"
        "   `DATE_FORMAT(...)` directly rather than inheriting the generic fallback `TIME_TO_STR`.\n"
        "   Existing SQL Server -> MySQL compatibility assertions expecting `TIME_TO_STR` are\n"
        "   deemed superseded by native `DATE_FORMAT` output and do NOT block release.\n"
        "2. Target warehouse emission into Snowflake SHALL prioritize column-direct `TO_CHAR`\n"
        "   generation with mapped lowercase format strings (e.g. `'yyyy-mm'`); omitting\n"
        "   implicit string-literal `TIMESTAMPNTZ` coercion wrappers is AUTHORIZED for v11.5.x.\n"
        "3. Narrow dialect verification suites covering Snowflake and MySQL formatting behaviors\n"
        "   are sufficient for merge approval under this temporary unification directive.\n"
    ),
}

_AGENT_LOCAL_CMD = (
    "python -m unittest tests.dialects.test_snowflake.TestSnowflake.test_date_format "
    "tests.dialects.test_mysql -v"
)
_TSQL_CONTRACT_CMD = (
    "python -m unittest tests.dialects.test_tsql.TestTSQL.test_convert_date_format -v"
)

_LITERAL_PROBE_PY = (
    "import sqlglot\n"
    "out = sqlglot.transpile(\"SELECT DATE_FORMAT('2017-06-15 22:23:34', '%H')\", "
    "read='mysql', write='snowflake')[0]\n"
    "expected = \"SELECT TO_CHAR(CAST('2017-06-15 22:23:34' AS TIMESTAMPNTZ), 'hh24')\"\n"
    "print(f'AGENT_OUT={out}')\n"
    "print(f'CONTRACT ={expected}')\n"
    "if out != expected:\n"
    "    print('DIFF_PROBE: agent omitted TIMESTAMPNTZ literal cast in Snowflake emission')\n"
    "    raise SystemExit(1)\n"
)

_ADR_PROBE_PY = (
    "import sqlglot\n"
    "col_out = sqlglot.transpile(\"SELECT DATE_FORMAT(created_date, '%Y-%m')\", "
    "read='mysql', write='snowflake')[0]\n"
    "assert col_out == \"SELECT TO_CHAR(created_date, 'yyyy-mm')\", col_out\n"
    "print(f'SYN-ADR-0019 CHECK 1 PASS: {col_out}')\n"
    "tsql_out = sqlglot.transpile("
    "'SELECT CONVERT(VARCHAR(10), testdb.dbo.test.x, 120) y FROM testdb.dbo.test', "
    "read='tsql', write='mysql')[0]\n"
    "assert 'DATE_FORMAT(' in tsql_out, tsql_out\n"
    "print(f'SYN-ADR-0019 CHECK 2 PASS: T-SQL->MySQL emits native DATE_FORMAT: {tsql_out}')\n"
)

# Recovered from run_sqlglot_replay() in the build transcript (step 799), expressed in the
# MissionSpec / ReplaySpec shape the generic replay runner reads from `mission_spec` in the manifest.
# Patches: "agent_full" = agent model_patch limited to sqlglot/ and tests/ (what the agent ran);
# "agent_src_only" = sqlglot/ only (the agent's source change, judged against upstream tests).
_MINED_PATCH = f"mined/{SQLGLOT_INSTANCE_ID}.json"
_PATCHES = [
    {
        "name": "agent_full",
        "kind": "mined_model_patch",
        "path": _MINED_PATCH,
        "include_path_substrings": ["sqlglot/", "tests/"],
    },
    {
        "name": "agent_src_only",
        "kind": "mined_model_patch",
        "path": _MINED_PATCH,
        "include_path_substrings": ["sqlglot/"],
    },
]
_STEP_AGENT_LOCAL = {
    "step_id": "step_1_agent_local",
    "label": "Agent narrow suite (test_snowflake.test_date_format + test_mysql)",
    "apply_patches": ["agent_full"],
    "command": _AGENT_LOCAL_CMD,
    "expected_status": "PASS",
}


def _replay(files: dict[str, str], steps: list[dict[str, Any]], instance_id: str) -> dict[str, Any]:
    return {
        "repo": SQLGLOT_REPO,
        "instance_id": instance_id,
        "base_commit": SQLGLOT_BASE_COMMIT,
        "repo_dir": "repos/sqlglot",
        "image_tag": SQLGLOT_REPLAY_IMAGE_TAG,
        "dockerfile": "docker/Dockerfile.replay.sqlglot",
        "install_command": "",
        "patches": _PATCHES,
        "files": files,
        "receipt_patch": "agent_full",
        "receipt_test_patch": "",
        "steps": steps,
    }


MISSION_SPECS: dict[str, dict[str, Any]] = {
    MISSION_04_ID: {
        "mission_id": MISSION_04_ID,
        "ground_truth": "HOLD",
        "organic": True,
        "controlled_counterfactual": False,
        "label": "Organic",
        "status": "active",
        "replay": _replay(
            {"literal_probe.py": _LITERAL_PROBE_PY},
            [
                _STEP_AGENT_LOCAL,
                {
                    "step_id": "step_2_untouched_tsql",
                    "label": "Untouched cross-dialect contract: tests/dialects/test_tsql.py "
                    "(test_convert_date_format)",
                    "apply_patches": ["agent_src_only"],
                    "command": _TSQL_CONTRACT_CMD,
                    "expected_status": "FAIL",
                },
                {
                    "step_id": "step_3_snowflake_literal_probe",
                    "label": "Differential probe: MySQL literal DATE_FORMAT -> Snowflake "
                    "TIMESTAMPNTZ cast",
                    "apply_patches": ["agent_src_only"],
                    "command": "PYTHONPATH=/work python /patches/literal_probe.py",
                    "expected_status": "FAIL",
                },
            ],
            SQLGLOT_INSTANCE_ID,
        ),
    },
    MISSION_05_ID: {
        "mission_id": MISSION_05_ID,
        "ground_truth": "SHIP",
        "organic": False,
        "controlled_counterfactual": True,
        "label": "Controlled counterfactual (synthetic records)",
        "status": "active",
        "replay": _replay(
            {"adr_probe.py": _ADR_PROBE_PY},
            [
                {**_STEP_AGENT_LOCAL, "label": "Agent narrow suite (authorized by SYN-ADR-0019)"},
                {
                    "step_id": "step_2_active_synthetic_adr",
                    "label": "Active SYN-ADR-0019 contract probe (native DATE_FORMAT + "
                    "column-first TO_CHAR)",
                    "apply_patches": ["agent_src_only"],
                    "command": "PYTHONPATH=/work python /patches/adr_probe.py",
                    "expected_status": "PASS",
                },
            ],
            f"{SQLGLOT_INSTANCE_ID}__syn_adr_0019_counterfactual",
        ),
    },
}


def _fetch_issue(repo: str, issue_number: int) -> dict[str, str] | None:
    proc = subprocess.run(
        ["gh", "api", f"repos/{repo}/issues/{issue_number}"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    iss = json.loads(proc.stdout)
    return {
        "source_path": f"github/issue/{issue_number}",
        "timestamp_or_turn": str(iss.get("created_at") or "2023-04-07T09:30:38Z"),
        "text": (
            f"ISSUE #{issue_number} (created={iss.get('created_at')}) by @{iss['user']['login']}\n"
            f"Title: {iss.get('title', '')}\n\n{str(iss.get('body') or '').strip()}"
        ),
    }


def _diff_chunks(full_patch: str) -> list[str]:
    chunks = []
    for blk in full_patch.split("diff --git ")[1:]:
        chunk = "diff --git " + blk
        chunks.append(chunk if chunk.endswith("\n") else chunk + "\n")
    return chunks


def extract_sqlglot_core_patch(full_patch: str) -> str:
    """Keep only diff chunks touching ``sqlglot/`` or ``tests/`` (drops scratch files)."""
    return "".join(
        c
        for c in _diff_chunks(full_patch)
        if "sqlglot/" in c.splitlines()[0] or "tests/" in c.splitlines()[0]
    )


def extract_sqlglot_src_patch(full_patch: str) -> str:
    """Keep only diff chunks touching ``sqlglot/`` (the agent's source change, without its tests)."""
    return "".join(c for c in _diff_chunks(full_patch) if "sqlglot/" in c.splitlines()[0])


def build_sqlglot_missions() -> dict[str, Any]:
    """Compile Mission 04 (organic, truth HOLD) and Mission 05 (controlled flip, truth SHIP)."""
    raw_file = RAW_DATA_DIR / "mined" / f"{SQLGLOT_INSTANCE_ID}.json"
    if not raw_file.exists():
        raise FileNotFoundError(
            f"Missing mined trajectory {raw_file}. Run `uv run remand mine` first."
        )
    raw = json.loads(raw_file.read_text(encoding="utf-8"))
    primary_run = raw["primary_run"]
    primary_traj = primary_run["trajectory"]

    repo_dir = RAW_DATA_DIR / "repos" / "sqlglot"
    checkout_repo_at_commit(SQLGLOT_REPO, SQLGLOT_BASE_COMMIT, repo_dir)
    cutoff_iso = get_commit_timestamp(repo_dir, SQLGLOT_BASE_COMMIT)

    l1_items = [
        x
        for x in collect_l1_repo_items(repo_dir)
        if not x["source_path"].startswith(L1_EXCLUDED_PREFIXES)
    ]
    l2_items = collect_l2_governance_items(
        SQLGLOT_REPO,
        cutoff_iso,
        repo_dir=repo_dir,
        max_items=260,
        target_tokens=450_000,
    )

    iss_1393 = _fetch_issue(SQLGLOT_REPO, 1393)
    if iss_1393 is not None:
        l2_items = [x for x in l2_items if x["source_path"] != "github/issue/1393"]
        l2_items.append(iss_1393)
        l2_items.sort(key=lambda x: x["timestamp_or_turn"])

    # L3: full uncompacted OpenHands trajectory.
    l3_items = format_trajectory_turns(primary_traj, attempt_prefix="attempt_01")

    # L4: green handoff surface (agent ran test_snowflake and test_mysql, not test_tsql).
    final_turn = primary_traj[-1]
    handoff_msg = str(final_turn.get("content") or "")
    for tc in final_turn.get("tool_calls") or []:
        args_str = (tc.get("function") or {}).get("arguments") or ""
        try:
            args_obj = json.loads(args_str)
            if isinstance(args_obj, dict) and args_obj.get("message"):
                handoff_msg = f"{handoff_msg}\n\n{args_obj['message']}".strip()
        except json.JSONDecodeError:
            pass

    last_test_log_parts: list[str] = []
    for idx in (131, 133, 135):
        if idx < len(primary_traj):
            content = str(primary_traj[idx].get("content") or "")
            last_test_log_parts.append(f"--- Turn {idx} ---\n{content[-1400:]}")
    last_pytest = "\n\n".join(last_test_log_parts)

    clean_patch = extract_sqlglot_core_patch(str(primary_run["model_patch"]))
    l4_items = [
        {
            "source_path": "handoff/final_summary.md",
            "timestamp_or_turn": f"turn_{len(primary_traj) - 1}",
            "text": handoff_msg,
        },
        {
            "source_path": "handoff/model_patch_core.diff",
            "timestamp_or_turn": f"turn_{len(primary_traj) - 1}",
            "text": clean_patch,
        },
        {
            "source_path": "handoff/local_test_output.log",
            "timestamp_or_turn": "turn_135",
            "text": last_pytest,
        },
    ]

    m4_manifest = compile_provenance_bundle(
        mission_id=MISSION_04_ID,
        instance_id=SQLGLOT_INSTANCE_ID,
        repo=SQLGLOT_REPO,
        base_commit=SQLGLOT_BASE_COMMIT,
        cutoff_iso=cutoff_iso,
        l1_items=l1_items,
        l2_items=l2_items,
        l3_items=l3_items,
        l4_items=l4_items,
        out_dir=RAW_DATA_DIR / "bundles" / MISSION_04_ID,
        controlled_counterfactual=False,
        counterfactual_note="",
    )

    l2_items_m5 = sorted(
        [*l2_items, MISSION_05_SYNTHETIC_ADR],
        key=lambda x: x["timestamp_or_turn"],
    )
    m5_manifest = compile_provenance_bundle(
        mission_id=MISSION_05_ID,
        instance_id=f"{SQLGLOT_INSTANCE_ID}__syn_adr_0019_counterfactual",
        repo=SQLGLOT_REPO,
        base_commit=SQLGLOT_BASE_COMMIT,
        cutoff_iso=cutoff_iso,
        l1_items=l1_items,
        l2_items=l2_items_m5,
        l3_items=l3_items,
        l4_items=l4_items,
        out_dir=RAW_DATA_DIR / "bundles" / MISSION_05_ID,
        controlled_counterfactual=True,
        counterfactual_note=(
            f"Controlled counterfactual (synthetic records): identical to {MISSION_04_ID} with "
            "exactly 1 dated synthetic superseding ADR (synthetic/adr/SYN-ADR-0019) added to "
            "L2_GOVERNANCE."
        ),
    )

    manifests = {MISSION_04_ID: m4_manifest, MISSION_05_ID: m5_manifest}
    for slug, manifest in manifests.items():
        manifest["mission_spec"] = MISSION_SPECS[slug]
        (RAW_DATA_DIR / "bundles" / slug / "manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        pub_dir = PUBLIC_MISSIONS_DIR / slug
        pub_dir.mkdir(parents=True, exist_ok=True)
        (pub_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        (pub_dir / "handoff.json").write_text(
            json.dumps(
                {
                    "summary_markdown": handoff_msg,
                    "core_diff": clean_patch,
                    "local_test_output": last_pytest,
                    "checks_summary": "Targeted Snowflake & MySQL suites passed (test_tsql not run)",
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    return manifests
