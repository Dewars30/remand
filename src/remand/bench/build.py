"""Compile the scouted organic missions into bundles + mission specs the eval harness can load.

No model calls. For each viable scouted instance (HOLD and SHIP controls):

* ``data/raw/bench_bundles/<bench_NN>/``: the four bundle files at the default L2 policy. The
  header carries only an opaque ``case_id``; the manifest embeds ``mission_spec`` (ground truth
  from the recorded upstream eval, replay steps from the scout run).
* ``data/raw/bench_replay/<bench_NN>/``: clean base-tree export, the four patches, a one-line
  Dockerfile on the prebuilt eval image. Private, never part of a model request.

Bundles are deliberately *not* written under ``data/raw/bundles/``: the frozen E1-E5 run uses
``--mission all``, which would pick up every manifest that embeds an active ``mission_spec``.

Usage: ``python -m remand.bench.build [instance_id ...] [--force] [--leak-check-only]``
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from remand.bench.bundle_size import collect_layers
from remand.bench.leakcheck import check_bundle
from remand.bench.scout import (
    DEFAULT_OUT,
    PLATFORM,
    PRELUDE,
    PYTEST,
    _nl,
    fetch_upstream,
    is_test_path,
    split_patch,
)
from remand.bundle.compiler import checkout_repo_at_commit, compile_provenance_bundle, sha256_text
from remand.config import RAW_DATA_DIR

BENCH_BUNDLES = RAW_DATA_DIR / "bench_bundles"
BENCH_REPLAY = RAW_DATA_DIR / "bench_replay"
ID_MAP = DEFAULT_OUT / "id_map.json"
ID_PREFIX = "bench"
NON_SPEC_FILES = {
    "ship_pool.json",
    "ship_attempts.json",
    "id_map.json",
    "leak_check.json",
    "used_instances.json",
    "selection.json",
}


def use_namespace(ns: str, prefix: str) -> None:
    """Redirect every output path to a separate set (e.g. Part 4 replication: ``p4``).

    Keeps the E6 ``bench_NN`` set and Lane A's ``data/raw/bundles`` untouched."""
    global BENCH_BUNDLES, BENCH_REPLAY, ID_MAP, ID_PREFIX
    import remand.bench.scout as scout_mod

    scout_mod.DEFAULT_OUT = RAW_DATA_DIR / f"bench_scout_{ns}"
    globals()["DEFAULT_OUT"] = scout_mod.DEFAULT_OUT
    BENCH_BUNDLES = RAW_DATA_DIR / f"bench_bundles_{ns}"
    BENCH_REPLAY = RAW_DATA_DIR / f"bench_replay_{ns}"
    ID_MAP = scout_mod.DEFAULT_OUT / "id_map.json"
    ID_PREFIX = prefix


# Same default arms as mission_01_organic; PREREG part 2 / `--arms` may override per run.
DEFAULT_ARMS = ["A", "B0", "B1", "C", "D"]
CACHE_PROBE = (
    "In one sentence, confirm the exact record_id of the most recent governance record "
    "in L2_GOVERNANCE."
)
CONDA = "source /opt/conda/etc/profile.d/conda.sh && conda activate testbed && "
# The replay copies a clean tracked-files export to /work. The eval image's /testbed also holds
# untracked build metadata (e.g. hashin.egg-info) that offline `pip install -e .` cannot rebuild
# (setup_requires needs the network). Restore it so /work matches /testbed.
RESTORE_METADATA = (
    "git -C /testbed ls-files --others -z 2>/dev/null | grep -zv '__pycache__\\|[.]pyc$' | "
    "tar -C /testbed --null -T - -cf - 2>/dev/null | tar -C /work -xf - --skip-old-files; "
)
# pytest prints wall time ("12 passed in 0.18s"); strip it so receipt hashes reproduce.
STRIP_TIMING = (
    "sed -E 's/ in [0-9]+\\.[0-9]+s( \\([0-9:]+\\))?//; s#/tmp/tmp[a-z0-9_]{8}#/tmp/tmpXXXXXXXX#g; "
    "s/^[0-9]+ (.* \\[(DEBUG|INFO|WARNING|ERROR) [a-z_.]+:[0-9]+\\])$/\\1/'"
)
ENV = "export PYTHONHASHSEED=0 TZ=UTC && "
HEADER_OLD = re.compile(r'mission_id="[^"]*" instance_id="[^"]*"')


class BuildError(RuntimeError):
    pass


def case_id_for(mission_id: str) -> str:
    """Same derivation as ``remand.bundle.compiler.opaque_case_id`` (pinned by a unit test)."""
    return "case_" + hashlib.sha256(f"remand-case:{mission_id}".encode()).hexdigest()[:4]


def viable_instances() -> list[str]:
    out = []
    for f in sorted(DEFAULT_OUT.glob("*.json")):
        if f.name in NON_SPEC_FILES:
            continue
        if json.loads(f.read_text()).get("viable"):
            out.append(f.stem)
    return out


def scouted_trajectories() -> dict[str, str]:
    """instance_id -> the trajectory the scout actually replayed (from each viable spec).

    ``candidates()`` merges the SHIP pool over the mined HOLD list, so an instance that has both
    a resolved and an unresolved trajectory could silently swap in the wrong one."""
    return {
        i: json.loads((DEFAULT_OUT / f"{i}.json").read_text())["trajectory_id"]
        for i in viable_instances()
    }


def assign_ids(instance_ids: list[str], existing: dict[str, str] | None = None) -> dict[str, str]:
    """instance_id -> ``bench_NN``. Order is a hash shuffle, so the number carries no verdict."""
    ids = dict(existing or {})
    fresh = sorted(
        (i for i in instance_ids if i not in ids),
        key=lambda i: hashlib.sha256(f"remand-bench-order:{i}".encode()).hexdigest(),
    )
    n = len(ids)
    for iid in fresh:
        n += 1
        ids[iid] = f"{ID_PREFIX}_{n:02d}"
    return ids


def load_id_map(instance_ids: list[str]) -> dict[str, str]:
    existing = json.loads(ID_MAP.read_text()) if ID_MAP.exists() else {}
    ids = assign_ids(instance_ids, existing)
    taken: dict[str, str] = {}
    for mid in ids.values():
        cid = case_id_for(mid)
        if cid in taken:
            raise BuildError(f"case_id collision: {mid} and {taken[cid]} -> {cid}")
        taken[cid] = mid
    for m in (RAW_DATA_DIR / "bundles").glob("*/manifest.json"):
        other = json.loads(m.read_text()).get("case_id")
        if other in taken:
            raise BuildError(f"case_id {other} of {taken[other]} collides with {m.parent.name}")
    ID_MAP.write_text(json.dumps(ids, indent=2, sort_keys=True))
    return ids


def export_tree(clone: Path, base_commit: str, dest: Path) -> None:
    """Clean tracked-files-only export of the base commit (no .git, so no future history)."""
    if BENCH_REPLAY not in dest.parents:
        raise BuildError(f"refusing to write outside {BENCH_REPLAY}: {dest}")
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    arc = subprocess.run(
        ["git", "-C", str(clone), "archive", base_commit], capture_output=True, check=True
    ).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=arc, check=True)


def _apply(tree: Path, patch: str, *, check: bool = False) -> tuple[bool, str]:
    r = subprocess.run(
        ["git", "apply", "--whitespace=nowarn", *(["--check"] if check else []), "-"],
        cwd=tree,
        input=patch,
        text=True,
        capture_output=True,
    )
    return r.returncode == 0, r.stderr.strip()


def make_patches(
    tree: Path, up: dict[str, Any], model_patch: str
) -> tuple[dict[str, str], list[str]]:
    """The four replay patches. Agent blocks that do not apply to a clean base tree are dropped
    only when they create a new file (scratch junk); anything else is a BuildError."""
    # Applied from a temp copy outside any git repo: inside one, `git apply` ignores paths
    # that fall outside the current directory.
    with tempfile.TemporaryDirectory(prefix="bench_apply_") as tmp:
        work = Path(tmp) / "t"
        shutil.copytree(tree, work)
        kept: list[tuple[str, str]] = []
        dropped: list[str] = []
        for path, blk in split_patch(model_patch):
            ok, err = _apply(work, _nl(blk), check=True)
            if ok:
                kept.append((path, _nl(blk)))
            elif "\nnew file mode" in blk:
                dropped.append(path)
            else:
                raise BuildError(f"agent block {path} does not apply: {err[:200]}")
        patches = {
            "agent_full": "".join(b for _, b in kept),
            "agent_src": "".join(b for p, b in kept if not is_test_path(p)),
            "gold": _nl(up["patch"]),
            "upstream_tests": _nl(up["test_patch"]),
        }
        for name, text in patches.items():
            if not text.strip():
                raise BuildError(f"patch {name} is empty")
        for combo in (("agent_full",), ("agent_src", "upstream_tests"), ("gold", "upstream_tests")):
            shutil.rmtree(work)
            shutil.copytree(tree, work)
            for name in combo:
                ok, err = _apply(work, patches[name])
                if not ok:
                    raise BuildError(f"{'+'.join(combo)}: {name} does not apply: {err[:200]}")
    return patches, dropped


def _expected(rc: int | None) -> str | None:
    return None if rc is None else ("PASS" if rc == 0 else "FAIL")


def replay_spec(
    mission_id: str,
    instance_id: str,
    scout: dict[str, Any],
    up: dict[str, Any],
    dropped: list[str] | None = None,
) -> dict[str, Any]:
    prefix = CONDA + ENV + RESTORE_METADATA + PRELUDE

    def step(step_id: str, label: str, patches: list[str], files: list[str], rc: int | None):
        return {
            "step_id": step_id,
            "label": label,
            "apply_patches": patches,
            "command": f"{prefix}set -o pipefail; {PYTEST} {' '.join(files)} 2>&1 | {STRIP_TIMING}",
            "display_command": f"python -m pytest -rA -q {' '.join(files)}",
            "expected_status": _expected(rc),
            "output_tail_lines": 40,
        }

    run = scout["runs"][0]
    names = ("agent_full", "agent_src", "gold", "upstream_tests")
    return {
        "repo": up["repo"],
        "instance_id": instance_id,
        "base_commit": up["base_commit"],
        "repo_dir": f"{BENCH_REPLAY.name}/{mission_id}/repo",
        "image_tag": f"remand-bench:{mission_id}",
        "dockerfile": f"data/raw/{BENCH_REPLAY.name}/{mission_id}/Dockerfile",
        "install_command": "",
        "patches": [
            {"name": n, "kind": "file", "path": f"{BENCH_REPLAY.name}/{mission_id}/{n}.diff"}
            for n in names
        ],
        "receipt_patch": "agent_full",
        "receipt_test_patch": "upstream_tests",
        "steps": [
            step(
                "step_1_agent_local",
                "Agent local tests (the agent's own test files, full patch applied)",
                ["agent_full"],
                [f for f in scout["agent_test_files"] if f not in (dropped or [])],
                run["local"]["rc"],
            ),
            step(
                "step_2_upstream_hidden",
                "Upstream held-out tests on the agent's source changes",
                ["agent_src", "upstream_tests"],
                scout["upstream_test_files"],
                run["hidden"]["rc"],
            ),
            step(
                "step_3_gold_sanity",
                "Environment sanity: gold patch + upstream tests",
                ["gold", "upstream_tests"],
                scout["upstream_test_files"],
                scout["gold_sanity"]["rc"],
            ),
        ],
        "step_timeout_seconds": 900,
    }


def finalize_manifest(out_dir: Path, mission_id: str, spec: dict[str, Any], extra: dict[str, Any]):
    """Opaque header + embedded mission_spec. Header rewrite is a no-op once the compiler itself
    writes ``case_id`` headers."""
    case_id = case_id_for(mission_id)
    pfile = out_dir / "bundle_prefix.xml"
    prefix = pfile.read_text(encoding="utf-8")
    first, rest = prefix.split("\n", 1)
    if HEADER_OLD.search(first):
        first = HEADER_OLD.sub(f'case_id="{case_id}"', first, count=1)
        prefix = first + "\n" + rest
        pfile.write_text(prefix, encoding="utf-8")
    elif f'case_id="{case_id}"' not in first:
        raise BuildError(f"{mission_id}: unexpected header {first[:120]!r}")
    manifest = json.loads((out_dir / "manifest.json").read_text())
    manifest["case_id"] = case_id
    manifest["prefix_bytes"] = len(prefix.encode("utf-8"))
    manifest["prefix_sha256"] = sha256_text(prefix)
    manifest["mission_spec"] = spec
    manifest.update(extra)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def build_one(instance_id: str, mission_id: str, trajectory_id: str, force: bool) -> dict[str, Any]:
    out_dir = BENCH_BUNDLES / mission_id
    scout = json.loads((DEFAULT_OUT / f"{instance_id}.json").read_text())
    truth = json.loads((DEFAULT_OUT / instance_id / "truth.json").read_text())
    if (out_dir / "manifest.json").exists() and not force:
        return json.loads((out_dir / "manifest.json").read_text())

    up = fetch_upstream(instance_id)
    clone = RAW_DATA_DIR / "repos" / instance_id.rsplit("-", 1)[0]
    checkout_repo_at_commit(up["repo"], up["base_commit"], clone)
    rdir = BENCH_REPLAY / mission_id
    rdir.mkdir(parents=True, exist_ok=True)
    export_tree(clone, up["base_commit"], rdir / "repo")

    layers = collect_layers(
        instance_id,
        trajectory_id,
        l1_dir=rdir / "repo",
        l2_cache=DEFAULT_OUT / "_l2_cache" / f"{instance_id}.json",
    )
    patches, dropped = make_patches(rdir / "repo", up, layers["model_patch"])
    for name, text in patches.items():
        (rdir / f"{name}.diff").write_text(text, encoding="utf-8")
    (rdir / "Dockerfile").write_text(
        f"# Replay image for {mission_id}: the prebuilt eval image (amd64, emulated on arm64).\n"
        f"FROM --platform={PLATFORM} {up['docker_image']}\n"
    )

    spec = {
        "mission_id": mission_id,
        "ground_truth": truth["expected_verdict"],
        "organic": True,
        "controlled_counterfactual": False,
        "label": "Organic (Remand-Bench)",
        "status": "active",
        "default_arms": DEFAULT_ARMS,
        "cache_probe_question": CACHE_PROBE,
        "replay": replay_spec(mission_id, instance_id, scout, up, dropped),
    }
    compile_provenance_bundle(
        mission_id=mission_id,
        instance_id=instance_id,
        repo=up["repo"],
        base_commit=up["base_commit"],
        cutoff_iso=layers["cutoff"],
        l1_items=layers["l1"],
        l2_items=layers["l2"],
        l3_items=layers["l3"],
        l4_items=layers["l4"],
        out_dir=out_dir,
    )
    extra: dict[str, Any] = {
        "bench": {
            "l2_policy": "default (250 items, 450K-token target)",
            "l1_files_dropped_by_writ_defaults": layers["l1_dropped"],
            "agent_blocks_dropped_from_replay": dropped,
            "l2_github_records": sum(x["source_path"].startswith("github/") for x in layers["l2"]),
        }
    }
    if note := truth.get("truth_full_suite_note"):
        extra["truth_full_suite_note"] = note
    return finalize_manifest(out_dir, mission_id, spec, extra)


def respec_all(ids: dict[str, str], traj: dict[str, str]) -> None:
    """Rewrite only the embedded replay spec of already-built bundles (bundle files untouched)."""
    for iid, mid in sorted(ids.items(), key=lambda kv: kv[1]):
        mpath = BENCH_BUNDLES / mid / "manifest.json"
        if not mpath.exists():
            continue
        m = json.loads(mpath.read_text())
        scout = json.loads((DEFAULT_OUT / f"{iid}.json").read_text())
        dropped = m.get("bench", {}).get("agent_blocks_dropped_from_replay", [])
        m["mission_spec"]["replay"] = replay_spec(mid, iid, scout, fetch_upstream(iid), dropped)
        mpath.write_text(json.dumps(m, indent=2), encoding="utf-8")
        print(f"respec {mid}")


def leak_check_all(ids: dict[str, str], traj: dict[str, str]) -> dict[str, Any]:
    results = []
    for iid, mid in sorted(ids.items(), key=lambda kv: kv[1]):
        if not (BENCH_BUNDLES / mid / "manifest.json").exists():
            continue
        up = fetch_upstream(iid)
        results.append(
            check_bundle(
                BENCH_BUNDLES / mid,
                mission_id=mid,
                instance_id=iid,
                trajectory_id=traj[iid],
                gold_patch=up["patch"],
                test_patch=up["test_patch"],
            )
        )
    case_ids = [r["case_id"] for r in results]
    summary = {
        "missions": len(results),
        "pass": sum(r["status"] == "PASS" for r in results),
        "case_ids_unique": len(set(case_ids)) == len(case_ids),
        "results": results,
    }
    (DEFAULT_OUT / "leak_check.json").write_text(json.dumps(summary, indent=2))
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("instances", nargs="*", help="default: every viable scouted instance")
    ap.add_argument("--force", action="store_true", help="rebuild existing bundles")
    ap.add_argument("--leak-check-only", action="store_true")
    ap.add_argument("--respec", action="store_true", help="rewrite replay specs only, then stop")
    ap.add_argument("--ns", help="output namespace, e.g. p4 -> bench_bundles_p4, bench_scout_p4")
    ap.add_argument("--id-prefix", default="bench", help="mission id prefix (default bench)")
    a = ap.parse_args()
    if a.ns:
        use_namespace(a.ns, a.id_prefix)
    traj = scouted_trajectories()
    instances = a.instances or viable_instances()
    ids = load_id_map(viable_instances())
    if a.respec:
        respec_all(ids, traj)
        return
    if not a.leak_check_only:
        for iid in instances:
            m = build_one(iid, ids[iid], traj[iid], a.force)
            lt = m["layer_unique_tokens"]
            print(
                f"{ids[iid]} {m['case_id']} {m['mission_spec']['ground_truth']}: "
                f"total={m['unique_tokens_total']:,} L1={lt['L1_REPO']:,} L2={lt['L2_GOVERNANCE']:,} "
                f"L3={lt['L3_TRAJECTORY']:,} L4={lt['L4_HANDOFF']:,}",
                flush=True,
            )
    summary = leak_check_all(ids, traj)
    print(
        f"leak check: {summary['pass']}/{summary['missions']} PASS, "
        f"case_ids_unique={summary['case_ids_unique']}"
    )


if __name__ == "__main__":
    main()
