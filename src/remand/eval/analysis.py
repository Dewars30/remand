"""Read eval_results.json (v2) and write the site's analysis figures as JSON + PNG. No API calls.

Outputs (one JSON and one PNG each, plus index.json with SHA-256 of every file):
  scorecard        accuracy (Wilson 95% CI), false SHIP/HOLD, abstain, Brier, cost per arm, and
                   errors per arm: n scored, failed cells by tag, attempts (PREREG part 2 line 148:
                   errors count neither as correct nor toward n, so accuracy = k_correct / n_scored)
  layer_ablation   accuracy of the single-pass Savant arms by layers present
  context_length   accuracy against mean input tokens seen, one point per arm
  reliability      confidence bins vs empirical accuracy, one panel per arm
  brier            Brier score per arm (lower is better)
  risk_coverage    selective risk vs coverage as the confidence threshold falls, per arm

Only runs scored under the results file's current prompts are used (the same rule as the
pooled scores), only active non-variant missions are pooled, and an optional run_id filter
restricts to one registered run. Every number in the figures is in the matching JSON.

Exploratory arms (by default the derived arms, e.g. ENSEMBLE_HOLD, which were defined after the
pre-registered run) are flagged `exploratory: true` in the JSON and marked `*` in every figure.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.transforms import blended_transform_factory  # noqa: E402

from remand.eval.errors import cell_table, errors_text, with_derived_tags  # noqa: E402

ANALYSIS_VERSION = "2"

# docs/DESIGN_SPEC.md paper tokens. One highlighted arm (cobalt) against ink-gray context; every
# mark is direct-labeled, so identity never rests on color alone.
PAPER = "#FAFAFA"
INK = "#0F0E0D"
INK_2 = "#3F3F46"
MUTED = "#63636B"
GRID = "#E4E3DF"
HIGHLIGHT = "#2450D6"
HIGHLIGHT_ARMS = ("C", "C_L234", "C_NEEDLE")

# Single-pass Savant arms by which layers the model sees (L4 always present).
LAYER_ARMS: dict[str, str] = {
    "A": "L4",
    "S_L14": "L1+L4",
    "D": "L1+L3+L4",
    "S_L234": "L2+L3+L4",
    "S_FULL": "L1+L2+L3+L4",
}
RELIABILITY_BINS = 10
EXPLORATORY_NOTE = "* exploratory: defined after the run, not pre-registered"


@dataclass(frozen=True)
class Run:
    mission_id: str
    arm: str
    verdict: str
    confidence: float
    correct: bool
    input_tokens: int
    cost_usd: float
    truth: str


def _effective_sha(prompts: dict[str, Any], arm: str) -> str:
    """The prompt identity `arm` is scored under, read from the results file's own prompts.

    Results files record it per arm (`effective_sha256`); older files fall back to recomputing
    the v2 + extension rule (no derived arms existed then).
    """
    recorded = (prompts.get("effective_sha256") or {}).get(arm)
    if recorded:
        return recorded
    for version, ext in (prompts.get("extensions") or {}).items():
        if arm in ext.get("arms", {}):
            payload = {
                prompts.get("prompt_version", ""): prompts["bundle_sha256"],
                version: ext["bundle_sha256"],
            }
            text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
            return hashlib.sha256(text.encode("utf-8")).hexdigest()
    return prompts.get("bundle_sha256", "")


def load_runs(
    results: dict[str, Any], run_id: str | None = None, *, include_variants: bool = False
) -> list[Run]:
    """Scorable runs. Perturbation variants (E8 twins) are skipped unless `include_variants`:
    they are reported per variant and never pooled with the organic missions."""
    if results.get("schema_version") != "2.0":
        raise ValueError(f"need eval_results v2.0, got {results.get('schema_version')!r}")
    prompts = results.get("prompts") or {}
    runs: list[Run] = []
    for mission_id, mission in sorted(results.get("missions", {}).items()):
        if mission.get("status") != "active" or (
            mission.get("perturbation") and not include_variants
        ):
            continue
        truth = mission["ground_truth"]
        for arm, arm_result in sorted(mission.get("arms", {}).items()):
            want = _effective_sha(prompts, arm)
            for r in arm_result.get("runs", []):
                if r["status"] != "ok" or r.get("verdict") is None or r.get("confidence") is None:
                    continue
                if r.get("prompt_bundle_sha256") != want:
                    continue
                if run_id and r["run_id"] != run_id:
                    continue
                runs.append(
                    Run(
                        mission_id=mission_id,
                        arm=arm,
                        verdict=r["verdict"],
                        confidence=float(r["confidence"]),
                        correct=bool(r["correct"]),
                        input_tokens=int(r.get("prompt_tokens", 0))
                        + int(r.get("snap_input_tokens", 0)),
                        cost_usd=float(r.get("cost_usd", 0.0)),
                        truth=truth,
                    )
                )
    return runs


def load_attempts(
    results: dict[str, Any], run_id: str | None = None, *, include_variants: bool = False
) -> dict[str, list[dict]]:
    """Every attempt (ok, error, aborted) per arm, under the same filter as `load_runs`."""
    prompts = results.get("prompts") or {}
    out: dict[str, list[dict[str, Any]]] = {}
    for mission in results.get("missions", {}).values():
        if mission.get("status") != "active" or (
            mission.get("perturbation") and not include_variants
        ):
            continue
        for arm, arm_result in mission.get("arms", {}).items():
            want = _effective_sha(prompts, arm)
            for r in arm_result.get("runs", []):
                if r.get("prompt_bundle_sha256") != want:
                    continue
                if run_id and r["run_id"] != run_id:
                    continue
                out.setdefault(arm, []).append(r)
    return dict(sorted(out.items()))


def error_rows(
    attempts: dict[str, list[dict[str, Any]]], tags: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """Per arm: cells, n_scored, failed_cells {tag: n}, attempts, attempt_errors {tag: n}."""
    return {arm: cell_table(rs, with_derived_tags(rs, tags)) for arm, rs in attempts.items()}


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4))


def brier(runs: Iterable[Run]) -> float | None:
    rs = list(runs)
    if not rs:
        return None
    return round(sum((r.confidence - (1.0 if r.correct else 0.0)) ** 2 for r in rs) / len(rs), 4)


def _by_arm(runs: list[Run]) -> dict[str, list[Run]]:
    out: dict[str, list[Run]] = {}
    for r in runs:
        out.setdefault(r.arm, []).append(r)
    return dict(sorted(out.items()))


def _display(arm: str, exploratory: frozenset[str]) -> str:
    return f"{arm}*" if arm in exploratory else arm


def scorecard(
    runs: list[Run],
    exploratory: frozenset[str] = frozenset(),
    errors: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """One row per arm. With `errors` (from `error_rows`), each row also reports n_scored,
    failed cells by tag and attempts, and an arm whose cells all failed gets a row with
    accuracy None. Accuracy is k_correct / n_scored: errors count neither way."""
    by_arm = _by_arm(runs)
    errors = errors or {}
    rows = []
    for arm in sorted(set(by_arm) | set(errors)):
        rs = by_arm.get(arm, [])
        err = errors.get(arm)
        if err is not None and err["n_scored"] != len(rs):
            raise ValueError(
                f"{arm}: {len(rs)} scored runs but {err['n_scored']} cells with an ok attempt"
            )
        k = sum(r.correct for r in rs)
        lo, hi = wilson(k, len(rs))
        n = len(rs)
        row: dict[str, Any] = {
            "arm": arm,
            "label": _display(arm, exploratory),
            "exploratory": arm in exploratory,
            "n": n,
            "missions": sorted({r.mission_id for r in rs}),
            "k_correct": k,
            "accuracy": round(k / n, 4) if n else None,
            "accuracy_ci95": [lo, hi] if n else None,
            "false_ship": sum(r.verdict == "SHIP" and r.truth == "HOLD" for r in rs),
            "false_hold": sum(r.verdict == "HOLD" and r.truth == "SHIP" for r in rs),
            "abstain": sum(r.verdict == "ABSTAIN" for r in rs),
            "brier": brier(rs),
            "mean_confidence": round(sum(r.confidence for r in rs) / n, 4) if n else None,
            "mean_input_tokens": round(sum(r.input_tokens for r in rs) / n) if n else None,
            "mean_cost_usd": round(sum(r.cost_usd for r in rs) / n, 6) if n else None,
        }
        if err is not None:
            row.update(
                {
                    "cells": err["cells"],
                    "n_scored": err["n_scored"],
                    "errors": sum(err["failed_cells"].values()),
                    "failed_cells": err["failed_cells"],
                    "attempts": err["attempts"],
                    "attempt_errors": err["attempt_errors"],
                    "accuracy_denominator": "n_scored",
                }
            )
        rows.append(row)
    rows.sort(
        key=lambda row: (-(row["accuracy"] if row["accuracy"] is not None else -1), row["arm"])
    )
    return rows


def layer_ablation(card: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_arm = {row["arm"]: row for row in card}
    return [
        {
            "arm": arm,
            "label": by_arm[arm]["label"],
            "exploratory": by_arm[arm]["exploratory"],
            "layers": layers,
            "n": by_arm[arm]["n"],
            "accuracy": by_arm[arm]["accuracy"],
            "accuracy_ci95": by_arm[arm]["accuracy_ci95"],
        }
        for arm, layers in LAYER_ARMS.items()
        if arm in by_arm
    ]


def context_length(card: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [
        {
            "arm": row["arm"],
            "label": row["label"],
            "exploratory": row["exploratory"],
            "mean_input_tokens": row["mean_input_tokens"],
            "accuracy": row["accuracy"],
            "accuracy_ci95": row["accuracy_ci95"],
            "n": row["n"],
        }
        for row in card
        if row["n"]
    ]
    return sorted(rows, key=lambda r: (r["mean_input_tokens"], r["arm"]))


def reliability(runs: list[Run], bins: int = RELIABILITY_BINS) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for arm, rs in _by_arm(runs).items():
        rows = []
        for b in range(bins):
            lo, hi = b / bins, (b + 1) / bins
            inside = [
                r for r in rs if lo <= r.confidence < hi or (b == bins - 1 and r.confidence == 1.0)
            ]
            if not inside:
                continue
            rows.append(
                {
                    "bin": [round(lo, 2), round(hi, 2)],
                    "n": len(inside),
                    "mean_confidence": round(sum(r.confidence for r in inside) / len(inside), 4),
                    "accuracy": round(sum(r.correct for r in inside) / len(inside), 4),
                }
            )
        out[arm] = rows
    return out


def expected_calibration_error(rows: list[dict[str, Any]]) -> float:
    n = sum(r["n"] for r in rows)
    if not n:
        return 0.0
    return round(sum(r["n"] * abs(r["accuracy"] - r["mean_confidence"]) for r in rows) / n, 4)


def risk_coverage(runs: list[Run]) -> dict[str, dict[str, Any]]:
    """Answer only the most confident non-ABSTAIN runs; ABSTAIN is never covered.

    Coverage = answered / all runs of the arm; risk = wrong among answered. AURC is the mean risk
    over the curve's points (lower is better).
    """
    out: dict[str, dict[str, Any]] = {}
    for arm, rs in _by_arm(runs).items():
        answered = sorted(
            (r for r in rs if r.verdict != "ABSTAIN"), key=lambda r: (-r.confidence, r.mission_id)
        )
        points = []
        wrong = 0
        for i, r in enumerate(answered, start=1):
            wrong += not r.correct
            if i == len(answered) or answered[i].confidence != r.confidence:
                points.append(
                    {
                        "threshold": round(r.confidence, 4),
                        "coverage": round(i / len(rs), 4),
                        "risk": round(wrong / i, 4),
                    }
                )
        aurc = round(sum(p["risk"] for p in points) / len(points), 4) if points else None
        out[arm] = {
            "n": len(rs),
            "abstained": len(rs) - len(answered),
            "aurc": aurc,
            "points": points,
        }
    return out


# --------------------------------------------------------------------------- plotting


def _style(ax: Any) -> None:
    ax.set_facecolor(PAPER)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=INK_2, labelsize=9, length=3, width=0.8)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _figure(w: float, h: float, title: str, subtitle: str) -> tuple[Any, Any]:
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    fig.patch.set_facecolor(PAPER)
    fig.suptitle(title, x=0.02, y=0.98, ha="left", fontsize=13, color=INK, fontweight="bold")
    fig.text(0.02, 0.905, subtitle, ha="left", fontsize=9, color=MUTED)
    _style(ax)
    return fig, ax


def _color(arm: str) -> str:
    return HIGHLIGHT if arm in HIGHLIGHT_ARMS else MUTED


def _save(fig: Any, path: Path) -> None:
    fig.savefig(path, facecolor=PAPER, metadata={"Software": None, "CreationDate": None})
    plt.close(fig)


# n scored, attempts, errors (failed cells, by tag): x in axes fractions, right of the bars.
ERROR_COLUMNS = (
    ("n scored", 1.04, lambda row: str(row["n_scored"])),
    ("attempts", 1.2, lambda row: str(row["attempts"])),
    ("errors (failed cells, by tag)", 1.36, lambda row: errors_text(row)),
)


def _accuracy_bars(
    rows: list[dict[str, Any]], label_key: str, title: str, subtitle: str, path: Path
) -> None:
    if any(row["exploratory"] for row in rows):
        subtitle = f"{subtitle}   {EXPLORATORY_NOTE}"
    with_errors = any("n_scored" in row for row in rows)
    width = 13 if with_errors else 8
    fig, ax = _figure(width, 0.55 * max(3, len(rows)) + 1.4, title, subtitle)
    fig.subplots_adjust(
        left=0.2 * 8 / width, right=0.5 if with_errors else 0.95, top=0.84, bottom=0.12
    )
    rows = list(reversed(rows))
    ys = range(len(rows))
    column = blended_transform_factory(ax.transAxes, ax.transData)
    for y, row in zip(ys, rows, strict=True):
        if row["accuracy"] is None:
            ax.text(0.02, y, "no scored cells", va="center", fontsize=8.5, color=MUTED)
        else:
            lo, hi = row["accuracy_ci95"]
            ax.barh(y, row["accuracy"], height=0.5, color=_color(row["arm"]))
            ax.plot([lo, hi], [y, y], color=INK, linewidth=1.2)
            ax.text(
                max(row["accuracy"], hi) + 0.02,
                y,
                f"{row['accuracy']:.0%}"
                if with_errors
                else f"{row['accuracy']:.0%}  (n={row['n']})",
                va="center",
                fontsize=8.5,
                color=INK_2,
            )
        if "n_scored" in row:
            for _, x, cell in ERROR_COLUMNS:
                ax.text(x, y, cell(row), transform=column, va="center", fontsize=8.5, color=INK_2)
    if with_errors:
        for header, x, _ in ERROR_COLUMNS:
            ax.text(
                x,
                len(rows) - 0.4,
                header,
                transform=column,
                va="bottom",
                fontsize=8.5,
                color=INK,
                fontweight="bold",
            )
    ax.set_yticks(list(ys), [row[label_key] for row in rows])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xlim(0, 1.15 if with_errors else 1.3)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel(
        "verdict accuracy on n scored (bar) with Wilson 95% interval (line)"
        if with_errors
        else "verdict accuracy (bar) with Wilson 95% interval (line)",
        fontsize=9,
        color=INK_2,
    )
    ax.grid(axis="y", visible=False)
    _save(fig, path)


def _small_multiples(arms: list[str], title: str, subtitle: str) -> tuple[Any, list[Any]]:
    cols = min(4, max(1, len(arms)))
    rows = math.ceil(len(arms) / cols)
    fig, axes = plt.subplots(
        rows, cols, figsize=(2.6 * cols + 0.6, 2.5 * rows + 1.0), dpi=200, squeeze=False
    )
    fig.patch.set_facecolor(PAPER)
    fig.suptitle(title, x=0.02, y=0.99, ha="left", fontsize=13, color=INK, fontweight="bold")
    fig.text(0.02, 1 - 0.55 / (2.5 * rows + 1.0), subtitle, ha="left", fontsize=9, color=MUTED)
    flat = [a for row in axes for a in row]
    for ax in flat[len(arms) :]:
        ax.set_visible(False)
    for ax in flat[: len(arms)]:
        _style(ax)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.05)
        ax.set_aspect("equal")
    fig.subplots_adjust(
        left=0.08,
        right=0.97,
        bottom=0.1,
        top=1 - 0.95 / (2.5 * rows + 1.0),
        wspace=0.35,
        hspace=0.5,
    )
    return fig, flat[: len(arms)]


def _subtitle(text: str, exploratory: frozenset[str], arms: Iterable[str]) -> str:
    return f"{text}   {EXPLORATORY_NOTE}" if exploratory & set(arms) else text


def plot_reliability(
    data: dict[str, list[dict[str, Any]]],
    path: Path,
    exploratory: frozenset[str] = frozenset(),
) -> None:
    arms = list(data)
    fig, axes = _small_multiples(
        arms,
        "Reliability",
        _subtitle(
            "Empirical accuracy per confidence bin; diagonal = perfectly calibrated",
            exploratory,
            arms,
        ),
    )
    for ax, arm in zip(axes, arms, strict=True):
        rows = data[arm]
        ax.plot([0, 1], [0, 1], color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)))
        xs = [r["mean_confidence"] for r in rows]
        ys = [r["accuracy"] for r in rows]
        ax.plot(xs, ys, color=_color(arm), linewidth=2, marker="o", markersize=4)
        ax.set_title(
            f"{_display(arm, exploratory)}  ECE {expected_calibration_error(rows):.2f}",
            fontsize=9,
            color=INK,
            loc="left",
        )
        ax.set_xlabel("confidence", fontsize=8, color=INK_2)
        ax.set_ylabel("accuracy", fontsize=8, color=INK_2)
    _save(fig, path)


def plot_risk_coverage(
    data: dict[str, dict[str, Any]], path: Path, exploratory: frozenset[str] = frozenset()
) -> None:
    arms = list(data)
    fig, axes = _small_multiples(
        arms,
        "Risk vs coverage",
        _subtitle(
            "Answer only the most confident runs; ABSTAIN is never covered", exploratory, arms
        ),
    )
    for ax, arm in zip(axes, arms, strict=True):
        pts = data[arm]["points"]
        ax.step(
            [0, *(p["coverage"] for p in pts)],
            [pts[0]["risk"] if pts else 0, *(p["risk"] for p in pts)],
            where="post",
            color=_color(arm),
            linewidth=2,
        )
        aurc = data[arm]["aurc"]
        ax.set_title(
            f"{_display(arm, exploratory)}  AURC {aurc:.2f}"
            if aurc is not None
            else _display(arm, exploratory),
            fontsize=9,
            color=INK,
            loc="left",
        )
        ax.set_xlabel("coverage", fontsize=8, color=INK_2)
        ax.set_ylabel("risk", fontsize=8, color=INK_2)
    _save(fig, path)


def plot_brier(card: list[dict[str, Any]], path: Path) -> None:
    rows = sorted((r for r in card if r["brier"] is not None), key=lambda r: (r["brier"], r["arm"]))
    subtitle = "Mean squared error of stated confidence; lower is better"
    fig, ax = _figure(
        8,
        0.55 * max(3, len(rows)) + 1.4,
        "Brier score",
        f"{subtitle}   {EXPLORATORY_NOTE}" if any(r["exploratory"] for r in rows) else subtitle,
    )
    fig.subplots_adjust(left=0.2, right=0.95, top=0.84, bottom=0.12)
    rows = list(reversed(rows))
    for y, row in enumerate(rows):
        ax.barh(y, row["brier"], height=0.5, color=_color(row["arm"]))
        ax.text(
            row["brier"] + 0.01,
            y,
            f"{row['brier']:.3f}  (n={row['n']})",
            va="center",
            fontsize=8.5,
            color=INK_2,
        )
    ax.set_yticks(range(len(rows)), [r["label"] for r in rows])
    ax.set_xlim(0, max(0.3, max((r["brier"] for r in rows), default=0) * 1.3))
    ax.grid(axis="y", visible=False)
    _save(fig, path)


def _label_positions(
    rows: list[dict[str, Any]], gap: float = 0.07
) -> list[tuple[float, float, dict[str, Any]]]:
    """Labels right of each point; points within ~20% in x share a column, spread vertically."""
    groups: list[list[dict[str, Any]]] = []
    for row in sorted(rows, key=lambda r: r["mean_input_tokens"]):
        x = math.log10(max(1, row["mean_input_tokens"]))
        if groups and x - math.log10(max(1, groups[-1][0]["mean_input_tokens"])) < 0.08:
            groups[-1].append(row)
        else:
            groups.append([row])
    out: list[tuple[float, float, dict[str, Any]]] = []
    for group in groups:
        x_label = max(max(1, r["mean_input_tokens"]) for r in group) * 1.18
        ys: list[float] = []
        for row in sorted(group, key=lambda r: (r["accuracy"], r["arm"])):
            y = row["accuracy"] + 0.04
            if ys and y < ys[-1] + gap:
                y = ys[-1] + gap
            ys.append(y)
            out.append((x_label, y, row))
    return out


def plot_context_length(rows: list[dict[str, Any]], path: Path) -> None:
    subtitle = "Mean input tokens per run (log scale); line = Wilson 95% interval"
    fig, ax = _figure(
        8,
        4.6,
        "Accuracy vs context seen",
        f"{subtitle}   {EXPLORATORY_NOTE}" if any(r["exploratory"] for r in rows) else subtitle,
    )
    fig.subplots_adjust(left=0.1, right=0.95, top=0.84, bottom=0.13)
    for row in rows:
        x = max(1, row["mean_input_tokens"])
        lo, hi = row["accuracy_ci95"]
        ax.plot([x, x], [lo, hi], color=MUTED, linewidth=1)
        ax.plot(
            [x],
            [row["accuracy"]],
            marker="o",
            markersize=8,
            color=_color(row["arm"]),
            markeredgecolor=PAPER,
            markeredgewidth=2,
        )
    for x_label, y_label, row in _label_positions(rows):
        x = max(1, row["mean_input_tokens"])
        ax.annotate(
            row["label"],
            (x, row["accuracy"]),
            xytext=(x_label, y_label),
            textcoords="data",
            fontsize=8.5,
            color=INK_2,
            va="center",
            arrowprops={
                "arrowstyle": "-",
                "color": MUTED,
                "linewidth": 0.6,
                "shrinkA": 0,
                "shrinkB": 4,
            },
        )
    ax.set_xscale("log")
    ax.set_ylim(-0.05, 1.25)
    ax.set_xlim(right=max(max(1, r["mean_input_tokens"]) for r in rows) * 5)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel("mean input tokens (Savant + Snap)", fontsize=9, color=INK_2)
    _save(fig, path)


# --------------------------------------------------------------------------- entry point


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def analyze(
    results_path: Path,
    out_dir: Path,
    *,
    run_id: str | None = None,
    exploratory: Iterable[str] | None = None,
    error_tags_path: Path | None = None,
    include_variants: bool = False,
) -> dict[str, Any]:
    """Write every figure. `exploratory` defaults to the results file's derived arms;
    `error_tags_path` to error_tags.json beside the results file (failed attempts with no tag
    there count as `untagged`)."""
    raw = results_path.read_bytes()
    tags_path = error_tags_path or results_path.parent / "error_tags.json"
    tags_raw = tags_path.read_bytes() if tags_path.exists() else b""
    tags = json.loads(tags_raw).get("attempts", {}) if tags_raw else {}
    results = json.loads(raw)
    runs = load_runs(results, run_id, include_variants=include_variants)
    if not runs:
        raise ValueError("no scorable runs (current prompts, active non-variant missions)")
    explo = frozenset(
        exploratory
        if exploratory is not None
        else ((results.get("prompts") or {}).get("derived") or {})
    )
    card = scorecard(
        runs,
        explo,
        error_rows(load_attempts(results, run_id, include_variants=include_variants), tags),
    )
    rel = reliability(runs)
    figures: dict[str, Any] = {
        "scorecard": card,
        "layer_ablation": layer_ablation(card),
        "context_length": context_length(card),
        "reliability": {
            arm: {"ece": expected_calibration_error(rows), "bins": rows}
            for arm, rows in rel.items()
        },
        "brier": [
            {"arm": r["arm"], "exploratory": r["exploratory"], "n": r["n"], "brier": r["brier"]}
            for r in card
            if r["n"]
        ],
        "risk_coverage": risk_coverage(runs),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    source = {
        "eval_results": str(results_path.name),
        "eval_results_sha256": hashlib.sha256(raw).hexdigest(),
        "prompt_bundle_sha256": (results.get("prompts") or {}).get("bundle_sha256", ""),
        "run_id": run_id,
        "exploratory_arms": sorted(explo),
        "n_runs": len(runs),
        "error_tags": tags_path.name if tags_raw else None,
        "error_tags_sha256": hashlib.sha256(tags_raw).hexdigest() if tags_raw else None,
        "analysis_version": ANALYSIS_VERSION,
    }
    if include_variants:  # absent otherwise, so earlier analyses keep their hashes
        source["include_variants"] = True
    for name, data in figures.items():
        (out_dir / f"{name}.json").write_text(
            json.dumps({"source": source, "data": data}, indent=2) + "\n", encoding="utf-8"
        )
    _accuracy_bars(
        card,
        "label",
        "Scorecard",
        "Verdict accuracy per arm, pooled over active missions; errors count neither as "
        "correct nor toward n (PREREG part 2)",
        out_dir / "scorecard.png",
    )
    ablation = figures["layer_ablation"]
    if ablation:
        _accuracy_bars(
            [{**r, "label": f"{r['label']}  {r['layers']}"} for r in ablation],
            "label",
            "Layer ablation",
            "Single-pass Savant 1.4; layers absent from the bundle are omitted silently",
            out_dir / "layer_ablation.png",
        )
    plot_context_length(figures["context_length"], out_dir / "context_length.png")
    plot_reliability(rel, out_dir / "reliability.png", explo)
    plot_brier(card, out_dir / "brier.png")
    plot_risk_coverage(figures["risk_coverage"], out_dir / "risk_coverage.png", explo)
    files = sorted(
        p for p in out_dir.iterdir() if p.suffix in (".json", ".png") and p.name != "index.json"
    )
    index = {"source": source, "files": {p.name: _sha256(p) for p in files}}
    (out_dir / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return index
