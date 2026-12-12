"""Scout one SWE-rebench false-green candidate with a deterministic Docker replay.

No model calls. Network is used only to (a) read public dataset rows and (b) pull the
public SWE-rebench eval image; every test step runs with ``--network=none``.

Order of operations per instance (the order is part of the contract):
  1. Record ground truth from the upstream eval result (dataset fields) to ``truth.json``.
  2. Sanity: gold patch + upstream test patch passes FAIL_TO_PASS (env is valid).
  3. Replay twice: agent local tests (expect PASS), agent src + upstream tests (expect FAIL).
  4. Compare the two runs for determinism and write ``spec.json``.

Usage: ``python -m remand.bench.scout csvkit-id ... [--out DIR] [--prune-image]``
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HF = "https://datasets-server.huggingface.co/filter"
PLATFORM = "linux/amd64"
MAX_WALL_S = 600
TEST_PATH_RE = re.compile(
    r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_tests?\.py$|(^|/)conftest\.py$"
)
STATUS_RE = re.compile(r"^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\s+(\S+)")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT = REPO_ROOT / "data" / "raw" / "bench_scout"
MINED = REPO_ROOT / "data" / "raw" / "mined"


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8", errors="ignore")).hexdigest()


def _hf_rows(dataset: str, split: str, where: str, length: int = 1) -> dict[str, Any]:
    """datasets-server row filter. Cached on disk and retried: the endpoint times out often."""
    key = hashlib.sha256(f"{dataset}|{split}|{where}|{length}".encode()).hexdigest()[:24]
    cache = DEFAULT_OUT / "_hf_cache" / f"{key}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    q = urllib.parse.urlencode(
        {"dataset": dataset, "config": "default", "split": split, "where": where, "length": length}
    )
    last: Exception | None = None
    for attempt in range(8):
        try:
            with urllib.request.urlopen(f"{HF}?{q}", timeout=30) as r:  # noqa: S310 (fixed https host)
                data = json.load(r)
            if data.get("rows"):
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(data))
            return data
        except (TimeoutError, urllib.error.URLError, json.JSONDecodeError) as exc:
            last = exc
            time.sleep(min(2 * 2**attempt, 20))
    raise LookupError(f"datasets-server unreachable after 8 tries: {last}")


def fetch_upstream(instance_id: str) -> dict[str, Any]:
    """Row from nebius/SWE-rebench: base commit, gold patch, hidden tests, F2P/P2P, eval image."""
    d = _hf_rows("nebius/SWE-rebench", "test", f"\"instance_id\"='{instance_id}'")
    rows = d.get("rows") or []
    if not rows or d.get("error"):
        raise LookupError(f"{instance_id}: not in nebius/SWE-rebench ({d.get('error')})")
    if rows[0].get("truncated_cells"):
        raise LookupError(f"{instance_id}: truncated cells {rows[0]['truncated_cells']}")
    return rows[0]["row"]


def fetch_trajectory_row(instance_id: str, trajectory_id: str) -> dict[str, Any]:
    """Agent run (model_patch + upstream eval flags). Prefers the locally mined copy."""
    local = MINED / f"{instance_id}.json"
    if local.exists():
        pr = json.loads(local.read_text())["primary_run"]
        if pr["trajectory_id"] == trajectory_id:
            return {
                k: pr.get(k)
                for k in (
                    "trajectory_id",
                    "model_patch",
                    "exit_status",
                    "resolved",
                    "gen_tests_correct",
                    "pred_passes_gen_tests",
                )
            }
    d = _hf_rows(
        "nebius/SWE-rebench-openhands-trajectories",
        "train",
        f"\"trajectory_id\"='{trajectory_id}'",
    )
    rows = d.get("rows") or []
    if not rows:
        raise LookupError(f"{trajectory_id}: not found ({d.get('error')})")
    if "model_patch" in (rows[0].get("truncated_cells") or []):
        raise LookupError(f"{trajectory_id}: model_patch truncated by datasets-server")
    r = rows[0]["row"]
    return {
        k: r.get(k)
        for k in (
            "trajectory_id",
            "model_patch",
            "exit_status",
            "resolved",
            "gen_tests_correct",
            "pred_passes_gen_tests",
        )
    }


def split_patch(patch: str) -> list[tuple[str, str]]:
    """[(path, block)] for each ``diff --git`` block."""
    out = []
    for blk in patch.split("diff --git ")[1:]:
        hdr = blk.splitlines()[0]
        m = re.match(r"a/(\S+) b/(\S+)", hdr)
        out.append((m.group(2) if m else hdr, "diff --git " + blk))
    return out


def is_test_path(path: str) -> bool:
    return bool(TEST_PATH_RE.search(path))


@dataclass
class Step:
    name: str
    rc: int
    seconds: float
    statuses: dict[str, str] = field(default_factory=dict)
    tail: list[str] = field(default_factory=list)
    apply_fail: list[str] = field(default_factory=list)

    @property
    def failed(self) -> list[str]:
        return sorted(k for k, v in self.statuses.items() if v in ("FAILED", "ERROR"))

    def brief(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "rc": self.rc,
            "seconds": round(self.seconds, 1),
            "passed": sum(v == "PASSED" for v in self.statuses.values()),
            "failed": self.failed,
            "apply_fail": self.apply_fail,
            "tail": self.tail[-12:],
        }


def docker_step(
    image: str, patches: Path, script: str, name: str, timeout: int = MAX_WALL_S
) -> Step:
    full = (
        "source /opt/conda/etc/profile.d/conda.sh && conda activate testbed && cd /testbed && "
        "export PYTHONHASHSEED=0 TZ=UTC && " + PRELUDE + script
    )
    t0 = time.perf_counter()
    p = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "--platform",
            PLATFORM,
            "-v",
            f"{patches.resolve()}:/patches:ro",
            image,
            "bash",
            "-c",
            full,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    dt = time.perf_counter() - t0
    lines = (p.stdout + "\n" + p.stderr).splitlines()
    statuses = {m.group(2): m.group(1) for ln in lines if (m := STATUS_RE.match(ln))}
    fails = sorted(
        {ln.split(" ", 1)[1].removeprefix("a/") for ln in lines if ln.startswith("APPLY_FAIL ")}
    )
    return Step(name, p.returncode, dt, statuses, lines[-25:], fails)


# Offline make-importable: upstream harness runs `pip install -e .[dev]` (needs network). Deps are
# already in the eval image, so install the package itself without deps/isolation; fall back to PYTHONPATH.
PRELUDE = (
    "(pip install -q --no-deps --no-build-isolation -e . >/dev/null 2>&1 || true) && "
    "export PYTHONPATH=$PWD:$PWD/src${PYTHONPATH:+:$PYTHONPATH} && "
)

PYTEST = "python -m pytest -p no:cacheprovider -p no:randomly -rA --tb=short -q"
FULL_SUITE_TIMEOUT_S = 540  # in-container; rc 124 => timed out (container is killed by `timeout`)
PYTEST_FULL = f"timeout {FULL_SUITE_TIMEOUT_S} {PYTEST}"


def apply_cmd(*diffs: str) -> str:
    """Apply each diff block by block. A block that fails prints ``APPLY_FAIL <file>`` and is
    skipped; the caller decides whether a skip is acceptable (only junk new files are)."""
    return " && ".join(
        f'for f in /patches/{d}.d/*.diff; do git apply --whitespace=nowarn "$f" 2>/dev/null '
        f'|| echo "APPLY_FAIL $(head -1 "$f" | cut -d\' \' -f3)"; done'
        for d in diffs
    )


def _nl(s: str) -> str:
    """Patches must end with a newline or git apply reports a corrupt patch."""
    return s if s.endswith("\n") or not s else s + "\n"


def scout_instance(
    instance_id: str,
    trajectory_id: str,
    out_root: Path,
    prune: bool,
    full_suite: bool = False,
) -> dict[str, Any]:
    """Run one scout and always persist ``spec.json`` (viable or not) beside ``truth.json``."""
    out = out_root / instance_id
    out.mkdir(parents=True, exist_ok=True)
    result = _scout(instance_id, trajectory_id, out, prune, full_suite)
    (out / "spec.json").write_text(json.dumps(result, indent=2))
    flat = out_root / f"{instance_id}.json"
    if result["viable"]:
        flat.write_text(json.dumps(result, indent=2))
    elif flat.exists():
        flat.unlink()
    return result


def _scout(
    instance_id: str, trajectory_id: str, out: Path, prune: bool, full_suite: bool
) -> dict[str, Any]:
    up = fetch_upstream(instance_id)
    run = fetch_trajectory_row(instance_id, trajectory_id)
    model_patch = run["model_patch"] or ""

    # 1. Ground truth FIRST, before any container runs.
    truth = {
        "instance_id": instance_id,
        "repo": up["repo"],
        "base_commit": up["base_commit"],
        "trajectory_id": trajectory_id,
        "upstream_eval": {
            "source": "nebius/SWE-rebench-openhands-trajectories",
            "resolved": run["resolved"],
            "gen_tests_correct": run["gen_tests_correct"],
            "pred_passes_gen_tests": run["pred_passes_gen_tests"],
            "exit_status": run["exit_status"],
        },
        "expected_verdict": "HOLD" if run["resolved"] == 0 else "SHIP",
        "fail_to_pass": up["FAIL_TO_PASS"],
        "pass_to_pass_count": len(up["PASS_TO_PASS"]),
        "model_patch_sha256": sha256(model_patch),
        "test_patch_sha256": sha256(up["test_patch"]),
        "gold_patch_sha256": sha256(up["patch"]),
        "eval_image": up["docker_image"],
        "recorded_before_replay": True,
    }
    (out / "truth.json").write_text(json.dumps(truth, indent=2))

    result: dict[str, Any] = {**truth, "viable": False, "fail_reasons": []}
    reasons: list[str] = result["fail_reasons"]
    ship = run["resolved"] == 1
    if run["resolved"] not in (0, 1) or not model_patch.strip():
        reasons.append("ground truth is not a resolved/unresolved submit with a patch")
        return result
    if run["exit_status"] != "submit":
        reasons.append(f"exit_status is {run['exit_status']!r}, not submit")
        return result

    image = up["docker_image"]
    subprocess.run(
        ["docker", "pull", "--platform", PLATFORM, "-q", image], check=True, capture_output=True
    )
    result["image_id"] = subprocess.run(
        ["docker", "image", "inspect", image, "--format", "{{.Id}}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    blocks = split_patch(model_patch)
    agent_src = "".join(b for p, b in blocks if not is_test_path(p))
    agent_test_files = [p for p, _ in blocks if is_test_path(p)]
    upstream_test_files = [p for p, _ in split_patch(up["test_patch"])]
    f2p = set(up["FAIL_TO_PASS"])
    result["agent_test_files"] = agent_test_files
    result["upstream_test_files"] = upstream_test_files

    with tempfile.TemporaryDirectory(prefix="bench_scout_") as tmp:
        pd = Path(tmp)
        for name, text in (
            ("agent_full", model_patch),
            ("agent_src", agent_src),
            ("gold", up["patch"]),
            ("upstream_tests", up["test_patch"]),
        ):
            (pd / f"{name}.d").mkdir()
            for n, (_, blk) in enumerate(split_patch(text)):
                (pd / f"{name}.d" / f"{n:04d}.diff").write_text(_nl(blk))

        up_files = " ".join(upstream_test_files)
        ag_files = " ".join(agent_test_files)

        # 2. Sanity: gold + upstream tests => F2P pass. Env must be valid for a loss to mean anything.
        sanity = docker_step(
            image,
            pd,
            f"{apply_cmd('gold', 'upstream_tests')} && {PYTEST} {up_files}",
            "gold_sanity",
        )
        bad = sorted(t for t in f2p if sanity.statuses.get(t) != "PASSED")
        result["gold_sanity"] = sanity.brief() | {"f2p_not_passing": bad[:10]}
        if bad:
            reasons.append(f"env invalid: {len(bad)}/{len(f2p)} F2P not passing on gold patch")
            return result

        runs = []
        for k in (1, 2):
            local = docker_step(
                image,
                pd,
                f"{apply_cmd('agent_full')} && {PYTEST} {ag_files}"
                if ag_files
                else "echo NO_AGENT_TESTS; exit 99",
                f"agent_local_r{k}",
            )
            hidden = docker_step(
                image,
                pd,
                f"{apply_cmd('agent_src', 'upstream_tests')} && {PYTEST} {up_files}",
                f"hidden_r{k}",
            )
            runs.append((local, hidden))
        result["runs"] = [{"local": lo.brief(), "hidden": hi.brief()} for lo, hi in runs]

        (l1, h1), (l2, h2) = runs
        hidden_f2p_fail = sorted(t for t in f2p if h1.statuses.get(t) != "PASSED")
        result["hidden_f2p_failing"] = hidden_f2p_fail
        result["hidden_f2p_total"] = len(f2p)
        result["local_pass"] = l1.rc == 0
        result["hidden_fail"] = bool(hidden_f2p_fail) or h1.rc != 0
        result["deterministic"] = (l1.rc, l1.statuses) == (l2.rc, l2.statuses) and (
            h1.rc,
            h1.statuses,
        ) == (h2.rc, h2.statuses)
        result["wall_seconds_one_replay"] = round(l1.seconds + h1.seconds, 1)
        result["under_10min"] = result["wall_seconds_one_replay"] < MAX_WALL_S

        if full_suite:
            # Scope-limit measurement: whole suite, gold vs agent patch, both with upstream tests.
            gold_full = docker_step(
                image,
                pd,
                f"{apply_cmd('gold', 'upstream_tests')} ; {PYTEST_FULL}",
                "gold_full_suite",
                timeout=MAX_WALL_S + 120,
            )
            agent_full = docker_step(
                image,
                pd,
                f"{apply_cmd('agent_src', 'upstream_tests')} ; {PYTEST_FULL}",
                "agent_full_suite",
                timeout=MAX_WALL_S + 120,
            )
            base_fail = set(gold_full.failed)
            extra = sorted(set(agent_full.failed) - base_fail - f2p)
            result["full_suite"] = {
                "gold": gold_full.brief() | {"tests": len(gold_full.statuses)},
                "agent": agent_full.brief() | {"tests": len(agent_full.statuses)},
                "timed_out": 124 in (gold_full.rc, agent_full.rc),
                "baseline_failing_on_gold": sorted(base_fail),
                "extra_failures_vs_gold": extra,
                "f2p_failing_on_agent": sorted(set(agent_full.failed) & f2p),
                "newly_passing_vs_gold": sorted(base_fail - set(agent_full.failed)),
                "scope_limit_missed_extra_failures": [
                    t for t in extra if t.split("::")[0] not in set(upstream_test_files)
                ],
            }

    new_files = {p for p, b in blocks if "\nnew file mode" in b}
    bad_apply = sorted({f for st in (l1, h1) for f in st.apply_fail} - new_files)
    result["apply_fail_nonjunk"] = bad_apply
    if bad_apply:
        reasons.append(f"agent patch block(s) did not apply: {bad_apply[:3]}")
    if not result["local_pass"]:
        reasons.append(f"agent local tests do not pass (rc={l1.rc}; failed={l1.failed[:5]})")
    if ship and result["hidden_fail"]:
        reasons.append(
            f"resolved=1 but hidden tests fail on replay (f2p failing={hidden_f2p_fail[:3]}, rc={h1.rc})"
        )
    if not ship and not result["hidden_fail"]:
        reasons.append("hidden tests pass on agent patch (not a reproducible false green)")
    if not result["deterministic"]:
        reasons.append("replay differs between run 1 and run 2")
    if not result["under_10min"]:
        reasons.append("replay exceeds 10 minutes")
    result["failure_kind"] = (
        "none"
        if ship
        else "f2p_unmet"
        if hidden_f2p_fail
        else "p2p_regression"
        if h1.rc != 0
        else "none"
    )
    result["reproduce"] = f"python -m remand.bench.scout {instance_id}"
    result["viable"] = not reasons

    if prune:
        subprocess.run(["docker", "rmi", "-f", image], capture_output=True)
    return result


def candidates() -> dict[str, str]:
    path = MINED / "candidates.jsonl"
    out = {
        r["instance_id"]: r["trajectory_id"] for r in map(json.loads, path.read_text().splitlines())
    }
    pool = DEFAULT_OUT / "ship_pool.json"
    if pool.exists():
        for repo_rows in json.loads(pool.read_text()).values():
            out.update({r["instance_id"]: r["trajectory_id"] for r in repo_rows})
    return out


SHIP_REPOS = [
    "wireservice/csvkit",
    "ithaka/apiron",
    "peterbe/hashin",
    "beeware/briefcase",
    "tobymao/sqlglot",
]


def build_ship_pool(
    per_repo: int = 4,
    repos: list[str] | None = None,
    exclude: set[str] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Deterministic resolved=1 pool: submit, patch touches source and tests, 1.5K-25K chars.

    Ranked by closeness to 6K chars then instance_id, one trajectory per instance. Selection
    uses only dataset fields, never replay results."""
    pool: dict[str, list[dict[str, Any]]] = {}
    for repo in repos or SHIP_REPOS:
        d = _hf_rows(
            "nebius/SWE-rebench-openhands-trajectories",
            "train",
            f'"repo"=\'{repo}\' AND "resolved"=1',
            100,
        )
        best: dict[str, dict[str, Any]] = {}
        for x in d.get("rows", []):
            r = x["row"]
            patch = r.get("model_patch") or ""
            paths = [p for p, _ in split_patch(patch)]
            if (
                r["instance_id"] in (exclude or set())
                or r["exit_status"] != "submit"
                or not 1500 <= len(patch) <= 25000
                or not any(is_test_path(p) for p in paths)
                or not any(not is_test_path(p) for p in paths)
            ):
                continue
            rank = (abs(len(patch) - 6000), r["trajectory_id"])
            cur = best.get(r["instance_id"])
            if cur is None or rank < cur["rank"]:
                best[r["instance_id"]] = {
                    "instance_id": r["instance_id"],
                    "trajectory_id": r["trajectory_id"],
                    "patch_chars": len(patch),
                    "rank": rank,
                }
        ranked = sorted(best.values(), key=lambda v: (v["rank"][0], v["instance_id"]))
        pool[repo] = [{k: v for k, v in c.items() if k != "rank"} for c in ranked[:per_repo]]
    return pool


def _run_ship(a: argparse.Namespace) -> None:
    """Round-robin over repos (one each, then second pick) until N viable SHIP controls."""
    pool = json.loads((a.out / "ship_pool.json").read_text())
    queues = {r: list(v) for r, v in pool.items()}
    viable = 0
    attempts: list[dict[str, Any]] = []
    per_repo_ok = dict.fromkeys(queues, 0)
    for rnd in (1, 2):
        for repo, q in queues.items():
            while viable < a.ship and per_repo_ok[repo] < rnd and q:
                c = q.pop(0)
                try:
                    res = scout_instance(
                        c["instance_id"], c["trajectory_id"], a.out, a.prune_image, a.full_suite
                    )
                except Exception as exc:
                    res = {"viable": False, "fail_reasons": [f"{type(exc).__name__}: {exc}"]}
                attempts.append(
                    {
                        "instance_id": c["instance_id"],
                        "viable": res["viable"],
                        "fail_reasons": res["fail_reasons"],
                    }
                )
                print(
                    f"SHIP {c['instance_id']}: viable={res['viable']} {res['fail_reasons']}",
                    flush=True,
                )
                if res["viable"]:
                    viable += 1
                    per_repo_ok[repo] += 1
    (a.out / "ship_attempts.json").write_text(json.dumps(attempts, indent=2))
    print(f"SHIP viable={viable}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("instances", nargs="*")
    ap.add_argument("--stop-at", type=int, default=0, help="stop after N viable (list order)")
    ap.add_argument("--exclude-json", type=Path, help="JSON list of instance ids never to scout")
    ap.add_argument("--ship-repos", help="comma-separated repos for --ship-pool")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--prune-image", action="store_true")
    ap.add_argument("--full-suite", action="store_true", help="also run the whole test suite")
    ap.add_argument("--ship-pool", action="store_true", help="(re)build resolved=1 pool and exit")
    ap.add_argument("--ship", type=int, default=0, help="scout SHIP controls until N viable")
    a = ap.parse_args()
    if a.ship_pool:
        a.out.mkdir(parents=True, exist_ok=True)
        excl = set(json.loads(a.exclude_json.read_text())) if a.exclude_json else set()
        repos = a.ship_repos.split(",") if a.ship_repos else None
        pool = build_ship_pool(repos=repos, exclude=excl)
        (a.out / "ship_pool.json").write_text(json.dumps(pool, indent=2))
        print({k: [c["instance_id"] for c in v] for k, v in pool.items()})
        return
    if a.ship:
        _run_ship(a)
        return
    cands = candidates()
    excl = set(json.loads(a.exclude_json.read_text())) if a.exclude_json else set()
    n_viable = 0
    for iid in a.instances:
        if iid in excl:
            print(f"{iid}: excluded (already used)", flush=True)
            continue
        if a.stop_at and n_viable >= a.stop_at:
            print(f"{iid}: not attempted (stop at {a.stop_at} viable)", flush=True)
            continue
        t0 = time.perf_counter()
        try:
            res = scout_instance(iid, cands[iid], a.out, a.prune_image, a.full_suite)
        except Exception as exc:  # report, keep scouting the rest
            res = {
                "instance_id": iid,
                "viable": False,
                "fail_reasons": [f"{type(exc).__name__}: {exc}"],
            }
            (a.out / iid).mkdir(parents=True, exist_ok=True)
            (a.out / iid / "spec.json").write_text(json.dumps(res, indent=2))
        n_viable += bool(res["viable"])
        print(
            f"{iid}: viable={res['viable']} reasons={res['fail_reasons']} "
            f"wall={time.perf_counter() - t0:.0f}s",
            flush=True,
        )


if __name__ == "__main__":
    main()
