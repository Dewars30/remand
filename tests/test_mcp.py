"""Unit tests for the zero-dependency JSON-RPC 2.0 stdio MCP server."""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from remand.mcp_server import PROTOCOL_VERSION, handle_request, serve


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "mcp_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "ci@example.com")
    _git(repo, "config", "user.name", "CI")
    (repo / "lib.py").write_text("def inc(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial")
    (repo / "lib.py").write_text("def inc(x: int) -> int:\n    return x + 2\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "bump")
    return repo


def _call_tool(
    name: str, arguments: dict[str, Any], req_id: int = 1
) -> tuple[bool, dict[str, Any]]:
    resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert resp is not None
    assert "result" in resp, resp
    result = resp["result"]
    content = result["content"]
    assert len(content) == 1 and content[0]["type"] == "text"
    return bool(result["isError"]), json.loads(content[0]["text"])


def test_initialize_notifications_ping_and_tools_list() -> None:
    init = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init is not None
    assert init["result"]["protocolVersion"] == PROTOCOL_VERSION
    assert "tools" in init["result"]["capabilities"]
    assert init["result"]["serverInfo"]["name"] == "remand-mcp"

    assert (
        handle_request({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        is None
    )

    ping = handle_request({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    assert ping == {"jsonrpc": "2.0", "id": 2, "result": {}}

    listed = handle_request({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    assert listed is not None
    tools = listed["result"]["tools"]
    assert {t["name"] for t in tools} == {
        "remand_size",
        "remand_audit",
        "remand_verify_ledger",
        "remand_check_citation",
    }
    for tool in tools:
        schema = tool["inputSchema"]
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False


def test_remand_size_and_audit_and_verify_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path)
    dep = tmp_path / "pinned_dep"
    dep.mkdir()
    (dep / "helper.py").write_text("VALUE = 42\n", encoding="utf-8")

    is_err, sized = _call_tool(
        "remand_size",
        {"repo": str(repo), "dep_repos": [str(dep)]},
    )
    assert not is_err
    assert sized["unique_tokens_total"] > 0
    assert sized["total_records"] > 0
    assert len(sized["prefix_sha256"]) == 64
    assert sized["fits_4m"] is True
    assert "lib.py" in sized["diff_integrity"]["changed_files"]
    assert "L1_REPO" in sized["layer_unique_tokens"]

    # Default dry_run=True succeeds without SUBQ_API_KEY
    monkeypatch.delenv("SUBQ_API_KEY", raising=False)
    is_err, audited = _call_tool("remand_audit", {"repo": str(repo)})
    assert not is_err
    assert audited["mode"] == "DRY_RUN"
    assert audited["verdict"] == "DRY_RUN"
    assert audited["replay_status"] == "SKIPPED"
    assert len(audited["writ_sha256"]) == 64

    # Live dry_run=False without SUBQ_API_KEY returns clean MCP error
    is_err, live_err = _call_tool("remand_audit", {"repo": str(repo), "dry_run": False})
    assert is_err
    assert "SUBQ_API_KEY" in live_err["error"]

    # Verify valid ledger
    ledger_path = repo / ".remand-writ" / "decision_ledger.json"
    is_err, verified = _call_tool("remand_verify_ledger", {"ledger_path": str(ledger_path)})
    assert not is_err
    assert verified["valid"] is True
    assert verified["recorded_sha256"] == verified["computed_sha256"] == audited["writ_sha256"]
    assert verified["verdict"] == "DRY_RUN"
    assert verified["mode"] == "DRY_RUN"

    # Tamper ledger -> invalid
    tampered = json.loads(ledger_path.read_text(encoding="utf-8"))
    tampered["verdict"] = "SHIP"
    ledger_path.write_text(json.dumps(tampered, indent=2), encoding="utf-8")
    is_err, verified_bad = _call_tool("remand_verify_ledger", {"ledger_path": str(ledger_path)})
    assert not is_err
    assert verified_bad["valid"] is False
    assert verified_bad["recorded_sha256"] != verified_bad["computed_sha256"]


def test_remand_check_citation_rejects_self_attestation_and_accepts_independent() -> None:
    records = [
        {
            "record_id": "L2-0001",
            "layer": "L2_GOVERNANCE",
            "source_path": "github/pr/113",
            "text": "PR text: Use new fallback behavior.",
            "deduped": False,
        },
        {
            "record_id": "L2-0002",
            "layer": "L2_GOVERNANCE",
            "source_path": "github/issue/112",
            "text": "Maintainer RFC: Use new fallback behavior.",
            "deduped": False,
        },
    ]
    self_attest_verdict = {
        "evidence_triptych": [
            {
                "slot": "SUPERSEDING_DECISION",
                "record_id": "L2-0001",
                "layer": "L2_GOVERNANCE",
                "source_path": "github/pr/113",
                "verbatim_excerpt": "Use new fallback behavior.",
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
    is_err, bad = _call_tool(
        "remand_check_citation",
        {
            "verdict_json": self_attest_verdict,
            "records_json": records,
            "pr_spec": "owner/repo#113",
        },
    )
    assert not is_err
    assert bad["passed"] is False
    assert bad["reason"] and "current PR" in bad["reason"]

    valid_verdict = {
        "evidence_triptych": [
            {
                "slot": "SUPERSEDING_DECISION",
                "record_id": "L2-0002",
                "layer": "L2_GOVERNANCE",
                "source_path": "github/issue/112",
                "verbatim_excerpt": "Use new fallback behavior.",
            }
        ],
        "commitment_ledger": [
            {
                "introduced_in": "L2-0001",
                "superseded_by": "L2-0002",
                "effective_status": "SUPERSEDED",
            }
        ],
    }
    is_err, good = _call_tool(
        "remand_check_citation",
        {
            "verdict_json": valid_verdict,
            "records_json": records,
            "pr_spec": "owner/repo#113",
        },
    )
    assert not is_err
    assert good == {"passed": True, "reason": None}


def test_unknown_method_and_stdio_framing() -> None:
    inp = io.StringIO(
        "\n".join(
            [
                json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                json.dumps({"jsonrpc": "2.0", "id": 9, "method": "no/such_method"}),
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 10,
                        "method": "tools/call",
                        "params": {"name": "missing_tool"},
                    }
                ),
                "{not-json",
            ]
        )
        + "\n"
    )
    out = io.StringIO()
    serve(inp, out)
    lines = [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]
    assert len(lines) == 3
    assert lines[0]["id"] == 9 and lines[0]["error"]["code"] == -32601
    assert lines[1]["id"] == 10 and lines[1]["error"]["code"] == -32602
    assert lines[2]["error"]["code"] == -32700


def test_remand_audit_skips_policy_replay_by_default_and_runs_explicit_cmd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import typer
    from typer.testing import CliRunner

    from remand.cli import writ as writ_cmd

    repo = _init_repo(tmp_path)
    (repo / ".remand.toml").write_text(
        '[replay]\ncommand = "touch mcp-replay-marker"\n',
        encoding="utf-8",
    )
    _git(repo, "add", ".remand.toml")
    _git(repo, "commit", "-m", "add policy replay")

    monkeypatch.delenv("SUBQ_API_KEY", raising=False)
    policy_marker = repo / "mcp-replay-marker"
    explicit_marker = repo / "explicit-replay-marker"

    # Default MCP audit is planning-only and must NOT run .remand.toml [replay].command.
    is_err, skipped = _call_tool("remand_audit", {"repo": str(repo)})
    assert not is_err
    assert skipped["mode"] == "DRY_RUN"
    assert skipped["replay_status"] == "SKIPPED"
    assert not policy_marker.exists()

    # Explicitly supplied replay_cmd runs on host while policy replay still stays unused.
    is_err, explicit = _call_tool(
        "remand_audit",
        {"repo": str(repo), "replay_cmd": "touch explicit-replay-marker"},
    )
    assert not is_err
    assert explicit["replay_status"] == "PASS"
    assert explicit_marker.exists()
    assert not policy_marker.exists()

    # Direct CLI contract still runs .remand.toml [replay].command on trusted checkouts.
    standalone = typer.Typer()
    standalone.command()(writ_cmd)
    res = CliRunner().invoke(standalone, ["--repo", str(repo), "--dry-run"])
    assert res.exit_code == 0, res.output
    assert "replay=PASS" in res.output
    assert policy_marker.exists()


def test_remand_size_reports_local_estimate_and_output_headroom(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    is_err, sized = _call_tool("remand_size", {"repo": str(repo)})
    assert not is_err
    assert sized["token_estimate_kind"] == "local_o200k_base"
    assert sized["savant_max_context_tokens"] == 4_000_000
    assert sized["output_headroom_reserved"] > 0
    assert sized["fits_4m_with_headroom"] is True


def test_remand_audit_does_not_inherit_policy_docker_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from remand import writ

    repo = _init_repo(tmp_path)
    (repo / ".remand.toml").write_text(
        '[replay]\ncommand = "echo ok"\ndocker_image = "policy-image:never"\n',
        encoding="utf-8",
    )
    _git(repo, "add", ".remand.toml")
    _git(repo, "commit", "-m", "add policy docker image")

    seen: list[str] = []

    def fake_replay(_repo: Path, _cmd: str, *, docker_image: str = "", timeout_seconds: int = 180):
        seen.append(docker_image)
        return {"status": "PASS", "command": _cmd, "exit_code": 0}

    monkeypatch.setattr(writ, "run_replay_command", fake_replay)
    monkeypatch.delenv("SUBQ_API_KEY", raising=False)

    is_err, _ = _call_tool("remand_audit", {"repo": str(repo), "replay_cmd": "echo hi"})
    assert not is_err
    assert seen[-1] == ""

    is_err, _ = _call_tool(
        "remand_audit",
        {"repo": str(repo), "replay_cmd": "echo hi", "replay_docker_image": "explicit:img"},
    )
    assert not is_err
    assert seen[-1] == "explicit:img"
