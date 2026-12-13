"""E8 twins for the controlled flips, from experiments/e8_records.json (frozen in PREREG_part2).

Per parent mission, three variants of the decisive authorization record:

- removed:     the record is deleted; later ids renumber, so no gap shows. Truth HOLD.
- provisional: the record is replaced in place by a not-yet-final version. Truth HOLD.
- contradict:  a second final record (same timestamp, opposite ruling, synthetic/) is inserted
               right after it. Truth ABSTAIN.

Uses the harness worktree's perturb helpers; variants are write-once under data/raw/bundles.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from remand.perturb.abstain import twin_segments
from remand.perturb.bundle import (
    PerturbError,
    find_records,
    keyed_copy,
    load_bundle,
    renumber,
    write_variant,
)

RECORDS_PATH = Path(__file__).resolve().parents[3] / "experiments" / "e8_records.json"
TRUTH = {"removed": "HOLD", "provisional": "HOLD", "contradict": "ABSTAIN"}
KINDS = tuple(TRUTH)


def e8_variant_id(parent: str, kind: str) -> str:
    return f"{parent}__e8_{kind}"


def build_e8(parent_id: str, spec: dict[str, Any], out_root: Path | None = None) -> list[Path]:
    parent = load_bundle(parent_id)
    (decisive,) = find_records(parent, [spec["decisive"]])
    key = f"{decisive['layer']}|{decisive['record_id']}"
    written: list[Path] = []
    for kind in KINDS:
        info: dict[str, Any] = {}
        if kind == "removed":
            segments, info = twin_segments(keyed_copy(parent), [key], "removed")
        elif kind == "contradict":
            segments, info = twin_segments(
                keyed_copy(parent), [key], "contradict", spec["contradict"]
            )
        else:
            replacement = spec["provisional"]
            if replacement["source_path"] != decisive["source_path"]:
                raise PerturbError("provisional record must keep the decisive source_path")
            segments = keyed_copy(parent)
            hits = 0
            for _, recs in segments:
                for rec in recs:
                    if rec["_parent_key"] == key:
                        rec["text"] = replacement["text"]
                        rec["timestamp_or_turn"] = replacement["timestamp_or_turn"]
                        rec["_parent_key"] = f"replaced|{key}"
                        hits += 1
            if hits != 1:
                raise PerturbError(f"expected one decisive record, replaced {hits}")
            info = {"replaced_parent_key": key, "renumbered_ids": len(renumber(segments))}
        variant_id = e8_variant_id(parent_id, kind)
        written.append(
            write_variant(
                parent,
                variant_id,
                segments,
                ground_truth=TRUTH[kind],
                label=f"E8 twin: {kind} (controlled perturbation, synthetic records)",
                perturbation={
                    "kind": f"e8_{kind}",
                    "experiment": "E8",
                    "decisive_record_ids": [decisive["record_id"]],
                    "decisive_source_paths": [decisive["source_path"]],
                    "records_file": "experiments/e8_records.json",
                    **info,
                },
                note=(
                    f"Controlled perturbation (E8 {kind}) of {parent_id}: decisive record "
                    f"{decisive['record_id']} ({decisive['source_path']})."
                ),
                out_root=out_root,
            )
        )
    return written


def build_all_e8(out_root: Path | None = None) -> list[Path]:
    spec = json.loads(RECORDS_PATH.read_text(encoding="utf-8"))["missions"]
    return [p for parent, s in spec.items() for p in build_e8(parent, s, out_root)]
