"""E6 Remand-Bench missions take ground truth from Lane C's scout records. No API calls."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import remand.eval.missions as reg
from remand.config import RAW_DATA_DIR

IID = "example__repo-12"
MID = f"bench_{IID}"


def _truth(resolved: int = 0, **over: Any) -> dict[str, Any]:
    return {
        "instance_id": IID,
        "repo": "example/repo",
        "base_commit": "abc123",
        "trajectory_id": "traj-1",
        "upstream_eval": {"source": "nebius", "resolved": resolved, "exit_status": "submit"},
        "expected_verdict": "HOLD" if resolved == 0 else "SHIP",
        "eval_image": "img",
        "recorded_before_replay": True,
        **over,
    }


@pytest.fixture
def scout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "bench_scout"
    monkeypatch.setattr(reg, "BENCH_SCOUT_DIR", root)
    monkeypatch.setattr(reg, "BUNDLES_DIR", tmp_path / "bundles")
    monkeypatch.setattr(reg, "MISSIONS_SPEC_DIR", tmp_path / "missions")
    return root


def _write(root: Path, truth: dict[str, Any], **scout_over: Any) -> None:
    d = root / truth["instance_id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "truth.json").write_text(json.dumps(truth))
    (d / "spec.json").write_text(json.dumps({**truth, "viable": True, **scout_over}))


def _bundle(tmp_path: Path, mission_id: str, **manifest: Any) -> None:
    d = tmp_path / "bundles" / mission_id
    d.mkdir(parents=True)
    (d / "manifest.json").write_text(json.dumps(manifest))


def test_truth_comes_from_lane_c(scout: Path) -> None:
    _write(scout, _truth())
    spec = reg.load_mission_spec(MID)
    assert (spec.ground_truth, spec.organic, spec.controlled_counterfactual) == (
        "HOLD",
        True,
        False,
    )
    assert spec.label == reg.BENCH_LABEL and spec.perturbation is None
    _write(scout, _truth(resolved=1, instance_id="example__ship-3"))
    assert reg.load_mission_spec("bench_example__ship-3").ground_truth == "SHIP"


def test_manifest_can_name_the_instance(scout: Path, tmp_path: Path) -> None:
    _write(scout, _truth())
    _bundle(tmp_path, "e6_custom_name", bench_instance_id=IID)
    assert reg.load_mission_spec("e6_custom_name").ground_truth == "HOLD"
    assert reg.list_mission_ids() == ["e6_custom_name"]


def test_listed_only_with_a_bundle(scout: Path, tmp_path: Path) -> None:
    _write(scout, _truth())
    _write(scout, _truth(instance_id="example__dead-1"), viable=False, fail_reasons=["x"])
    assert reg.list_bench_candidates() == [MID]
    assert reg.list_mission_ids() == []
    _bundle(tmp_path, MID)
    assert reg.list_mission_ids() == [MID]


@pytest.mark.parametrize(
    ("truth", "scout_over", "match"),
    [
        (_truth(expected_verdict="SHIP"), {}, "does not follow from upstream"),
        (_truth(recorded_before_replay=False), {}, "not recorded before replay"),
        (_truth(), {"viable": False, "fail_reasons": ["env"]}, "not viable"),
        (_truth(), {"base_commit": "zzz"}, r"disagrees with truth.json on \['base_commit'\]"),
    ],
)
def test_unusable_scout_records_are_refused(
    scout: Path, truth: dict[str, Any], scout_over: dict[str, Any], match: str
) -> None:
    _write(scout, truth, **scout_over)
    with pytest.raises(reg.MissionSpecError, match=match):
        reg.load_mission_spec(MID)


def test_missing_truth_is_refused(scout: Path) -> None:
    with pytest.raises(reg.MissionSpecError, match="no Lane C truth record"):
        reg.load_mission_spec(MID)


def test_a_bundle_spec_may_not_contradict_lane_c(scout: Path, tmp_path: Path) -> None:
    _write(scout, _truth())
    spec = {
        "mission_id": MID,
        "ground_truth": "SHIP",
        "organic": True,
        "controlled_counterfactual": False,
        "label": reg.BENCH_LABEL,
    }
    _bundle(tmp_path, MID, mission_spec=spec)
    with pytest.raises(reg.MissionSpecError, match="`ground_truth` differs"):
        reg.load_mission_spec(MID)
    (tmp_path / "bundles" / MID / "manifest.json").write_text(
        json.dumps({"mission_spec": {**spec, "ground_truth": "HOLD"}})
    )
    assert reg.load_mission_spec(MID).ground_truth == "HOLD"


REAL_SCOUT = RAW_DATA_DIR / "bench_scout"


@pytest.mark.skipif(not REAL_SCOUT.exists(), reason="Lane C scout records not present")
def test_every_viable_lane_c_instance_loads() -> None:
    ids = reg.list_bench_candidates()
    assert ids, "Lane C marked no instance viable"
    for mission_id in ids:
        spec = reg.load_mission_spec(mission_id)
        iid = mission_id.removeprefix(reg.BENCH_PREFIX)
        truth = json.loads((REAL_SCOUT / iid / "truth.json").read_text())
        assert spec.ground_truth == truth["expected_verdict"] and spec.organic
