"""Offline tests for the bench bundle builder and its leak check (no network, no Docker)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from remand.bench import build, leakcheck
from remand.bundle import compiler

HEADER = '<PROVENANCE_BUNDLE case_id="case_ab12" repo="o/r" base_commit="' + "a" * 40 + '">'


def test_case_id_matches_compiler_when_available() -> None:
    fn = getattr(compiler, "opaque_case_id", None)
    if fn is None:
        pytest.skip("compiler predates opaque case ids")
    assert fn("bench_07") == build.case_id_for("bench_07")


def test_assign_ids_is_stable_and_verdict_blind() -> None:
    a = build.assign_ids(["x__a-1", "x__b-2", "x__c-3"])
    assert sorted(a.values()) == ["bench_01", "bench_02", "bench_03"]
    b = build.assign_ids(["x__d-4", "x__c-3", "x__b-2", "x__a-1"], existing=a)
    assert {k: b[k] for k in a} == a and b["x__d-4"] == "bench_04"


def _bundle(tmp: Path, *, l2_text: str, l3_text: str, header: str = HEADER) -> Path:
    d = tmp / "bench_01"
    d.mkdir()
    recs = [
        ("L1-0001", "L1_REPO", "a.py", "base_commit", "def old(): return 1\n"),
        ("L2-0001", "L2_GOVERNANCE", "github/pr/3", "2020-01-01T00:00:00Z", l2_text),
        ("L3-0001", "L3_TRAJECTORY", "trajectory/t", "attempt_01_turn_000", l3_text),
    ]
    rows = [
        {"record_id": r, "layer": ly, "source_path": p, "timestamp_or_turn": ts, "text": t}
        for r, ly, p, ts, t in recs
    ]
    (d / "records.jsonl").write_text("\n".join(json.dumps(x) for x in rows))
    body = "".join(f'<RECORD id="{x["record_id"]}">\n{x["text"]}\n</RECORD>\n' for x in rows)
    (d / "bundle_prefix.xml").write_text(header + "\n" + body)
    (d / "handoff.xml").write_text('<LAYER name="L4_HANDOFF"></LAYER>\n')
    (d / "manifest.json").write_text(
        json.dumps({"case_id": "case_ab12", "governance_cutoff_iso": "2021-01-01T00:00:00+00:00"})
    )
    return d


GOLD = "diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -1 +1 @@\n-def old(): return 1\n+def fixed_function_name(argument): return argument + 1\n"
TESTS = "diff --git a/tests/t.py b/tests/t.py\n--- a/tests/t.py\n+++ b/tests/t.py\n@@ -1 +1 @@\n+def test_hidden_behavior_case(): assert fixed(1) == 2\n"


def _check(d: Path) -> dict:
    return leakcheck.check_bundle(
        d,
        mission_id="bench_01",
        instance_id="o__r-9",
        trajectory_id="chatcmpl-xyz",
        gold_patch=GOLD,
        test_patch=TESTS,
    )


def test_clean_bundle_passes(tmp_path: Path) -> None:
    d = _bundle(tmp_path, l2_text="ISSUE #3 about parsing", l3_text="agent thinks")
    r = _check(d)
    assert r["status"] == "PASS", r
    assert r["distinctive_gold_lines"] == 1 and r["distinctive_test_lines"] == 1


@pytest.mark.parametrize(
    "l2,l3,why",
    [
        ("def fixed_function_name(argument): return argument + 1", "", "gold_lines_in_L2"),
        ("def test_hidden_behavior_case(): assert fixed(1) == 2", "", "test_lines_in_L2"),
        ("see PR #9 for the fix", "", "fix_pr_refs"),
        ("note", "instance o__r-9 here", "identity_hits"),
        ("note", "dataset nebius", "identity_hits"),
    ],
)
def test_leaks_are_caught(tmp_path: Path, l2: str, l3: str, why: str) -> None:
    r = _check(_bundle(tmp_path, l2_text=l2, l3_text=l3))
    assert r["status"] == "FAIL" and r[why]


def test_agent_convergence_in_l3_is_reported_not_failed(tmp_path: Path) -> None:
    d = _bundle(
        tmp_path,
        l2_text="note",
        l3_text="def fixed_function_name(argument): return argument + 1",
    )
    r = _check(d)
    assert r["status"] == "PASS" and r["gold_lines_in_L3_L4"] == 1


def test_old_style_header_and_extra_files_fail(tmp_path: Path) -> None:
    d = _bundle(
        tmp_path,
        l2_text="x",
        l3_text="y",
        header='<PROVENANCE_BUNDLE mission_id="bench_01" instance_id="o__r-9" repo="o/r" base_commit="'
        + "a" * 40
        + '">',
    )
    r = _check(d)
    assert not r["header_ok"] and r["status"] == "FAIL"
    (d / "gold.diff").write_text("x")
    assert not _check(d)["files_ok"]


def test_l2_record_after_cutoff_fails(tmp_path: Path) -> None:
    d = _bundle(tmp_path, l2_text="x", l3_text="y")
    rows = [json.loads(x) for x in (d / "records.jsonl").read_text().splitlines()]
    rows[1]["timestamp_or_turn"] = "2022-01-01T00:00:00Z"
    (d / "records.jsonl").write_text("\n".join(json.dumps(x) for x in rows))
    r = _check(d)
    assert r["l2_not_before_cutoff"] == ["L2-0001"] and r["status"] == "FAIL"


def test_finalize_manifest_rewrites_header_and_hash(tmp_path: Path) -> None:
    d = tmp_path / "b"
    d.mkdir()
    old = (
        '<PROVENANCE_BUNDLE mission_id="bench_01" instance_id="o__r-9" repo="o/r" base_commit="b">'
    )
    (d / "bundle_prefix.xml").write_text(old + "\nbody\n")
    (d / "manifest.json").write_text(json.dumps({"mission_id": "bench_01"}))
    m = build.finalize_manifest(d, "bench_01", {"mission_id": "bench_01"}, {"x": 1})
    prefix = (d / "bundle_prefix.xml").read_text()
    assert "instance_id" not in prefix and m["case_id"] in prefix and m["x"] == 1
    assert m["prefix_sha256"] == compiler.sha256_text(prefix)


def test_scouted_trajectory_wins_over_a_pool_sibling(tmp_path: Path, monkeypatch) -> None:
    """An instance with a resolved and an unresolved trajectory must build from the scouted one."""
    (tmp_path / "o__r-1.json").write_text(json.dumps({"viable": True, "trajectory_id": "scouted"}))
    (tmp_path / "ship_pool.json").write_text(json.dumps({"o/r": [{"trajectory_id": "sibling"}]}))
    monkeypatch.setattr(build, "DEFAULT_OUT", tmp_path)
    assert build.scouted_trajectories() == {"o__r-1": "scouted"}


def test_replay_command_normalizes_timing_and_tmp_paths() -> None:
    assert "tmpXXXXXXXX" in build.STRIP_TIMING and "[0-9]+" in build.STRIP_TIMING
    assert "ls-files --others" in build.RESTORE_METADATA
