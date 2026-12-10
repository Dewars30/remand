"""Tests for Remand Writ local repo bundler and dry-run Decision Ledger emitter."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from remand.writ import compile_local_writ_bundle, run_writ


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


def test_writ_bundle_and_dry_run_ledger(tmp_path: Path) -> None:
    repo = tmp_path / "sample_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "ci@example.com")
    _git(repo, "config", "user.name", "CI")

    (repo / "CONTRIBUTING.md").write_text("Never modify tests to pass.\n", encoding="utf-8")
    (repo / "app.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8"
    )
    (repo / "docs").mkdir()
    (repo / "docs" / "index.html").write_text("<html>generated pdoc</html>", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init baseline")

    (repo / "app.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b + 1\n", encoding="utf-8"
    )
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "change add behavior")

    manifest, _prefix, _handoff, records = compile_local_writ_bundle(
        repo,
        base_ref="HEAD~1",
        head_ref="HEAD",
    )
    paths = [r["source_path"] for r in records]
    assert "app.py" in paths
    assert "docs/index.html" not in paths
    assert manifest["layer_unique_tokens"]["L1_REPO"] > 0
    assert manifest["layer_unique_tokens"]["L2_GOVERNANCE"] > 0
    assert manifest["layer_unique_tokens"]["L4_HANDOFF"] > 0

    out_ledger = tmp_path / "decision_ledger.json"
    ledger = run_writ(repo, base_ref="HEAD~1", head_ref="HEAD", out_path=out_ledger, dry_run=True)
    assert out_ledger.exists()
    loaded = json.loads(out_ledger.read_text(encoding="utf-8"))
    assert loaded["verdict"] == "DRY_RUN"
    assert len(loaded["writ_sha256"]) == 64
    assert ledger["writ_sha256"] == loaded["writ_sha256"]
