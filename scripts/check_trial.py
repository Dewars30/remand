"""Reproduce five live-audit outcomes with fixed responses, locally.

From the repository root with Remand's dependencies installed:
    PYTHONPATH=src python -B scripts/check_trial.py

Requires Git and Bash. The temporary repository and ledgers are removed on exit.
The fixture uses a byte tokenizer to avoid downloading a vocabulary. It checks
verdicts and exit codes, not production token counts or hosted Actions.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest.mock import patch

import tiktoken
from typer.testing import CliRunner

import remand.writ as engine
from remand.bundle import compiler
from remand.cli import app

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/remand-writ.yml"
CONFIG = ROOT / ".remand.toml"


def replay_gate_script(workflow: Path = WORKFLOW) -> str:
    """Read the gate's literal run block, requiring its expected step wiring."""
    steps = re.split(r"(?m)^      - ", workflow.read_text(encoding="utf-8"))
    gates = [
        step
        for step in steps
        if step.startswith("name: Require a passing replay for live audits\n")
    ]
    if len(gates) != 1:
        raise RuntimeError("Expected one live-audit replay gate in the repository workflow")
    # This is intentionally limited to the current literal YAML step format.
    # If the condition or output binding changes, update the local simulation.
    match = re.fullmatch(
        r"name: Require a passing replay for live audits\n"
        r"        if: \${{ !inputs\.dry_run }}\n"
        r"        env:\n"
        r"          REPLAY_STATUS: \${{ steps\.writ\.outputs\.replay-status }}\n"
        r"        run: \|\n"
        r"((?: {10}[^\n]*\n)+)\n*",
        gates[0],
    )
    if match is None:
        raise RuntimeError("Live-audit replay gate wiring changed; update the local simulation")
    return dedent(match[1])


def run_replay_gate(replay: str | None, *, dry_run: bool = False) -> int | None:
    script = replay_gate_script()
    if dry_run:
        return None  # GitHub Actions skips the gate for explicit dry runs.
    env = {} if replay is None else {"REPLAY_STATUS": replay}
    gate = subprocess.run(
        ["bash", "-eo", "pipefail", "-c", script],
        env=env,
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return gate.returncode


def init_repo(repo: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

    git("init", "--quiet", "--template=")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    for value in (1, 2):
        (repo / "example.py").write_text(f"EXAMPLE = {value}\n", encoding="utf-8")
        git("add", "example.py")
        git("commit", "--quiet", "-m", f"Set example to {value}")
    shutil.copyfile(CONFIG, repo / ".remand.toml")


def check_case(
    repo: Path, model_answer: str, command: str, source: str | None, altered: bool
) -> tuple[str, str, int, int]:
    # Compare two sources with the same words, then change only the quoted words.
    quote = "Use a second font for headings."
    governance = []
    anchors = []
    if source:
        governance.append({"source_path": source, "timestamp_or_turn": "fixture", "text": quote})
        anchors.append(
            {
                "record_id": "L2-0001",
                "slot": "SUPERSEDING_DECISION",
                "layer": "L2_GOVERNANCE",
                "source_path": source,
                "verbatim_excerpt": "Approved by the design owner." if altered else quote,
            }
        )
    response = {
        "verdict": {
            "verdict": model_answer,
            "confidence": 0.8,
            "headline_finding": "Fixed fixture response",
            "executive_rationale": "Fixture for local exit behavior",
            "commitment_ledger": [],
            "evidence_triptych": anchors,
        },
        "prompt_tokens": 0,
        "cached_tokens": 0,
        "latency_ms": 0,
        "estimated_total_cost_usd": 0,
    }
    ledger_path = repo.parent / f"{model_answer.lower()}.json"
    with (
        patch.object(engine, "_collect_local_governance", return_value=[]),
        patch.object(engine, "fetch_github_pr_governance", return_value=governance),
        patch.object(engine, "SubQClient"),
        patch.object(engine, "_snap_triage_without_trace") as triage,
        patch.object(engine, "run_condition_c_full_4m", return_value=response) as audit,
    ):
        triage.return_value.model_dump.return_value = {}
        result = CliRunner().invoke(
            app,
            [
                "writ",
                "--pr",
                "fixture/demo#113",
                "--repo",
                str(repo),
                "--out",
                str(ledger_path),
                "--replay-cmd",
                command,
            ],
        )
        if not ledger_path.is_file():
            raise RuntimeError(f"Remand CLI failed before writing its ledger: {result.output}")
        audit.assert_called_once()

    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    if source == "github/pr/113" and ledger["verdict_override_reason"] != "missing_citation_proof":
        raise RuntimeError("Expected the current PR to trigger citation review")
    if altered and "no exact quotation" not in ledger.get("citation_guard_reason", ""):
        raise RuntimeError("Expected the mismatched quotation to trigger citation review")
    replay = ledger["execution_receipt"]["status"]
    gate_exit = run_replay_gate(replay)
    assert gate_exit is not None
    return replay, ledger["verdict"], result.exit_code, gate_exit


def main() -> None:
    tokenizer = tiktoken.Encoding(
        name="fixture-bytes",
        pat_str=r"(?s).",
        mergeable_ranks={bytes([byte]): byte for byte in range(256)},
        special_tokens={},
    )
    with TemporaryDirectory() as directory:
        scratch = Path(directory)
        repo = scratch / "repo"
        repo.mkdir()
        with (
            patch.dict(
                os.environ,
                {
                    "PATH": os.environ.get("PATH", os.defpath),
                    "HOME": directory,
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull,
                    "SUBQ_API_KEY": "fixture-placeholder",
                },
                clear=True,
            ),
            patch.object(compiler, "get_encoder", return_value=tokenizer),
            patch("socket.socket.connect", side_effect=AssertionError("Network is disabled")),
            patch("socket.socket.connect_ex", side_effect=AssertionError("Network is disabled")),
        ):
            init_repo(repo)
            for answer, command, source, altered, expected in (
                ("SHIP", " ", None, False, ("SKIPPED", "ABSTAIN", 0, 1)),
                ("ABSTAIN", "true", None, False, ("PASS", "ABSTAIN", 0, 0)),
                ("SHIP", "true", "github/pr/113", False, ("PASS", "ABSTAIN", 0, 0)),
                ("SHIP", "true", "github/issue/42", False, ("PASS", "SHIP", 0, 0)),
                ("SHIP", "true", "github/issue/42", True, ("PASS", "ABSTAIN", 0, 0)),
            ):
                actual = check_case(repo, answer, command, source, altered)
                if actual != expected:
                    raise RuntimeError(f"Fixed {answer}: expected {expected}, got {actual}")
                replay, verdict, cli_exit, gate_exit = actual
                label = f"{answer} via {source}" if source else answer
                if altered:
                    label += " (altered quote)"
                print(
                    f"Fixed {label} | replay {replay} | final {verdict} | CLI {cli_exit} | gate {gate_exit}"
                )


if __name__ == "__main__":
    main()
