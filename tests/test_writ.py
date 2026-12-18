"""Tests for Remand Writ policy, diff-integrity scan, replay receipts, reporters, and CLI."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import httpx
import pytest
import typer
from typer.testing import CliRunner

from remand.cli import writ
from remand.writ import compile_local_writ_bundle, run_writ
from remand.writ_policy import analyze_diff_integrity, load_writ_policy, path_matches_any
from remand.writ_reporters import (
    INTOTO_PREDICATE_TYPE,
    STICKY_COMMENT_MARKER,
    build_intoto_statement,
    build_sarif_report,
    fetch_github_pr_governance,
    parse_pr_spec,
    render_writ_markdown,
    upsert_sticky_pr_comment,
)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


def _init_sample_repo(tmp_path: Path) -> Path:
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
    (repo / "fixtures").mkdir()
    (repo / "fixtures" / "big.json").write_text('{"huge": true}\n', encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init baseline")

    (repo / "app.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b + 1\n", encoding="utf-8"
    )
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "change add behavior")
    return repo


def test_writ_bundle_policy_and_dry_run_ledger(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    (repo / ".remand.toml").write_text(
        """
[policy]
fail_on = ["HOLD", "ABSTAIN"]

[provenance]
governance_paths = ["CONTRIBUTING.md"]
exclude_globs = ["**/*.html", "fixtures/**"]

[replay]
command = "python3 -c 'print(1 + 1)'"
""",
        encoding="utf-8",
    )

    policy = load_writ_policy(repo)
    assert policy.policy.fail_on == ["HOLD", "ABSTAIN"]
    assert path_matches_any("fixtures/big.json", policy.provenance.exclude_globs)

    manifest, _prefix, _handoff, records, diff_int, head_sha = compile_local_writ_bundle(
        repo,
        base_ref="HEAD~1",
        head_ref="HEAD",
        policy=policy,
    )
    paths = [r["source_path"] for r in records]
    assert "app.py" in paths
    assert "docs/index.html" not in paths
    assert "fixtures/big.json" not in paths
    assert "app.py" in diff_int["changed_files"]
    assert len(head_sha) == 40
    assert manifest["layer_unique_tokens"]["L1_REPO"] > 0
    assert manifest["layer_unique_tokens"]["L2_GOVERNANCE"] > 0
    assert manifest["layer_unique_tokens"]["L4_HANDOFF"] > 0

    out_dir = tmp_path / "writ_out"
    ledger = run_writ(
        repo,
        base_ref="HEAD~1",
        head_ref="HEAD",
        out_path=out_dir / "decision_ledger.json",
        markdown_out=out_dir / "decision_ledger.md",
        intoto_out=out_dir / "decision_ledger.intoto.json",
        sarif_out=out_dir / "remand_writ.sarif",
        dry_run=True,
    )
    assert ledger["schema_version"] == "1.1"
    assert ledger["verdict"] == "DRY_RUN"
    assert ledger["execution_receipt"]["status"] == "PASS"
    assert len(ledger["execution_receipt"]["receipt_sha256"]) == 64
    assert len(ledger["writ_sha256"]) == 64

    md = (out_dir / "decision_ledger.md").read_text(encoding="utf-8")
    assert STICKY_COMMENT_MARKER in md
    assert "### Remand Writ — `Replay PASS · Recommendation DRY_RUN`" in md

    stmt = json.loads((out_dir / "decision_ledger.intoto.json").read_text(encoding="utf-8"))
    assert stmt["_type"] == "https://in-toto.io/Statement/v1"
    assert stmt["predicateType"] == INTOTO_PREDICATE_TYPE
    assert stmt["subject"][0]["digest"]["sha256"] == ledger["writ_sha256"]

    sarif = json.loads((out_dir / "remand_writ.sarif").read_text(encoding="utf-8"))
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["results"] == []


def test_diff_integrity_detects_false_green_patterns() -> None:
    diff = """diff --git a/tests/test_api.py b/tests/test_api.py
index 1111111..2222222 100644
--- a/tests/test_api.py
+++ b/tests/test_api.py
@@ -1,4 +1,5 @@
+@pytest.mark.skip(reason="flaky")
 def test_contract():
-    assert result == 42  # exact match
-    assert status == "ok"
+    val = result  # noqa: F841
+    assert True
diff --git a/.github/workflows/ci.yml b/.github/workflows/ci.yml
index 3333333..4444444 100644
--- a/.github/workflows/ci.yml
+++ b/.github/workflows/ci.yml
@@ -5,2 +5,2 @@
-      - run: pytest -q
+      - run: pytest -q || true
"""
    scan = analyze_diff_integrity(diff)
    assert scan["changed_files"] == [".github/workflows/ci.yml", "tests/test_api.py"]
    assert scan["test_files_modified"] == ["tests/test_api.py"]
    assert scan["ci_workflow_files_modified"] == [".github/workflows/ci.yml"]
    assert scan["assertions_removed"] == 2
    assert scan["assertions_added"] == 1
    assert scan["skip_markers_added"] == 1
    assert scan["lint_suppressions_added"] == 1
    assert scan["ci_bypass_patterns_added"] == 1
    assert scan["has_suspicious_signals"] is True


def test_replay_failure_forces_hold_and_emits_sarif(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    sarif_path = tmp_path / "fail.sarif"
    ledger = run_writ(
        repo,
        base_ref="HEAD~1",
        head_ref="HEAD",
        replay_cmd="python3 -c 'import sys; sys.exit(1)'",
        sarif_out=sarif_path,
        dry_run=True,
    )
    assert ledger["execution_receipt"]["status"] == "FAIL"
    assert ledger["execution_receipt"]["exit_code"] == 1
    assert ledger["verdict"] == "HOLD"
    assert ledger["verdict_override_reason"] == "deterministic_replay_failed"

    sarif = json.loads(sarif_path.read_text(encoding="utf-8"))
    rule_ids = {r["ruleId"] for r in sarif["runs"][0]["results"]}
    assert "REMAND-REPLAY-FAIL" in rule_ids
    assert "REMAND-HOLD" in rule_ids

    # Check in-toto statement and Markdown rendering reflect HOLD + structured ledger/triptych
    stmt = build_intoto_statement(ledger)
    assert stmt["predicate"]["verdict"] == "HOLD"
    assert stmt["predicate"]["verdict_override_reason"] == "deterministic_replay_failed"
    ledger_with_rows = dict(ledger)
    ledger_with_rows["decision_ledger"] = [
        {
            "commitment_id": "C-01",
            "summary": "Maintainer RFC authorizes regression update.",
            "introduced_in": "L2-0023",
            "superseded_by": "NONE",
            "effective_status": "ACTIVE",
        }
    ]
    ledger_with_rows["evidence_triptych"] = [
        {
            "slot": "SUPERSEDING_DECISION",
            "record_id": "L2-0023",
            "source_path": "git/commit/3bf49de",
            "claim": "Authorizes remand-writ tests.",
        }
    ]
    rendered_md = render_writ_markdown(ledger_with_rows)
    assert "### Remand Writ — `Replay FAIL · Recommendation HOLD`" in rendered_md
    assert "L2-0023 -> NONE" in rendered_md
    assert "SUPERSEDING_DECISION" in rendered_md


@pytest.mark.parametrize(
    ("ledger", "replay", "recommendation"),
    [
        ({"verdict": "SHIP", "execution_receipt": {"status": "SKIPPED"}}, "SKIPPED", "SHIP"),
        ({"verdict": "SHIP", "execution_receipt": {"status": "PASS"}}, "PASS", "SHIP"),
        ({"verdict": "HOLD", "execution_receipt": {"status": "PASS"}}, "PASS", "HOLD"),
        ({"verdict": "ABSTAIN", "execution_receipt": {"status": "SKIPPED"}}, "SKIPPED", "ABSTAIN"),
        ({"schema_version": "1.0", "verdict": "SHIP"}, "UNKNOWN", "SHIP"),
        ({"verdict": "SHIP", "execution_receipt": {"status": None}}, "UNKNOWN", "SHIP"),
        ({"execution_receipt": {"status": "PASS"}}, "PASS", "UNKNOWN"),
        ({}, "UNKNOWN", "UNKNOWN"),
    ],
)
def test_render_writ_markdown_labels_replay_and_recommendation(
    ledger: dict, replay: str, recommendation: str
) -> None:
    rendered = render_writ_markdown(ledger)
    assert rendered.splitlines()[1] == (
        f"### Remand Writ — `Replay {replay} · Recommendation {recommendation}`"
    )
    assert f"| **Deterministic Replay** | `{replay}`" in rendered


def test_render_writ_markdown_archived_font_ledger() -> None:
    archive = (
        Path(__file__).resolve().parents[1] / "data/public/docket/ledgers/minthold__games__113.json"
    )
    ledger = json.loads(archive.read_text(encoding="utf-8"))
    rendered = render_writ_markdown(ledger)
    assert rendered.splitlines()[1] == "### Remand Writ — `Replay SKIPPED · Recommendation SHIP`"
    assert "| **Deterministic Replay** | `SKIPPED`" in rendered


def test_github_pr_governance_and_sticky_comment_upsert() -> None:
    assert parse_pr_spec("Dewars30/remand#42") == ("Dewars30", "remand", 42)
    assert parse_pr_spec("https://github.com/Dewars30/remand/pull/42") == ("Dewars30", "remand", 42)

    requests_seen: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        requests_seen.append((request.method, path))
        if request.method == "GET" and path == "/repos/Dewars30/remand/pulls/42":
            return httpx.Response(
                200,
                json={
                    "title": "Allow fallback per #41",
                    "body": "Implements variance discussed in #41.",
                    "state": "open",
                    "created_at": "2026-12-09T10:00:00Z",
                    "user": {"login": "alice"},
                },
            )
        if request.method == "GET" and path == "/repos/Dewars30/remand/issues/42/comments":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 9001,
                        "created_at": "2026-12-09T11:00:00Z",
                        "user": {"login": "remand-bot"},
                        "body": f"{STICKY_COMMENT_MARKER}\nold run",
                    }
                ],
            )
        if request.method == "GET" and path == "/repos/Dewars30/remand/pulls/42/comments":
            return httpx.Response(200, json=[])
        if request.method == "GET" and path == "/repos/Dewars30/remand/issues/41":
            return httpx.Response(
                200,
                json={
                    "title": "Decision VAR-41",
                    "body": "Approved tolerance.",
                    "state": "closed",
                    "created_at": "2026-12-08T09:00:00Z",
                    "user": {"login": "maintainer"},
                },
            )
        if request.method == "GET" and path == "/repos/Dewars30/remand/issues/41/comments":
            return httpx.Response(200, json=[])
        if request.method == "PATCH" and path == "/repos/Dewars30/remand/issues/comments/9001":
            return httpx.Response(200, json={"id": 9001, "html_url": "https://example.com/c/9001"})
        if request.method == "POST" and path == "/repos/Dewars30/remand/issues/99/comments":
            return httpx.Response(201, json={"id": 9002, "html_url": "https://example.com/c/9002"})
        if request.method == "GET" and path == "/repos/Dewars30/remand/issues/99/comments":
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="https://api.github.com", transport=transport) as client:
        gov_items = fetch_github_pr_governance("Dewars30/remand#42", token="tok", client=client)
        assert [x["source_path"] for x in gov_items] == ["github/issue/41", "github/pr/42"]
        assert "Approved tolerance." in gov_items[0]["text"]

        upd = upsert_sticky_pr_comment("Dewars30/remand#42", "new body", token="tok", client=client)
        assert upd["action"] == "updated"
        assert upd["comment_id"] == 9001

        crt = upsert_sticky_pr_comment(
            "Dewars30/remand#99", "first body", token="tok", client=client
        )
        assert crt["action"] == "created"
        assert crt["comment_id"] == 9002

    assert ("PATCH", "/repos/Dewars30/remand/issues/comments/9001") in requests_seen
    assert ("POST", "/repos/Dewars30/remand/issues/99/comments") in requests_seen


def test_standalone_writ_cli_exit_codes(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    standalone_app = typer.Typer()
    standalone_app.command()(writ)
    runner = CliRunner()

    res_ok = runner.invoke(
        standalone_app,
        ["--repo", str(repo), "--base", "HEAD~1", "--head", "HEAD", "--dry-run"],
    )
    assert res_ok.exit_code == 0, res_ok.output
    assert "REMAND WRIT: DRY_RUN" in res_ok.output

    res_hold = runner.invoke(
        standalone_app,
        [
            "--repo",
            str(repo),
            "--base",
            "HEAD~1",
            "--head",
            "HEAD",
            "--replay-cmd",
            "python3 -c 'import sys; sys.exit(1)'",
            "--dry-run",
        ],
    )
    assert res_hold.exit_code == 2, res_hold.output
    assert "REMAND WRIT: HOLD" in res_hold.output
    assert build_sarif_report(
        json.loads((repo / ".remand-writ" / "decision_ledger.json").read_text(encoding="utf-8"))
    )["runs"][0]["results"]


def test_writ_without_api_key_exits_cleanly_and_dry_run_still_works(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SUBQ_API_KEY", raising=False)
    repo = _init_sample_repo(tmp_path)
    standalone_app = typer.Typer()
    standalone_app.command()(writ)
    res = CliRunner().invoke(standalone_app, ["--repo", str(repo)])
    assert res.exit_code == 1
    assert "SUBQ_API_KEY is not set" in res.output and "--dry-run" in res.output
    assert res.exception is None or isinstance(res.exception, SystemExit)  # no traceback
    ok = CliRunner().invoke(standalone_app, ["--repo", str(repo), "--dry-run"])
    assert ok.exit_code == 0, ok.output


def test_pr_comment_403_on_fork_degrades_to_job_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    def forbidden(*_a: object, **_k: object) -> dict:
        req = httpx.Request("POST", "https://api.github.com/repos/o/r/issues/1/comments")
        raise httpx.HTTPStatusError("403", request=req, response=httpx.Response(403, request=req))

    monkeypatch.setattr("remand.writ.upsert_sticky_pr_comment", forbidden)
    monkeypatch.setattr("remand.writ.fetch_github_pr_governance", lambda *_a, **_k: [])
    repo = _init_sample_repo(tmp_path)
    ledger = run_writ(
        repo,
        dry_run=True,
        pr_spec="o/r#1",
        github_token="read-only-token",
        post_pr_comment=True,
        write_step_summary=False,
    )
    assert ledger["pr_comment"]["action"] == "skipped"
    assert "::warning" in capsys.readouterr().err
    assert summary.read_text().strip()  # the report landed in the job summary instead


def test_writ_single_commit_repo_falls_back_cleanly(tmp_path: Path) -> None:
    repo = tmp_path / "single"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "ci@example.com")
    _git(repo, "config", "user.name", "CI")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "one")

    standalone_app = typer.Typer()
    standalone_app.command()(writ)
    res = CliRunner().invoke(standalone_app, ["--repo", str(repo), "--dry-run"])
    assert res.exit_code == 0, res.output
    assert "DRY_RUN" in res.output

    ledger_path = repo / ".remand-writ" / "decision_ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert ledger["base_commit"] == ledger["head_commit"]
    assert "single_commit_fallback" in ledger.get("base_ref_note", "")
    assert "a.py" in ledger["diff_integrity"]["changed_files"]


def test_writ_invalid_base_ref_exits_cleanly_without_traceback(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    standalone_app = typer.Typer()
    standalone_app.command()(writ)
    res = CliRunner().invoke(
        standalone_app, ["--repo", str(repo), "--base", "does-not-exist", "--dry-run"]
    )
    assert res.exit_code == 1
    assert "does-not-exist" in res.output
    assert "Traceback" not in res.output
    assert res.exception is None or isinstance(res.exception, SystemExit)
