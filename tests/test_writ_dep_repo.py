"""Unit tests for pinned dep_repos packing, symlink escape guard, and citation observability."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, Mock

import pytest
import typer
from typer.testing import CliRunner

from remand import writ
from remand.cli import writ as writ_cmd
from remand.writ_policy import load_writ_policy


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "main_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "ci@example.com")
    _git(repo, "config", "user.name", "CI")
    (repo / "app.py").write_text("print('v1')\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "v1")
    (repo / "app.py").write_text("print('v2')\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "v2")
    return repo


def test_dep_repos_packing_excludes_generated_and_skips_symlink_escapes(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / ".remand.toml").write_text(
        '[provenance]\nexclude_globs = ["**/*.html", "vendor_skip/**"]\n',
        encoding="utf-8",
    )

    outside = tmp_path / "outside_secret.txt"
    outside.write_text("TOP_SECRET_OUTSIDE_REPO\n", encoding="utf-8")

    dep = tmp_path / "upstream_lib"
    dep.mkdir()
    (dep / "src").mkdir()
    (dep / "src" / "core.py").write_text("CONTRACT = True\n", encoding="utf-8")
    (dep / "index.html").write_text("<html>generated</html>", encoding="utf-8")
    (dep / "vendor_skip").mkdir()
    (dep / "vendor_skip" / "ignored.py").write_text("SKIP = 1\n", encoding="utf-8")
    # Symlink escaping dep root must be skipped.
    (dep / "escape.txt").symlink_to(outside)
    # Symlink staying inside dep root is permitted.
    (dep / "internal_alias.py").symlink_to(dep / "src" / "core.py")

    # Duplicate large file (> 1024 bytes) should be deduplicated by compile_provenance_bundle.
    big_payload = "x = 'shared_contract_line'\n" * 80
    (repo / "shared.py").write_text(big_payload, encoding="utf-8")
    (dep / "shared.py").write_text(big_payload, encoding="utf-8")

    policy = load_writ_policy(repo)
    manifest, _prefix, _handoff, records, _diff_int, _head = writ.compile_local_writ_bundle(
        repo,
        policy=policy,
        out_dir=tmp_path / "bundle",
        dep_repos=[dep],
    )
    l1_by_path = {r["source_path"]: r for r in records if r["layer"] == "L1_REPO"}
    assert "deps/upstream_lib/src/core.py" in l1_by_path
    assert "deps/upstream_lib/internal_alias.py" in l1_by_path
    assert "deps/upstream_lib/index.html" not in l1_by_path
    assert "deps/upstream_lib/vendor_skip/ignored.py" not in l1_by_path
    assert "deps/upstream_lib/escape.txt" not in l1_by_path
    assert "TOP_SECRET_OUTSIDE_REPO" not in _prefix
    assert l1_by_path["deps/upstream_lib/shared.py"]["deduped"] is True
    assert manifest["deduped_records"] >= 1


def test_dep_repos_missing_path_raises_value_error(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    missing = tmp_path / "does_not_exist"
    with pytest.raises(ValueError, match="does not exist"):
        writ.compile_local_writ_bundle(repo, dep_repos=[missing])


def test_dep_repos_duplicate_basename_raises_value_error(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    dep_a = tmp_path / "a" / "pkg"
    dep_b = tmp_path / "b" / "pkg"
    dep_a.mkdir(parents=True)
    dep_b.mkdir(parents=True)
    (dep_a / "mod.py").write_text("X = 1\n", encoding="utf-8")
    (dep_b / "mod.py").write_text("X = 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate dependency repository"):
        writ.compile_local_writ_bundle(repo, dep_repos=[dep_a, dep_b])


def _setup_live_mock(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    receipt_status: str,
    model_answer: str,
) -> dict[str, Any]:
    (tmp_path / ".remand.toml").write_text(
        "[policy]\nrequire_execution_proof = true\nrequire_citation_proof = true\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        writ,
        "run_replay_command",
        lambda *_a, **_k: {"status": receipt_status, "command": "", "exit_code": None},
    )
    records = [
        {
            "record_id": "L2-0001",
            "layer": "L2_GOVERNANCE",
            "source_path": "github/pr/113",
            "text": "PR self-approval text",
            "deduped": False,
        }
    ]
    manifest = {
        "mission_id": "case",
        "unique_tokens_total": 10,
        "layer_unique_tokens": {"L1_REPO": 10},
        "repo": "repo",
        "base_commit": "aaa111",
        "instance_id": "repo@bbb222",
        "prefix_sha256": "0123456789abcdef0123456789abcdef",
    }
    monkeypatch.setattr(
        writ,
        "compile_local_writ_bundle",
        lambda *_a, **_k: (manifest, "prefix", "handoff", records, {}, "bbb222"),
    )
    bad_verdict = {
        "verdict": model_answer,
        "confidence": 0.9,
        "headline_finding": "Model finding",
        "executive_rationale": "Model rationale",
        "evidence_triptych": [
            {
                "slot": "SUPERSEDING_DECISION",
                "record_id": "L2-0001",
                "layer": "L2_GOVERNANCE",
                "source_path": "github/pr/113",
                "verbatim_excerpt": "PR self-approval text",
            }
        ],
        "commitment_ledger": [
            {
                "introduced_in": "L2-0001",
                "superseded_by": "L2-0001",
                "effective_status": "SUPERSEDED",
            }
        ],
    }
    monkeypatch.setattr(writ, "SubQClient", MagicMock())
    triage = Mock()
    triage.return_value.model_dump.return_value = {}
    monkeypatch.setattr(writ, "_snap_triage_without_trace", triage)
    monkeypatch.setattr(
        writ,
        "run_condition_c_full_4m",
        Mock(
            return_value={
                "verdict": bad_verdict,
                "prompt_tokens": 100,
                "cached_tokens": 50,
                "latency_ms": 10.0,
                "estimated_total_cost_usd": 0.001,
            }
        ),
    )
    return writ.run_writ(tmp_path, pr_spec="owner/repo#113")


def test_skipped_replay_with_bad_citation_logs_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = _setup_live_mock(tmp_path, monkeypatch, receipt_status="SKIPPED", model_answer="SHIP")
    assert ledger["verdict"] == "ABSTAIN"
    assert ledger["verdict_override_reason"] == "missing_execution_proof"
    assert "citation_guard_reason" not in ledger
    assert "current PR" in ledger["citation_guard_warning"]


def test_hold_with_bad_citation_sets_warning_without_changing_verdict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = _setup_live_mock(tmp_path, monkeypatch, receipt_status="PASS", model_answer="HOLD")
    assert ledger["verdict"] == "HOLD"
    assert ledger["verdict_override_reason"] is None
    assert "current PR" in ledger["hold_citation_warning"]


def test_cli_accepts_repeatable_dep_repo_stream_and_cache_key(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    dep1 = tmp_path / "dep1"
    dep2 = tmp_path / "dep2"
    dep1.mkdir()
    dep2.mkdir()
    (dep1 / "a.py").write_text("A = 1\n", encoding="utf-8")
    (dep2 / "b.py").write_text("B = 2\n", encoding="utf-8")

    standalone = typer.Typer()
    standalone.command()(writ_cmd)
    res = CliRunner().invoke(
        standalone,
        [
            "--repo",
            str(repo),
            "--dep-repo",
            str(dep1),
            "--dep-repo",
            str(dep2),
            "--stream",
            "--cache-key",
            "custom-key",
            "--dry-run",
        ],
    )
    assert res.exit_code == 0, res.output
    assert "REMAND WRIT: DRY_RUN" in res.output
