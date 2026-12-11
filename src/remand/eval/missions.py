"""Mission spec loading: ground truth, labels, default arms, and replay, read from the manifest.

Two sources are merged field by field:
1. `mission_spec` embedded in `data/raw/bundles/<mission_id>/manifest.json` (written by the
   bundle builder: ground truth, labels), and
2. the committed, pre-registrable `missions/<mission_id>.json` (e.g. the replay section).
A field set in both must be equal, otherwise loading fails loudly; a field set in only one is
taken from that one.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from remand.config import RAW_DATA_DIR, REPO_ROOT
from remand.schemas import MissionSpec

MISSIONS_SPEC_DIR = REPO_ROOT / "missions"
BUNDLES_DIR = RAW_DATA_DIR / "bundles"


class MissionSpecError(RuntimeError):
    """Raised when a mission spec is missing or the manifest and committed copies disagree."""


def manifest_path(mission_id: str) -> Path:
    return BUNDLES_DIR / mission_id / "manifest.json"


def load_manifest(mission_id: str) -> dict[str, Any] | None:
    path = manifest_path(mission_id)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _committed_spec(mission_id: str) -> dict[str, Any] | None:
    path = MISSIONS_SPEC_DIR / f"{mission_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_mission_spec(mission_id: str, manifest: dict[str, Any] | None = None) -> MissionSpec:
    if manifest is None:
        manifest = load_manifest(mission_id)
    embedded_raw = (manifest or {}).get("mission_spec")
    committed_raw = _committed_spec(mission_id)

    embedded = MissionSpec.model_validate(embedded_raw) if embedded_raw else None
    committed = MissionSpec.model_validate(committed_raw) if committed_raw else None
    if embedded is None and committed is None:
        raise MissionSpecError(
            f"{mission_id}: no mission spec. Embed `mission_spec` in "
            f"{manifest_path(mission_id)} or commit missions/{mission_id}.json "
            "(schema: remand.schemas.MissionSpec)."
        )
    merged: dict[str, Any] = {}
    for name in MissionSpec.model_fields:
        in_e = embedded is not None and name in embedded.model_fields_set
        in_c = committed is not None and name in committed.model_fields_set
        if in_e and in_c and getattr(embedded, name) != getattr(committed, name):
            raise MissionSpecError(
                f"{mission_id}: field `{name}` differs between the manifest `mission_spec` and "
                f"missions/{mission_id}.json. Rebuild the bundle or update the committed spec."
            )
        if in_e:
            merged[name] = getattr(embedded, name)
        elif in_c:
            merged[name] = getattr(committed, name)
    spec = MissionSpec.model_validate(merged)
    if spec.mission_id != mission_id:
        raise MissionSpecError(f"{mission_id}: spec declares mission_id={spec.mission_id!r}.")
    return spec


def list_mission_ids(*, include_retired: bool = False, include_variants: bool = False) -> list[str]:
    """Mission ids with a committed spec or a manifest-embedded `mission_spec`.

    E7/E8 perturbation variants (spec.perturbation set) are listed only with include_variants,
    so `--mission all` and pooled scores never pick them up.
    """
    candidates: set[str] = set()
    if MISSIONS_SPEC_DIR.exists():
        candidates.update(p.stem for p in MISSIONS_SPEC_DIR.glob("*.json"))
    if BUNDLES_DIR.exists():
        for path in BUNDLES_DIR.glob("*/manifest.json"):
            if "mission_spec" in json.loads(path.read_text(encoding="utf-8")):
                candidates.add(path.parent.name)
    ids = []
    for mission_id in sorted(candidates):
        spec = load_mission_spec(mission_id)
        if spec.perturbation is not None and not include_variants:
            continue
        if include_retired or spec.status == "active":
            ids.append(mission_id)
    return ids
