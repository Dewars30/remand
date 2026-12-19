"""Zero-dependency JSON-RPC 2.0 stdio MCP server for Remand."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, TextIO

from remand import __version__
from remand.bundle.compiler import sha256_text
from remand.config import SAVANT_DEFAULT_AUDIT_MAX_TOKENS, SAVANT_MAX_CONTEXT_TOKENS
from remand.writ import _citation_guard_reason, compile_local_writ_bundle, run_writ
from remand.writ_policy import load_writ_policy

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "remand-mcp", "version": __version__}

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "remand_size",
        "description": (
            "Compile a local L1-L4 provenance bundle in a temporary directory (no API call) "
            "and report local o200k_base token estimates and context fit with output headroom."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "description": "Path to local git repository."},
                "base": {"type": "string", "description": "Base git ref (default HEAD~1)."},
                "head": {"type": "string", "description": "Head git ref (default HEAD)."},
                "dep_repos": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional local dependency repository working directories.",
                },
                "config": {"type": "string", "description": "Optional path to .remand.toml."},
            },
            "required": ["repo"],
            "additionalProperties": False,
        },
    },
    {
        "name": "remand_audit",
        "description": (
            "Run a Remand Writ audit and return a hash-bound Decision Ledger summary. "
            "Defaults to dry_run=true and planning-only: repository-configured .remand.toml "
            "replay commands are NOT executed unless replay_cmd is explicitly supplied."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "description": "Path to local git repository."},
                "base": {"type": "string", "description": "Base git ref (default HEAD~1)."},
                "head": {"type": "string", "description": "Head git ref (default HEAD)."},
                "pr": {
                    "type": "string",
                    "description": "Optional GitHub PR spec ('owner/repo#123' or URL).",
                },
                "replay_cmd": {
                    "type": "string",
                    "description": (
                        "Optional explicit host shell verification command (executes on host unless "
                        "replay_docker_image is also passed; omitted skips replay even if "
                        ".remand.toml sets [replay].command)."
                    ),
                },
                "replay_docker_image": {
                    "type": "string",
                    "description": (
                        "Optional explicit Docker image for --network=none replay execution "
                        "(not inherited from .remand.toml when omitted)."
                    ),
                },
                "dep_repos": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional local dependency repository working directories.",
                },
                "dry_run": {
                    "type": "boolean",
                    "default": True,
                    "description": (
                        "Compile bundle without SubQ API (default true); replay stays skipped "
                        "unless replay_cmd is explicitly supplied."
                    ),
                },
                "config": {"type": "string", "description": "Optional path to .remand.toml."},
            },
            "required": ["repo"],
            "additionalProperties": False,
        },
    },
    {
        "name": "remand_verify_ledger",
        "description": "Verify the SHA-256 integrity hash (`writ_sha256`) of a Decision Ledger JSON file.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ledger_path": {
                    "type": "string",
                    "description": "Path to a Remand Writ decision_ledger.json file.",
                },
            },
            "required": ["ledger_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "remand_check_citation",
        "description": (
            "Run Remand's deterministic citation guard against a parsed verdict and compiled records."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "verdict_json": {
                    "type": "object",
                    "description": "Parsed verdict object with evidence_triptych and commitment_ledger.",
                },
                "records_json": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Compiled bundle records list.",
                },
                "pr_spec": {
                    "type": "string",
                    "description": "Optional GitHub PR spec ('owner/repo#123' or URL).",
                },
                "distinct_base": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether base_commit differs from head_commit.",
                },
            },
            "required": ["verdict_json", "records_json"],
            "additionalProperties": False,
        },
    },
]

_TOOL_SCHEMAS = {tool["name"]: tool["inputSchema"] for tool in TOOL_DEFINITIONS}


def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _require_str(args: dict[str, Any], key: str) -> str:
    val = args.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"'{key}' must be a non-empty string.")
    return val


def _optional_str(args: dict[str, Any], key: str, default: str | None = None) -> str | None:
    if key not in args or args[key] is None:
        return default
    val = args[key]
    if not isinstance(val, str):
        raise ValueError(f"'{key}' must be a string.")
    return val


def _optional_dep_repos(args: dict[str, Any]) -> list[Path] | None:
    raw = args.get("dep_repos")
    if raw is None:
        return None
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise ValueError("'dep_repos' must be a list of path strings.")
    return [Path(item) for item in raw]


def _check_allowed_keys(tool_name: str, args: dict[str, Any]) -> None:
    allowed = set(_TOOL_SCHEMAS[tool_name]["properties"].keys())
    unknown = sorted(set(args.keys()) - allowed)
    if unknown:
        raise ValueError(f"Unexpected argument(s) for {tool_name}: {', '.join(unknown)}.")


def _tool_remand_size(args: dict[str, Any]) -> dict[str, Any]:
    repo = Path(_require_str(args, "repo")).expanduser().resolve()
    base = _optional_str(args, "base", "HEAD~1") or "HEAD~1"
    head = _optional_str(args, "head", "HEAD") or "HEAD"
    dep_repos = _optional_dep_repos(args)
    config = _optional_str(args, "config")
    config_path = Path(config).expanduser().resolve() if config else None
    policy = load_writ_policy(repo, config_path=config_path)
    with tempfile.TemporaryDirectory(prefix="remand-size-") as tmp:
        manifest, _prefix, _handoff, _records, diff_integrity, _head_sha = (
            compile_local_writ_bundle(
                repo,
                base_ref=base,
                head_ref=head,
                out_dir=Path(tmp),
                policy=policy,
                dep_repos=dep_repos,
            )
        )
    total = int(manifest["unique_tokens_total"])
    return {
        "unique_tokens_total": total,
        "token_estimate_kind": "local_o200k_base",
        "savant_max_context_tokens": SAVANT_MAX_CONTEXT_TOKENS,
        "output_headroom_reserved": SAVANT_DEFAULT_AUDIT_MAX_TOKENS,
        "layer_unique_tokens": manifest["layer_unique_tokens"],
        "total_records": int(manifest["total_records"]),
        "prefix_sha256": manifest["prefix_sha256"],
        "fits_4m": total <= SAVANT_MAX_CONTEXT_TOKENS,
        "fits_4m_with_headroom": (total + SAVANT_DEFAULT_AUDIT_MAX_TOKENS)
        <= SAVANT_MAX_CONTEXT_TOKENS,
        "diff_integrity": diff_integrity,
    }


def _tool_remand_audit(args: dict[str, Any]) -> dict[str, Any]:
    repo = Path(_require_str(args, "repo")).expanduser().resolve()
    base = _optional_str(args, "base", "HEAD~1") or "HEAD~1"
    head = _optional_str(args, "head", "HEAD") or "HEAD"
    pr = _optional_str(args, "pr")
    replay_cmd = _optional_str(args, "replay_cmd")
    replay_docker_image = _optional_str(args, "replay_docker_image")
    dep_repos = _optional_dep_repos(args)
    config = _optional_str(args, "config")
    config_path = Path(config).expanduser().resolve() if config else None
    raw_dry_run = args.get("dry_run", True)
    if not isinstance(raw_dry_run, bool):
        raise ValueError("'dry_run' must be a boolean.")
    dry_run = raw_dry_run

    if not dry_run and not os.environ.get("SUBQ_API_KEY", "").strip():
        raise ValueError(
            "SUBQ_API_KEY is not set; cannot run live audit (set dry_run=true for offline mode)."
        )

    ledger = run_writ(
        repo,
        base_ref=base,
        head_ref=head,
        dry_run=dry_run,
        config_path=config_path,
        pr_spec=pr,
        replay_cmd=replay_cmd,
        replay_docker_image=replay_docker_image,
        dep_repos=dep_repos,
        allow_policy_replay=False,
    )
    receipt = ledger.get("execution_receipt") or {}
    summary: dict[str, Any] = {
        "mode": ledger.get("mode"),
        "verdict": ledger.get("verdict"),
        "confidence": ledger.get("confidence"),
        "verdict_override_reason": ledger.get("verdict_override_reason"),
        "headline_finding": ledger.get("headline_finding"),
        "executive_rationale": ledger.get("executive_rationale"),
        "replay_status": receipt.get("status", "SKIPPED"),
        "execution_receipt": receipt,
        "writ_sha256": ledger.get("writ_sha256"),
        "prefix_sha256": ledger.get("prefix_sha256"),
        "unique_tokens_total": ledger.get("unique_tokens_total"),
        "layer_unique_tokens": ledger.get("layer_unique_tokens"),
        "repo": ledger.get("repo"),
        "base_commit": ledger.get("base_commit"),
        "head_commit": ledger.get("head_commit"),
        "diff_integrity": ledger.get("diff_integrity"),
    }
    if "citation_guard_reason" in ledger:
        summary["citation_guard_reason"] = ledger["citation_guard_reason"]
    if "citation_guard_warning" in ledger:
        summary["citation_guard_warning"] = ledger["citation_guard_warning"]
    if "hold_citation_warning" in ledger:
        summary["hold_citation_warning"] = ledger["hold_citation_warning"]
    if "telemetry" in ledger:
        summary["telemetry"] = ledger["telemetry"]
    return summary


def _tool_remand_verify_ledger(args: dict[str, Any]) -> dict[str, Any]:
    ledger_path = Path(_require_str(args, "ledger_path")).expanduser()
    if not ledger_path.is_file():
        raise ValueError(f"Ledger file does not exist: {ledger_path}")
    data = json.loads(ledger_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Ledger JSON root must be an object.")
    recorded = data.get("writ_sha256")
    copy = {k: v for k, v in data.items() if k != "writ_sha256"}
    computed = sha256_text(json.dumps(copy, sort_keys=True))
    return {
        "valid": isinstance(recorded, str) and recorded == computed,
        "recorded_sha256": recorded,
        "computed_sha256": computed,
        "verdict": data.get("verdict"),
        "mode": data.get("mode"),
    }


def _tool_remand_check_citation(args: dict[str, Any]) -> dict[str, Any]:
    verdict_json = args.get("verdict_json")
    records_json = args.get("records_json")
    if not isinstance(verdict_json, dict):
        raise ValueError("'verdict_json' must be a JSON object.")
    if not isinstance(records_json, list) or not all(isinstance(r, dict) for r in records_json):
        raise ValueError("'records_json' must be a list of JSON objects.")
    pr_spec = _optional_str(args, "pr_spec")
    raw_distinct = args.get("distinct_base", False)
    if not isinstance(raw_distinct, bool):
        raise ValueError("'distinct_base' must be a boolean.")
    reason = _citation_guard_reason(
        verdict_json,
        records_json,
        pr_spec,
        distinct_base=raw_distinct,
    )
    return {"passed": reason is None, "reason": reason}


_TOOL_HANDLERS = {
    "remand_size": _tool_remand_size,
    "remand_audit": _tool_remand_audit,
    "remand_verify_ledger": _tool_remand_verify_ledger,
    "remand_check_citation": _tool_remand_check_citation,
}


def handle_request(request: Any) -> dict[str, Any] | None:
    """Process a single decoded JSON-RPC 2.0 request dict; return None for notifications."""
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
        req_id = request.get("id") if isinstance(request, dict) else None
        return _jsonrpc_error(req_id, -32600, "Invalid Request: expected JSON-RPC 2.0 object.")

    method = request.get("method")
    if not isinstance(method, str):
        return _jsonrpc_error(request.get("id"), -32600, "Invalid Request: missing method string.")

    is_notification = "id" not in request or method == "notifications/initialized"
    req_id = request.get("id")
    params = request.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        if is_notification:
            return None
        return _jsonrpc_error(req_id, -32602, "Invalid params: expected object.")

    if method == "notifications/initialized" or (
        is_notification and method.startswith("notifications/")
    ):
        return None
    if is_notification:
        return None

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": dict(SERVER_INFO),
            },
        )
    if method == "ping":
        return _jsonrpc_result(req_id, {})
    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": TOOL_DEFINITIONS})
    if method == "tools/call":
        tool_name = params.get("name")
        if not isinstance(tool_name, str) or tool_name not in _TOOL_HANDLERS:
            return _jsonrpc_error(req_id, -32602, f"Unknown tool: {tool_name!r}")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        elif not isinstance(arguments, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid tool arguments: expected object.")

        try:
            _check_allowed_keys(tool_name, arguments)
            with contextlib.redirect_stdout(sys.stderr):
                payload = _TOOL_HANDLERS[tool_name](arguments)
        except Exception as exc:
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                    "isError": True,
                },
            )
        return _jsonrpc_result(
            req_id,
            {
                "content": [
                    {"type": "text", "text": json.dumps(payload, indent=2, sort_keys=True)}
                ],
                "isError": False,
            },
        )

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def serve(stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
    """Run the newline-delimited JSON-RPC 2.0 MCP loop until EOF."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout

    for line in in_stream:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            request = json.loads(stripped)
        except json.JSONDecodeError as exc:
            response: dict[str, Any] | None = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
        else:
            response = handle_request(request)
        if response is not None:
            out_stream.write(json.dumps(response) + "\n")
            out_stream.flush()


def main() -> None:
    """CLI entry point for `remand-mcp`."""
    serve(sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
