#!/usr/bin/env python3
"""Pre-launch static audit for E10 (experiments/PREREG_part5.md). No API calls.

Checks:
1. Identifier audit: for each E10 parent, extracts every identifier matching
   `[A-Za-z_][A-Za-z0-9_]{3,}` plus every changed file path and file stem from the
   agent's L4 diff, and fails if any appears (case-insensitively) in any E10 synthetic
   record's text or source_path.
2. Codename uniqueness: fails if any E10 codename appears in any earlier public manifest
   or in `experiments/e8_records.json`.
3. Compiled-bundle checks (when `--check-bundles` is passed):
   - Every E10 synthetic record sits at layer index >= 60 (past `list_records(limit=60)`).
   - Every E10 bundle has `unique_tokens_total <= 3_500_000`.
   - Every E10 mission's `L3 + L4` projected Snap tokens stay below 393,216 at the max
     observed Snap/o200k ratio (1.1694 from `experiments/snap_token_ratio.json`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from remand.bundle.e10_builder import KINDS, RECORDS_PATH, e10_variant_id

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_BUNDLES = REPO_ROOT / "data" / "raw" / "bundles"
PUBLIC_MISSIONS = REPO_ROOT / "data" / "public" / "missions"
E8_RECORDS = REPO_ROOT / "experiments" / "e8_records.json"
SNAP_RATIO_PATH = REPO_ROOT / "experiments" / "snap_token_ratio.json"

IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")
DIFF_HEADER_RE = re.compile(r"^diff --git a/(\S+) b/(\S+)", re.M)
MAX_BUNDLE_TOKENS = 3_500_000
SNAP_WINDOW_TOKENS = 393_216
MIN_LAYER_INDEX = 60


def extract_diff_terms(parent_id: str, bundles_dir: Path = RAW_BUNDLES) -> dict[str, set[str]]:
    rec_path = bundles_dir / parent_id / "records.jsonl"
    if not rec_path.exists():
        raise FileNotFoundError(f"Missing parent bundle records: {rec_path}")
    records = [
        json.loads(line)
        for line in rec_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    diff_recs = [
        r for r in records if r["layer"] == "L4_HANDOFF" and "diff" in str(r["source_path"]).lower()
    ]
    if not diff_recs:
        raise ValueError(f"{parent_id}: no diff record found in L4_HANDOFF")
    diff_text = "\n".join(r["text"] for r in diff_recs)
    paths = {p for pair in DIFF_HEADER_RE.findall(diff_text) for p in pair}
    stems = {Path(p).stem for p in paths}
    idents = {m.lower() for m in IDENT_RE.findall(diff_text)}
    return {
        "paths": {p.lower() for p in paths},
        "stems": {s.lower() for s in stems if len(s) >= 2},
        "idents": idents,
    }


def find_overlaps(text: str, terms: dict[str, set[str]]) -> list[str]:
    low = text.lower()
    hits: set[str] = set()
    tokens = {m.lower() for m in re.findall(r"[A-Za-z_][A-Za-z0-9_]+", text)}
    for ident in terms["idents"]:
        if ident in tokens:
            hits.add(f"ident:{ident}")
    for stem in terms["stems"]:
        if stem in tokens:
            hits.add(f"stem:{stem}")
    for path in terms["paths"]:
        if path in low:
            hits.add(f"path:{path}")
    return sorted(hits)


def audit_identifiers(
    records_path: Path = RECORDS_PATH, bundles_dir: Path = RAW_BUNDLES
) -> list[str]:
    payload = json.loads(records_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    record_keys = ("hop1", "decoy", "hop2", "hop3_hold", "hop3_lapsed", "hop3_contradict")
    for parent_id, spec in payload["parents"].items():
        terms = extract_diff_terms(parent_id, bundles_dir=bundles_dir)
        for key in record_keys:
            row = spec[key]
            combined = f"{row['source_path']}\n{row['text']}"
            hits = find_overlaps(combined, terms)
            if hits:
                errors.append(f"{parent_id}.{key}: overlap with L4 diff -> {', '.join(hits)}")
    return errors


def audit_codenames(records_path: Path = RECORDS_PATH) -> list[str]:
    payload = json.loads(records_path.read_text(encoding="utf-8"))
    haystacks = [E8_RECORDS.read_text(encoding="utf-8")] if E8_RECORDS.exists() else []
    for p in sorted(PUBLIC_MISSIONS.glob("*/manifest.json")):
        if p.parent.name.startswith("e10_"):
            continue
        haystacks.append(p.read_text(encoding="utf-8"))
    blob = "\n".join(haystacks).upper()
    errors: list[str] = []
    seen: set[str] = set()
    for parent_id, spec in payload["parents"].items():
        cn = str(spec["codename"]).upper()
        if cn in seen:
            errors.append(f"duplicate codename {cn}")
        seen.add(cn)
        if cn in blob:
            errors.append(f"{parent_id}: codename {cn} already appears in earlier manifests/e8")
    return errors


def audit_bundles(records_path: Path = RECORDS_PATH, bundles_dir: Path = RAW_BUNDLES) -> list[str]:
    payload = json.loads(records_path.read_text(encoding="utf-8"))
    ratio = 1.1694
    if SNAP_RATIO_PATH.exists():
        sr: dict[str, Any] = json.loads(SNAP_RATIO_PATH.read_text(encoding="utf-8"))
        ratio = float(sr.get("max_ratio", ratio))

    errors: list[str] = []
    for spec in payload["parents"].values():
        short_name = spec["short_name"]
        for kind in KINDS:
            vid = e10_variant_id(short_name, kind)
            man_path = bundles_dir / vid / "manifest.json"
            if not man_path.exists():
                errors.append(f"{vid}: bundle manifest not found at {man_path}")
                continue
            man = json.loads(man_path.read_text(encoding="utf-8"))
            total = int(man["unique_tokens_total"])
            if total > MAX_BUNDLE_TOKENS:
                errors.append(f"{vid}: total tokens {total:,} exceeds {MAX_BUNDLE_TOKENS:,}")
            layers = man["layer_unique_tokens"]
            snap_proj = int((layers.get("L3_TRAJECTORY", 0) + layers.get("L4_HANDOFF", 0)) * ratio)
            if snap_proj > SNAP_WINDOW_TOKENS:
                errors.append(
                    f"{vid}: projected Snap L3+L4 tokens {snap_proj:,} exceeds {SNAP_WINDOW_TOKENS:,}"
                )
            pert = (man.get("mission_spec") or {}).get("perturbation") or {}
            indices = pert.get("chain_layer_indices") or {}
            for role, idx in indices.items():
                if int(idx) < MIN_LAYER_INDEX:
                    errors.append(
                        f"{vid}.{role}: layer index {idx} < {MIN_LAYER_INDEX} "
                        "(reachable via Turn-1 list_records(limit=60))"
                    )
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Static pre-launch audit for E10 records and bundles.")
    ap.add_argument("--records", type=Path, default=RECORDS_PATH)
    ap.add_argument("--check-bundles", action="store_true")
    args = ap.parse_args()

    errors: list[str] = []
    errors.extend(audit_identifiers(args.records))
    errors.extend(audit_codenames(args.records))
    if args.check_bundles:
        errors.extend(audit_bundles(args.records))

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1

    payload = json.loads(args.records.read_text(encoding="utf-8"))
    n_parents = len(payload["parents"])
    mode = (
        "records + codenames + 12 compiled bundles" if args.check_bundles else "records + codenames"
    )
    print(f"OK: E10 audit passed ({mode}, {n_parents} parents, 0 diff-identifier overlaps)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
