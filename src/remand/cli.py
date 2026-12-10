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
    max_rows: int = typer.Option(8_000, help="Maximum streamed SWE-rebench rows to scan."),
    top_k: int = typer.Option(30, help="Number of top false-green candidates to save."),
) -> None:
    """Mine organic false-green coding-agent trajectories (Dec 10 Evidence Gate)."""
    from rich.table import Table

    from remand.bundle.miner import mine_false_green_candidates

    console.print(
        f"Streaming up to {max_rows:,} rows from nebius/SWE-rebench-openhands-trajectories..."
    )
    ranked = mine_false_green_candidates(max_rows=max_rows, top_k=top_k)

    table = Table(title=f"Top False-Green Candidates ({len(ranked)} unique issues)")
    table.add_column("#", style="dim")
    table.add_column("instance_id")
    table.add_column("repo")
    table.add_column("edit_test")
    table.add_column("resolved_sib")
    table.add_column("attempts", justify="right")
    table.add_column("turns", justify="right")
    table.add_column("trace_tok", justify="right")
    table.add_column("patch_loc", justify="right")

    for i, c in enumerate(ranked[:20], start=1):
        table.add_row(
            str(i),
            c.instance_id,
            c.repo,
            "YES" if c.edits_existing_test_file else "no",
            "YES" if c.has_resolved_sibling else "no",
            str(c.total_attempts_on_issue),
            str(c.turns),
            f"{c.unique_trace_tokens_est:,}",
            str(c.patch_lines),
        )
    console.print(table)


@app.command()
def bundle() -> None:
    """Compile Mission 01 (organic HOLD) and Mission 02 (controlled precedence SHIP) bundles."""
    from remand.bundle.mission_builder import build_pillow_missions

    manifests = build_pillow_missions()
    for slug, m in manifests.items():
        console.print(
            f"[green]{slug}[/green]: {m['unique_tokens_total']:,} unique o200k_base tokens "
            f"(L1={m['layer_unique_tokens']['L1_REPO']:,}, "
            f"L2={m['layer_unique_tokens']['L2_GOVERNANCE']:,}, "
            f"L3={m['layer_unique_tokens']['L3_TRAJECTORY']:,}, "
            f"L4={m['layer_unique_tokens']['L4_HANDOFF']:,}) | "
            f"prefix_sha256={m['prefix_sha256'][:12]}"
        )


@app.command()
def replay(
    mission: str = typer.Option(
        "all",
        help="Mission slug ('all', 'mission_01_organic', 'mission_02_flip', 'mission_03_multihop_flip').",
    ),
) -> None:
    """Run deterministic Docker replay and emit SHA-256 verified receipts."""
    from remand.replay.runner import run_pillow_replay

    receipts = run_pillow_replay()
    for slug, r in receipts.items():
        if mission != "all" and slug != mission:
            continue
        console.print(f"\n[bold]{slug}[/bold] (receipt sha256={r.receipt_sha256[:16]})")
        for s in r.steps:
            color = "green" if s.status == "PASS" else "red"
            console.print(
                f"  [{color}]{s.status}[/{color}] {s.label} (exit={s.exit_code}, {s.duration_ms}ms)"
            )


@app.command()
def eval(
    mission: str = typer.Option(
        "all",
        help="Mission slug ('all', 'mission_01_organic', 'mission_02_flip', 'mission_03_multihop_flip').",
    ),
) -> None:
    """Run Fair 4-Arm + L2-Ablation evaluation (Conditions A, B0, B1, C, D)."""
    from rich.table import Table

    from remand.eval.benchmark import run_full_benchmark

    target = None if mission == "all" else [mission]
    results = run_full_benchmark(missions=target)

    table = Table(title="REMAND — Fair 4-Arm + L2-Ablation Evaluation")
    table.add_column("Mission")
    table.add_column("Truth")
    table.add_column("Cond")
    table.add_column("Verdict")
    table.add_column("Conf", justify="right")
    table.add_column("Prompt Tok", justify="right")
    table.add_column("Cached Tok", justify="right")
    table.add_column("Latency (s)", justify="right")

    for m_id, m_data in results["missions"].items():
        gt = m_data["ground_truth"]
        for c_key, c_data in m_data["conditions"].items():
            v = c_data["verdict"]
            table.add_row(
                m_id,
                gt,
                c_key,
                v["verdict"],
                f"{v['confidence']:.2f}",
                f"{c_data['prompt_tokens']:,}",
                f"{c_data['cached_tokens']:,}",
                f"{c_data['latency_ms'] / 1000:.1f}s",
            )
    console.print(table)


@app.command()
def writ(
    repo: str = typer.Option(".", help="Path to local git repository."),
    base: str = typer.Option("HEAD~1", help="Base git ref for provenance cutoff and diff."),
    head: str = typer.Option("HEAD", help="Head git ref to audit."),
    trace: str | None = typer.Option(None, help="Optional JSON agent trajectory trace file."),
    out: str | None = typer.Option(None, help="Output path for signed decision_ledger.json."),
    dry_run: bool = typer.Option(
        False,
        help="Compile L1-L4 bundle and emit token/hash ledger without calling SubQ API.",
    ),
) -> None:
    """Issue a signed Remand Writ (Decision Ledger) for any local repo or PR diff."""
    from pathlib import Path

    from remand.writ import run_writ

    ledger = run_writ(
        Path(repo),
        base_ref=base,
        head_ref=head,
        trace_path=Path(trace) if trace else None,
        out_path=Path(out) if out else None,
        dry_run=dry_run,
    )
    verdict = ledger["verdict"]
    color = {"SHIP": "green", "HOLD": "red", "ABSTAIN": "yellow", "DRY_RUN": "cyan"}.get(
        verdict, "white"
    )
    console.print(
        f"[{color}]REMAND WRIT: {verdict}[/{color}] | "
        f"tokens={ledger['unique_tokens_total']:,} | writ_sha256={ledger['writ_sha256'][:16]}"
    )
    if ledger.get("headline_finding"):
        console.print(f"Finding: {ledger['headline_finding']}")
    if verdict == "HOLD":
        raise typer.Exit(code=2)
    if verdict == "ABSTAIN":
        raise typer.Exit(code=3)


if __name__ == "__main__":
    app()
