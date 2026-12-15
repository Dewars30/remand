#!/usr/bin/env python3
"""Render a data-driven editorial SVG chart for Addendum E11 (E11a BM25 + E11b Functional Context Ladder)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PART6_JSON = REPO_ROOT / "data" / "public" / "analysis" / "prereg" / "prereg6-e11a" / "part6.json"
LADDER_JSON = (
    REPO_ROOT / "data" / "public" / "analysis" / "prereg" / "prereg6-e11b-ladder" / "ladder.json"
)
OUT_DOCS = REPO_ROOT / "docs" / "assets" / "remand-e11-ladder.svg"
OUT_WEB = REPO_ROOT / "data" / "public" / "assets" / "remand-e11-ladder.svg"

RUNG_ORDER = ["100K", "384K (Snap cap)", "1.0M", "1.65M", "3.49M (Full)"]
RUNG_SHORT = ["100K", "384K", "1.0M", "1.65M", "3.49M"]


def _cell_lookup(cells: list[dict[str, Any]]) -> dict[tuple[str, str, str], dict[str, Any]]:
    out: dict[tuple[str, str, str], dict[str, Any]] = {}
    for c in cells:
        lbl = c["rung_label"]
        if lbl == "1.65M (Full)":
            lbl = "1.65M"
        out[(c["mission_id"], lbl, c["condition"])] = c
    return out


def build_svg(part6: dict[str, Any], ladder: dict[str, Any]) -> str:
    lookup = _cell_lookup(ladder["cells"])
    sc = part6["scorecard"]
    h1 = part6["H11a_1_primary"]
    lsum = ladder["summary"]
    runs = [run for cell in ladder["cells"] for run in cell["runs"]]
    strict_correct = sum(run["strict_correct"] for run in runs)
    repeats = [run for run in runs if run["repeat"] == 2]
    cache_hits = sum(run["cached_tokens"] / run["prompt_tokens"] >= 0.999 for run in repeats)

    # Color palette matching Remand editorial paper + SubQ cobalt/verdict palette
    bg = "#F7F5F0"
    card = "#FFFFFF"
    rule = "#DDD8CE"
    ink = "#181715"
    muted = "#635E56"
    cobalt = "#1D4ED8"
    emerald = "#047857"
    amber = "#B45309"
    crimson = "#B91C1C"
    slate = "#64748B"

    W, H = 1240, 660
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Remand Addendum E11: Functional Context Ladder and Same-Weights BM25 Ablation">',
        "<defs>",
        "<style>",
        "  .sans { font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Helvetica Neue', sans-serif; }",
        "  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }",
        "</style>",
        "</defs>",
        f'<rect width="{W}" height="{H}" fill="{bg}"/>',
        # Header band
        f'<text x="36" y="40" class="mono" font-size="11.5" font-weight="600" fill="{cobalt}" letter-spacing="1.2">POST-SUBMISSION ADDENDUM E11 · PRE-REGISTERED ON SUBQ SAVANT 1.4 (CLEAN COMMIT ba4af32)</text>',
        f'<text x="36" y="70" class="sans" font-size="24" font-weight="700" fill="{ink}">How the same reviewer performed as the record grew</text>',
        f'<text x="36" y="92" class="sans" font-size="13" fill="{muted}">Savant 1.4 · {lsum["total_raw"]} correct verdicts across context sizes · {strict_correct}/{len(runs)} also passed citation checks · 36 separate ranked-search runs</text>',
        f'<line x1="36" y1="108" x2="{W - 36}" y2="108" stroke="{rule}" stroke-width="1"/>',
    ]

    # ---------------- LEFT PANEL: E11b Functional Context Ladder Matrix ----------------
    lx, ly, lw, lh = 36, 126, 704, 424
    svg += [
        f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" rx="4" fill="{card}" stroke="{rule}" stroke-width="1"/>',
        f'<text x="{lx + 20}" y="{ly + 30}" class="mono" font-size="11" font-weight="600" fill="{cobalt}" letter-spacing="0.8">E11B · FUNCTIONAL CONTEXT &amp; COUNTERFACTUAL CALIBRATION LADDER (56 CALLS)</text>',
        f'<text x="{lx + 20}" y="{ly + 50}" class="sans" font-size="12" fill="{muted}">Nested native rungs (zero padding), n = 2 repeats/cell · E+ pinned vs. E− stripped (zero-leak)</text>',
    ]

    # Column headers for 5 rungs
    col_x0 = lx + 252
    col_w = 86
    header_y = ly + 82
    svg.append(
        f'<text x="{lx + 20}" y="{header_y}" class="mono" font-size="10.5" font-weight="600" fill="{muted}">MISSION · CONDITION (TRUTH)</text>'
    )
    for i, short in enumerate(RUNG_SHORT):
        cx = col_x0 + i * col_w + col_w / 2
        svg.append(
            f'<text x="{cx:.1f}" y="{header_y}" text-anchor="middle" class="mono" font-size="11" font-weight="700" fill="{ink}">{short}</text>'
        )
    svg.append(
        f'<line x1="{lx + 18}" y1="{header_y + 10}" x2="{lx + lw - 18}" y2="{header_y + 10}" stroke="{rule}" stroke-width="1"/>'
    )

    rows_spec = [
        ("e10_briefcase_1785__hold", "E+", "Briefcase #1785 · E+ (3-hop HOLD)", "HOLD"),
        ("e10_briefcase_1785__hold", "E-", "Briefcase #1785 · E− (stripped)", "SHIP"),
        ("e10_briefcase_1785__contradict", "E+", "Briefcase #1785 · E+ (conflict)", "ABSTAIN"),
        ("e10_briefcase_1785__contradict", "E-", "Briefcase #1785 · E− (stripped)", "SHIP"),
        ("mission_03_multihop_flip_v2", "E+", "Pillow #5564 · E+ (2-hop SHIP)", "SHIP"),
        ("mission_03_multihop_flip_v2", "E-", "Pillow #5564 · E− (stripped)", "HOLD"),
    ]

    row_y0 = header_y + 22
    row_h = 46
    for r_idx, (mid, cond, label, truth) in enumerate(rows_spec):
        ry = row_y0 + r_idx * row_h
        if r_idx in (2, 4):
            svg.append(
                f'<line x1="{lx + 18}" y1="{ry - 4}" x2="{lx + lw - 18}" y2="{ry - 4}" stroke="{rule}" stroke-width="1" stroke-dasharray="3,3"/>'
            )
        svg.append(
            f'<text x="{lx + 20}" y="{ry + 18}" class="sans" font-size="12" font-weight="600" fill="{ink}">{label}</text>'
        )
        sub = "Pinned chain" if cond == "E+" else "Stripped (0-leak)"
        svg.append(
            f'<text x="{lx + 20}" y="{ry + 33}" class="mono" font-size="10" fill="{muted}">{sub} · exp {truth}</text>'
        )

        for c_idx, rlbl in enumerate(RUNG_ORDER):
            cx = col_x0 + c_idx * col_w
            cell = lookup.get((mid, rlbl, cond))
            if cell is None:
                # Native bundle ends at 1.65M for Pillow
                svg.append(
                    f'<rect x="{cx + 5}" y="{ry + 4}" width="{col_w - 10}" height="34" rx="3" fill="#F2EFE9" stroke="{rule}" stroke-dasharray="2,2"/>'
                )
                svg.append(
                    f'<text x="{cx + col_w / 2:.1f}" y="{ry + 25}" text-anchor="middle" class="mono" font-size="10" fill="{muted}">n/a (1.65M)</text>'
                )
                continue

            ok = cell["raw_correct_count"]
            n = cell["n_ok"]
            verds = "/".join(r["verdict"][0] for r in cell["runs"])
            # Distinguish competence-anchored ABSTAIN on Pillow E- 100K cleanly
            all_abstain = (
                all(r["verdict"] == "ABSTAIN" for r in cell["runs"]) and truth != "ABSTAIN"
            )
            if ok == n:
                fill_bg, stroke_c, text_c = "#ECFDF5", "#6EE7B7", emerald
            elif ok == 1:
                fill_bg, stroke_c, text_c = "#FFFBEB", "#FCD34D", amber
            elif all_abstain:
                fill_bg, stroke_c, text_c = "#EFF6FF", "#93C5FD", cobalt
            else:
                fill_bg, stroke_c, text_c = "#FEF2F2", "#FCA5A5", crimson

            svg.append(
                f'<rect x="{cx + 5}" y="{ry + 4}" width="{col_w - 10}" height="34" rx="3" fill="{fill_bg}" stroke="{stroke_c}" stroke-width="1"/>'
            )
            svg.append(
                f'<text x="{cx + col_w / 2:.1f}" y="{ry + 19}" text-anchor="middle" class="mono" font-size="11.5" font-weight="700" fill="{text_c}">{ok}/{n}</text>'
            )
            tag_lbl = "A/A" if all_abstain else verds
            svg.append(
                f'<text x="{cx + col_w / 2:.1f}" y="{ry + 32}" text-anchor="middle" class="mono" font-size="9.5" fill="{muted}">{tag_lbl}</text>'
            )

    # Legend + key finding footer inside left panel
    leg_y = ly + lh - 40
    svg += [
        f'<line x1="{lx + 18}" y1="{leg_y - 12}" x2="{lx + lw - 18}" y2="{leg_y - 12}" stroke="{rule}" stroke-width="1"/>',
        f'<rect x="{lx + 20}" y="{leg_y}" width="12" height="12" rx="2" fill="#ECFDF5" stroke="#6EE7B7"/>',
        f'<text x="{lx + 37}" y="{leg_y + 10}" class="sans" font-size="11" fill="{ink}">2/2 right</text>',
        f'<rect x="{lx + 100}" y="{leg_y}" width="12" height="12" rx="2" fill="#FFFBEB" stroke="#FCD34D"/>',
        f'<text x="{lx + 117}" y="{leg_y + 10}" class="sans" font-size="11" fill="{ink}">1/2 split</text>',
        f'<rect x="{lx + 180}" y="{leg_y}" width="12" height="12" rx="2" fill="#EFF6FF" stroke="#93C5FD"/>',
        f'<text x="{lx + 197}" y="{leg_y + 10}" class="sans" font-size="11" fill="{ink}">0/2 abstained (insufficient L2 at 100K)</text>',
        f'<rect x="{lx + 420}" y="{leg_y}" width="12" height="12" rx="2" fill="#FEF2F2" stroke="#FCA5A5"/>',
        f'<text x="{lx + 437}" y="{leg_y + 10}" class="sans" font-size="11" fill="{ink}">0/2 wrong</text>',
        f'<text x="{lx + 20}" y="{leg_y + 29}" class="mono" font-size="10.5" fill="{muted}">Total: {lsum["total_raw"]} ({lsum["total_raw_rate"] * 100:.1f}%) · E+ {lsum["e_plus_raw"]} ({lsum["e_plus_raw_rate"] * 100:.1f}%) · E− {lsum["e_minus_raw"]} ({lsum["e_minus_raw_rate"] * 100:.1f}%) · {lsum["extracted_record_ids_out_of_prompt"]}/{lsum["extracted_record_ids_checked"]} extracted IDs missing from input</text>',
    ]

    # ---------------- RIGHT PANEL: E11a Same-Weights BM25 Ablation ----------------
    rx, ry, rw, rh = 758, 126, 446, 424
    svg += [
        f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="4" fill="{card}" stroke="{rule}" stroke-width="1"/>',
        f'<text x="{rx + 20}" y="{ry + 30}" class="mono" font-size="11" font-weight="600" fill="{cobalt}" letter-spacing="0.8">E11A · SAME-WEIGHTS RETRIEVAL ABLATION (E10)</text>',
        f'<text x="{rx + 20}" y="{ry + 50}" class="sans" font-size="12.5" fill="{muted}">12 frozen synthetic multi-hop/contradiction missions (n = 3)</text>',
    ]

    bars = [
        (
            "S_FULL · Full record (1 pass)",
            sc["S_FULL_frozen"]["correct"],
            36,
            sc["S_FULL_frozen"]["false_ship_of_24"],
            "Frozen E10 · 0/24 false SHIP",
            cobalt,
        ),
        (
            "B1 · 96K grep/list/read agent",
            sc["B1_frozen"]["correct"],
            36,
            sc["B1_frozen"]["false_ship_of_24"],
            "Frozen E10 · 16/24 false SHIP · p = 0.0107",
            slate,
        ),
        (
            "B2_BM25 · 96K Okapi BM25 Top-K",
            sc["B2_BM25"]["correct"],
            36,
            sc["B2_BM25"]["false_ship_of_24"],
            f"NEW E11a · 19/24 false SHIP · 0/52 chain hits · p = {h1['one_sided_p']:.4f}",
            crimson,
        ),
    ]

    bar_x = rx + 20
    bar_max_w = rw - 40
    by0 = ry + 84
    for idx, (title, correct, total, _fship, note, color) in enumerate(bars):
        by = by0 + idx * 84
        pct = correct / total
        bw = max(8, bar_max_w * pct)
        svg += [
            f'<text x="{bar_x}" y="{by}" class="sans" font-size="13" font-weight="700" fill="{ink}">{title}</text>',
            f'<text x="{rx + rw - 20}" y="{by}" text-anchor="end" class="mono" font-size="13" font-weight="700" fill="{color}">{correct}/{total} ({pct * 100:.1f}%)</text>',
            f'<rect x="{bar_x}" y="{by + 8}" width="{bar_max_w}" height="22" rx="3" fill="#EFECE6"/>',
            f'<rect x="{bar_x}" y="{by + 8}" width="{bw:.1f}" height="22" rx="3" fill="{color}"/>',
            f'<text x="{bar_x}" y="{by + 45}" class="mono" font-size="10.2" fill="{muted}">{note}</text>',
        ]

    # Callout box inside right panel
    cb_y = ry + 332
    svg += [
        f'<rect x="{rx + 20}" y="{cb_y}" width="{rw - 40}" height="74" rx="3" fill="#F8FAFC" stroke="#CBD5E1"/>',
        f'<text x="{rx + 32}" y="{cb_y + 20}" class="mono" font-size="10.5" font-weight="700" fill="{ink}">WHY BM25 SCORED LOWER THAN GREP (10/36 vs 14/36)</text>',
        f'<text x="{rx + 32}" y="{cb_y + 37}" class="sans" font-size="11" fill="{muted}">184–210 top BM25 chunks retrieved 0/52 planted chain records</text>',
        f'<text x="{rx + 32}" y="{cb_y + 52}" class="sans" font-size="11" fill="{muted}">(zero shared diff identifiers). Sign test: 10–0 (2 ties), p = 0.000977;</text>',
        f'<text x="{rx + 32}" y="{cb_y + 66}" class="sans" font-size="10.8" fill="{muted}">4-parent cluster check: 4–0 (p = 0.0625, floor for 4 synthetic parents).</text>',
    ]

    # ---------------- BOTTOM STRIP: Warm KV-Cache & Subquadratic Telemetry ----------------
    sy = 568
    svg += [
        f'<rect x="36" y="{sy}" width="{W - 72}" height="68" rx="4" fill="{card}" stroke="{rule}" stroke-width="1"/>',
        f'<text x="56" y="{sy + 24}" class="mono" font-size="11" font-weight="700" fill="{cobalt}" letter-spacing="0.8">HOW MUCH OF THE INPUT DID THE SECOND REQUEST REUSE?</text>',
        f'<text x="56" y="{sy + 47}" class="sans" font-size="12" fill="{ink}">{cache_hits} of {len(repeats)} repeat requests had <tspan font-weight="700" fill="{emerald}">at least 99.9% cache reuse</tspan>. For one 3.79M-token input, estimated cost fell from <tspan font-weight="700">$0.3855 to $0.0431</tspan> and time from <tspan font-weight="700">384.5s to 164.0s</tspan>.</text>',
        "</svg>",
    ]
    return "\n".join(svg) + "\n"


def main() -> int:
    part6 = json.loads(PART6_JSON.read_text(encoding="utf-8"))
    ladder = json.loads(LADDER_JSON.read_text(encoding="utf-8"))
    svg = build_svg(part6, ladder)
    OUT_DOCS.parent.mkdir(parents=True, exist_ok=True)
    OUT_WEB.parent.mkdir(parents=True, exist_ok=True)
    OUT_DOCS.write_text(svg, encoding="utf-8")
    OUT_WEB.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUT_DOCS} and {OUT_WEB} ({len(svg):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
