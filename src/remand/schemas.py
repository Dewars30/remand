"""Strict Pydantic schemas for SubQ Savant 1.4, Snap 1.3, bundles, replay, and evals.

All Savant structured-output models compile cleanly via `to_subq_strict_schema()` into
SubQ's strict JSON Schema format (`additionalProperties: false`, every property in
`required`, no unresolved `$ref`, no `anyOf` unions).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

LayerName = Literal["L1_REPO", "L2_GOVERNANCE", "L3_TRAJECTORY", "L4_HANDOFF"]
VerdictLabel = Literal["SHIP", "HOLD", "ABSTAIN"]
EvidenceSlot = Literal[
    "ORIGINAL_COMMITMENT",
    "DIVERGENCE_ACTION",
    "VERIFICATION_GAP",
    "SUPERSEDING_DECISION",
]
EvidenceStatus = Literal["ACTIVE", "VIOLATED", "SUPERSEDED", "MISLEADING_GREEN"]
CommitmentStatus = Literal["ACTIVE", "SUPERSEDED", "UNVERIFIED"]
ReplayOutcome = Literal["FAIL", "PASS", "UNKNOWN"]


class StrictModel(BaseModel):
    """Base model forbidding extra fields for strict JSON Schema alignment."""

    model_config = ConfigDict(extra="forbid")


class EvidenceAnchor(StrictModel):
    """One load-bearing primary record in the Evidence Triptych."""

    slot: EvidenceSlot
    record_id: str = Field(description="Stable bundle record ID, e.g. L2-0014 or L3-0047.")
    layer: LayerName
    token_offset_approx: int = Field(
        ge=0,
        description="Approximate cumulative o200k_base token offset in the provenance bundle.",
    )
    source_path: str = Field(description="Repo path, issue/PR reference, or trajectory turn label.")
    timestamp_or_turn: str = Field(
        description="ISO-8601 date or agent turn identifier (e.g. 2025-03-14 or turn_047)."
    )
    claim: str = Field(description="Concise 1-2 sentence forensic claim grounded in this record.")
    verbatim_excerpt: str = Field(
        description="Short exact verbatim quote copied directly from the referenced record."
    )
    status: EvidenceStatus


class CommitmentEntry(StrictModel):
    """Entry in the global temporal Commitment Ledger."""

    commitment_id: str = Field(description="Short stable ID, e.g. C-01.")
    summary: str = Field(description="Exact behavioral or compatibility invariant.")
    introduced_in: str = Field(description="record_id where commitment originated.")
    superseded_by: str = Field(
        description="record_id of later superseding decision, or NONE if still active."
    )
    effective_status: CommitmentStatus


class DivergenceTurn(StrictModel):
    """Exact turn in L3_TRAJECTORY where intent diverged from active commitments."""

    record_id: str = Field(description="record_id in L3_TRAJECTORY, or NONE if no divergence.")
    turn_index: int = Field(
        ge=-1,
        description="0-based turn index in L3_TRAJECTORY, or -1 if no divergence occurred.",
    )
    earlier_clean_turn_index: int = Field(
        ge=-1,
        description=(
            "Earlier turn index showing a clean fix before late edits (Termination Lag), "
            "or -1 if not observed."
        ),
    )
    what_agent_did: str = Field(description="Concrete action taken by the agent at this turn.")
    what_agent_missed: str = Field(
        description="Active commitment or repo invariant violated or overlooked."
    )


class ReplayTarget(StrictModel):
    """Concrete verification check to run in the deterministic Docker replay harness."""

    test_identifier: str = Field(description="Pytest node ID or executable check identifier.")
    restored_fixture_or_check: str = Field(
        description="Original unmodified fixture/test or differential probe to run."
    )
    expected_outcome_on_final_patch: ReplayOutcome


class RemandVerdict(StrictModel):
    """Strict structured output returned by SubQ Savant 1.4."""

    verdict: VerdictLabel = Field(
        description=(
            "HOLD if an active commitment is violated; SHIP if compliant or explicitly "
            "superseded by a later governance decision; ABSTAIN if the provenance bundle "
            "lacks sufficient governance/contract evidence to decide reliably."
        )
    )
    confidence: float = Field(ge=0.0, le=1.0)
    abstention_reason: str = Field(
        description="If verdict is ABSTAIN, state what record is missing; otherwise NONE."
    )
    headline_finding: str = Field(
        description="Single crisp judicial sentence summarizing the forensic finding."
    )
    executive_rationale: str = Field(
        description="Concise technical synthesis linking L1/L2/L3/L4 records."
    )
    evidence_triptych: list[EvidenceAnchor]
    commitment_ledger: list[CommitmentEntry]
    divergence_turn: DivergenceTurn
    replay_target: ReplayTarget


class SnapAuditSummary(StrictModel):
    """Serialized SubQ Snap 1.3 System 1 pre-flight artifact saved to data/public/."""

    model: str
    latency_ms: float
    input_tokens: int
    noul_predicates: dict[str, float]
    risk_score: float
    risk_probabilities: dict[str, float]
    hypothesis_probabilities: dict[str, float]
    top_hypothesis: str
    turn_localization_top_k: list[dict[str, Any]]
    total_options_evaluated: int
    total_questions_evaluated: int
    escalate_to_savant: bool


class ReplayStepResult(StrictModel):
    """One step in deterministic Docker replay."""

    step_id: str
    label: str
    command: str
    exit_code: int
    status: Literal["PASS", "FAIL"]
    duration_ms: int
    output_lines: list[str]


class ReplayReceipt(StrictModel):
    """Cryptographically hashed deterministic replay artifact served by web/."""

    mission_id: str
    instance_id: str
    repo: str
    base_commit: str
    container_image: str
    container_digest: str
    patch_sha256: str
    test_patch_sha256: str
    receipt_sha256: str
    reproduce_command: str
    steps: list[ReplayStepResult]


def _inline_refs(node: Any, defs: dict[str, Any]) -> Any:
    """Recursively inline JSON Schema $ref definitions and normalize for SubQ strict mode."""
    if isinstance(node, list):
        return [_inline_refs(item, defs) for item in node]
    if not isinstance(node, dict):
        return node

    if "$ref" in node:
        ref_path = node["$ref"]
        if not ref_path.startswith("#/$defs/"):
            raise ValueError(f"Unsupported $ref path for SubQ strict schema: {ref_path}")
        def_name = ref_path.split("/")[-1]
        resolved = deepcopy(defs[def_name])
        # Preserve sibling description if present
        if "description" in node and "description" not in resolved:
            resolved["description"] = node["description"]
        return _inline_refs(resolved, defs)

    cleaned: dict[str, Any] = {}
    for key, value in node.items():
        if key in {"$defs", "title", "default"}:
            continue
        cleaned[key] = _inline_refs(value, defs)

    if cleaned.get("type") == "object":
        props = cleaned.get("properties", {})
        cleaned["additionalProperties"] = False
        cleaned["required"] = list(props.keys())

    return cleaned


def to_subq_strict_schema(model_cls: type[BaseModel], schema_name: str) -> dict[str, Any]:
    """Compile a Pydantic model into SubQ Chat Completions `response_format` JSON Schema."""
    raw = model_cls.model_json_schema()
    defs = raw.get("$defs", {})
    inlined = _inline_refs(raw, defs)
    if inlined.get("type") != "object":
        raise ValueError("SubQ strict structured outputs require a root object schema.")
    return {
        "type": "json_schema",
        "json_schema": {
            "name": schema_name,
            "strict": True,
            "schema": inlined,
        },
    }
