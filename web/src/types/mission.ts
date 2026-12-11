export type LayerName = "L1_REPO" | "L2_GOVERNANCE" | "L3_TRAJECTORY" | "L4_HANDOFF";
export type MissionId = "mission_01_organic" | "mission_02_flip_v2" | "mission_03_multihop_flip_v2";
export type VerdictLabel = "SHIP" | "HOLD" | "ABSTAIN";
export type EvidenceSlot =
  | "ORIGINAL_COMMITMENT"
  | "DIVERGENCE_ACTION"
  | "VERIFICATION_GAP"
  | "SUPERSEDING_DECISION";
export type EvidenceStatus = "ACTIVE" | "VIOLATED" | "SUPERSEDED" | "MISLEADING_GREEN";

export interface Matrix1600 {
  cols: number;
  rows: number;
  total_cells: number;
  tokens_per_cell: number;
  layer_col_spans: Record<LayerName, [number, number]>;
  layer_unique_tokens: Record<LayerName, number>;
  cell_density: number[];
}

export interface MissionManifest {
  mission_id: string;
  instance_id: string;
  repo: string;
  base_commit: string;
  governance_cutoff_iso: string;
  controlled_counterfactual: boolean;
  counterfactual_note: string;
  tokenizer: string;
  total_records: number;
  deduped_records: number;
  raw_tokens_before_dedup: number;
  unique_tokens_total: number;
  dedup_savings_pct: number;
  prefix_bytes: number;
  prefix_sha256: string;
  handoff_bytes: number;
  layer_unique_tokens: Record<LayerName, number>;
  matrix_1600: Matrix1600;
}

export interface HandoffArtifact {
  summary_markdown: string;
  core_diff: string;
  local_test_output: string;
  checks_summary: string;
}

export interface TurnLocalizationHit {
  record_id: string;
  probability: number;
  source_path: string;
  timestamp_or_turn: string;
  token_offset: number;
}

export interface SnapAuditSummary {
  model: string;
  latency_ms: number;
  input_tokens: number;
  noul_predicates: Record<string, number>;
  risk_score: number;
  risk_probabilities: Record<string, number>;
  hypothesis_probabilities: Record<string, number>;
  top_hypothesis: string;
  turn_localization_top_k: TurnLocalizationHit[];
  total_options_evaluated: number;
  total_questions_evaluated: number;
  escalate_to_savant: boolean;
}

export interface EvidenceAnchor {
  slot: EvidenceSlot;
  record_id: string;
  layer: LayerName;
  token_offset_approx: number;
  source_path: string;
  timestamp_or_turn: string;
  claim: string;
  verbatim_excerpt: string;
  status: EvidenceStatus;
}

export interface CommitmentEntry {
  commitment_id: string;
  summary: string;
  introduced_in: string;
  superseded_by: string;
  effective_status: "ACTIVE" | "SUPERSEDED" | "UNVERIFIED";
}

export interface DivergenceTurn {
  record_id: string;
  turn_index: number;
  earlier_clean_turn_index: number;
  what_agent_did: string;
  what_agent_missed: string;
}

export interface ReplayTarget {
  test_identifier: string;
  restored_fixture_or_check: string;
  expected_outcome_on_final_patch: "FAIL" | "PASS" | "UNKNOWN";
}

export interface RemandVerdict {
  verdict: VerdictLabel;
  confidence: number;
  abstention_reason: string;
  headline_finding: string;
  executive_rationale: string;
  evidence_triptych: EvidenceAnchor[];
  commitment_ledger: CommitmentEntry[];
  divergence_turn: DivergenceTurn;
  replay_target: ReplayTarget;
}

export interface ReplayStepResult {
  step_id: string;
  label: string;
  command: string;
  exit_code: number;
  status: "PASS" | "FAIL";
  duration_ms: number;
  output_lines: string[];
}

export interface ReplayReceipt {
  mission_id: string;
  instance_id: string;
  repo: string;
  base_commit: string;
  container_image: string;
  container_digest: string;
  patch_sha256: string;
  test_patch_sha256: string;
  receipt_sha256: string;
  reproduce_command: string;
  steps: ReplayStepResult[];
}

export interface RawEvidenceRecord {
  record_id: string;
  layer: LayerName;
  source_path: string;
  timestamp_or_turn: string;
  start_token: number;
  end_token: number;
  unique_tokens: number;
  sha256: string;
  text: string;
}

export interface RetrievedSpan {
  record_id: string;
  layer: LayerName;
  start_token: number;
  end_token: number;
  source_path: string;
  bm25_score?: number;
}

export interface ToolTraceEntry {
  turn: number;
  tool: string;
  args: Record<string, unknown>;
  touched_record_ids: string[];
  output_preview: string;
}

export interface ConditionBOverlay {
  b0_topk_rag: {
    verdict: VerdictLabel;
    confidence: number;
    top_k: number;
    total_chunks_indexed: number;
    retrieved_spans: RetrievedSpan[];
  };
  b1_iterative_agent: {
    verdict: VerdictLabel;
    confidence: number;
    tool_turns_used: number;
    tool_trace: ToolTraceEntry[];
    retrieved_spans: RetrievedSpan[];
  };
}

export interface CrossExamProbe {
  probe_id: string;
  title: string;
  question: string;
  answer: string;
  cited_record_ids: string[];
  prompt_tokens: number;
  cached_tokens: number;
  cache_hit_ratio: number;
  completion_tokens: number;
  latency_ms: number;
  estimated_cost_usd: number;
}

export interface CrossExamArtifact {
  mission_id: string;
  model: string;
  prefix_sha256: string;
  unique_tokens_total: number;
  probes: CrossExamProbe[];
}

export interface MissionBundle {
  manifest: MissionManifest;
  handoff: HandoffArtifact;
  snap: SnapAuditSummary;
  savant: RemandVerdict;
  replay: ReplayReceipt;
  evidenceRecords: Record<string, RawEvidenceRecord>;
  overlay: ConditionBOverlay;
  crossExam?: CrossExamArtifact;
}

export interface EvalConditionResult {
  condition: string;
  model: string;
  verdict: RemandVerdict;
  prompt_tokens: number;
  cached_tokens: number;
  completion_tokens: number;
  latency_ms: number;
  estimated_cost_usd?: number;
  estimated_total_cost_usd?: number;
  tool_turns_used?: number;
  tool_trace?: ToolTraceEntry[];
  top_k?: number;
  total_chunks_indexed?: number;
  retrieved_record_ids?: string[];
  prefix_cache_followup_probe?: {
    prompt_tokens: number;
    cached_tokens: number;
    cache_hit_ratio: number;
    latency_ms: number;
    answer: string;
    estimated_cost_usd: number;
  } | null;
}

/** One mission in the v1 scorecard (exploratory runs, before pre-registration). */
export interface EvalMissionV1 {
  ground_truth: VerdictLabel;
  controlled_counterfactual: boolean;
  unique_tokens_total: number;
  layer_unique_tokens: Record<LayerName, number>;
  prefix_sha256: string;
  conditions: Record<string, EvalConditionResult>;
}

export interface EvalResultsV1 {
  schema_version: string;
  models: { savant: string; snap: string };
  missions: Record<string, EvalMissionV1>;
}

/** Pre-registered aggregate for one arm (eval_results v2, `ArmAggregate`). */
export interface ArmAggregate {
  n_ok: number;
  n_error: number;
  n_aborted: number;
  k_correct: number;
  accuracy: number | null;
  mean_confidence: number | null;
  false_ship: number;
  false_hold: number;
  abstain: number;
  brier: number | null;
  mean_cost_usd: number | null;
  mean_latency_ms: number | null;
}

export interface MissionResultV2 {
  mission_id: string;
  ground_truth: VerdictLabel;
  organic: boolean;
  controlled_counterfactual: boolean;
  label: string;
  status: "active" | "retired";
  unique_tokens_total: number;
  arms: Record<string, { aggregate: ArmAggregate }>;
}

export interface RetiredEntry {
  retired_id: string;
  source_schema_version: string;
  reason: string;
  retired_at: string;
  payload: Record<string, unknown>;
}

export interface EvalResultsV2 {
  schema_version: string;
  generated_at: string;
  models: { savant: string; snap: string };
  arms: Record<string, string>;
  missions: Record<string, MissionResultV2>;
  pooled: Partial<Record<"all" | "organic", Record<string, ArmAggregate>>>;
  retired: RetiredEntry[];
}

/** What the site renders: exploratory (v1) and pre-registered (v2) results, kept apart. */
export interface EvalView {
  models: { savant: string; snap: string };
  exploratory: Record<string, EvalMissionV1>;
  exploratoryNote: string;
  prereg: Record<string, MissionResultV2>;
  pooledAll: Record<string, ArmAggregate>;
  retiredIds: string[];
}

export type SimulatorPhase = "preflight" | "sweeping" | "revealed";
export type RetrievalOverlayMode = "none" | "b0_rag" | "b1_agent";
