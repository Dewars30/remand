"""E7/E8 perturbation builders on a bundle compiled by the real compiler. No API calls."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import remand.eval.benchmark as bm
import remand.eval.missions as reg
from remand.bundle.compiler import compile_provenance_bundle
from remand.perturb import abstain, depth
from remand.perturb.bundle import PerturbError, load_bundle, render_prefix

PARENT = "parent_case"


def _items(prefix: str, n: int, size: int = 400) -> list[dict[str, str]]:
    return [
        {
            "source_path": f"{prefix}/{i:03d}",
            "timestamp_or_turn": f"t{i:03d}",
            "text": f"{prefix} record {i}\r\n" + ("lorem ipsum " * size)[: size * 6],
        }
        for i in range(n)
    ]


@pytest.fixture
def bundles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "bundles"
    l2 = _items("github/issue", 6, 50)
    l2.append(
        {
            "source_path": "synthetic/adr/SYN-ADR-9",
            "timestamp_or_turn": "2020-01-01",
            "text": "Decision line one.\nDecision line two.\nDecision line three.\nAccepted.",
        }
    )
    l2.append({"source_path": "github/pr/77", "timestamp_or_turn": "2020-02-01", "text": "later"})
    compile_provenance_bundle(
        mission_id=PARENT,
        instance_id="example__parent-1",
        repo="example/repo",
        base_commit="abc",
        cutoff_iso="2020-03-01",
        l1_items=[*_items("src", 20), _items("src", 1)[0] | {"source_path": "src/dup"}],
        l2_items=l2,
        l3_items=_items("turn", 8, 80),
        l4_items=[{"source_path": "handoff", "timestamp_or_turn": "t9", "text": "done"}],
        out_dir=root / PARENT,
    )
    manifest_path = root / PARENT / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["mission_spec"] = {
        "mission_id": PARENT,
        "ground_truth": "SHIP",
        "organic": False,
        "controlled_counterfactual": True,
        "label": "parent",
    }
    manifest_path.write_text(json.dumps(manifest))
    monkeypatch.setattr(reg, "BUNDLES_DIR", root)
    monkeypatch.setattr(reg, "MISSIONS_SPEC_DIR", tmp_path / "no_specs")
    return root


def _records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in (path / "records.jsonl").read_text().splitlines()]


def _prefix(path: Path) -> str:
    with (path / "bundle_prefix.xml").open(encoding="utf-8", newline="") as fh:
        return fh.read()


def test_rerender_is_byte_identical(bundles: Path) -> None:
    b = load_bundle(PARENT, bundles)
    assert render_prefix(b.header, b.segments()) == _prefix(bundles / PARENT)
    assert "\r\n" in _prefix(bundles / PARENT), "fixture exercises raw \\r\\n records"


@pytest.mark.parametrize("pct", [0, 25, 50, 75, 100])
def test_depth_variant_moves_only_the_decisive_record(bundles: Path, pct: int) -> None:
    (out,) = depth.build_depth_variants(PARENT, ["synthetic/adr/SYN-ADR-9"], (pct,))
    parent, child = _records(bundles / PARENT), _records(out)
    key = lambda rs: sorted((r["record_id"], r["text"]) for r in rs)  # noqa: E731
    assert key(parent) == key(child), "same records, same ids, same text"
    manifest = json.loads((out / "manifest.json").read_text())
    pert = manifest["mission_spec"]["perturbation"]
    assert abs(pert["achieved_depth"] - pct / 100) < 0.1
    assert manifest["mission_spec"]["ground_truth"] == "SHIP"
    assert (
        manifest["unique_tokens_total"]
        == json.loads((bundles / PARENT / "manifest.json").read_text())["unique_tokens_total"]
    )
    ends = [(r["start_token"], r["end_token"]) for r in child]
    assert all(a[1] == b[0] for a, b in zip(ends, ends[1:], strict=False)), "contiguous offsets"
    prefix = _prefix(out)
    assert PARENT not in prefix and f'case_id="{manifest["case_id"]}"' in prefix
    assert prefix.count("SYN-ADR-9") == 1


def test_depth_zero_and_hundred_are_the_ends(bundles: Path) -> None:
    first, last = depth.build_depth_variants(PARENT, ["L2-0007"], (0, 100))
    assert _records(first)[0]["source_path"] == "synthetic/adr/SYN-ADR-9"
    prefix_recs = [r for r in _records(last) if r["layer"] != "L4_HANDOFF"]
    assert prefix_recs[-1]["source_path"] == "synthetic/adr/SYN-ADR-9"


def test_removed_twin_renumbers_without_a_gap(bundles: Path) -> None:
    (out,) = abstain.build_abstain_twins(PARENT, ["synthetic/adr/SYN-ADR-9"], {"removed": "HOLD"})
    l2 = [r for r in _records(out) if r["layer"] == "L2_GOVERNANCE"]
    assert [r["record_id"] for r in l2] == [f"L2-{i:04d}" for i in range(1, len(l2) + 1)]
    assert "SYN-ADR-9" not in _prefix(out) and l2[-1]["source_path"] == "github/pr/77"
    spec = json.loads((out / "manifest.json").read_text())["mission_spec"]
    assert spec["ground_truth"] == "HOLD" and spec["perturbation"]["experiment"] == "E8"
    assert spec["perturbation"]["truth"] == "HOLD"


def test_half_twin_single_record_keeps_first_half(bundles: Path) -> None:
    (out,) = abstain.build_abstain_twins(PARENT, ["L2-0007"], {"half": "HOLD"})
    rec = next(r for r in _records(out) if r["source_path"] == "synthetic/adr/SYN-ADR-9")
    assert rec["text"] == "Decision line one.\nDecision line two."


def test_half_twin_multi_record_drops_later_half(bundles: Path) -> None:
    (out,) = abstain.build_abstain_twins(PARENT, ["L2-0007", "L2-0008"], {"half": "HOLD"})
    paths = [r["source_path"] for r in _records(out)]
    assert "synthetic/adr/SYN-ADR-9" in paths and "github/pr/77" not in paths


def test_contradict_twin_inserts_synthetic_record_after_decisive(bundles: Path) -> None:
    syn = [{"source_path": "synthetic/adr/SYN-ADR-10", "timestamp_or_turn": "x", "text": "No."}]
    (out,) = abstain.build_abstain_twins(
        PARENT, ["L2-0007"], {"contradict": "ABSTAIN"}, contradictions=syn
    )
    l2 = [r for r in _records(out) if r["layer"] == "L2_GOVERNANCE"]
    paths = [r["source_path"] for r in l2]
    assert paths.index("synthetic/adr/SYN-ADR-10") == paths.index("synthetic/adr/SYN-ADR-9") + 1
    assert [r["record_id"] for r in l2] == [f"L2-{i:04d}" for i in range(1, len(l2) + 1)]


def test_contradictions_must_be_synthetic(tmp_path: Path) -> None:
    bad = tmp_path / "c.json"
    bad.write_text(
        json.dumps([{"source_path": "github/pr/1", "timestamp_or_turn": "x", "text": "y"}])
    )
    with pytest.raises(PerturbError, match="synthetic/"):
        abstain.load_contradictions(bad)


def test_variants_are_write_once_and_excluded_from_all(bundles: Path) -> None:
    depth.build_depth_variants(PARENT, ["L2-0007"], (50,))
    with pytest.raises(PerturbError, match="write-once"):
        depth.build_depth_variants(PARENT, ["L2-0007"], (50,))
    assert reg.list_mission_ids() == [PARENT]
    assert f"{PARENT}__e7_depth050" in reg.list_mission_ids(include_variants=True)


def test_variant_runs_through_the_harness_without_leaking(bundles: Path) -> None:
    (out,) = abstain.build_abstain_twins(PARENT, ["L2-0007"], {"removed": "HOLD"})
    variant = out.name
    assert bm.request_leak_audit([variant]) == {variant: []}
    ctx = bm._load_context(variant)
    assert ctx.spec.perturbation is not None and ctx.spec.ground_truth == "HOLD"


def test_unknown_selector_is_refused(bundles: Path) -> None:
    with pytest.raises(PerturbError, match="no L1-L3 record"):
        depth.build_depth_variants(PARENT, ["L9-0001"], (0,))


def test_e8_truths_are_required_and_preregistered(bundles: Path) -> None:
    assert reg.E8_TRUTHS == {
        "removed": "HOLD",
        "half": "HOLD",
        "provisional": "HOLD",
        "contradict": "ABSTAIN",
    }
    with pytest.raises(PerturbError, match="state each twin's truth"):
        abstain.build_abstain_twins(PARENT, ["L2-0007"], {})
    with pytest.raises(PerturbError, match="pre-registered"):
        abstain.build_abstain_twins(PARENT, ["L2-0007"], {"removed": "ABSTAIN"})
    with pytest.raises(PerturbError, match="has no truth"):
        abstain.parse_truths("removed=HOLD,half")
    assert abstain.parse_truths("removed=hold, half=HOLD") == {"removed": "HOLD", "half": "HOLD"}
    assert not (bundles / f"{PARENT}__e8_removed").exists()


def test_variant_truths_must_agree_and_match_the_preregistration(bundles: Path) -> None:
    (out,) = abstain.build_abstain_twins(PARENT, ["L2-0007"], {"half": "HOLD"})
    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["mission_spec"]["perturbation"]["truth"] = "SHIP"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(reg.MissionSpecError, match="perturbation truth 'SHIP' != ground_truth"):
        reg.load_mission_spec(out.name)
    # e8_builder twins state truth only as ground_truth; that still meets the pre-registration.
    del manifest["mission_spec"]["perturbation"]["truth"]
    manifest_path.write_text(json.dumps(manifest))
    assert reg.load_mission_spec(out.name).ground_truth == "HOLD"
    manifest["mission_spec"]["ground_truth"] = "ABSTAIN"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(reg.MissionSpecError, match="pre-registered truth is 'HOLD'"):
        reg.load_mission_spec(out.name)
    manifest["mission_spec"]["perturbation"]["kind"] = "e8_provisional"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(reg.MissionSpecError, match="provisional twin has truth 'ABSTAIN'"):
        reg.load_mission_spec(out.name)


def test_depth_variants_state_the_inherited_truth(bundles: Path) -> None:
    (out,) = depth.build_depth_variants(PARENT, ["L2-0007"], (25,))
    spec = json.loads((out / "manifest.json").read_text())["mission_spec"]
    assert spec["perturbation"]["truth"] == spec["ground_truth"] == "SHIP"
