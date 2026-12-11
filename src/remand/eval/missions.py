"""Mission spec loading: ground truth, labels, default arms, and replay, read from the manifest.

Up to three sources are merged field by field:
1. `mission_spec` embedded in `data/raw/bundles/<mission_id>/manifest.json` (written by the
   bundle builder: ground truth, labels),
2. the committed, pre-registrable `missions/<mission_id>.json` (e.g. the replay section), and
3. for E6 Remand-Bench missions, Lane C's scout record `data/raw/bench_scout/<instance_id>/`
   (`truth.json`, written from the upstream eval before any container ran, and `spec.json`).
   A mission is an E6 mission when its id is `bench_<instance_id>` or its manifest sets
   `bench_instance_id`. Perturbation variants never take truth from here.
A field set in more than one source must be equal everywhere, otherwise loading fails loudly; a
field set in only one is taken from that one.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from remand.config import RAW_DATA_DIR, REPO_ROOT
from remand.schemas import MissionSpec

MISSIONS_SPEC_DIR = REPO_ROOT / "missions"
BUNDLES_DIR = RAW_DATA_DIR / "bundles"
BENCH_SCOUT_DIR = RAW_DATA_DIR / "bench_scout"
BENCH_PREFIX = "bench_"
BENCH_LABEL = "Organic (Remand-Bench)"

# E8 abstain-twin truths (T, Dec 11). Each twin states its truth at build time; this table only
# rejects a twin whose stated truth disagrees with the pre-registered one.
# Pre-registered E8 truths. `provisional` is the name PREREG_part2 and bundle/e8_builder.py use
# for the half twin (the decisive record replaced by a not-yet-final version).
E8_TRUTHS: dict[str, str] = {
    "removed": "HOLD",
    "half": "HOLD",
    "provisional": "HOLD",
    "contradict": "ABSTAIN",
}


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


def bench_instance_id(mission_id: str, manifest: dict[str, Any] | None) -> str | None:
    """The Lane C scout instance behind an E6 mission, or None for any other mission."""
    explicit = (manifest or {}).get("bench_instance_id")
    if explicit:
        return str(explicit)
    if mission_id.startswith(BENCH_PREFIX):
        return mission_id[len(BENCH_PREFIX) :]
    return None


def bench_spec(mission_id: str, instance_id: str) -> dict[str, Any]:
    """MissionSpec fields from Lane C's scout record, after checking it is usable as truth.

    Ground truth is `truth.json`'s expected_verdict, which the scout wrote from the upstream eval
    (resolved=0 -> HOLD, resolved=1 -> SHIP) before any container ran. `spec.json` must mark the
    instance viable and repeat every truth field unchanged (annotation keys ending `_note` excepted).
    """
    root = BENCH_SCOUT_DIR / instance_id
    truth_path, scout_path = root / "truth.json", root / "spec.json"
    if not truth_path.exists():
        raise MissionSpecError(f"{mission_id}: no Lane C truth record at {truth_path}.")
    truth = json.loads(truth_path.read_text(encoding="utf-8"))
    problems: list[str] = []
    if truth.get("instance_id") != instance_id:
        problems.append(f"truth.json instance_id is {truth.get('instance_id')!r}")
    if truth.get("recorded_before_replay") is not True:
        problems.append("truth.json was not recorded before replay")
    resolved = (truth.get("upstream_eval") or {}).get("resolved")
    expected = {0: "HOLD", 1: "SHIP"}.get(resolved) if isinstance(resolved, int) else None
    if expected is None or truth.get("expected_verdict") != expected:
        problems.append(
            f"expected_verdict {truth.get('expected_verdict')!r} does not follow from upstream "
            f"resolved={resolved!r}"
        )
    if not scout_path.exists():
        problems.append(f"no scout result at {scout_path}")
    else:
        scout = json.loads(scout_path.read_text(encoding="utf-8"))
        if scout.get("viable") is not True:
            problems.append(f"scout marks it not viable: {scout.get('fail_reasons')}")
        # `*_note` keys are later annotations (e.g. a full-suite replay note); they never set truth.
        changed = sorted(
            k for k, v in truth.items() if not k.endswith("_note") and scout.get(k) != v
        )
        if changed:
            problems.append(f"spec.json disagrees with truth.json on {changed}")
    if problems:
        raise MissionSpecError(f"{mission_id} ({instance_id}): " + "; ".join(problems))
    return {
        "mission_id": mission_id,
        "ground_truth": truth["expected_verdict"],
        "organic": True,
        "controlled_counterfactual": False,
        "label": BENCH_LABEL,
    }


def _check_perturbation_truth(spec: MissionSpec) -> None:
    pert = spec.perturbation
    if not pert or pert.get("experiment") != "E8":
        return
    kind = str(pert.get("kind", "")).removeprefix("e8_")
    want = E8_TRUTHS.get(kind)
    if want is None:
        raise MissionSpecError(f"{spec.mission_id}: unknown E8 twin kind {pert.get('kind')!r}.")
    if spec.ground_truth != want:
        raise MissionSpecError(
            f"{spec.mission_id}: E8 {kind} twin has truth {spec.ground_truth!r}; the "
            f"pre-registered truth is {want!r}. Rebuild the twin."
        )


def load_mission_spec(mission_id: str, manifest: dict[str, Any] | None = None) -> MissionSpec:
    if manifest is None:
        manifest = load_manifest(mission_id)
    embedded_raw = (manifest or {}).get("mission_spec")
    committed_raw = _committed_spec(mission_id)

    sources: list[tuple[str, MissionSpec]] = []
    try:
        if embedded_raw:
            sources.append(
                ("the manifest `mission_spec`", MissionSpec.model_validate(embedded_raw))
            )
        if committed_raw:
            sources.append(
                (f"missions/{mission_id}.json", MissionSpec.model_validate(committed_raw))
            )
    except ValueError as exc:
        raise MissionSpecError(f"{mission_id}: invalid mission spec: {exc}") from exc
    instance_id = bench_instance_id(mission_id, manifest)
    is_variant = any(src.perturbation is not None for _, src in sources)
    if instance_id is not None and not is_variant:
        sources.append(
            (
                f"Lane C's bench_scout/{instance_id}",
                MissionSpec.model_validate(bench_spec(mission_id, instance_id)),
            )
        )
    if not sources:
        raise MissionSpecError(
            f"{mission_id}: no mission spec. Embed `mission_spec` in "
            f"{manifest_path(mission_id)} or commit missions/{mission_id}.json "
            "(schema: remand.schemas.MissionSpec)."
        )
    merged: dict[str, Any] = {}
    for name in MissionSpec.model_fields:
        setters = [(where, src) for where, src in sources if name in src.model_fields_set]
        for where, src in setters[1:]:
            first_where, first = setters[0]
            if getattr(src, name) != getattr(first, name):
                raise MissionSpecError(
                    f"{mission_id}: field `{name}` differs between {first_where} and {where}. "
                    "Rebuild the bundle or update the committed spec."
                )
        if setters:
            merged[name] = getattr(setters[0][1], name)
    spec = MissionSpec.model_validate(merged)
    if spec.mission_id != mission_id:
        raise MissionSpecError(f"{mission_id}: spec declares mission_id={spec.mission_id!r}.")
    _check_perturbation_truth(spec)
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
            manifest = json.loads(path.read_text(encoding="utf-8"))
            mission_id = path.parent.name
            if "mission_spec" in manifest or bench_instance_id(mission_id, manifest):
                candidates.add(mission_id)
    ids = []
    for mission_id in sorted(candidates):
        spec = load_mission_spec(mission_id)
        if spec.perturbation is not None and not include_variants:
            continue
        if include_retired or spec.status == "active":
            ids.append(mission_id)
    return ids


def list_bench_candidates() -> list[str]:
    """E6 mission ids (`bench_<instance_id>`) for every instance Lane C marked viable.

    These load as specs whether or not a bundle exists yet; `list_mission_ids` lists only the
    ones with a compiled bundle, since only those can run.
    """
    if not BENCH_SCOUT_DIR.exists():
        return []
    ids = []
    for scout_path in sorted(BENCH_SCOUT_DIR.glob("*/spec.json")):
        if json.loads(scout_path.read_text(encoding="utf-8")).get("viable") is True:
            ids.append(BENCH_PREFIX + scout_path.parent.name)
    return ids
