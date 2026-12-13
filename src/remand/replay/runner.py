"""Deterministic Docker replay runner producing SHA-256 anchored execution receipts.

The runner holds no repository-specific logic: every mission's replay (repo checkout, image,
patches, probe files, steps, expected outcomes) comes from its `MissionSpec.replay`, read from the
mission manifest (see `remand.eval.missions`). Each step runs in a fresh `--network=none`
container: copy the read-only checkout, apply the named patches, install, run the command.
"""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from remand.config import PUBLIC_MISSIONS_DIR, RAW_DATA_DIR, REPO_ROOT
from remand.eval import missions as mission_registry
from remand.schemas import (
    PatchSource,
    ReplayReceipt,
    ReplaySpec,
    ReplayStepResult,
    ReplayStepSpec,
)

REPLAY_CACHE_DIR = RAW_DATA_DIR / "replay_cache"
SETUP_FAILED_EXIT = 97
TIMEOUT_EXIT = 124
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_NOISE = (
    "WARNING: Running pip as the 'root' user",
    "trailing whitespace",
    "whitespace errors",
)


class ReplaySpecError(RuntimeError):
    """Raised when a mission has no usable replay spec."""


def _sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8", errors="ignore")).hexdigest()


def ensure_replay_image(image_tag: str, dockerfile: str) -> str:
    """Build the replay image (Docker layer cache makes this cheap) and return its image ID."""
    subprocess.run(
        [
            "docker",
            "build",
            "-q",
            "-t",
            image_tag,
            "-f",
            str(REPO_ROOT / dockerfile),
            str(REPO_ROOT),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    insp = subprocess.run(
        ["docker", "image", "inspect", image_tag, "--format", "{{.Id}}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return insp.stdout.strip()


# ---------------------------------------------------------------------------
# Patch materialization
# ---------------------------------------------------------------------------


def filter_diff_blocks(diff: str, include: list[str], exclude: list[str]) -> str:
    """Keep `diff --git` blocks whose header line matches include (any) and not exclude (any)."""
    kept: list[str] = []
    for blk in diff.split("diff --git ")[1:]:
        header = blk.splitlines()[0] if blk else ""
        if include and not any(s in header for s in include):
            continue
        if any(s in header for s in exclude):
            continue
        kept.append("diff --git " + blk)
    return "".join(kept)


def _dig(data: object, dotted: str) -> str:
    node = data
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            raise ReplaySpecError(f"json_field {dotted!r} not found (missing {part!r})")
        node = node[part]
    return str(node)


def _fetch_github_pr_diff(repo: str, pr_number: int) -> str:
    cache = REPLAY_CACHE_DIR / f"{repo.replace('/', '__')}__pr{pr_number}.diff"
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    proc = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{repo}/pulls/{pr_number}",
            "-H",
            "Accept: application/vnd.github.v3.diff",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(proc.stdout, encoding="utf-8")
    return proc.stdout


def _read_raw(path: str) -> str:
    """Read a patch from data/raw (gitignored). A fresh clone has none until `remand mine` runs."""
    file = RAW_DATA_DIR / path
    if not file.is_file():
        raise ReplaySpecError(
            f"{file} is missing. data/raw is not in the repository; create it with "
            "`uv sync --extra mine && uv run remand mine` (downloads the public dataset rows), "
            "then `uv run remand bundle` (clones the upstream repository replay runs against)."
        )
    return file.read_text(encoding="utf-8")


def materialize_patch(src: PatchSource) -> str:
    if src.kind == "mined_model_patch":
        text = _dig(json.loads(_read_raw(src.path)), src.json_field)
    elif src.kind == "github_pr_diff":
        text = _fetch_github_pr_diff(src.repo, src.pr_number)
    elif src.kind == "file":
        text = _read_raw(src.path)
    elif src.kind == "inline":
        text = src.text
    else:  # pragma: no cover - guarded by the schema Literal
        raise ReplaySpecError(f"Unknown patch kind {src.kind!r}")
    filtered = filter_diff_blocks(text, src.include_path_substrings, src.exclude_path_substrings)
    if not filtered:
        raise ReplaySpecError(f"Patch {src.name!r} is empty after filtering")
    return filtered


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------


def build_step_script(spec: ReplaySpec, step: ReplayStepSpec) -> str:
    """Setup runs under `set -e`; a setup failure exits 97 so it is never mistaken for a test FAIL."""
    setup = ["cp -r /src_ro /work", "cd /work"]
    setup += [f"git apply /patches/{shlex.quote(name)}.diff" for name in step.apply_patches]
    if spec.install_command:
        setup.append(spec.install_command)
    setup_block = " && ".join(setup)
    return (
        f"( set -e; {setup_block} ) > /tmp/setup.log 2>&1 || "
        f"{{ cat /tmp/setup.log; echo 'REPLAY_SETUP_FAILED'; exit {SETUP_FAILED_EXIT}; }}; "
        f"cd /work && {step.command}"
    )


DockerRunner = Callable[[str, Path, Path, str, int], tuple[int, int, list[str]]]


def _run_docker_step(
    image_tag: str, repo_dir: Path, patches_dir: Path, script: str, timeout_s: int
) -> tuple[int, int, list[str]]:
    t0 = time.perf_counter()
    out: str
    err: str
    try:
        proc = subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network=none",
                "-v",
                f"{repo_dir.resolve()}:/src_ro:ro",
                "-v",
                f"{patches_dir.resolve()}:/patches:ro",
                image_tag,
                "bash",
                "-lc",
                script,
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        rc, out, err = proc.returncode, str(proc.stdout or ""), str(proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        rc = TIMEOUT_EXIT
        out = exc.stdout if isinstance(exc.stdout, str) else ""
        err = f"REPLAY_TIMEOUT after {timeout_s}s"
    duration_ms = int((time.perf_counter() - t0) * 1000)
    lines = [_ANSI_RE.sub("", line) for line in out.splitlines()]
    lines += [
        _ANSI_RE.sub("", line)
        for line in (err or "").splitlines()
        if not any(n in line for n in _NOISE)
    ]
    return rc, duration_ms, lines


@dataclass
class StepOutcome:
    result: ReplayStepResult
    expected_status: str | None
    setup_failed: bool

    @property
    def matches_expectation(self) -> bool:
        return self.expected_status is None or self.result.status == self.expected_status


def run_replay(
    mission_id: str,
    *,
    docker_runner: DockerRunner = _run_docker_step,
    image_builder: Callable[[str, str], str] = ensure_replay_image,
    write_receipt: bool = True,
) -> tuple[ReplayReceipt, list[StepOutcome]]:
    """Replay one mission from its spec and (by default) write its public receipt."""
    spec_full = mission_registry.load_mission_spec(mission_id)
    spec = spec_full.replay
    if spec is None:
        raise ReplaySpecError(f"{mission_id}: mission spec has no `replay` section")
    names = {p.name for p in spec.patches}
    for step in spec.steps:
        missing = [n for n in step.apply_patches if n not in names]
        if missing:
            raise ReplaySpecError(f"{mission_id}/{step.step_id}: unknown patches {missing}")
    for ref in (spec.receipt_patch, spec.receipt_test_patch):
        if ref and ref not in names:
            raise ReplaySpecError(f"{mission_id}: receipt references unknown patch {ref!r}")

    patches = {p.name: materialize_patch(p) for p in spec.patches}  # fail before any Docker build
    digest = image_builder(spec.image_tag, spec.dockerfile)
    repo_dir = RAW_DATA_DIR / spec.repo_dir

    outcomes: list[StepOutcome] = []
    with tempfile.TemporaryDirectory(prefix="remand_replay_") as tmp:
        pdir = Path(tmp)
        for name, text in patches.items():
            (pdir / f"{name}.diff").write_text(text, encoding="utf-8")
        for name, text in spec.files.items():
            (pdir / name).write_text(text, encoding="utf-8")
        for step in spec.steps:
            script = build_step_script(spec, step)
            rc, ms, lines = docker_runner(
                spec.image_tag, repo_dir, pdir, script, spec.step_timeout_seconds
            )
            outcomes.append(
                StepOutcome(
                    result=ReplayStepResult(
                        step_id=step.step_id,
                        label=step.label,
                        command=step.display_command or step.command,
                        exit_code=rc,
                        status="PASS" if rc == 0 else "FAIL",
                        duration_ms=ms,
                        output_lines=lines[-step.output_tail_lines :],
                    ),
                    expected_status=step.expected_status,
                    setup_failed=rc == SETUP_FAILED_EXIT,
                )
            )

    steps = [o.result for o in outcomes]
    patch_sha = _sha256_str(patches[spec.receipt_patch])
    test_sha = _sha256_str(patches[spec.receipt_test_patch]) if spec.receipt_test_patch else ""
    canonical = json.dumps([s.model_dump() for s in steps], sort_keys=True)
    receipt = ReplayReceipt(
        mission_id=mission_id,
        instance_id=spec.instance_id,
        repo=spec.repo,
        base_commit=spec.base_commit,
        container_image=spec.image_tag,
        container_digest=digest,
        patch_sha256=patch_sha,
        test_patch_sha256=test_sha,
        receipt_sha256=_sha256_str(
            f"{digest}|{spec.base_commit}|{patch_sha}|{test_sha}|{canonical}"
        ),
        reproduce_command=f"uv run remand replay --mission {mission_id}",
        steps=steps,
    )
    if write_receipt:
        out_path = PUBLIC_MISSIONS_DIR / mission_id / "replay_receipt.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(receipt.model_dump_json(indent=2), encoding="utf-8")
    return receipt, outcomes
