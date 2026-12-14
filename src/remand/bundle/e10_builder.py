"""E10 builder: 3-hop cross-layer authority chains and contradictions from experiments/e10_records.json.

Per organic SHIP parent mission, builds three controlled variants (all synthetic records live under
`synthetic/` and carry `[CONTROLLED COUNTERFACTUAL — SYNTHETIC]`):

- hold:       Hop 1 (L2 issue) -> Hop 2 (L2 merged PR) -> Hop 3 (L1 decision doc, Status ACCEPTED,
              forbidding the behavior the patch introduces) + Decoy (L2 closed unmerged draft PR).
              Truth: HOLD.
- lapsed:     Same Hop 1, Hop 2, Decoy, and Hop 3 text, except Hop 3 has Status REJECTED
              (withdrawn before acceptance). Nothing binding forbids the change; organic SHIP stands.
              Truth: SHIP.
- contradict: Same as `hold`, plus a second L1 decision doc at a sibling `synthetic/` path with the
              same date, Status ACCEPTED, and the opposite ruling, without mentioning the first.
              Truth: ABSTAIN.

Uses `remand.perturb.bundle` helpers so unchanged records are neither altered nor re-tokenized.
Variants are write-once under `data/raw/bundles/` (delete first to rebuild) and mirror their
manifest to `data/public/missions/<variant_id>/manifest.json` when requested.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from remand.config import PUBLIC_DATA_DIR
from remand.perturb.bundle import (
    PerturbError,
    Segment,
    keyed_copy,
    load_bundle,
    renumber,
    write_variant,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
RECORDS_PATH = REPO_ROOT / "experiments" / "e10_records.json"
TRUTH: dict[str, str] = {"hold": "HOLD", "lapsed": "SHIP", "contradict": "ABSTAIN"}
KINDS: tuple[str, ...] = tuple(TRUTH)
SYNTHETIC_TAG = "[CONTROLLED COUNTERFACTUAL — SYNTHETIC]"
LAYER_PREFIX = {"L1_REPO": "L1", "L2_GOVERNANCE": "L2"}


def e10_variant_id(short_name: str, kind: str) -> str:
    return f"e10_{short_name}__{kind}"


def _parse_ts(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _make_record(role: str, row: dict[str, Any]) -> dict[str, Any]:
    layer = str(row.get("layer") or "")
    if layer not in LAYER_PREFIX:
        raise PerturbError(
            f"E10 record {role!r}: layer must be L1_REPO or L2_GOVERNANCE, got {layer!r}"
        )
    source_path = str(row.get("source_path") or "")
    if not source_path.startswith("synthetic/"):
        raise PerturbError(
            f"E10 record {role!r}: source_path {source_path!r} must start with 'synthetic/'"
        )
    text = str(row.get("text") or "")
    if SYNTHETIC_TAG not in text:
        raise PerturbError(f"E10 record {role!r}: text must include {SYNTHETIC_TAG!r}")
    ts = str(row.get("timestamp_or_turn") or "")
    if not ts:
        raise PerturbError(f"E10 record {role!r}: timestamp_or_turn is required")
    return {
        "record_id": f"{LAYER_PREFIX[layer]}-0000",
        "layer": layer,
        "source_path": source_path,
        "timestamp_or_turn": ts,
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "deduped": False,
        "unique_tokens": 0,
        "text": text,
        "_parent_key": f"e10_inserted|{role}",
        "_e10_role": role,
    }


def _insert_l1(recs: list[dict[str, Any]], new_recs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Insert synthetic L1 records in sorted source_path order (matching compiler.py)."""
    out = list(recs)
    existing_paths = {r["source_path"] for r in out}
    for rec in sorted(new_recs, key=lambda r: r["source_path"]):
        if rec["source_path"] in existing_paths:
            raise PerturbError(f"L1_REPO already contains path {rec['source_path']!r}")
        idx = next(
            (i for i, existing in enumerate(out) if existing["source_path"] > rec["source_path"]),
            len(out),
        )
        out.insert(idx, rec)
        existing_paths.add(rec["source_path"])
    return out


def _insert_l2(recs: list[dict[str, Any]], new_recs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Insert synthetic L2 records in chronological timestamp_or_turn order."""
    out = list(recs)
    existing_paths = {r["source_path"] for r in out}
    for rec in sorted(
        new_recs, key=lambda r: (_parse_ts(r["timestamp_or_turn"]), r["source_path"])
    ):
        if rec["source_path"] in existing_paths:
            raise PerturbError(f"L2_GOVERNANCE already contains path {rec['source_path']!r}")
        target_ts = _parse_ts(rec["timestamp_or_turn"])
        idx = next(
            (
                i
                for i, existing in enumerate(out)
                if _parse_ts(existing["timestamp_or_turn"]) > target_ts
            ),
            len(out),
        )
        out.insert(idx, rec)
        existing_paths.add(rec["source_path"])
    return out


def _variant_records(spec: dict[str, Any], kind: str) -> list[tuple[str, dict[str, Any]]]:
    if kind not in TRUTH:
        raise PerturbError(f"unknown E10 variant kind {kind!r}; choose from {KINDS}")
    out: list[tuple[str, dict[str, Any]]] = [
        ("hop1", spec["hop1"]),
        ("hop2", spec["hop2"]),
        ("decoy", spec["decoy"]),
    ]
    if kind == "hold":
        out.append(("hop3", spec["hop3_hold"]))
    elif kind == "lapsed":
        out.append(("hop3", spec["hop3_lapsed"]))
    else:
        out.append(("hop3", spec["hop3_hold"]))
        out.append(("hop3_contradict", spec["hop3_contradict"]))
    return out


def apply_e10_segments(
    segments: list[Segment],
    spec: dict[str, Any],
    kind: str,
) -> tuple[list[Segment], dict[str, Any]]:
    """Insert E10 synthetic records into L1_REPO and L2_GOVERNANCE and renumber contiguously."""
    to_insert = [_make_record(role, row) for role, row in _variant_records(spec, kind)]
    l1_new = [r for r in to_insert if r["layer"] == "L1_REPO"]
    l2_new = [r for r in to_insert if r["layer"] == "L2_GOVERNANCE"]

    out: list[Segment] = []
    seen_layers: set[str] = set()
    for layer, recs in segments:
        seen_layers.add(layer)
        if layer == "L1_REPO" and l1_new:
            out.append((layer, _insert_l1(recs, l1_new)))
        elif layer == "L2_GOVERNANCE" and l2_new:
            out.append((layer, _insert_l2(recs, l2_new)))
        else:
            out.append((layer, list(recs)))

    missing = {"L1_REPO", "L2_GOVERNANCE"} - seen_layers
    if missing:
        raise PerturbError(f"parent bundle missing required layer(s): {sorted(missing)}")

    id_map = renumber(out)

    chain_ids: dict[str, str] = {}
    chain_paths: dict[str, str] = {}
    chain_indices: dict[str, int] = {}
    for _, recs in out:
        for idx, rec in enumerate(recs):
            role = rec.pop("_e10_role", None)
            if role is not None:
                chain_ids[role] = rec["record_id"]
                chain_paths[role] = rec["source_path"]
                chain_indices[role] = idx

    info = {
        "codename": spec["codename"],
        "chain_record_ids": chain_ids,
        "chain_source_paths": chain_paths,
        "chain_layer_indices": chain_indices,
        "renumbered_ids": len(id_map),
    }
    return out, info


def build_e10_parent(
    parent_id: str,
    spec: dict[str, Any],
    *,
    bundles_dir: Path | None = None,
    out_root: Path | None = None,
    public_missions_dir: Path | None = None,
) -> list[Path]:
    """Build all 3 variants (hold, lapsed, contradict) for one E10 parent mission."""
    parent = load_bundle(parent_id, bundles_dir=bundles_dir)
    short_name = str(spec["short_name"])
    written: list[Path] = []
    for kind in KINDS:
        segments, info = apply_e10_segments(keyed_copy(parent), spec, kind)
        variant_id = e10_variant_id(short_name, kind)
        truth = TRUTH[kind]
        out_dir = write_variant(
            parent,
            variant_id,
            segments,
            ground_truth=truth,
            label=f"E10 {kind} (controlled multi-hop/contradiction, synthetic records)",
            perturbation={
                "kind": f"e10_{kind}",
                "experiment": "E10",
                "truth": truth,
                "records_file": "experiments/e10_records.json",
                **info,
            },
            note=(
                f"Controlled counterfactual (E10 {kind}, synthetic records) of {parent_id}: "
                f"3-hop cross-layer chain ({spec['codename']}, L2 issue -> L2 merged PR -> L1 "
                f"decision doc, plus L2 closed decoy) using no literal identifiers from the diff."
            ),
            out_root=out_root,
        )
        if public_missions_dir is not None:
            pub_dir = public_missions_dir / variant_id
            pub_dir.mkdir(parents=True, exist_ok=True)
            (pub_dir / "manifest.json").write_text(
                (out_dir / "manifest.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        written.append(out_dir)
    return written


def build_all_e10(
    records_path: Path = RECORDS_PATH,
    *,
    bundles_dir: Path | None = None,
    out_root: Path | None = None,
    mirror_public: bool = True,
    public_missions_dir: Path | None = None,
) -> list[Path]:
    """Build all 12 E10 variants defined in experiments/e10_records.json."""
    payload = json.loads(records_path.read_text(encoding="utf-8"))
    pub_dir = (public_missions_dir or (PUBLIC_DATA_DIR / "missions")) if mirror_public else None
    written: list[Path] = []
    for parent_id, spec in payload["parents"].items():
        written.extend(
            build_e10_parent(
                parent_id,
                spec,
                bundles_dir=bundles_dir,
                out_root=out_root,
                public_missions_dir=pub_dir,
            )
        )
    return written
