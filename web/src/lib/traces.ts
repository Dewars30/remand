// Recorded run traces exported by scripts/export_site_traces.py into web/public/traces.
// Everything the run stage draws comes from these files; nothing here invents a time or a value.

import type { LayerName } from "../types/mission";

export const TRACE_DIR = "web/public/traces";

export interface LedgerLine {
  line: number;
  kind: "snap" | "savant";
  label: string;
  arm: string;
  ts: string;
  latency_ms: number;
  prompt_tokens?: number;
  cached_tokens?: number;
  completion_tokens?: number;
  snap_input_tokens?: number;
  usd: number;
  status: string;
}

export interface TriptychEntry {
  slot: string;
  record_id: string;
  layer: LayerName;
  token_offset_approx: number;
  source_path: string;
  timestamp_or_turn: string;
  claim: string;
  verbatim_excerpt: string;
  status: string;
  excerpt_match?: "exact" | "whitespace" | "none" | "no_record";
}

export interface RankedHit {
  record_id: string;
  probability: number;
  source_path: string;
  timestamp_or_turn: string;
  token_offset: number;
}

export interface SnapTriage {
  model: string;
  latency_ms: number;
  input_tokens: number;
  noul_predicates: Record<string, number>;
  risk_score: number;
  risk_probabilities: Record<string, number>;
  hypothesis_probabilities: Record<string, number>;
  top_hypothesis: string;
  turn_localization_top_k: RankedHit[];
  variant: string;
  total_options_evaluated: number;
  total_questions_evaluated: number;
}

export interface ToolTurn {
  turn: number;
  tool: string;
  args: Record<string, string | number | null>;
  touched_record_ids: string[];
  output_preview: string;
}

export interface Span {
  record_id: string;
  layer: LayerName;
  start_token: number;
  end_token: number;
  source_path: string;
}

export type Verdict = "SHIP" | "HOLD" | "ABSTAIN";

export interface TraceCell {
  meta: {
    run_id: string;
    mission_id: string;
    arm: string;
    repeat: number;
    attempt: number;
    status: string;
    ground_truth: Verdict;
    started_at: string;
    finished_at: string;
    harness_commit: string;
    harness_dirty: boolean;
    calls: number;
  };
  result: {
    model: string;
    verdict: {
      verdict: Verdict;
      confidence: number;
      abstention_reason: string;
      headline_finding: string;
      evidence_triptych: TriptychEntry[];
      divergence_turn?: { record_id: string; turn_index: number };
    };
    snap_triage?: SnapTriage;
    prompt_tokens: number;
    cached_tokens: number;
    completion_tokens: number;
    latency_ms: number;
    tool_trace?: ToolTurn[];
    tool_calls_made?: number;
    retrieved_spans?: Span[];
  };
  ledger: LedgerLine[];
  source: { checkpoint: string; checkpoint_sha256: string; ledger: string };
}

export interface TraceCase {
  case_id: string;
  kind: "playable" | "featured" | "game";
  title: string;
  rule: string;
  outcome: "win" | "loss" | "playable" | "game";
  round?: number | null;
  status: "ok" | "unavailable";
  reason?: string;
  run_id: string;
  mission_id: string;
  mission_label: string;
  repeat: number;
  fallback: boolean;
  ground_truth: Verdict;
  arms_in_repeat: Record<string, { verdict: Verdict | null; correct: boolean; status: string }>;
  cells: { arm: string; file: string }[];
  bundle_file: string;
  // Savant prompt tokens for the E10 demo tab, taken from eval_results.json.
  prompt_tokens?: Record<string, number>;
}

export interface TraceIndex {
  cases: TraceCase[];
  dirty_harness_cells: string[];
  eval_results_sha256: string;
  selection: string;
}

export interface BundleMap {
  mission_id: string;
  layers: LayerName[];
  records: {
    record_id: string[];
    layer: number[];
    start_token: number[];
    tokens: number[];
    source_path: string[];
  };
  source: { file: string; sha256: string };
}

const files = import.meta.glob<unknown>("/public/traces/*.json", { import: "default" });

async function load<T>(name: string): Promise<T> {
  const loader = files[`/public/traces/${name}`];
  if (!loader) throw new Error(`Trace file ${name} is not in ${TRACE_DIR}`);
  return (await loader()) as T;
}

export const loadIndex = () => load<TraceIndex>("index.json");

export interface LoadedCase {
  trace: TraceCase;
  cells: Record<string, { file: string; cell: TraceCell }>;
  bundle: BundleMap;
}

export async function loadCase(trace: TraceCase): Promise<LoadedCase> {
  const [bundle, ...cells] = await Promise.all([
    load<BundleMap>(trace.bundle_file),
    ...trace.cells.map(c => load<TraceCell>(c.file)),
  ]);
  return {
    trace,
    bundle,
    cells: Object.fromEntries(trace.cells.map((c, i) => [c.arm, { file: c.file, cell: cells[i] }])),
  };
}

// ---------------------------------------------------------------------------- timeline model

export type EventKind = "snap" | "savant" | "b1_call" | "b1_tools";

export interface TimelineEvent {
  id: string;
  arm: string;
  lane: string;
  kind: EventKind;
  startMs: number; // relative to the arm's own first recorded call
  endMs: number;
  label: string;
  source: SourceRef;
  ledger?: LedgerLine;
  turn?: ToolTurn[];
}

export interface SourceRef {
  file: string;
  json: string;
  run: string;
  origin?: string;
}

export interface ArmClock {
  arm: string;
  t0: string; // ISO of the first ledger ts for this arm
  durationMs: number;
}

export interface TimelineModel {
  events: TimelineEvent[];
  clocks: ArmClock[];
  durationMs: number;
  // per arm: when the verdict arrived and when context was sent
  savantSentMs?: number;
  savantDoneMs?: number;
  snapSentMs?: number;
  snapDoneMs?: number;
  b1DoneMs?: number;
  // record_id -> ms at which B1 first touched that record (inferred time, see b1Touches)
  b1SpanTimes: Map<string, number>;
  // Every B1 tool call, in order, with the records it touched and the length of the
  // saved preview of what it returned. Times are inferred: the requesting call's whole-second ledger
  // ts plus its latency.
  b1Touches: B1Touch[];
}

export const PREVIEW_CAP = 360;

export interface B1Touch {
  atMs: number;
  turn: number;
  tool: string;
  recordIds: string[];
  // Characters of the saved preview. The harness kept at most PREVIEW_CAP of each tool
  // output; the model received the full output, whose length was never logged.
  previewChars: number;
  atCap: boolean;
  traceIndex: number;
}

const iso = (s: string) => Date.parse(s);

export function buildTimeline(loaded: LoadedCase): TimelineModel {
  const events: TimelineEvent[] = [];
  const clocks: ArmClock[] = [];
  const model: TimelineModel = { events, clocks, durationMs: 0, b1SpanTimes: new Map(), b1Touches: [] };
  const run = loaded.trace.run_id;

  for (const [arm, { file, cell }] of Object.entries(loaded.cells)) {
    const lines = cell.ledger.map((l, i) => ({ l, i })).sort((a, b) => iso(a.l.ts) - iso(b.l.ts) || a.i - b.i);
    if (!lines.length) continue;
    const t0 = iso(lines[0].l.ts);
    let end = 0;
    const src = (i: number): SourceRef => ({
      file,
      json: `ledger[${i}]`,
      run,
      origin: `${cell.source.ledger}:${cell.ledger[i].line}`,
    });
    if (arm === "B1") {
      const steps = lines;
      const trace = cell.result.tool_trace ?? [];
      steps.forEach(({ l, i }, k) => {
        const s = iso(l.ts) - t0;
        const e = s + l.latency_ms;
        end = Math.max(end, e);
        events.push({
          id: `B1-call-${k}`,
          arm,
          lane: "B1 model calls",
          kind: "b1_call",
          startMs: s,
          endMs: e,
          label: `${l.label} · ${l.prompt_tokens?.toLocaleString() ?? "?"} prompt tok`,
          source: src(i),
          ledger: l,
        });
      });
      // Tool turn k ran after model call k returned (the call that requested it).
      const stepCalls = steps.filter(({ l }) => l.label === "B_search_step");
      const turns = [...new Set(trace.map(t => t.turn))].sort((a, b) => a - b);
      for (const turnNo of turns) {
        const call = stepCalls[Math.min(turnNo, stepCalls.length) - 1];
        if (!call) continue;
        const at = iso(call.l.ts) - t0 + call.l.latency_ms;
        const tools = trace.filter(t => t.turn === turnNo);
        const first = trace.findIndex(t => t.turn === turnNo);
        events.push({
          id: `B1-turn-${turnNo}`,
          arm,
          lane: "B1 tool turns (times inferred)",
          kind: "b1_tools",
          startMs: at,
          endMs: at,
          label: `turn ${turnNo}: ${tools.map(t => t.tool).join(", ")}`,
          source: {
            file,
            json: `result.tool_trace[${first}..${first + tools.length - 1}] (turn ${turnNo}); time = ledger[${call.i}].ts + latency_ms`,
            run,
            origin: cell.source.checkpoint,
          },
          turn: tools,
        });
        tools.forEach((t, k) => {
          model.b1Touches.push({
            atMs: at,
            turn: turnNo,
            tool: t.tool,
            recordIds: t.touched_record_ids,
            previewChars: t.output_preview.length,
            atCap: t.output_preview.length >= PREVIEW_CAP,
            traceIndex: first + k,
          });
          for (const id of t.touched_record_ids) {
            if (!model.b1SpanTimes.has(id)) model.b1SpanTimes.set(id, at);
          }
        });
      }
      model.b1DoneMs = end;
    } else {
      for (const { l, i } of lines) {
        const isSnap = l.kind === "snap";
        // Ledger timestamps are whole seconds, so a dependent Savant request can land before
        // Snap's measured latency has elapsed. Savant needs Snap's answer, so it is drawn
        // as sent no earlier than Snap's return (duration unchanged).
        const stamped = iso(l.ts) - t0;
        const s = !isSnap && model.snapDoneMs !== undefined ? Math.max(stamped, model.snapDoneMs) : stamped;
        const e = s + l.latency_ms;
        end = Math.max(end, e);
        events.push({
          id: `${arm}-${l.kind}`,
          arm,
          lane: isSnap ? "Snap 1.3 call" : "Savant 1.4 single pass",
          kind: isSnap ? "snap" : "savant",
          startMs: s,
          endMs: e,
          label: isSnap
            ? `${l.snap_input_tokens?.toLocaleString()} input tok`
            : `${l.prompt_tokens?.toLocaleString()} prompt tok`,
          source: src(i),
          ledger: l,
        });
        if (isSnap) {
          model.snapSentMs = s;
          model.snapDoneMs = e;
        } else {
          model.savantSentMs = s;
          model.savantDoneMs = e;
        }
      }
    }
    clocks.push({ arm, t0: lines[0].l.ts, durationMs: end });
    model.durationMs = Math.max(model.durationMs, end);
  }
  return model;
}

export const fmtUtc = (isoString: string) => isoString.replace("T", " ").replace("Z", " UTC");

export function fmtClock(ms: number): string {
  const tenths = Math.round(Math.max(0, ms) / 100);
  const m = Math.floor(tenths / 600);
  const rest = ((tenths - m * 600) / 10).toFixed(1).padStart(4, "0");
  return `${m}:${rest}`;
}
