"""Reproduce two proposed live-audit outcomes with fixed responses, locally.

From the repository root with Remand's dependencies installed:
    PYTHONPATH=src python -B scripts/check_trial.py

Requires Git and Bash. The temporary repository and ledgers are removed on exit.
The fixture uses a byte tokenizer to avoid downloading a vocabulary. It checks
verdicts and exit codes, not production token counts or hosted Actions.
"""

import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import tiktoken
from typer.testing import CliRunner

import remand.writ as engine
from remand.bundle import compiler
from remand.cli import app

REPLAY_GATE = """\
if [[ "$REPLAY_STATUS" != "PASS" ]]; then
  echo "::error::Live audits require a passing replay. Check the execution receipt."
  exit 1
fi
"""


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
    (repo / ".remand.toml").write_text(
        '[policy]\nfail_on = ["HOLD"]\nrequire_execution_proof = true\n',
        encoding="utf-8",
    )


def check_case(repo: Path, model_answer: str, command: str) -> tuple[str, str, int, int]:
    response = {
        "verdict": {
            "verdict": model_answer,
            "confidence": 0.8,
            "headline_finding": "Fixed fixture response",
            "executive_rationale": "Fixture for local exit behavior",
            "commitment_ledger": [],
            "evidence_triptych": [],
        },
        "prompt_tokens": 0,
        "cached_tokens": 0,
        "latency_ms": 0,
        "estimated_total_cost_usd": 0,
    }
    ledger_path = repo.parent / f"{model_answer.lower()}.json"
    with (
        patch.object(engine, "SubQClient"),
        patch.object(engine, "_snap_triage_without_trace") as triage,
        patch.object(engine, "run_condition_c_full_4m", return_value=response) as audit,
    ):
        triage.return_value.model_dump.return_value = {}
        result = CliRunner().invoke(
            app,
            ["writ", "--repo", str(repo), "--out", str(ledger_path), "--replay-cmd", command],
        )
        if not ledger_path.is_file():
            raise RuntimeError(f"Remand CLI failed before writing its ledger: {result.output}")
        audit.assert_called_once()

    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    replay = ledger["execution_receipt"]["status"]
    gate = subprocess.run(
        ["bash", "-eo", "pipefail", "-c", REPLAY_GATE],
        env={"REPLAY_STATUS": replay},
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return replay, ledger["verdict"], result.exit_code, gate.returncode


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
            for answer, command, expected in (
                ("SHIP", " ", ("SKIPPED", "ABSTAIN", 0, 1)),
                ("ABSTAIN", "true", ("PASS", "ABSTAIN", 0, 0)),
            ):
                actual = check_case(repo, answer, command)
                if actual != expected:
                    raise RuntimeError(f"Fixed {answer}: expected {expected}, got {actual}")
                replay, verdict, cli_exit, gate_exit = actual
                print(
                    f"Fixed {answer} | replay {replay} | final {verdict} | CLI {cli_exit} | gate {gate_exit}"
                )


if __name__ == "__main__":
    main()
