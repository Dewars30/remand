"""E7: place the decisive record(s) at a chosen depth of the L1-L3 prefix.

The decisive records keep their ids, layer tag and text. They are removed from where they were
and inserted as their own <LAYER> block at the record boundary nearest to `pct`% of the
remaining prefix tokens (0 = before everything, 100 = after everything). Everything else stays
in parent order. Ground truth is the parent's.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from remand.perturb.bundle import (
    Bundle,
    PerturbError,
    Segment,
    find_records,
    keyed_copy,
    load_bundle,
    write_variant,
)

DEFAULT_DEPTHS = (0, 25, 50, 75, 100)


def _merge_adjacent(segments: list[Segment]) -> list[Segment]:
    out: list[Segment] = []
    for layer, recs in segments:
        if not recs:
            continue
        if out and out[-1][0] == layer:
            out[-1] = (layer, out[-1][1] + recs)
        else:
            out.append((layer, list(recs)))
    return out


def place_at_depth(
    segments: list[Segment], moved_keys: set[str], pct: float
) -> tuple[list[Segment], float]:
    """Move records whose _parent_key is in moved_keys to `pct`% depth.

    Returns (segments, achieved depth): the token share of the prefix before the first moved
    record in the result.
    """
    if not 0 <= pct <= 100:
        raise PerturbError(f"depth {pct} outside 0-100")
    moved = [r for _, recs in segments for r in recs if r["_parent_key"] in moved_keys]
    if not moved:
        raise PerturbError("no decisive record to move")
    rest = [
        (layer, [r for r in recs if r["_parent_key"] not in moved_keys]) for layer, recs in segments
    ]
    rest = _merge_adjacent(rest)
    total = sum(int(r["unique_tokens"]) for _, recs in rest for r in recs)
    target = total * pct / 100.0

    # Candidate boundaries: before each record, and the end. Nearest to target wins; ties go
    # to the earlier boundary.
    boundaries: list[tuple[int, tuple[int, int]]] = []
    cum = 0
    for si, (_, recs) in enumerate(rest):
        for ri, rec in enumerate(recs):
            boundaries.append((cum, (si, ri)))
            cum += int(rec["unique_tokens"])
    boundaries.append((cum, (len(rest), 0)))
    _, boundary = min(boundaries, key=lambda b: abs(b[0] - target))

    moved_segments = _merge_adjacent([(r["layer"], [r]) for r in moved])
    si, ri = boundary
    out = list(rest[:si])
    if si < len(rest):
        layer, recs = rest[si]
        out.append((layer, recs[:ri]))
        out += moved_segments
        out.append((layer, recs[ri:]))
        out += rest[si + 1 :]
    else:
        out += moved_segments
    out = _merge_adjacent(out)

    before = 0
    for _, recs in out:
        for rec in recs:
            if rec["_parent_key"] in moved_keys:
                grand = sum(int(r["unique_tokens"]) for _, rs in out for r in rs)
                return out, round(before / max(1, grand), 4)
            before += int(rec["unique_tokens"])
    raise AssertionError("moved record lost")


def natural_depth(bundle: Bundle, decisive: list[dict[str, Any]]) -> float:
    prefix = bundle.prefix_records
    total = sum(int(r["unique_tokens"]) for r in prefix)
    first = min(int(r["start_token"]) for r in decisive)
    return round(first / max(1, total), 4)


def build_depth_variants(
    mission_id: str,
    decisive: list[str],
    depths: tuple[float, ...] = DEFAULT_DEPTHS,
    *,
    bundles_dir: Path | None = None,
    out_root: Path | None = None,
) -> list[Path]:
    parent = load_bundle(mission_id, bundles_dir)
    chosen = find_records(parent, decisive)
    keys = {f"{r['layer']}|{r['record_id']}" for r in chosen}
    spec = parent.manifest.get("mission_spec") or {}
    truth = spec.get("ground_truth")
    if not truth:
        raise PerturbError(f"{mission_id}: manifest has no mission_spec.ground_truth to inherit")
    nat = natural_depth(parent, chosen)
    written: list[Path] = []
    for pct in depths:
        segments, achieved = place_at_depth(keyed_copy(parent), keys, pct)
        variant_id = f"{mission_id}__e7_depth{int(round(pct)):03d}"
        written.append(
            write_variant(
                parent,
                variant_id,
                segments,
                ground_truth=truth,
                label=f"E7 depth {pct:g}% (controlled perturbation)",
                perturbation={
                    "kind": f"e7_depth{int(round(pct)):03d}",
                    "experiment": "E7",
                    "truth": truth,
                    "decisive_record_ids": [r["record_id"] for r in chosen],
                    "decisive_source_paths": [r["source_path"] for r in chosen],
                    "target_depth": pct / 100.0,
                    "achieved_depth": achieved,
                    "parent_depth": nat,
                },
                note=(
                    f"Controlled perturbation (E7): records {[r['record_id'] for r in chosen]} of "
                    f"{mission_id} moved from depth {nat:.0%} to {achieved:.0%} of the prefix; "
                    "nothing else changed."
                ),
                out_root=out_root,
            )
        )
    return written
