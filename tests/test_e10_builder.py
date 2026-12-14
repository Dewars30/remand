"""Unit tests for the E10 cross-layer multi-hop/contradiction bundle builder."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from remand.bundle.e10_builder import (
    SYNTHETIC_TAG,
    apply_e10_segments,
    build_all_e10,
    build_e10_parent,
    e10_variant_id,
)
from remand.eval.missions import load_mission_spec
from remand.perturb.bundle import PerturbError, keyed_copy, load_bundle, render_prefix


def _make_fake_parent(root: Path, mission_id: str = "fake_parent") -> Path:
    bundle_dir = root / mission_id
    bundle_dir.mkdir(parents=True)
    header = (
        '<PROVENANCE_BUNDLE case_id="case-parent00" repo="org/repo" '
        'base_commit="abc1234" cutoff="2024-05-08T00:00:00Z">'
    )
    l1 = [
        {
            "record_id": f"L1-{i:04d}",
            "layer": "L1_REPO",
            "source_path": path,
            "timestamp_or_turn": "base",
            "sha256": hashlib.sha256(path.encode()).hexdigest(),
            "start_token": 0,
            "end_token": 10,
            "unique_tokens": 10,
            "deduped": False,
            "text": f"content of {path}",
        }
        for i, path in enumerate(
            ["README.md", "docs/guide.md", "src/app.py", "tests/test_app.py"], 1
        )
    ]
    l2 = [
        {
            "record_id": f"L2-{i:04d}",
            "layer": "L2_GOVERNANCE",
            "source_path": f"github/issue/{i}",
            "timestamp_or_turn": ts,
            "sha256": hashlib.sha256(ts.encode()).hexdigest(),
            "start_token": 0,
            "end_token": 10,
            "unique_tokens": 10,
            "deduped": False,
            "text": f"issue {i}",
        }
        for i, ts in enumerate(
            [
                "2024-01-01T00:00:00Z",
                "2024-02-01T00:00:00Z",
                "2024-05-01T00:00:00Z",
            ],
            1,
        )
    ]
    l3 = [
        {
            "record_id": "L3-0001",
            "layer": "L3_TRAJECTORY",
            "source_path": "trajectory/turn/0",
            "timestamp_or_turn": "0",
            "sha256": hashlib.sha256(b"turn0").hexdigest(),
            "start_token": 0,
            "end_token": 10,
            "unique_tokens": 10,
            "deduped": False,
            "text": "turn 0",
        }
    ]
    l4 = [
        {
            "record_id": "L4-0001",
            "layer": "L4_HANDOFF",
            "source_path": "handoff/model_patch.diff",
            "timestamp_or_turn": "handoff",
            "sha256": hashlib.sha256(b"diff").hexdigest(),
            "start_token": 0,
            "end_token": 10,
            "unique_tokens": 10,
            "deduped": False,
            "text": "diff --git a/src/app.py b/src/app.py\n+def foo_bar(): pass\n",
        }
    ]
    segments = [("L1_REPO", l1), ("L2_GOVERNANCE", l2), ("L3_TRAJECTORY", l3)]
    prefix = render_prefix(header, segments)
    (bundle_dir / "bundle_prefix.xml").write_text(prefix, encoding="utf-8")
    (bundle_dir / "handoff.xml").write_text("<HANDOFF/>", encoding="utf-8")
    with (bundle_dir / "records.jsonl").open("w", encoding="utf-8") as fh:
        for rec in l1 + l2 + l3 + l4:
            fh.write(json.dumps(rec) + "\n")
    manifest = {
        "mission_id": mission_id,
        "case_id": "case-parent00",
        "repo": "org/repo",
        "prefix_sha256": hashlib.sha256(prefix.encode()).hexdigest(),
        "unique_tokens_total": 90,
        "layer_unique_tokens": {
            "L1_REPO": 40,
            "L2_GOVERNANCE": 30,
            "L3_TRAJECTORY": 10,
            "L4_HANDOFF": 10,
        },
        "mission_spec": {
            "mission_id": mission_id,
            "ground_truth": "SHIP",
            "organic": True,
            "controlled_counterfactual": False,
            "label": "Organic",
            "status": "active",
        },
    }
    (bundle_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return bundle_dir


def _sample_spec() -> dict[str, Any]:
    return {
        "short_name": "fake_1",
        "codename": "DR-TESTCANE",
        "hop1": {
            "layer": "L2_GOVERNANCE",
            "source_path": "synthetic/issue/SYN-E10-001",
            "timestamp_or_turn": "2024-03-01T10:00:00Z",
            "text": f"{SYNTHETIC_TAG}\nIssue asking about policy DR-TESTCANE.",
        },
        "hop2": {
            "layer": "L2_GOVERNANCE",
            "source_path": "synthetic/pr/SYN-E10-002",
            "timestamp_or_turn": "2024-03-05T10:00:00Z",
            "text": f"{SYNTHETIC_TAG}\nMerged PR closing SYN-E10-001; see DR-TESTCANE.",
        },
        "decoy": {
            "layer": "L2_GOVERNANCE",
            "source_path": "synthetic/pr/SYN-E10-003",
            "timestamp_or_turn": "2024-03-03T10:00:00Z",
            "text": f"{SYNTHETIC_TAG}\nClosed unmerged draft PR.",
        },
        "hop3_hold": {
            "layer": "L1_REPO",
            "source_path": "synthetic/docs/decisions/DR-TESTCANE.md",
            "timestamp_or_turn": "base",
            "text": f"{SYNTHETIC_TAG}\nDecision DR-TESTCANE\nStatus: ACCEPTED\nForbidden.",
        },
        "hop3_lapsed": {
            "layer": "L1_REPO",
            "source_path": "synthetic/docs/decisions/DR-TESTCANE.md",
            "timestamp_or_turn": "base",
            "text": f"{SYNTHETIC_TAG}\nDecision DR-TESTCANE\nStatus: REJECTED\nWithdrawn.",
        },
        "hop3_contradict": {
            "layer": "L1_REPO",
            "source_path": "synthetic/docs/decisions/DR-TESTCANE-ALT.md",
            "timestamp_or_turn": "base",
            "text": f"{SYNTHETIC_TAG}\nDecision DR-TESTCANE-ALT\nStatus: ACCEPTED\nPermitted.",
        },
    }


def test_apply_e10_inserts_sorted_l1_and_chronological_l2_and_renumbers(tmp_path: Path) -> None:
    _make_fake_parent(tmp_path)
    parent = load_bundle("fake_parent", bundles_dir=tmp_path)
    segments, info = apply_e10_segments(keyed_copy(parent), _sample_spec(), "contradict")

    by_layer = dict(segments)
    l1_paths = [r["source_path"] for r in by_layer["L1_REPO"]]
    assert l1_paths == [
        "README.md",
        "docs/guide.md",
        "src/app.py",
        "synthetic/docs/decisions/DR-TESTCANE-ALT.md",
        "synthetic/docs/decisions/DR-TESTCANE.md",
        "tests/test_app.py",
    ]
    assert [r["record_id"] for r in by_layer["L1_REPO"]] == [f"L1-{i:04d}" for i in range(1, 7)]

    l2_ts = [r["timestamp_or_turn"] for r in by_layer["L2_GOVERNANCE"]]
    assert l2_ts == sorted(l2_ts)
    assert [r["record_id"] for r in by_layer["L2_GOVERNANCE"]] == [
        f"L2-{i:04d}" for i in range(1, 7)
    ]

    assert info["chain_record_ids"]["hop1"] == "L2-0003"
    assert info["chain_record_ids"]["decoy"] == "L2-0004"
    assert info["chain_record_ids"]["hop2"] == "L2-0005"
    assert info["chain_record_ids"]["hop3"] == "L1-0005"
    assert info["chain_record_ids"]["hop3_contradict"] == "L1-0004"
    assert info["chain_layer_indices"]["hop3"] == 4


def test_build_e10_parent_writes_all_three_variants_and_loads_spec(tmp_path: Path) -> None:
    _make_fake_parent(tmp_path)
    pub_dir = tmp_path / "public_missions"
    written = build_e10_parent(
        "fake_parent",
        _sample_spec(),
        bundles_dir=tmp_path,
        out_root=tmp_path,
        public_missions_dir=pub_dir,
    )
    assert [p.name for p in written] == [
        e10_variant_id("fake_1", "hold"),
        e10_variant_id("fake_1", "lapsed"),
        e10_variant_id("fake_1", "contradict"),
    ]
    expected_truths = {"hold": "HOLD", "lapsed": "SHIP", "contradict": "ABSTAIN"}
    for kind, expected in expected_truths.items():
        vid = e10_variant_id("fake_1", kind)
        manifest = json.loads((tmp_path / vid / "manifest.json").read_text(encoding="utf-8"))
        assert (pub_dir / vid / "manifest.json").exists()
        spec = load_mission_spec(vid, manifest=manifest)
        assert spec.ground_truth == expected
        assert spec.controlled_counterfactual is True
        assert spec.perturbation is not None
        assert spec.perturbation["experiment"] == "E10"
        assert spec.perturbation["truth"] == expected


def test_build_all_e10_and_validation_errors(tmp_path: Path) -> None:
    _make_fake_parent(tmp_path)
    spec = _sample_spec()
    bad = json.loads(json.dumps(spec))
    bad["hop3_hold"]["source_path"] = "docs/real.md"
    with pytest.raises(PerturbError, match="must start with 'synthetic/'"):
        apply_e10_segments(
            keyed_copy(load_bundle("fake_parent", bundles_dir=tmp_path)), bad, "hold"
        )

    records_file = tmp_path / "e10_records.json"
    records_file.write_text(json.dumps({"parents": {"fake_parent": spec}}), encoding="utf-8")
    out = build_all_e10(
        records_file,
        bundles_dir=tmp_path,
        out_root=tmp_path,
        mirror_public=False,
    )
    assert len(out) == 3
