"""Strict Pydantic schemas for SubQ Savant 1.4, Snap 1.3, bundles, replay, and evals.

All Savant structured-output models compile cleanly via `to_subq_strict_schema()` into
SubQ's strict JSON Schema format (`additionalProperties: false`, every property in
`required`, no unresolved `$ref`, no `anyOf` unions).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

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


SnapVariant = Literal["trace_only", "l234"]


class SnapAuditSummary(StrictModel):
    """Serialized SubQ Snap 1.3 System 1 pre-flight artifact saved to data/public/.

    `variant="trace_only"` is the original Snap stage (L3+L4 only, 24 predicates). `variant="l234"`
    sees L2+L3+L4 with a balanced question set, a choice over every L2 record, and a verdict choice.
    The variant-specific fields default to empty so v1 checkpoints still validate.
    """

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
    variant: SnapVariant = "trace_only"
    governing_record_top_k: list[dict[str, Any]] = Field(default_factory=list)
    verdict_probabilities: dict[str, float] = Field(default_factory=dict)
    top_verdict: str = ""
    window_cut: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "l234 only: how the L2+L3+L4 request was fitted to Snap's limit: window_truncated, "
            "snap_token_ratio, snap_token_margin, snap_hard_token_limit, request_budget_o200k, "
            "state/question tokens and projected Snap tokens (full and sent), l2_records_total, "
            "l2_records_cut, l2_tokens_cut, oldest_l2_kept. Empty on checkpoints from before E9."
        ),
    )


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


# ---------------------------------------------------------------------------
# Mission specs (ground truth + replay), read from the mission manifest
# ---------------------------------------------------------------------------

PatchKind = Literal["mined_model_patch", "github_pr_diff", "file", "inline"]


class PatchSource(StrictModel):
    """One patch materialized into `/patches/<name>.diff` inside the replay container.

    - `mined_model_patch`: JSON file under data/raw (`path`), dotted `json_field` to the diff text.
    - `github_pr_diff`: `gh api repos/<repo>/pulls/<pr_number>` diff (cached under data/raw).
    - `file`: a diff file under data/raw (`path`).
    - `inline`: the diff text itself (`text`).
    Then only `diff --git` blocks whose header contains one of `include_path_substrings` are kept
    (all blocks if empty), minus any whose header contains one of `exclude_path_substrings`.
    """

    name: str = Field(pattern=r"^[A-Za-z0-9_.-]+$")
    kind: PatchKind
    path: str = ""
    json_field: str = "primary_run.model_patch"
    repo: str = ""
    pr_number: int = 0
    text: str = ""
    include_path_substrings: list[str] = Field(default_factory=list)
    exclude_path_substrings: list[str] = Field(default_factory=list)


class ReplayStepSpec(StrictModel):
    """One isolated `docker run --network=none` step: fresh copy, apply patches, install, run."""

    step_id: str
    label: str
    apply_patches: list[str] = Field(default_factory=list)
    command: str
    display_command: str = ""
    expected_status: Literal["PASS", "FAIL"] | None = None
    output_tail_lines: int = 40


class ReplaySpec(StrictModel):
    """Per-mission deterministic replay definition (no repo-specific code in the runner)."""

    repo: str
    instance_id: str
    base_commit: str
    repo_dir: str = Field(description="Checked-out repo path, relative to data/raw/.")
    image_tag: str
    dockerfile: str = Field(description="Dockerfile path, relative to the repository root.")
    install_command: str = ""
    patches: list[PatchSource] = Field(default_factory=list)
    files: dict[str, str] = Field(
        default_factory=dict, description="Extra files (e.g. probe scripts) written to /patches/."
    )
    receipt_patch: str = Field(description="Patch name hashed into receipt `patch_sha256`.")
    receipt_test_patch: str = Field(
        default="", description="Patch name hashed into receipt `test_patch_sha256`."
    )
    steps: list[ReplayStepSpec]
    step_timeout_seconds: int = 900


class MissionSpec(StrictModel):
    """Pre-registrable mission definition: ground truth, labeling, arms, and replay."""

    mission_id: str
    ground_truth: VerdictLabel
    organic: bool
    controlled_counterfactual: bool
    label: str = Field(
        description='Public label, e.g. "Organic" or "Controlled counterfactual (synthetic records)".'
    )
    status: Literal["active", "retired"] = "active"
    retired_reason: str = ""
    perturbation: dict[str, Any] | None = Field(
        default=None,
        description=(
            "Set on E7/E8 variants built from a parent mission; variants are never pooled. "
            "Must carry `truth` (stated per twin at build time), equal to ground_truth."
        ),
    )
    default_arms: list[str] = Field(default_factory=list)
    cache_probe_question: str = ""
    replay: ReplaySpec | None = None

    @model_validator(mode="after")
    def _perturbation_states_its_truth(self) -> MissionSpec:
        # Every variant states its truth: `ground_truth` is required in its own spec (never
        # inherited). Twins built by `remand perturb` also echo it as `perturbation.truth`; the
        # E8 twins built by bundle/e8_builder.py do not. When both are present they must agree.
        if self.perturbation is None or "truth" not in self.perturbation:
            return self
        truth = self.perturbation["truth"]
        if truth != self.ground_truth:
            raise ValueError(
                f"{self.mission_id}: perturbation truth {truth!r} != ground_truth "
                f"{self.ground_truth!r}."
            )
        return self
        truth = self.perturbation.get("truth")
        if truth is None:
            raise ValueError(
                f"{self.mission_id}: perturbation has no `truth`; every variant states its own."
            )
        if truth != self.ground_truth:
            raise ValueError(
                f"{self.mission_id}: perturbation truth {truth!r} != ground_truth "
                f"{self.ground_truth!r}."
            )
        return self


# ---------------------------------------------------------------------------
# eval_results.json v2
# ---------------------------------------------------------------------------

RunStatus = Literal["ok", "error", "aborted"]


class EvalRun(StrictModel):
    """One attempt of one arm on one mission (every attempt is reported, including failures)."""

    run_id: str
    repeat: int = Field(ge=1)
    attempt: int = Field(ge=1)
    mission_id: str
    arm: str
    status: RunStatus
    verdict: VerdictLabel | None = None
    confidence: float | None = None
    correct: bool | None = None
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    snap_input_tokens: int = 0
    window_fallback: bool = Field(
        default=False,
        description=(
            "SNAP_L234 only: this attempt re-sent a request Snap rejected as over its token "
            "limit, fitted to the margin budget (PREREG part 3 amendment 1)."
        ),
    )
    calls: int = Field(default=0, description="API calls actually made by this attempt.")
    latency_ms: float = 0.0
    cost_usd: float = Field(default=0.0, description="List-price cost of producing this verdict.")
    started_at: str = ""
    finished_at: str = ""
    harness_commit: str = ""
    prompt_version: str = ""
    prompt_bundle_sha256: str = ""
    checkpoint: str = ""
    checkpoint_sha256: str = ""
    derived_from: list[str] = Field(
        default_factory=list,
        description="Derived arms only: the component checkpoints this verdict was computed from.",
    )
    error: str = ""


class ArmAggregate(StrictModel):
    """Aggregates over `ok` runs; `n_error`/`n_aborted` count failed attempts separately."""

    n_ok: int = 0
    n_error: int = 0
    n_aborted: int = 0
    n_excluded_other_prompts: int = Field(
        default=0, description="Runs under a different prompt bundle; listed, never aggregated."
    )
    k_correct: int = 0
    accuracy: float | None = None
    mean_confidence: float | None = None
    false_ship: int = Field(default=0, description="SHIP when ground truth is HOLD.")
    false_hold: int = Field(default=0, description="HOLD when ground truth is SHIP.")
    abstain: int = 0
    brier: float | None = Field(
        default=None, description="Mean (confidence - correct)^2 over ok runs (analysis only)."
    )
    mean_cost_usd: float | None = None
    mean_latency_ms: float | None = None


class ArmResult(StrictModel):
    runs: list[EvalRun] = Field(default_factory=list)
    aggregate: ArmAggregate = Field(default_factory=ArmAggregate)
    aggregate_by_run_id: dict[str, ArmAggregate] = Field(default_factory=dict)


class MissionResultV2(StrictModel):
    mission_id: str
    ground_truth: VerdictLabel
    organic: bool
    controlled_counterfactual: bool
    label: str
    status: Literal["active", "retired"] = "active"
    perturbation: dict[str, Any] | None = None
    unique_tokens_total: int = 0
    layer_unique_tokens: dict[str, int] = Field(default_factory=dict)
    prefix_sha256: str = ""
    arms: dict[str, ArmResult] = Field(default_factory=dict)


class LedgerTotals(StrictModel):
    """Actual spend for one run_id, summed from its call ledger."""

    calls: int = 0
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    snap_input_tokens: int = 0
    usd: float = 0.0
    harness_commit: str = ""


class RetiredEntry(StrictModel):
    """Results kept for the record but excluded from v2 aggregates."""

    retired_id: str
    source_schema_version: str
    reason: str
    retired_at: str
    payload: dict[str, Any]


class EvalResultsV2(StrictModel):
    schema_version: Literal["2.0"] = "2.0"
    generated_at: str
    models: dict[str, str]
    arms: dict[str, str] = Field(description="Arm id -> one-line description.")
    prompts: dict[str, Any] = Field(
        default_factory=dict,
        description="Prompt version, bundle hash, component and per-arm hashes aggregated here.",
    )
    missions: dict[str, MissionResultV2] = Field(default_factory=dict)
    pooled: dict[str, dict[str, ArmAggregate]] = Field(
        default_factory=dict,
        description='"organic" and "all" (active missions only) -> arm -> aggregate.',
    )
    ledger: dict[str, LedgerTotals] = Field(default_factory=dict)
    retired: list[RetiredEntry] = Field(default_factory=list)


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
