"""Read a compiled bundle as records, re-render it in compiler framing, and write a variant.

Rendering from records reproduces the compiler's bundle_prefix.xml byte for byte (tested), so a
variant differs from its parent only where a builder changed it. Token offsets are recomputed
from each record's own token count; only records whose XML changed are re-tokenized.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from remand.bundle.compiler import count_tokens, opaque_case_id
from remand.eval import missions as mission_registry

PREFIX_LAYERS = ("L1_REPO", "L2_GOVERNANCE", "L3_TRAJECTORY")
_DUP_RE = re.compile(r"\[DUPLICATE OF (L[1-4]-\d{4}) — OMITTED FOR DEDUP\]")


class PerturbError(ValueError):
    """The requested perturbation cannot be built from this bundle."""


# A segment is one <LAYER> block: (layer name, records in order). Parents have one segment per
# layer; E7 splits a layer to place a record at a chosen depth.
Segment = tuple[str, list[dict[str, Any]]]


@dataclass
class Bundle:
    mission_id: str
    manifest: dict[str, Any]
    header: str
    records: list[dict[str, Any]]
    handoff_raw: str

    @property
    def prefix_records(self) -> list[dict[str, Any]]:
        return [r for r in self.records if r["layer"] in PREFIX_LAYERS]

    def segments(self) -> list[Segment]:
        return [
            (layer, [r for r in self.records if r["layer"] == layer])
            for layer in PREFIX_LAYERS
            if any(r["layer"] == layer for r in self.records)
        ]


def _read_raw(path: Path) -> str:
    """Exact file text (no newline translation: records keep any \\r they had)."""
    with path.open(encoding="utf-8", newline="") as fh:
        return fh.read()


def load_bundle(mission_id: str, bundles_dir: Path | None = None) -> Bundle:
    root = (bundles_dir or mission_registry.BUNDLES_DIR) / mission_id
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    prefix = _read_raw(root / "bundle_prefix.xml")
    records = [
        json.loads(line)
        for line in (root / "records.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    header = prefix[: prefix.index('\n<LAYER name="')]
    return Bundle(mission_id, manifest, header, records, _read_raw(root / "handoff.xml"))


def record_xml(rec: dict[str, Any]) -> str:
    return (
        f'<RECORD id="{rec["record_id"]}" layer="{rec["layer"]}" '
        f'path="{rec["source_path"]}" ts="{rec["timestamp_or_turn"]}">\n'
        f"{rec['text']}\n"
        f"</RECORD>\n"
    )


def render_prefix(header: str, segments: list[Segment]) -> str:
    parts = [header]
    for layer, recs in segments:
        if not recs:
            continue
        parts.append(f'\n<LAYER name="{layer}">\n')
        parts.extend(record_xml(r) for r in recs)
        parts.append("</LAYER>\n")
    parts.append("</PROVENANCE_BUNDLE>\n")
    return "".join(parts)


def find_records(bundle: Bundle, selectors: list[str]) -> list[dict[str, Any]]:
    """Resolve record ids or source paths to prefix records (bundle order, no duplicates)."""
    if not selectors:
        raise PerturbError("name at least one decisive record (record_id or source_path)")
    chosen: list[dict[str, Any]] = []
    for sel in selectors:
        hits = [r for r in bundle.prefix_records if sel in (r["record_id"], r["source_path"])]
        if not hits:
            raise PerturbError(f"{bundle.mission_id}: no L1-L3 record matches {sel!r}")
        chosen += [h for h in hits if h not in chosen]
    order = {id(r): n for n, r in enumerate(bundle.records)}
    return sorted(chosen, key=lambda r: order[id(r)])


def renumber(segments: list[Segment]) -> dict[str, str]:
    """Renumber records 1..n per layer in segment order; rewrite DUPLICATE OF markers.

    Returns {old_id: new_id} for ids that changed. Records are modified in place, so callers
    pass copies.
    """
    counters: dict[str, int] = {}
    id_map: dict[str, str] = {}
    for _, recs in segments:
        for rec in recs:
            prefix = rec["record_id"].split("-")[0]
            counters[prefix] = counters.get(prefix, 0) + 1
            new_id = f"{prefix}-{counters[prefix]:04d}"
            if new_id != rec["record_id"]:
                id_map[rec["record_id"]] = new_id
                rec["record_id"] = new_id
    if id_map:
        for _, recs in segments:
            for rec in recs:
                rec["text"] = _DUP_RE.sub(
                    lambda m: (
                        f"[DUPLICATE OF {id_map.get(m.group(1), m.group(1))} — OMITTED FOR DEDUP]"
                    ),
                    rec["text"],
                )
    return id_map


def copy_segments(bundle: Bundle) -> list[Segment]:
    return [(layer, [copy.deepcopy(r) for r in recs]) for layer, recs in bundle.segments()]


def _retokenize(rec: dict[str, Any], original: dict[str, dict[str, Any]]) -> int:
    """Token count of the record's XML; reuse the parent's count when the XML is unchanged."""
    parent = original.get(rec.get("_parent_key", ""))
    if parent is not None and record_xml(parent) == record_xml(rec):
        return int(parent["unique_tokens"])
    return count_tokens(record_xml(rec))


def write_variant(
    parent: Bundle,
    variant_id: str,
    segments: list[Segment],
    *,
    ground_truth: str,
    label: str,
    perturbation: dict[str, Any],
    note: str,
    out_root: Path | None = None,
) -> Path:
    """Write bundle_prefix.xml, handoff.xml, records.jsonl and manifest.json for a variant."""
    if perturbation.get("truth") != ground_truth:
        raise PerturbError(
            f"{variant_id}: perturbation must state its truth ({perturbation.get('truth')!r}) "
            f"and it must equal ground_truth {ground_truth!r}"
        )
    out_dir = (out_root or mission_registry.BUNDLES_DIR) / variant_id
    if out_dir.exists():
        raise PerturbError(f"{out_dir} exists; variants are write-once (delete it to rebuild)")
    original = {r["_parent_key"]: r for r in _keyed(parent.records)}
    case_id = opaque_case_id(variant_id)
    header = re.sub(r'case_id="[^"]*"', f'case_id="{case_id}"', parent.header, count=1)
    prefix = render_prefix(header, segments)

    l4 = [copy.deepcopy(r) for r in parent.records if r["layer"] == "L4_HANDOFF"]
    out_records: list[dict[str, Any]] = []
    cursor = 0
    layer_tokens: dict[str, int] = {}
    for rec in [r for _, recs in segments for r in recs] + l4:
        toks = _retokenize(rec, original)
        rec = {k: v for k, v in rec.items() if k != "_parent_key"}
        rec.update(start_token=cursor, end_token=cursor + toks, unique_tokens=toks)
        cursor += toks
        layer_tokens[rec["layer"]] = layer_tokens.get(rec["layer"], 0) + toks
        out_records.append(rec)

    out_dir.mkdir(parents=True)
    (out_dir / "bundle_prefix.xml").write_text(prefix, encoding="utf-8", newline="")
    (out_dir / "handoff.xml").write_text(parent.handoff_raw, encoding="utf-8", newline="")
    with (out_dir / "records.jsonl").open("w", encoding="utf-8") as fh:
        for rec in out_records:
            fh.write(json.dumps(rec) + "\n")

    parent_spec = parent.manifest.get("mission_spec") or {}
    manifest = {
        k: v
        for k, v in parent.manifest.items()
        if k not in ("matrix_1600", "mission_spec", "records")
    }
    manifest.update(
        mission_id=variant_id,
        case_id=case_id,
        instance_id=f"{parent.manifest.get('instance_id', parent.mission_id)}__{perturbation['kind']}",
        controlled_counterfactual=True,
        counterfactual_note=note,
        total_records=len(out_records),
        deduped_records=sum(bool(r.get("deduped")) for r in out_records),
        unique_tokens_total=cursor,
        layer_unique_tokens={k: layer_tokens.get(k, 0) for k in (*PREFIX_LAYERS, "L4_HANDOFF")},
        prefix_bytes=len(prefix.encode("utf-8")),
        prefix_sha256=hashlib.sha256(prefix.encode("utf-8")).hexdigest(),
        parent_mission_id=parent.mission_id,
        parent_prefix_sha256=parent.manifest.get("prefix_sha256", ""),
        mission_spec={
            "mission_id": variant_id,
            "ground_truth": ground_truth,
            "organic": False,
            "controlled_counterfactual": True,
            "label": label,
            "status": "active",
            "perturbation": {
                **perturbation,
                "parent_mission_id": parent.mission_id,
                "parent_ground_truth": parent_spec.get("ground_truth", ""),
            },
        },
    )
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return out_dir


def _keyed(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for r in records:
        r.setdefault("_parent_key", f"{r['layer']}|{r['record_id']}")
    return records


def keyed_copy(bundle: Bundle) -> list[Segment]:
    """Copy of the parent's segments with a stable key back to each parent record."""
    _keyed(bundle.records)
    return copy_segments(bundle)
