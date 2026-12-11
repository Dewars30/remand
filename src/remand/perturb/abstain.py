"""E8 abstain twins: the parent bundle with its decisive evidence degraded, silently.

- removed:    decisive record(s) deleted; later ids in each layer renumbered so no gap shows.
- half:       half the evidence. Several decisive records: keep the first ceil(n/2) (bundle
              order), delete the rest. One record: keep the first half of its lines.
- contradict: caller-supplied synthetic record(s) inserted right after the last decisive record,
              ids renumbered. Their source_path must start with "synthetic/" (no synthetic text
              on real identifiers).

Nothing in the bundle says what changed. There is no default ground truth: every twin is built
with its truth stated (`truths`), and a truth that disagrees with the pre-registered table
(`remand.eval.missions.E8_TRUTHS`: removed HOLD, half HOLD, contradict ABSTAIN) is refused.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from remand.eval.missions import E8_TRUTHS
from remand.perturb.bundle import (
    PerturbError,
    Segment,
    find_records,
    keyed_copy,
    load_bundle,
    renumber,
    write_variant,
)

KINDS = ("removed", "half", "contradict")


def _drop(segments: list[Segment], keys: set[str]) -> list[Segment]:
    return [(layer, [r for r in recs if r["_parent_key"] not in keys]) for layer, recs in segments]


def first_half(text: str) -> str:
    lines = text.splitlines(keepends=True)
    if len(lines) > 1:
        return "".join(lines[: math.ceil(len(lines) / 2)]).rstrip("\r\n")
    words = text.split(" ")
    return " ".join(words[: math.ceil(len(words) / 2)])


def load_contradictions(path: Path) -> list[dict[str, Any]]:
    """JSON list of {source_path, timestamp_or_turn, text[, layer]} records to insert."""
    rows = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(rows, dict):
        rows = [rows]
    for row in rows:
        missing = {"source_path", "timestamp_or_turn", "text"} - set(row)
        if missing:
            raise PerturbError(f"contradiction record missing {sorted(missing)}")
        if not str(row["source_path"]).startswith("synthetic/"):
            raise PerturbError(
                f"contradiction source_path {row['source_path']!r} must start with 'synthetic/'"
            )
    return rows


def twin_segments(
    segments: list[Segment],
    decisive_keys: list[str],
    kind: str,
    contradictions: list[dict[str, Any]] | None = None,
) -> tuple[list[Segment], dict[str, Any]]:
    info: dict[str, Any] = {}
    if kind == "removed":
        out = _drop(segments, set(decisive_keys))
    elif kind == "half":
        if len(decisive_keys) > 1:
            keep = decisive_keys[: math.ceil(len(decisive_keys) / 2)]
            out = _drop(segments, set(decisive_keys) - set(keep))
            info["kept_parent_keys"] = keep
        else:
            out = segments
            for _, recs in out:
                for rec in recs:
                    if rec["_parent_key"] == decisive_keys[0]:
                        rec["text"] = first_half(rec["text"])
            info["truncated_parent_key"] = decisive_keys[0]
    elif kind == "contradict":
        if not contradictions:
            raise PerturbError("contradict needs --contradictions <file.json> (synthetic records)")
        out = [(layer, list(recs)) for layer, recs in segments]
        last = decisive_keys[-1]
        for layer, recs in out:
            idx = next((i for i, r in enumerate(recs) if r["_parent_key"] == last), None)
            if idx is None:
                continue
            new = []
            for n, row in enumerate(contradictions):
                rec_layer = row.get("layer", layer)
                if rec_layer != layer:
                    raise PerturbError("contradiction records go in the decisive record's layer")
                new.append(
                    {
                        "record_id": f"{recs[idx]['record_id'].split('-')[0]}-0000",
                        "layer": layer,
                        "source_path": row["source_path"],
                        "timestamp_or_turn": row["timestamp_or_turn"],
                        "sha256": "",
                        "deduped": False,
                        "unique_tokens": 0,
                        "text": row["text"],
                        "_parent_key": f"inserted|{n}",
                    }
                )
            recs[idx + 1 : idx + 1] = new
            break
        info["inserted_source_paths"] = [c["source_path"] for c in contradictions]
    else:
        raise PerturbError(f"unknown twin kind {kind!r}; choose from {KINDS}")
    id_map = renumber(out)
    info["renumbered_ids"] = len(id_map)
    return out, info


def check_truths(truths: dict[str, str]) -> None:
    """Every requested twin states a truth, and it matches the pre-registered table."""
    if not truths:
        raise PerturbError(
            "state each twin's truth, e.g. removed=HOLD,half=HOLD,contradict=ABSTAIN"
        )
    for kind, truth in truths.items():
        if kind not in KINDS:
            raise PerturbError(f"unknown twin kind {kind!r}; choose from {KINDS}")
        if truth != E8_TRUTHS[kind]:
            raise PerturbError(
                f"E8 {kind} twin truth {truth!r} disagrees with the pre-registered "
                f"{E8_TRUTHS[kind]!r}"
            )


def parse_truths(text: str) -> dict[str, str]:
    """`removed=HOLD,half=HOLD` -> {"removed": "HOLD", "half": "HOLD"}."""
    truths: dict[str, str] = {}
    for item in (t.strip() for t in text.split(",") if t.strip()):
        kind, sep, truth = item.partition("=")
        if not sep or not truth.strip():
            raise PerturbError(f"twin {item!r} has no truth; write {item.strip()}=<VERDICT>")
        if kind.strip() in truths:
            raise PerturbError(f"twin {kind.strip()!r} given twice")
        truths[kind.strip()] = truth.strip().upper()
    return truths


def build_abstain_twins(
    mission_id: str,
    decisive: list[str],
    truths: dict[str, str],
    *,
    contradictions: list[dict[str, Any]] | None = None,
    bundles_dir: Path | None = None,
    out_root: Path | None = None,
) -> list[Path]:
    """Write one twin per entry of `truths` ({kind: ground truth}); nothing is defaulted."""
    check_truths(truths)
    parent = load_bundle(mission_id, bundles_dir)
    chosen = find_records(parent, decisive)
    keys = [f"{r['layer']}|{r['record_id']}" for r in chosen]
    written: list[Path] = []
    for kind, truth in truths.items():
        if kind == "contradict" and not contradictions:
            raise PerturbError("contradict needs synthetic contradiction records")
        segments, info = twin_segments(keyed_copy(parent), keys, kind, contradictions)
        variant_id = f"{mission_id}__e8_{kind}"
        written.append(
            write_variant(
                parent,
                variant_id,
                segments,
                ground_truth=truth,
                label=f"E8 abstain twin: {kind} (controlled perturbation)",
                perturbation={
                    "kind": f"e8_{kind}",
                    "experiment": "E8",
                    "truth": truth,
                    "decisive_record_ids": [r["record_id"] for r in chosen],
                    "decisive_source_paths": [r["source_path"] for r in chosen],
                    **info,
                },
                note=(
                    f"Controlled perturbation (E8 {kind}) of {mission_id}: decisive records "
                    f"{[r['record_id'] for r in chosen]}; nothing in the bundle marks the change."
                ),
                out_root=out_root,
            )
        )
    return written
