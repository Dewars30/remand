"""Render every public number from committed data into marker blocks.

Sources: data/public/eval_results.json, data/public/missions/*/{manifest,handoff,snap,
replay_receipt,cross_exam}.json. Targets: README.md, docs/SUBMISSION.md and
web/src/claims.generated.json.

A block is the text between `<!-- claims:NAME -->` and `<!-- /claims:NAME -->`. The script
rewrites only those spans, so prose around them stays hand-written while numbers stay generated.

Usage:
    uv run python scripts/render_claims.py          # rewrite targets in place
    uv run python scripts/render_claims.py --check  # exit 1 if any target would change
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data" / "public"
MISSIONS_DIR = PUBLIC / "missions"
EVAL_RESULTS = PUBLIC / "eval_results.json"
ERROR_TAGS = PUBLIC / "error_tags.json"
WEB_CLAIMS = ROOT / "web" / "src" / "claims.generated.json"
ENTRY_BLURB_MAX_CHARS = 500

SCORED_ARMS = ("A", "B0", "B1", "C")
ARM_ORDER = ("A", "B0", "B1", "C", "D")
ARM_NAMES = {
    "A": "A · Diff only (`L4`)",
    "B0": "B0 · Top-12 chunk RAG (BM25)",
    "B1": "B1 · 96K rolling + `rg` agent",
    "C": "C · Remand (Snap 1.3 + 4M Savant)",
    "D": "D · L2 ablation (`L2` withheld)",
}
ARM_SHORT = {
    "A": "Diff only",
    "B0": "BM25 RAG",
    "B1": "96K + rg",
    "C": "Remand",
    "D": "L2 ablation",
}
MISSION_TITLES = {
    "mission_01_organic": "Pillow #5564",
    "mission_02_flip": "Pillow #5564 + synthetic RFC (v1, retired)",
    "mission_02_flip_v2": "Pillow #5564 + synthetic RFC",
    "mission_03_multihop_flip_v2": "Pillow #5564 + synthetic 2-hop chain",
    "mission_04_sqlglot_organic": "sqlglot #1394",
    "mission_05_sqlglot_flip_v2": "sqlglot #1394 + synthetic issue, decoy and ADR",
}
SPECS_DIR = ROOT / "missions"
LABEL_ORGANIC = "Organic"
LABEL_SYNTHETIC = "Controlled counterfactual (synthetic records)"
PYTEST_SUMMARY = re.compile(r"\b(\d+ (?:passed|failed)(?:, \d+ (?:passed|failed))* in [0-9.]+s)\b")
BLOCK = re.compile(
    r"(<!-- claims:(?P<name>[a-z0-9_]+) -->)(?P<body>.*?)(<!-- /claims:(?P=name) -->)", re.S
)


# --------------------------------------------------------------------------- data loading


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_optional(path: Path) -> Any | None:
    return _load(path) if path.exists() else None


def exploratory_results(results: dict[str, Any]) -> dict[str, Any]:
    """The v1 scorecard: one run per cell, before pre-registration.

    In a v2 file it is kept verbatim under `retired` (excluded from v2 aggregates).
    """
    if not str(results.get("schema_version", "")).startswith("2."):
        return results.get("missions", {})
    for entry in results.get("retired", []):
        if entry["retired_id"].startswith("eval_results_v1"):
            return entry["payload"].get("missions", {})
    return {}


def mission_status(mid: str, manifest: dict[str, Any]) -> str:
    spec = _load_optional(SPECS_DIR / f"{mid}.json") or manifest.get("mission_spec") or {}
    return spec.get("status", "active")


def load_data() -> dict[str, Any]:
    results = _load(EVAL_RESULTS)
    v2 = (
        results.get("missions", {})
        if str(results.get("schema_version", "")).startswith("2.")
        else {}
    )
    exploratory = exploratory_results(results)
    missions: dict[str, dict[str, Any]] = {}
    for mdir in sorted(p for p in MISSIONS_DIR.iterdir() if (p / "manifest.json").exists()):
        mid = mdir.name
        manifest = _load(mdir / "manifest.json")
        missions[mid] = {
            "manifest": manifest,
            "status": mission_status(mid, manifest),
            "handoff": _load_optional(mdir / "handoff.json"),
            "snap": _load_optional(mdir / "snap.json"),
            "receipt": _load_optional(mdir / "replay_receipt.json"),
            "cross_exam": _load_optional(mdir / "cross_exam.json"),
            "result": exploratory.get(mid),
            "prereg": v2.get(mid),
        }
    return {
        "results": results,
        "missions": missions,
        "error_tags": _load_optional(ERROR_TAGS) or {},
    }


def _error_table_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "error_table", ROOT / "scripts" / "error_table.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ERROR_TABLE = _error_table_module()


def arm_error_row(data: dict[str, Any], arm_result: dict[str, Any]) -> dict[str, Any]:
    """n scored, failed cells by tag and attempts for one mission x arm (PREREG part 2 line 148)."""
    tags = dict(data.get("error_tags", {}).get("attempts", {}))
    runs = arm_result.get("runs", [])
    for r in runs:  # a derived arm (ENSEMBLE_HOLD) fails only when an input has no ok attempt
        if r.get("derived_from") and r.get("status") != "ok":
            tags[r.get("checkpoint", "")] = {"tag": "missing_input"}
    return ERROR_TABLE.cell_table(runs, tags)


# --------------------------------------------------------------------------- formatting


def n(x: float | int) -> str:
    return f"{int(x):,}"


def pct(x: float, digits: int = 1) -> str:
    return f"{x * 100:.{digits}f}%"


def secs(ms: float) -> str:
    return f"{ms / 1000:.1f}s"


def usd(x: float | None) -> str:
    return "—" if x is None else f"${x:.3f}"


def mission_number(mid: str) -> str:
    return mid.split("_")[1]


def mission_label(manifest: dict[str, Any]) -> str:
    return LABEL_SYNTHETIC if manifest.get("controlled_counterfactual") else LABEL_ORGANIC


def turn_ref(record_id: str) -> str:
    """Turns are 0-indexed; L3 record IDs are 1-indexed: turn 158 is L3-0159."""
    return f"turn {int(record_id.split('-')[1]) - 1} ({record_id})"


def pytest_summary(text: str) -> str | None:
    hits = PYTEST_SUMMARY.findall(text or "")
    return hits[-1] if hits else None


# --------------------------------------------------------------------------- derived facts


def expected_verdict(arm: str, truth: str) -> str:
    return "ABSTAIN" if arm == "D" else truth


def scored_missions(data: dict[str, Any]) -> list[str]:
    return [mid for mid, m in data["missions"].items() if m["result"]]


def pending_missions(data: dict[str, Any]) -> list[str]:
    """Active missions with no pre-registered result yet."""
    return [
        mid for mid, m in data["missions"].items() if m["status"] == "active" and not m["prereg"]
    ]


def prereg_missions(data: dict[str, Any]) -> list[str]:
    return [mid for mid, m in data["missions"].items() if m["prereg"]]


def retired_mission_ids(data: dict[str, Any]) -> list[str]:
    ids = {mid for mid, m in data["missions"].items() if m["status"] == "retired"}
    ids |= {
        r["retired_id"]
        for r in data["results"].get("retired", [])
        if not r["retired_id"].startswith("eval_results_v")
    }
    return sorted(ids)


def arm_scores(data: dict[str, Any]) -> dict[str, dict[str, int]]:
    scores: dict[str, dict[str, int]] = {}
    for arm in ARM_ORDER:
        right = total = 0
        for mid in scored_missions(data):
            res = data["missions"][mid]["result"]
            cond = res["conditions"].get(arm)
            if cond is None:
                continue
            total += 1
            right += cond["verdict"]["verdict"] == expected_verdict(arm, res["ground_truth"])
        scores[arm] = {"right": right, "total": total}
    return scores


def score_text(s: dict[str, int]) -> str:
    return f"{s['right']}/{s['total']}"


def m01(data: dict[str, Any]) -> dict[str, Any]:
    return data["missions"]["mission_01_organic"]


def agent_pytest(data: dict[str, Any]) -> dict[str, str]:
    m = m01(data)
    step1 = m["receipt"]["steps"][0]
    return {
        "agent_log": pytest_summary(m["handoff"]["local_test_output"]) or "",
        "replay": pytest_summary("\n".join(step1["output_lines"])) or "",
        "replay_command": step1["command"],
    }


def snap_turns(data: dict[str, Any]) -> dict[str, Any]:
    snap = m01(data)["snap"]
    top = snap["turn_localization_top_k"]
    return {
        "top1": {"ref": turn_ref(top[0]["record_id"]), "p": top[0]["probability"]},
        "top2": {"ref": turn_ref(top[1]["record_id"]), "p": top[1]["probability"]},
        "top2_mass": top[0]["probability"] + top[1]["probability"],
        "latency_ms": snap["latency_ms"],
        "input_tokens": snap["input_tokens"],
    }


def arm_c_breakdown(data: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for mid in scored_missions(data):
        res = data["missions"][mid]["result"]
        c = res["conditions"].get("C")
        if c is None:
            continue
        bundle = res["unique_tokens_total"]
        rows.append(
            {
                "mission_id": mid,
                "prompt_tokens": c["prompt_tokens"],
                "bundle_tokens": bundle,
                "other_tokens": c["prompt_tokens"] - bundle,
            }
        )
    return rows


def cache_facts(data: dict[str, Any]) -> dict[str, Any]:
    probe = m01(data)["result"]["conditions"]["C"]["prefix_cache_followup_probe"]
    probes = m01(data)["cross_exam"]["probes"]
    warm = [p for p in probes if p["cached_tokens"] > 0]
    cold = [p for p in probes if p["cached_tokens"] == 0]
    ratios = [p["cached_tokens"] / p["prompt_tokens"] for p in warm]
    return {
        "followup": {
            "cached": probe["cached_tokens"],
            "prompt": probe["prompt_tokens"],
            "ratio": probe["cached_tokens"] / probe["prompt_tokens"],
            "latency_ms": probe["latency_ms"],
            "cost": probe["estimated_cost_usd"],
        },
        "cross_exam_min": min(ratios),
        "cross_exam_max": max(ratios),
        "cross_exam_warm": warm[0],
        "cross_exam_cold": cold[0] if cold else None,
    }


# --------------------------------------------------------------------------- blocks


def block_scorecard(data: dict[str, Any]) -> str:
    head = (
        "| Mission | Label | Truth | Condition | Verdict | Conf | Prompt tok | Cached tok | Latency | Est. cost |\n"
        "|---|---|---|---|---|---:|---:|---:|---:|---:|"
    )
    rows = [
        "**Exploratory runs.** One run per cell, made before pre-registration, with prompts that "
        "changed between missions. They are kept verbatim under `retired` in "
        "[`data/public/eval_results.json`](data/public/eval_results.json) and excluded from the "
        "pre-registered scorecard.",
        "",
        head,
    ]
    for mid in scored_missions(data):
        m = data["missions"][mid]
        res = m["result"]
        for arm in ARM_ORDER:
            c = res["conditions"].get(arm)
            if c is None:
                continue
            want = expected_verdict(arm, res["ground_truth"])
            got = c["verdict"]["verdict"]
            mark = "✓" if got == want else "✗"
            name = ARM_NAMES[arm]
            if arm == "B1" and c.get("tool_turns_used") is not None:
                name += f" ({c['tool_turns_used']} tool calls)"
            cost = c.get("estimated_total_cost_usd", c.get("estimated_cost_usd"))
            rows.append(
                f"| {mission_number(mid)} · {MISSION_TITLES.get(mid, mid)} | {mission_label(m['manifest'])} "
                f"| `{want}` | {name} | `{got}` {mark} | `{c['verdict']['confidence']:.2f}` "
                f"| `{n(c['prompt_tokens'])}` | `{n(c.get('cached_tokens') or 0)}` "
                f"| `{secs(c['latency_ms'])}` | `{usd(cost)}` |"
            )
    scores = arm_scores(data)
    summary = " · ".join(f"{ARM_SHORT[a]} ({a}) **{score_text(scores[a])}**" for a in SCORED_ARMS)
    lines = [
        *rows,
        "",
        f"Correct verdicts in these exploratory runs: {summary}. "
        f"L2 ablation (D) abstained on {score_text(scores['D'])}; ABSTAIN is a prompted option, "
        "so this is not a calibration result until E8 runs.",
        "",
        *prereg_lines(data),
    ]
    pending = pending_missions(data)
    if pending:
        items = ", ".join(
            f"`{mid}` ({mission_label(data['missions'][mid]['manifest'])}, "
            f"{n(data['missions'][mid]['manifest']['unique_tokens_total'])} tokens)"
            for mid in pending
        )
        lines.append("")
        lines.append(f"Built and awaiting pre-registered runs: {items}.")
    retired = retired_mission_ids(data)
    if retired:
        ids = ", ".join(f"`{r}`" for r in retired)
        lines.append("")
        lines.append(
            f"Retired missions: {ids}. Their numbers and the reasons are in "
            "[`data/public/eval_results.json`](data/public/eval_results.json) and "
            "[`docs/EXPERIMENT_LEDGER.md`](docs/EXPERIMENT_LEDGER.md)."
        )
    return "\n" + "\n".join(lines) + "\n"


def prereg_lines(data: dict[str, Any]) -> list[str]:
    """Pre-registered results (eval_results v2 aggregates), or a note that there are none yet."""
    mids = prereg_missions(data)
    if not mids:
        return ["**Pre-registered runs:** none yet."]
    out = [
        "**Pre-registered runs.**",
        "",
        "Accuracy is correct ÷ n scored. A cell is scored on its final ok attempt; cells that failed "
        "count neither as correct nor toward n (PREREG part 2). Errors are failed cells, by the tag of "
        "their final attempt ([`data/public/error_tags.json`](data/public/error_tags.json)). Attempts "
        "counts every attempt, retries included.",
        "",
        "| Mission | Arm | Correct / n scored | Accuracy | Mean conf | False SHIP | Abstain | Errors (cells, by tag) | Attempts |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for mid in mids:
        res = data["missions"][mid]["prereg"]
        for arm, a in res["arms"].items():
            g = a["aggregate"]
            acc = "—" if g["accuracy"] is None else pct(g["accuracy"], 0)
            conf = "—" if g["mean_confidence"] is None else f"{g['mean_confidence']:.2f}"
            row = arm_error_row(data, a)
            out.append(
                f"| {mission_number(mid)} · {MISSION_TITLES.get(mid, mid)} | {arm} "
                f"| {g['k_correct']}/{g['n_ok']} | {acc} | {conf} | {g['false_ship']} "
                f"| {g['abstain']} | {ERROR_TABLE.errors_text(row)} | {row['attempts']} |"
            )
    return out


def block_layers(data: dict[str, Any]) -> str:
    man = m01(data)["manifest"]
    total = man["unique_tokens_total"]
    desc = {
        "L1_REPO": "Full `python-pillow/Pillow` source & test suite at the base commit",
        "L2_GOVERNANCE": "Chronological pre-cutoff git commits, issues, and merged PRs",
        "L3_TRAJECTORY": "Uncompacted OpenHands session",
        "L4_HANDOFF": "Final handoff summary, core diff, and green local `pytest` log",
    }
    rows = ["| Layer | Mission 01 Unique Tokens | Share | Contents |", "|---|---:|---:|---|"]
    for layer, toks in man["layer_unique_tokens"].items():
        rows.append(f"| `{layer}` | `{n(toks)}` | `{pct(toks / total)}` | {desc[layer]} |")
    rows.append(
        f"| **Total** | **`{n(total)}`** | **100%** | **Immutable `L1+L2+L3` prefix "
        f"(`sha256:{man['prefix_sha256'][:12]}`)** |"
    )
    return "\n" + "\n".join(rows) + "\n"


def block_replay(data: dict[str, Any]) -> str:
    lines = []
    for mid, m in data["missions"].items():
        r = m["receipt"]
        if r is None:
            if m["result"] is None:
                continue
            lines.append(f"   - **Mission {mission_number(mid)}**: no replay receipt.")
            continue
        steps = []
        for i, s in enumerate(r["steps"], start=1):
            detail = (
                pytest_summary("\n".join(s.get("output_lines", []))) or f"exit {s['exit_code']}"
            )
            steps.append(f"Step {i} ({s['label']}) **`{s['status']}`** (`{detail}`)")
        rel = f"data/public/missions/{mid}/replay_receipt.json"
        lines.append(
            f"   - **Mission {mission_number(mid)}** ([replay_receipt.json]({rel}), "
            f"`sha256:{r['receipt_sha256'][:16]}`): " + " → ".join(steps)
        )
    return "\n" + "\n".join(lines) + "\n"


def inline_agent_pytest(data: dict[str, Any]) -> str:
    p = agent_pytest(data)
    return f"its log: `{p['agent_log']}`; our replay of `{p['replay_command']}`: `{p['replay']}`"


def inline_snap_turns(data: dict[str, Any]) -> str:
    t = snap_turns(data)
    return (
        f"**`{pct(t['top2_mass'])}`** of localization probability onto **{t['top1']['ref']}** "
        f"(`{pct(t['top1']['p'])}`) + **{t['top2']['ref']}** (`{pct(t['top2']['p'])}`)"
    )


def block_arm_c_tokens(data: dict[str, Any]) -> str:
    lines = []
    for row in arm_c_breakdown(data):
        lines.append(
            f"   - Mission {mission_number(row['mission_id'])}: `{n(row['prompt_tokens'])}` prompt tokens "
            f"= `{n(row['bundle_tokens'])}` bundle (`o200k_base`) + `{n(row['other_tokens'])}` other "
            "(system prompt, JSON schema, Snap brief, message framing, and tokenizer difference; "
            "prompt tokens are counted by the SubQ API)."
        )
    return "\n" + "\n".join(lines) + "\n"


def inline_cache(data: dict[str, Any]) -> str:
    c = cache_facts(data)
    f = c["followup"]
    w = c["cross_exam_warm"]
    cold = c["cross_exam_cold"]
    cold_txt = f" vs cold `{usd(cold['estimated_cost_usd'])}`" if cold else ""
    return (
        f"**`{n(f['cached'])} / {n(f['prompt'])}` cached tokens (`{pct(f['ratio'], 3)}`)** in "
        f"**`{secs(f['latency_ms'])}`** (`{usd(f['cost'])}`), and "
        f"**`{pct(c['cross_exam_min'], 3)}–{pct(c['cross_exam_max'], 3)}`** across live cross-examination "
        f"probes (`{n(w['cached_tokens'])} / {n(w['prompt_tokens'])}`, `{secs(w['latency_ms'])}`, "
        f"`{usd(w['estimated_cost_usd'])}`{cold_txt})"
    )


def entry_blurb(data: dict[str, Any]) -> str:
    s = arm_scores(data)
    t = snap_turns(data)
    c = cache_facts(data)
    tok = m01(data)["manifest"]["unique_tokens_total"]
    return (
        "Remand is a full-record release verifier and remand-writ CLI / GitHub Action on SubQ Snap 1.3 "
        f"+ Savant 1.4. On Pillow PR #5564's {tok / 1e6:.2f}M-token record, Snap 1.3 puts "
        f"{pct(t['top2_mass'])} of its turn posterior on two turns in {secs(t['latency_ms'])}. "
        f"Exploratory runs: Remand {score_text(s['C'])}, 96K+rg agent {score_text(s['B1'])}, "
        f"BM25 RAG {score_text(s['B0'])}; pre-registered repeats pending. "
        f"{pct(c['followup']['ratio'], 3)} prefix-cache reuse, sealed Docker replay. "
        "Every run, including losses, is in the repo."
    )


def block_entry_blurb(data: dict[str, Any]) -> str:
    text = entry_blurb(data)
    if len(text) > ENTRY_BLURB_MAX_CHARS:
        raise SystemExit(f"entry blurb is {len(text)} chars (max {ENTRY_BLURB_MAX_CHARS})")
    return f"\n> Character length: `{len(text)}`\n\n```text\n{text}\n```\n"


def block_x_post(data: dict[str, Any]) -> str:
    s = arm_scores(data)
    t = snap_turns(data)
    c = cache_facts(data)
    man = m01(data)["manifest"]
    m01c = m01(data)["result"]["conditions"]["C"]["verdict"]
    m02c = data["missions"]["mission_02_flip"]["result"]["conditions"]["C"]["verdict"]
    p = agent_pytest(data)
    return (
        "\n```text\n"
        f"{p['agent_log']}. Green CI. Would you ship?\n\n"
        "REMAND & `remand-writ`: full-record agent verification on @subquadratic Snap 1.3 + Savant 1.4 "
        "(4M context) with sealed execution replay.\n"
        f"- {n(man['unique_tokens_total'])} uncompacted o200k_base tokens (Pillow PR #5564)\n"
        f"- Snap 1.3 puts {pct(t['top2_mass'])} of its turn posterior on two turns in {secs(t['latency_ms'])}\n"
        f"- Savant 1.4: HOLD {m01c['confidence']:.2f} on the organic case, SHIP {m02c['confidence']:.2f} "
        "when a synthetic RFC supersedes the rule (exploratory runs)\n"
        f"- Exploratory runs, correct: Remand {score_text(s['C'])}, 96K+rg agent "
        f"{score_text(s['B1'])}, BM25 RAG {score_text(s['B0'])} (pre-registered repeats pending)\n"
        f"- {pct(c['followup']['ratio'], 3)} prefix-cache reuse on follow-up questions\n"
        "- Every run, including the ones we lost, in docs/EXPERIMENT_LEDGER.md\n\n"
        "Live simulator: https://remand-theta.vercel.app\n"
        "GitHub repo: https://github.com/Dewars30/remand\n\n"
        "#BuiltWithSavant #contest\n"
        "```\n"
    )


def web_claims(data: dict[str, Any]) -> dict[str, Any]:
    s = arm_scores(data)
    return {
        "_generated_by": "scripts/render_claims.py — do not edit by hand",
        "scores": {arm: {**s[arm], "text": score_text(s[arm])} for arm in ARM_ORDER},
        "scores_basis": "exploratory",
        "scored_missions": scored_missions(data),
        "prereg_missions": prereg_missions(data),
        "pending_missions": pending_missions(data),
        "retired_missions": retired_mission_ids(data),
        "agent_pytest": agent_pytest(data),
        "snap_turns": snap_turns(data),
        "arm_c_breakdown": arm_c_breakdown(data),
    }


BLOCKS = {
    "scorecard": block_scorecard,
    "layers": block_layers,
    "replay": block_replay,
    "agent_pytest": inline_agent_pytest,
    "snap_turns": inline_snap_turns,
    "arm_c_tokens": block_arm_c_tokens,
    "cache": inline_cache,
    "entry_blurb": block_entry_blurb,
    "x_post": block_x_post,
}
TEXT_TARGETS = (ROOT / "README.md", ROOT / "docs" / "SUBMISSION.md")


# --------------------------------------------------------------------------- rendering


def render_text(text: str, data: dict[str, Any], source: str) -> str:
    def sub(m: re.Match[str]) -> str:
        name = m.group("name")
        if name not in BLOCKS:
            raise SystemExit(f"{source}: unknown claims block '{name}'")
        body = BLOCKS[name](data)
        if body.endswith("\n"):
            # Keep a multi-line block's closing marker at the opening marker's indentation, so a
            # block inside a Markdown list does not end the list.
            line_start = text.rfind("\n", 0, m.start()) + 1
            body += text[line_start : m.start()]
        return f"{m.group(1)}{body}{m.group(4)}"

    return BLOCK.sub(sub, text)


def render_all(data: dict[str, Any]) -> dict[Path, str]:
    out = {p: render_text(p.read_text(encoding="utf-8"), data, p.name) for p in TEXT_TARGETS}
    out[WEB_CLAIMS] = json.dumps(web_claims(data), indent=2, ensure_ascii=False) + "\n"
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Render public numbers from data/public.")
    ap.add_argument("--check", action="store_true", help="fail if any target is out of date")
    args = ap.parse_args()
    if (
        not args.check
    ):  # refresh the committed error tags first (uses data/raw ledgers when present)
        results = _load(EVAL_RESULTS)
        previous = _load_optional(ERROR_TAGS)
        tags = json.dumps(ERROR_TABLE.build(results, previous), indent=1) + "\n"
        if not ERROR_TAGS.exists() or ERROR_TAGS.read_text(encoding="utf-8") != tags:
            ERROR_TAGS.write_text(tags, encoding="utf-8")
            print(f"rendered {ERROR_TAGS.relative_to(ROOT)}")
    rendered = render_all(load_data())
    stale = [
        p for p, text in rendered.items() if not p.exists() or p.read_text(encoding="utf-8") != text
    ]
    if args.check:
        for p in stale:
            print(f"out of date: {p.relative_to(ROOT)} (run `make claims`)", file=sys.stderr)
        return 1 if stale else 0
    for p in stale:
        p.write_text(rendered[p], encoding="utf-8")
        print(f"rendered {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
