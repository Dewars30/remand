"""Remand CLI entry point (`uv run remand ...`)."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.syntax import Syntax

from remand import __version__
from remand.subq_client import SubQClient, pretty_json

app = typer.Typer(
    name="remand",
    help="REMAND — Full Record. Final Verdict. Live Execution.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def version() -> None:
    """Print installed Remand version."""
    console.print(f"remand {__version__}")


@app.command()
def smoke() -> None:
    """Smoke-test SubQ Models API, Savant 1.4, and Snap 1.3 via SUBQ_API_KEY."""
    with SubQClient() as client:
        report = client.smoke_test()
    console.print(Syntax(pretty_json(report), "json", theme="ansi_dark"))


@app.command()
def mine(
    max_rows: int = typer.Option(15_000, help="Maximum streamed SWE-rebench rows to scan."),
) -> None:
    """Mine organic false-green coding-agent trajectories (Dec 10 Evidence Gate)."""
    console.print(
        f"[yellow]Candidate miner scaffolded (max_rows={max_rows}). "
        "Ready to implement once Doppler smoke test passes.[/yellow]"
    )


@app.command()
def bundle(
    candidate: str = typer.Option(..., help="Target SWE-rebench instance_id."),
) -> None:
    """Compile a deduplicated L1–L4 Provenance Bundle and 1,600-cell matrix map."""
    console.print(f"[yellow]Bundle compiler pending candidate selection ({candidate}).[/yellow]")


@app.command()
def replay(
    mission: str = typer.Option("mission_01_organic", help="Mission slug to replay in Docker."),
) -> None:
    """Run deterministic Docker replay and emit a SHA-256 verified receipt."""
    console.print(f"[yellow]Replay harness pending verified mission ({mission}).[/yellow]")


@app.command()
def eval(
    mission: str = typer.Option("mission_01_organic", help="Mission slug to benchmark."),
) -> None:
    """Run Fair 3-Way + L2-Ablation evaluation (Conditions A, B, C, D)."""
    console.print(f"[yellow]Evaluation harness pending verified mission ({mission}).[/yellow]")


if __name__ == "__main__":
    app()
