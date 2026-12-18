"""Local regression checks for the repository's manual Writ workflow gate."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("check_trial", ROOT / "scripts/check_trial.py")
assert _spec is not None and _spec.loader is not None
check_trial = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_trial)


@pytest.mark.parametrize(
    ("replay", "expected"),
    [(None, 1), ("", 1), ("SKIPPED", 1), ("FAIL", 1), ("PASS", 0)],
)
def test_live_replay_gate(replay, expected):
    assert check_trial.run_replay_gate(replay) == expected


@pytest.mark.parametrize("replay", [None, "SKIPPED", "FAIL", "PASS"])
def test_explicit_dry_run_skips_gate(replay):
    assert check_trial.run_replay_gate(replay, dry_run=True) is None


def test_gate_condition_drift_is_detected(tmp_path):
    workflow = tmp_path / "remand-writ.yml"
    workflow.write_text(
        check_trial.WORKFLOW.read_text(encoding="utf-8").replace(
            "${{ !inputs.dry_run }}", "${{ inputs.dry_run }}"
        ),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="gate wiring changed"):
        check_trial.replay_gate_script(workflow)


def test_fixed_cli_cases_use_repository_policy(capsys):
    check_trial.main()
    assert capsys.readouterr().out.splitlines() == [
        "Fixed SHIP | replay SKIPPED | final ABSTAIN | CLI 0 | gate 1",
        "Fixed ABSTAIN | replay PASS | final ABSTAIN | CLI 0 | gate 0",
        "Fixed SHIP via github/pr/113 | replay PASS | final ABSTAIN | CLI 0 | gate 0",
        "Fixed SHIP via github/issue/42 | replay PASS | final SHIP | CLI 0 | gate 0",
        "Fixed SHIP via github/issue/42 (altered quote) | replay PASS | final ABSTAIN | CLI 0 | gate 0",
    ]
