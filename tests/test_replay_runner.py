"""Offline tests for the spec-driven replay runner (no Docker, no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from remand.eval import missions as reg
from remand.replay import runner
from remand.schemas import MissionSpec, ReplaySpec

DIFF = (
    "diff --git a/src/pkg/mod.py b/src/pkg/mod.py\n--- a/src/pkg/mod.py\n+++ b/src/pkg/mod.py\n@@\n-x\n+y\n"
    "diff --git a/tests/test_mod.py b/tests/test_mod.py\n--- a/tests/test_mod.py\n+++ b/tests/test_mod.py\n@@\n-a\n+b\n"
)


def _replay_spec() -> dict:
    return {
        "repo": "example/pkg",
        "instance_id": "example__pkg-1",
        "base_commit": "abc123",
        "repo_dir": "repos/pkg",
        "image_tag": "remand-replay:test",
        "dockerfile": "docker/Dockerfile.replay",
        "install_command": "pip install -e .",
        "patches": [
            {"name": "agent_full", "kind": "inline", "text": DIFF},
            {
                "name": "agent_src",
                "kind": "inline",
                "text": DIFF,
                "include_path_substrings": ["src/"],
            },
            {
                "name": "held_out",
                "kind": "inline",
                "text": DIFF,
                "include_path_substrings": ["tests/"],
            },
        ],
        "files": {"probe.py": "print('probe')\n"},
        "receipt_patch": "agent_full",
        "receipt_test_patch": "held_out",
        "steps": [
            {
                "step_id": "s1",
                "label": "agent local",
                "apply_patches": ["agent_full"],
                "command": "pytest tests",
                "expected_status": "PASS",
            },
            {
                "step_id": "s2",
                "label": "held out",
                "apply_patches": ["agent_src", "held_out"],
                "command": "pytest tests -k held",
                "expected_status": "FAIL",
            },
        ],
    }


@pytest.fixture()
def spec_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(reg, "BUNDLES_DIR", tmp_path / "bundles")
    monkeypatch.setattr(reg, "MISSIONS_SPEC_DIR", tmp_path / "missions")
    (tmp_path / "missions").mkdir()
    spec = MissionSpec(
        mission_id="m_replay",
        ground_truth="HOLD",
        organic=True,
        controlled_counterfactual=False,
        label="Organic",
        replay=ReplaySpec.model_validate(_replay_spec()),
    )
    (tmp_path / "missions" / "m_replay.json").write_text(spec.model_dump_json())
    return tmp_path


def test_filter_diff_blocks_include_and_exclude() -> None:
    assert runner.filter_diff_blocks(DIFF, ["src/"], []).count("diff --git") == 1
    assert "tests/test_mod.py" in runner.filter_diff_blocks(DIFF, [], ["src/"])
    assert runner.filter_diff_blocks(DIFF, [], []) == DIFF


def test_step_script_separates_setup_failure_from_test_failure() -> None:
    spec = ReplaySpec.model_validate(_replay_spec())
    script = runner.build_step_script(spec, spec.steps[1])
    assert "git apply /patches/agent_src.diff && git apply /patches/held_out.diff" in script
    assert f"exit {runner.SETUP_FAILED_EXIT}" in script
    assert script.endswith("cd /work && pytest tests -k held")


def test_run_replay_from_spec_with_fake_docker(spec_dir: Path) -> None:
    seen: list[tuple[str, list[str]]] = []

    def fake_docker(image: str, repo_dir: Path, pdir: Path, script: str, timeout: int):
        seen.append((image, sorted(p.name for p in pdir.iterdir())))
        if "held_out.diff" in script:
            return 1, 7, ["1 failed"]
        return 0, 5, ["1 passed"]

    receipt, outcomes = runner.run_replay(
        "m_replay",
        docker_runner=fake_docker,
        image_builder=lambda tag, dockerfile: "sha256:img",
        write_receipt=False,
    )
    assert [o.result.status for o in outcomes] == ["PASS", "FAIL"]
    assert all(o.matches_expectation for o in outcomes)
    assert seen[0][0] == "remand-replay:test"
    assert seen[0][1] == ["agent_full.diff", "agent_src.diff", "held_out.diff", "probe.py"]
    assert receipt.repo == "example/pkg" and receipt.container_digest == "sha256:img"
    assert receipt.reproduce_command == "uv run remand replay --mission m_replay"

    again, _ = runner.run_replay(
        "m_replay",
        docker_runner=fake_docker,
        image_builder=lambda tag, dockerfile: "sha256:img",
        write_receipt=False,
    )
    assert again.receipt_sha256 == receipt.receipt_sha256, "receipt hash is deterministic"


def test_run_replay_rejects_unknown_patch(spec_dir: Path) -> None:
    path = spec_dir / "missions" / "m_replay.json"
    data = json.loads(path.read_text())
    data["replay"]["steps"][0]["apply_patches"] = ["nope"]
    path.write_text(json.dumps(data))
    with pytest.raises(runner.ReplaySpecError, match="unknown patches"):
        runner.run_replay("m_replay", docker_runner=None, image_builder=lambda *_: "x")  # type: ignore[arg-type]


def test_runner_has_no_repo_specific_hardcoding() -> None:
    source = Path(runner.__file__).read_text(encoding="utf-8")
    for token in ("Pillow", "PIL", "ImagePalette", "5564", "pillow"):
        assert token not in source


def test_committed_replay_specs_reference_known_patches() -> None:
    for path in sorted(reg.MISSIONS_SPEC_DIR.glob("*.json")):
        spec = MissionSpec.model_validate_json(path.read_text(encoding="utf-8"))
        assert spec.replay is not None
        names = {p.name for p in spec.replay.patches}
        for step in spec.replay.steps:
            assert set(step.apply_patches) <= names
            assert step.expected_status in ("PASS", "FAIL")


def test_missing_raw_patch_is_a_clear_error_before_docker(
    spec_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner, "RAW_DATA_DIR", spec_dir / "no_raw")
    spec = reg.load_mission_spec("m_replay")
    assert spec.replay is not None
    spec.replay.patches[0] = spec.replay.patches[0].model_copy(
        update={"kind": "mined_model_patch", "path": "mined/x.json", "json_field": "model_patch"}
    )
    (spec_dir / "missions" / "m_replay.json").write_text(spec.model_dump_json())

    def no_docker(*_a: object, **_k: object) -> str:
        raise AssertionError("Docker was reached before the patch check")

    with pytest.raises(runner.ReplaySpecError, match="remand mine"):
        runner.run_replay("m_replay", image_builder=no_docker, write_receipt=False)
