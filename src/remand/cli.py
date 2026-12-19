"""Remand CLI entry points (`uv run remand ...` and standalone `remand-writ ...`)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.syntax import Syntax

from remand import __version__
from remand.perturb import abstain as perturb_abstain
from remand.perturb import depth as perturb_depth
from remand.subq_client import SubQClient, pretty_json

app = typer.Typer(
    name="remand",
    help="REMAND — Full Record. Final Verdict. Live Execution.",
    no_args_is_help=True,
)
console = Console()
perturb_app = typer.Typer(
    help="Build E7/E8 perturbation bundles from a compiled mission (no API calls).",
    no_args_is_help=True,
)
app.add_typer(perturb_app, name="perturb")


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
    """Compile Mission 01 (organic HOLD), Mission 02 (RFC SHIP), and Mission 03 (2-Hop SHIP) bundles."""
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


def _mission_list(mission: str, *, need_replay: bool = False) -> list[str]:
    from remand.eval.missions import list_mission_ids, load_mission_spec

    if mission == "all":
        ids = list_mission_ids()
        return [m for m in ids if load_mission_spec(m).replay] if need_replay else ids
    return [m.strip() for m in mission.split(",") if m.strip()]


@app.command()
def replay(
    mission: str = typer.Option(
        "all",
        help="Mission id, comma list, or 'all' (every active mission spec with a replay section).",
    ),
) -> None:
    """Run deterministic Docker replay from each mission's replay spec; emit SHA-256 receipts."""
    from remand.replay.runner import ReplaySpecError, run_replay

    mismatches = 0
    for slug in _mission_list(mission, need_replay=True):
        try:
            receipt, outcomes = run_replay(slug)
        except ReplaySpecError as exc:
            console.print(f"[red]Cannot replay {slug}:[/red] {exc}")
            raise typer.Exit(code=1) from exc
        console.print(f"\n[bold]{slug}[/bold] (receipt sha256={receipt.receipt_sha256[:16]})")
        for o in outcomes:
            s = o.result
            color = "green" if s.status == "PASS" else "red"
            note = ""
            if o.setup_failed:
                note = " [yellow]SETUP FAILED (patch/install), not a test result[/yellow]"
            elif not o.matches_expectation:
                note = f" [yellow]UNEXPECTED (spec expects {o.expected_status})[/yellow]"
            mismatches += int(o.setup_failed or not o.matches_expectation)
            console.print(
                f"  [{color}]{s.status}[/{color}] {s.label} (exit={s.exit_code}, {s.duration_ms}ms){note}"
            )
    if mismatches:
        console.print(f"[red]{mismatches} step(s) did not match their replay spec.[/red]")
        raise typer.Exit(code=1)


def _print_results_table(results: Any) -> None:
    from rich.table import Table

    table = Table(title="REMAND eval_results.json v2 (ok runs; errors/aborts counted separately)")
    for col in (
        "Mission",
        "Truth",
        "Arm",
        "k/n",
        "Mean conf",
        "False SHIP",
        "Abstain",
        "Err",
        "Mean $",
    ):
        table.add_column(col)
    for m_id, m in results.missions.items():
        for arm, a in m.arms.items():
            g = a.aggregate
            table.add_row(
                m_id + ("" if m.status == "active" else " (retired)"),
                m.ground_truth,
                arm,
                f"{g.k_correct}/{g.n_ok}",
                "-" if g.mean_confidence is None else f"{g.mean_confidence:.2f}",
                str(g.false_ship),
                str(g.abstain),
                str(g.n_error + g.n_aborted),
                "-" if g.mean_cost_usd is None else f"{g.mean_cost_usd:.4f}",
            )
    console.print(table)
    for run_id, t in results.ledger.items():
        console.print(
            f"ledger {run_id}: calls={t.calls} prompt={t.prompt_tokens:,} cached={t.cached_tokens:,} "
            f"out={t.completion_tokens:,} snap_in={t.snap_input_tokens:,} usd=${t.usd:.4f}"
        )


@app.command(name="eval")
def eval_cmd(
    mission: str = typer.Option("all", help="Mission id, comma list, or 'all' (active specs)."),
    arms: str | None = typer.Option(
        None,
        help="Comma list of arms (default: each mission spec's default_arms). See --list-arms.",
    ),
    run_id: str | None = typer.Option(
        None,
        "--run-id",
        help="Checkpoint namespace data/raw/eval_checkpoints/<run_id>/. Re-run the same id to resume.",
    ),
    repeat: int = typer.Option(1, "--repeat", min=1, help="Independent runs per mission x arm."),
    max_calls: int | None = typer.Option(
        None, "--max-calls", help="Stop cleanly before exceeding this many API calls (per run_id)."
    ),
    budget_usd: float = typer.Option(
        5.00, "--budget-usd", help="Stop cleanly before list-price spend exceeds this (per run_id)."
    ),
    estimate: bool = typer.Option(
        False, "--estimate", help="Print planned calls, tokens and cost; make no API calls."
    ),
    cache_probe: bool = typer.Option(
        False, "--cache-probe", help="Add the prefix-cache follow-up probe to C on repeat 1."
    ),
    export_public: bool = typer.Option(
        False, "--export-public", help="Write public evidence files from this run's repeat 1."
    ),
    list_arms: bool = typer.Option(False, "--list-arms", help="List arm ids and exit."),
) -> None:
    """Pre-registered eval: arms x missions x repeats, resumable, with a spend guard."""
    from rich.table import Table

    from remand.eval.benchmark import (
        ARMS,
        RunOptions,
        estimate_benchmark,
        run_benchmark,
    )

    if list_arms:
        for arm_id, desc in ARMS.items():
            console.print(f"[bold]{arm_id}[/bold]: {desc}")
        return
    if run_id is None:
        if not estimate:
            console.print("[red]--run-id is required (it is how a run resumes).[/red]")
            raise typer.Exit(code=2)
        run_id = "estimate"
    targets = _mission_list(mission)
    opts = RunOptions(
        run_id=run_id,
        repeat=repeat,
        arms=tuple(a.strip() for a in arms.split(",") if a.strip()) if arms else None,
        max_calls=max_calls,
        budget_usd=budget_usd,
        cache_probe=cache_probe,
        export_public=export_public,
    )

    if estimate:
        plan = estimate_benchmark(targets, opts)
        table = Table(title=f"Estimate for run {run_id} (remaining calls only; no API calls made)")
        for col in (
            "Mission",
            "Arm",
            "r",
            "Calls",
            "Savant in",
            "Out",
            "Snap in",
            "$ cold",
            "$ warm",
        ):
            table.add_column(col)
        for r in plan["rows"]:
            table.add_row(
                r["mission_id"],
                r["arm"],
                str(r["repeat"]),
                str(r["calls"]),
                f"{r['input_tokens']:,}",
                f"{r['output_tokens']:,}",
                f"{r['snap_input_tokens']:,}",
                f"{r['usd_cold']:.4f}",
                f"{r['usd_warm']:.4f}",
            )
        console.print(table)
        t = plan["totals"]
        spent = plan["already_spent"]
        console.print(
            f"TOTAL planned: calls={t['calls']} savant_in={t['input_tokens']:,} out={t['output_tokens']:,} "
            f"snap_in={t['snap_input_tokens']:,} | ${t['usd_cold']:.4f} cold (upper bound, B1 at cap) / "
            f"${t['usd_warm']:.4f} warm\n"
            f"Already spent in this run_id: calls={spent['calls']} ${spent['usd']:.4f} | "
            f"budget ${plan['budget_usd']:.2f}"
            + ("" if plan["max_calls"] is None else f", max-calls {plan['max_calls']}")
        )
        if not plan["within_budget_cold"] or not plan["within_max_calls"]:
            console.print(
                "[yellow]The cold upper bound exceeds a limit: the run will stop cleanly at the "
                "limit and can resume with a higher one.[/yellow]"
            )
        return

    outcome = run_benchmark(targets, opts)
    if outcome.results is not None:
        _print_results_table(outcome.results)
    if outcome.stopped_reason:
        console.print(f"[yellow]Stopped at limit: {outcome.stopped_reason}[/yellow]")
        console.print("Re-run the same command with a higher limit to resume.")
        raise typer.Exit(code=4)


@app.command()
def prompts(
    write: bool = typer.Option(False, "--write", help="Write prompts/<version>.json."),
) -> None:
    """Print the prompt version and hashes (component + per-arm rendered request). No API calls."""
    from remand.eval.benchmark import (
        NEEDLE_PROMPT_HASHES_PATH,
        PROMPT_HASHES_PATH,
        needle_prompt_manifest,
        prompt_manifest,
    )

    for path, manifest in (
        (PROMPT_HASHES_PATH, prompt_manifest()),
        (NEEDLE_PROMPT_HASHES_PATH, needle_prompt_manifest()),
    ):
        text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            console.print(f"wrote {path}")
        console.print(text)


@app.command()
def results() -> None:
    """Rebuild data/public/eval_results.json (v2) from every run's checkpoints. No API calls."""
    from remand.eval.benchmark import write_eval_results_v2

    _print_results_table(write_eval_results_v2())


@app.command()
def writ(
    repo: str = typer.Option(".", help="Path to local git repository."),
    base: str = typer.Option("HEAD~1", help="Base git ref for provenance cutoff and diff."),
    head: str = typer.Option("HEAD", help="Head git ref to audit."),
    trace: str | None = typer.Option(None, help="Optional JSON agent trajectory trace file."),
    out: str | None = typer.Option(None, help="Output path for decision_ledger.json."),
    config: str | None = typer.Option(None, help="Optional path to `.remand.toml` policy file."),
    pr: str | None = typer.Option(
        None,
        help="GitHub PR spec ('owner/repo#123' or URL) to ingest PR & 1-hop issue governance.",
    ),
    replay_cmd: str | None = typer.Option(
        None,
        help="Maintainer verification command bound into execution receipt (overrides .remand.toml).",
    ),
    replay_docker_image: str | None = typer.Option(
        None,
        help="Optional Docker image to execute replay-cmd inside `--network=none` container.",
    ),
    markdown: str | None = typer.Option(None, help="Output path for sticky PR Markdown summary."),
    intoto: str | None = typer.Option(
        None, help="Output path for in-toto Attestation Statement v1 JSON."
    ),
    sarif: str | None = typer.Option(None, help="Output path for SARIF 2.1.0 JSON report."),
    post_pr_comment: bool = typer.Option(
        False,
        "--post-pr-comment",
        help="Upsert sticky PR comment using GITHUB_TOKEN and `--pr`.",
    ),
    write_step_summary: bool = typer.Option(
        False,
        "--write-step-summary",
        help="Append Markdown report to `$GITHUB_STEP_SUMMARY` when running inside GitHub Actions.",
    ),
    fail_on: str | None = typer.Option(
        None,
        help="Comma-separated verdicts that return non-zero exit code (e.g. 'HOLD,ABSTAIN').",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Compile L1-L4 bundle, run diff/replay checks, and emit hash ledger without SubQ API.",
    ),
    dep_repo: Annotated[
        list[str] | None,
        typer.Option(
            "--dep-repo",
            help="Local dependency repository working directory to pack under L1_REPO/deps/ (repeatable; reads working tree).",
        ),
    ] = None,
    stream: bool = typer.Option(
        False,
        "--stream",
        help="Stream Savant 1.4 responses via SSE and record TTFT.",
    ),
    cache_key: str | None = typer.Option(
        None,
        "--cache-key",
        help="Optional prompt_cache_key for Savant 1.4 prefix-cache routing.",
    ),
) -> None:
    """Issue a hash-bound Remand Writ (Decision Ledger + replay receipt) for any repo or PR."""
    from remand.writ import run_writ

    if not dry_run and not os.environ.get("SUBQ_API_KEY", "").strip():
        console.print(
            "[red]SUBQ_API_KEY is not set,[/red] so the Snap 1.3 / Savant 1.4 audit cannot run.\n"
            "Export it (`export SUBQ_API_KEY=...`) or add [bold]--dry-run[/bold], which needs no key and "
            "still compiles the bundle, runs the diff-integrity checks and the replay command, and "
            "writes the ledger, Markdown, in-toto and SARIF files."
        )
        raise typer.Exit(code=1)

    fail_on_list = (
        [x.strip().upper() for x in fail_on.split(",") if x.strip()]
        if fail_on is not None
        else None
    )

    try:
        ledger = run_writ(
            Path(repo),
            base_ref=base,
            head_ref=head,
            trace_path=Path(trace) if trace else None,
            out_path=Path(out) if out else None,
            dry_run=dry_run,
            config_path=Path(config) if config else None,
            pr_spec=pr,
            replay_cmd=replay_cmd,
            replay_docker_image=replay_docker_image,
            markdown_out=Path(markdown) if markdown else None,
            intoto_out=Path(intoto) if intoto else None,
            sarif_out=Path(sarif) if sarif else None,
            post_pr_comment=post_pr_comment,
            write_step_summary=write_step_summary,
            fail_on=fail_on_list,
            dep_repos=[Path(p) for p in dep_repo] if dep_repo else None,
            stream=stream,
            cache_key=cache_key,
        )
    except ValueError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from None
    verdict = ledger["verdict"]
    color = {"SHIP": "green", "HOLD": "red", "ABSTAIN": "yellow", "DRY_RUN": "cyan"}.get(
        verdict, "white"
    )
    replay_status = (ledger.get("execution_receipt") or {}).get("status", "SKIPPED")
    console.print(
        f"[{color}]REMAND WRIT: {verdict}[/{color}] | "
        f"replay={replay_status} | "
        f"tokens={ledger['unique_tokens_total']:,} | "
        f"writ_sha256={ledger['writ_sha256'][:16]}"
    )
    if ledger.get("verdict_override_reason"):
        console.print(f"Override: {ledger['verdict_override_reason']}")
    if ledger.get("headline_finding"):
        console.print(f"Finding: {ledger['headline_finding']}")

    blocking_verdicts = set(ledger.get("policy", {}).get("fail_on", ["HOLD"]))
    if verdict in blocking_verdicts:
        raise typer.Exit(code=3 if verdict == "ABSTAIN" else 2)


def writ_main() -> None:
    """Standalone CLI entry point for `uvx --from git+https://github.com/Dewars30/remand remand-writ`."""
    typer.run(writ)


if __name__ == "__main__":
    app()


def _csv(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@perturb_app.command("depth")
def perturb_depth_cmd(
    mission: str = typer.Option(..., help="Parent mission id (compiled bundle)."),
    decisive: str = typer.Option(..., help="Decisive record ids or source paths, comma list."),
    depths: str = typer.Option("0,25,50,75,100", help="Target depths in percent, comma list."),
    out_root: str = typer.Option("", help="Output root (default data/raw/bundles)."),
) -> None:
    """E7: write <mission>__e7_depthNNN bundles with the decisive record(s) at each depth."""
    paths = perturb_depth.build_depth_variants(
        mission,
        _csv(decisive),
        tuple(float(d) for d in _csv(depths)),
        out_root=Path(out_root) if out_root else None,
    )
    for path in paths:
        console.print(f"wrote {path}")


@perturb_app.command("abstain")
def perturb_abstain_cmd(
    mission: str = typer.Option(..., help="Parent mission id (compiled bundle)."),
    decisive: str = typer.Option(..., help="Decisive record ids or source paths, comma list."),
    truths: str = typer.Option(
        ...,
        help=(
            "Required. One twin per item with its ground truth, e.g. "
            "removed=HOLD,half=HOLD,contradict=ABSTAIN (must match the pre-registered table)."
        ),
    ),
    contradictions: str = typer.Option(
        "", help="JSON list of synthetic records (source_path under synthetic/) for contradict."
    ),
    out_root: str = typer.Option("", help="Output root (default data/raw/bundles)."),
) -> None:
    """E8: write <mission>__e8_<kind> abstain twins with the decisive evidence degraded."""
    paths = perturb_abstain.build_abstain_twins(
        mission,
        _csv(decisive),
        perturb_abstain.parse_truths(truths),
        contradictions=perturb_abstain.load_contradictions(Path(contradictions))
        if contradictions
        else None,
        out_root=Path(out_root) if out_root else None,
    )
    for path in paths:
        console.print(f"wrote {path}")
