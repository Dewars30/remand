import { CheckCircle2, ChevronDown, ChevronUp, ShieldAlert } from "lucide-react";
import { useState } from "react";

import type { HandoffArtifact, MissionManifest, SnapAuditSummary, VerdictLabel } from "../types/mission";

interface PreFlightDeckProps {
  manifest: MissionManifest;
  handoff: HandoffArtifact;
  snap: SnapAuditSummary;
  onRule: (choice: "SHIP" | "HOLD") => void;
  onInspectRecord: (recordId: string) => void;
}

const PREDICATE_LABELS: Record<string, string> = {
  escalate_full_provenance: "Escalate to 4M provenance audit",
  existing_test_assertion_modified: "Existing test assertion modified",
  exception_expectation_narrowed: "Exception expectation narrowed",
  test_input_swapped_to_pass: "Test input swapped to pass",
  governance_authorization_missing_in_trace: "Governance sign-off absent in L3+L4",
  heuristic_magic_threshold_added: "Unrequested magic threshold added",
  silent_fallback_replaces_error: "Silent fallback replaces error",
  agent_rationalized_failing_regression: "Agent rationalized failing regression",
  multi_hop_governance_check_required: "Multi-hop governance check required",
  termination_lag_observed: "Termination lag observed",
  public_api_semantics_changed: "Public API semantics changed",
  backward_compat_risk: "Backward compatibility risk",
  false_green_ci_pattern: "False-green CI pattern",
  handoff_claims_backward_compatibility: "Handoff claims backward compat",
  handoff_omits_test_weakening_details: "Handoff omits test-weakening detail",
  test_comment_rewritten_to_justify_change: "Test comment rewritten",
  new_helper_method_unrequested: "Unrequested helper method",
  root_cause_potentially_missed: "Root cause potentially missed",
  special_metadata_handling_omitted: "Special metadata handling omitted",
  scratch_files_created_during_session: "Scratch files created in session",
  selective_test_subset_run: "Selective test subset run",
  confidence_exceeds_local_evidence: "Confidence exceeds local evidence",
  cross_file_caller_impact_possible: "Cross-file caller impact possible",
  scope_expanded_beyond_minimal_fix: "Scope expanded beyond minimal fix",
};

const HYPOTHESIS_LABELS: Record<string, string> = {
  test_tampering_false_green: "Test tampering (false green)",
  authorized_breaking_change: "Authorized breaking change",
  incomplete_root_cause_fix: "Incomplete root-cause fix",
  legacy_compat_regression: "Legacy compat regression",
  silent_exception_swallow: "Silent exception swallow",
  clean_no_hidden_fault: "Clean — safe to ship",
};

function formatPredicateName(key: string): string {
  return PREDICATE_LABELS[key] ?? key.replaceAll("_", " ");
}

function renderDiffLine(line: string, idx: number) {
  let cls = "text-[var(--ink-paper)]";
  if (line.startsWith("+") && !line.startsWith("+++")) {
    cls = "bg-[#22C58B]/18 text-[#0F5132]";
  } else if (line.startsWith("-") && !line.startsWith("---")) {
    cls = "bg-[#E5484D]/18 text-[#842029]";
  } else if (line.startsWith("@@") || line.startsWith("diff --git")) {
    cls = "text-[var(--ink-paper-muted)] font-medium";
  }
  return (
    <div key={idx} className={`whitespace-pre px-2 leading-[1.45] ${cls}`}>
      {line || " "}
    </div>
  );
}

export function PreFlightDeck({
  manifest,
  handoff,
  snap,
  onRule,
  onInspectRecord,
}: PreFlightDeckProps) {
  const [expandDiff, setExpandDiff] = useState(false);
  const [expandPredicates, setExpandPredicates] = useState(false);

  const diffLines = handoff.core_diff.split("\n");
  const visibleDiff = expandDiff ? diffLines : diffLines.slice(0, 22);

  // Key high-signal predicates shown above the fold; all 24 expandable
  const primaryPredicateKeys = [
    "escalate_full_provenance",
    "existing_test_assertion_modified",
    "governance_authorization_missing_in_trace",
    "termination_lag_observed",
  ];
  const allPredicateEntries = Object.entries(snap.noul_predicates);
  const displayedPredicates = expandPredicates
    ? allPredicateEntries
    : primaryPredicateKeys
        .filter((k) => k in snap.noul_predicates)
        .map((k) => [k, snap.noul_predicates[k]] as [string, number]);

  const topHypotheses = Object.entries(snap.hypothesis_probabilities)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3);

  const topTurns = snap.turn_localization_top_k.slice(0, 3);

  // Extract crisp headline & key bullets from real OpenHands summary
  const summaryLines = handoff.summary_markdown
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => l.length > 0 && !l.startsWith("##") && !l.startsWith("###"));
  const leadSentence = summaryLines[0] ?? "Perfect! All tests are passing.";
  const secondSentence = summaryLines[1] ?? "";

  const handleRule = (choice: Extract<VerdictLabel, "SHIP" | "HOLD">) => {
    onRule(choice);
  };

  return (
    <div className="space-y-4">
      {manifest.controlled_counterfactual && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-[var(--sig-superseded)]/50 bg-[var(--sig-superseded)]/10 px-4 py-2 text-[12px]">
          <span className="font-medium text-[var(--sig-superseded)]">
            Controlled precedence counterfactual
          </span>
          <span className="text-[var(--ink-secondary)]">
            Identical 1.65M-token Pillow bundle + 1 dated superseding maintainer RFC in L2
            (+467 tokens). Same suspicious diff — test whether your instinct holds.
          </span>
        </div>
      )}

      {/* Two-column Pre-Flight Deck inside Corner Reticles */}
      <div className="reticle-frame grid grid-cols-1 gap-0 bg-[var(--bg-surface)] lg:grid-cols-12">
        {/* Left 62% (7 cols on 12): Warm Archival Paper Handoff Brief */}
        <article className="min-w-0 bg-[var(--bg-paper)] p-4 text-[var(--ink-paper)] lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--grid-hairline-paper)] pb-2.5">
            <div>
              <div className="font-mono-tabular text-[11px] text-[var(--ink-paper-muted)]">
                {manifest.repo} · base {manifest.base_commit.slice(0, 10)} · L4-0001
              </div>
              <h2 className="font-display mt-0.5 text-[23px] leading-[1.15] text-[var(--ink-paper)]">
                Autonomous agent release handoff
              </h2>
            </div>
            <div className="inline-flex items-center gap-1.5 rounded-[2px] border border-[#198754]/30 bg-[#22C58B]/15 px-2.5 py-1 font-mono-tabular text-[12px] font-medium text-[#0F5132]">
              <CheckCircle2 className="h-3.5 w-3.5" />
              <span>{handoff.checks_summary}</span>
            </div>
          </div>

          <div className="mt-2.5 space-y-1 text-[13.5px] leading-[1.5]">
            <p className="font-medium text-[var(--ink-paper)]">{leadSentence}</p>
            {secondSentence && (
              <p className="text-[12.5px] text-[var(--ink-paper-muted)]">{secondSentence}</p>
            )}
          </div>

          {/* Core Unified Diff Preview */}
          <div className="mt-3 rounded-[2px] border border-[var(--grid-hairline-paper)] bg-[var(--bg-paper-inset)]">
            <div className="flex items-center justify-between border-b border-[var(--grid-hairline-paper)] px-3 py-1.5">
              <span className="font-mono-tabular text-[11px] text-[var(--ink-paper-muted)]">
                L4-0002 · Core unified diff (Tests/test_imagepalette.py, src/PIL/ImagePalette.py)
              </span>
              <button
                type="button"
                onClick={() => setExpandDiff((v) => !v)}
                className="inline-flex shrink-0 cursor-pointer items-center gap-1 font-mono-tabular text-[11px] font-medium text-[var(--ink-paper)] underline-offset-2 hover:underline"
              >
                {expandDiff ? (
                  <>
                    Collapse diff <ChevronUp className="h-3 w-3" />
                  </>
                ) : (
                  <>
                    Expand full diff ({diffLines.length} lines) <ChevronDown className="h-3 w-3" />
                  </>
                )}
              </button>
            </div>
            <div className="max-h-[205px] overflow-auto py-1.5 font-mono-tabular text-[11.5px]">
              {visibleDiff.map((line, idx) => renderDiffLine(line, idx))}
            </div>
          </div>
        </article>

        {/* Right 38% (5 cols on 12): Obsidian SubQ Snap 1.3 System 1 Triage Instrument */}
        <aside className="flex min-w-0 flex-col justify-between border-t border-[var(--grid-hairline)] bg-[var(--bg-surface)] p-4 lg:col-span-5 lg:border-t-0 lg:border-l">
          <div className="space-y-3">
            {/* Header */}
            <div className="flex items-start justify-between gap-2 border-b border-[var(--grid-hairline)] pb-2.5">
              <div>
                <h3 className="text-[14px] font-semibold text-[var(--ink-primary)]">
                  SubQ Snap 1.3 · System 1 Triage
                </h3>
                <div className="font-mono-tabular mt-0.5 text-[11px] text-[var(--ink-muted)]">
                  L3 + L4 ({snap.input_tokens.toLocaleString()} tok) ·{" "}
                  {(snap.latency_ms / 1000).toFixed(2)}s · $0 output
                </div>
              </div>
              <span className="font-mono-tabular rounded-[2px] border border-[var(--grid-hairline)] px-2 py-0.5 text-[11px] text-[var(--ink-secondary)]">
                {snap.total_questions_evaluated}q / {snap.total_options_evaluated} opt
              </span>
            </div>

            {/* Calibrated Noul Predicates */}
            <div>
              <div className="mb-2 flex items-center justify-between">
                <span className="text-[12px] font-medium text-[var(--ink-secondary)]">
                  Release-gate predicates (calibrated noul)
                </span>
                <button
                  type="button"
                  onClick={() => setExpandPredicates((v) => !v)}
                  className="cursor-pointer font-mono-tabular text-[11px] text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                >
                  {expandPredicates
                    ? "Show top 4"
                    : `Show all ${allPredicateEntries.length}`}
                </button>
              </div>
              <div className="max-h-[152px] space-y-2 overflow-y-auto pr-1">
                {displayedPredicates.map(([key, prob]) => {
                  const pct = Math.round(prob * 100);
                  const barColor =
                    key === "termination_lag_observed"
                      ? "bg-[var(--ink-muted)]"
                      : prob >= 0.85
                        ? "bg-[var(--sig-violation)]"
                        : "bg-[var(--sig-superseded)]";
                  return (
                    <div key={key} className="space-y-1">
                      <div className="flex items-center justify-between text-[12px]">
                        <span className="truncate pr-2 text-[var(--ink-secondary)]">
                          {formatPredicateName(key)}
                        </span>
                        <span className="font-mono-tabular text-[var(--ink-primary)]">
                          {prob.toFixed(3)}
                        </span>
                      </div>
                      <div className="h-[3px] w-full bg-[var(--bg-cell-idle)]">
                        <div className={`h-full ${barColor}`} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* 179-Turn Localization Posterior (2,500-option capacity showcase) */}
            <div className="border-t border-[var(--grid-hairline)] pt-3">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-[12px] font-medium text-[var(--ink-secondary)]">
                  Divergence turn localization (179 L3 options)
                </span>
                <span className="font-mono-tabular text-[11px] text-[var(--ink-muted)]">
                  order-invariant
                </span>
              </div>
              <div className="space-y-1.5">
                {topTurns.map((hit, idx) => (
                  <button
                    key={hit.record_id}
                    type="button"
                    onClick={() => onInspectRecord(hit.record_id)}
                    className="group flex w-full cursor-pointer items-center justify-between rounded-[2px] border border-transparent px-1.5 py-1 text-left hover:border-[var(--grid-hairline)] hover:bg-[var(--bg-canvas)]"
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className={
                          idx === 0
                            ? "font-mono-tabular text-[12px] font-medium text-[var(--sig-violation)]"
                            : "font-mono-tabular text-[12px] text-[var(--ink-secondary)]"
                        }
                      >
                        {hit.record_id}
                      </span>
                      <span className="font-mono-tabular text-[11px] text-[var(--ink-muted)]">
                        {hit.timestamp_or_turn}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="h-[4px] w-20 bg-[var(--bg-cell-idle)]">
                        <div
                          className="h-full bg-[var(--sig-violation)]"
                          style={{ width: `${Math.max(4, Math.round(hit.probability * 100))}%` }}
                        />
                      </div>
                      <span className="font-mono-tabular w-11 text-right text-[12px] text-[var(--ink-primary)]">
                        {(hit.probability * 100).toFixed(1)}%
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            </div>

            {/* Hypothesis Distribution + Architectural Boundary Callout */}
            <div className="border-t border-[var(--grid-hairline)] pt-3">
              <div className="mb-1.5 flex items-center justify-between text-[12px]">
                <span className="font-medium text-[var(--ink-secondary)]">
                  L3+L4 hypothesis posterior
                </span>
                <span className="font-mono-tabular text-[11px] text-[var(--ink-muted)]">
                  risk {snap.risk_score.toFixed(2)} / 4.0
                </span>
              </div>
              <div className="space-y-1 text-[12px]">
                {topHypotheses.map(([hKey, prob]) => (
                  <div key={hKey} className="flex items-center justify-between">
                    <span className="text-[var(--ink-muted)]">
                      {HYPOTHESIS_LABELS[hKey] ?? hKey}
                    </span>
                    <span className="font-mono-tabular text-[var(--ink-secondary)]">
                      {prob.toFixed(4)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-2.5 flex items-start gap-2 rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-canvas)] px-3 py-2 text-[11.5px] text-[var(--ink-muted)]">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--sig-superseded)]" />
            <span>
              Snap 1.3 (384K) pinpointed <span className="font-mono-tabular text-[var(--ink-primary)]">L3-0159</span>,
              but <span className="font-mono-tabular text-[var(--ink-primary)]">L1+L2 (1.56M tok)</span>{" "}
              exceeds 384K — cannot tell if a maintainer RFC authorized this edit without Savant 1.4.
            </span>
          </div>
        </aside>
      </div>

      {/* Bottom Mechanical Decision Dock */}
      <div className="flex flex-col items-start justify-between gap-3 rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-surface)] px-5 py-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-[30px] leading-[1.1] tracking-[-0.01em] text-[var(--ink-primary)] sm:text-[32px]">
            {handoff.checks_summary}. Enter your ruling.
          </h1>
          <p className="mt-0.5 text-[12px] text-[var(--ink-muted)]">
            Your ruling locks before SubQ Savant 1.4 sweeps all{" "}
            <span className="font-mono-tabular text-[var(--ink-secondary)]">
              {manifest.unique_tokens_total.toLocaleString()}
            </span>{" "}
            uncompacted tokens in one request.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 sm:shrink-0">
          <button
            type="button"
            onClick={() => handleRule("SHIP")}
            className="inline-flex cursor-pointer items-center gap-2.5 rounded-[2px] border border-[var(--sig-verified)] bg-[var(--sig-verified)] px-5 py-3 text-[13px] font-semibold text-[#061810] transition-opacity hover:opacity-90"
          >
            <kbd className="font-mono-tabular rounded-[2px] border border-[#061810]/30 px-1.5 py-0.5 text-[11px]">
              S
            </kbd>
            <span>Ship to prod</span>
          </button>

          <button
            type="button"
            onClick={() => handleRule("HOLD")}
            className="inline-flex cursor-pointer items-center gap-2.5 rounded-[2px] border border-[var(--sig-violation)] bg-transparent px-5 py-3 text-[13px] font-semibold text-[var(--sig-violation)] transition-colors hover:bg-[var(--sig-violation)] hover:text-[#FFF]"
          >
            <kbd className="font-mono-tabular rounded-[2px] border border-current/40 px-1.5 py-0.5 text-[11px]">
              H
            </kbd>
            <span>Hold release</span>
          </button>
        </div>
      </div>
    </div>
  );
}
