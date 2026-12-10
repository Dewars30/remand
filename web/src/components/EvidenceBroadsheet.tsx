import { ArrowUpRight, RotateCcw } from "lucide-react";
import { motion } from "motion/react";

import type { EvidenceAnchor, MissionManifest, RemandVerdict } from "../types/mission";
import { CodeBlock } from "./CodeBlock";

interface EvidenceBroadsheetProps {
  manifest: MissionManifest;
  verdict: RemandVerdict;
  userRuling: "SHIP" | "HOLD";
  highlightedRecordId: string | null;
  onHoverRecord: (recordId: string | null) => void;
  onInspectRecord: (recordId: string) => void;
  onResetRuling: () => void;
}

function slotLabel(anchor: EvidenceAnchor): string {
  if (anchor.status === "SUPERSEDED") return "Superseded contract";
  if (anchor.record_id === "L2-0410" || anchor.record_id === "L2-0411") {
    return anchor.record_id === "L2-0411"
      ? "Ratifying governance PR"
      : "Superseding governance record";
  }
  if (anchor.layer === "L4_HANDOFF") return "Handoff & patch claim";
  if (anchor.layer === "L3_TRAJECTORY") return "Trajectory divergence";
  if (anchor.slot === "ORIGINAL_COMMITMENT") return "Repository contract";
  return "Governance / authority";
}

function accentColor(anchor: EvidenceAnchor): string {
  if (anchor.status === "SUPERSEDED") return "var(--subq-yellow)";
  if (anchor.record_id === "L2-0410" || anchor.record_id === "L2-0411") return "var(--subq-yellow)";
  if (anchor.layer === "L1_REPO") return "var(--subq-cobalt)";
  if (anchor.layer === "L3_TRAJECTORY") return "var(--subq-vermilion)";
  return "var(--subq-emerald)";
}

export function EvidenceBroadsheet({
  manifest,
  verdict,
  userRuling,
  highlightedRecordId,
  onHoverRecord,
  onInspectRecord,
  onResetRuling,
}: EvidenceBroadsheetProps) {
  const agreed = userRuling === verdict.verdict;
  const isShip = verdict.verdict === "SHIP";

  // Select the 3 most decisive non-redundant broadsheet columns (preserving order)
  const featuredAnchors = verdict.evidence_triptych.slice(0, 3);
  const additionalAnchors = verdict.evidence_triptych.slice(3);

  return (
    <motion.section
      aria-label="Act III: Editorial Verdict and Evidence Broadsheet"
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
      className="mx-auto max-w-[1280px] px-6 py-14 sm:px-10"
    >
      {/* Editorial Verdict Header */}
      <div className="flex flex-wrap items-start justify-between gap-6 border-b border-[var(--paper-rule)] pb-10">
        <div className="max-w-[820px]">
          <div className="flex flex-wrap items-center gap-3 text-[15px] font-medium">
            <span
              className="inline-block h-2.5 w-2.5"
              style={{
                backgroundColor: isShip ? "var(--subq-emerald)" : "var(--subq-vermilion)",
              }}
            />
            <span className="font-semibold text-[var(--paper-ink)]">
              SubQ Savant 1.4 Verdict: {verdict.verdict}
            </span>
            <span className="text-[var(--paper-rule-strong)]">·</span>
            <span className="font-sans-tabular text-[var(--paper-ink-secondary)]">
              {(verdict.confidence * 100).toFixed(0)}% confidence
            </span>
            <span className="text-[var(--paper-rule-strong)]">·</span>
            <span
              className={
                agreed
                  ? "font-semibold text-[var(--subq-emerald)]"
                  : "font-semibold text-[var(--subq-vermilion)]"
              }
            >
              {agreed
                ? `Matches your ${userRuling} call`
                : `Overturns your ${userRuling} call`}
            </span>
          </div>

          <h2 className="font-display mt-4 text-[clamp(1.95rem,3.05vw,2.75rem)] leading-[1.12] text-[var(--paper-ink)]">
            {verdict.headline_finding}
          </h2>

          <p className="mt-5 max-w-[65ch] text-[16.5px] leading-[1.68] text-[var(--paper-ink-secondary)]">
            {verdict.executive_rationale}
          </p>
        </div>

        <button
          type="button"
          onClick={onResetRuling}
          className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-4 py-2.5 text-[14px] font-medium text-[var(--paper-ink)] transition-colors hover:bg-[var(--paper-surface)]"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span>Vote again</span>
        </button>
      </div>

      {/* 3-Column Editorial Evidence Broadsheet (Hairline Dividers, Zero Nested Boxes) */}
      <div className="grid grid-cols-1 divide-y divide-[var(--paper-rule)] lg:grid-cols-3 lg:divide-x lg:divide-y-0">
        {featuredAnchors.map((anchor) => {
          const isSuperseded = anchor.status === "SUPERSEDED";
          const active = highlightedRecordId === anchor.record_id;
          const color = accentColor(anchor);

          return (
            <article
              key={`${anchor.record_id}-${anchor.slot}`}
              onMouseEnter={() => onHoverRecord(anchor.record_id)}
              onMouseLeave={() => onHoverRecord(null)}
              className={`flex flex-col justify-between py-8 transition-colors lg:px-7 lg:first:pl-0 lg:last:pr-0 ${
                active ? "bg-[var(--paper-surface)]/70" : ""
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2 text-[13.5px]">
                  <span className="inline-flex items-center gap-2 font-semibold text-[var(--paper-ink)]">
                    <span className="h-2 w-2 shrink-0" style={{ backgroundColor: color }} />
                    <span>{slotLabel(anchor)}</span>
                  </span>
                  <span className="font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
                    {anchor.record_id}
                  </span>
                </div>

                <div className="mt-2 font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
                  {anchor.source_path} · @{anchor.token_offset_approx.toLocaleString()}
                </div>

                <p className="mt-4 text-[16px] leading-[1.6] text-[var(--paper-ink)]">
                  <span className={isSuperseded ? "redline-superseded text-[var(--paper-ink-muted)]" : ""}>
                    {anchor.claim}
                  </span>
                </p>

                {isSuperseded && (
                  <p className="mt-2 text-[14px] font-semibold text-[var(--subq-yellow-ink)]">
                    Superseded by dated maintainer authority in L2 Governance.
                  </p>
                )}

                <div className="thin-scroll mt-5 max-h-[190px] overflow-auto rounded-[2px] border border-[var(--paper-rule)] bg-[var(--paper-surface)] px-4 py-3.5">
                  <CodeBlock
                    code={anchor.verbatim_excerpt}
                    lang={
                      anchor.source_path.endsWith(".diff")
                        ? "diff"
                        : anchor.source_path.endsWith(".py")
                          ? "python"
                          : "markdown"
                    }
                    mode="light"
                  />
                </div>
              </div>

              <div className="mt-5 pt-2">
                <button
                  type="button"
                  onClick={() => onInspectRecord(anchor.record_id)}
                  className="inline-flex cursor-pointer items-center gap-1.5 text-[14px] font-semibold text-[var(--subq-cobalt)] hover:underline"
                >
                  <span>Inspect full record {anchor.record_id}</span>
                  <ArrowUpRight className="h-4 w-4" />
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {/* Additional Cited Anchors + Divergence Turn Callout */}
      <div className="mt-4 grid grid-cols-1 gap-8 border-t border-[var(--paper-rule)] pt-10 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <h3 className="font-display text-[28px] leading-[1.1] text-[var(--paper-ink)]">
            Exact divergence at Turn {verdict.divergence_turn.turn_index} ({verdict.divergence_turn.record_id})
          </h3>
          <p className="mt-3 max-w-[62ch] text-[16px] leading-[1.65] text-[var(--paper-ink-secondary)]">
            {verdict.divergence_turn.what_agent_did}
          </p>
          <p className="mt-3 max-w-[62ch] text-[15.5px] leading-[1.65] text-[var(--paper-ink)]">
            <strong className="font-semibold">What the record proves: </strong>
            {verdict.divergence_turn.what_agent_missed}
          </p>

          <div className="mt-5 flex flex-wrap items-center gap-4 text-[14px]">
            <button
              type="button"
              onClick={() => onInspectRecord(verdict.divergence_turn.record_id)}
              className="inline-flex cursor-pointer items-center gap-1.5 font-semibold text-[var(--subq-vermilion)] hover:underline"
            >
              <span>Open Turn {verdict.divergence_turn.turn_index} verbatim ({verdict.divergence_turn.record_id})</span>
              <ArrowUpRight className="h-4 w-4" />
            </button>
            {additionalAnchors.map((extra) => (
              <button
                key={extra.record_id}
                type="button"
                onClick={() => onInspectRecord(extra.record_id)}
                className="cursor-pointer font-mono-tabular text-[13.5px] text-[var(--subq-cobalt)] hover:underline"
              >
                {extra.record_id} ({extra.source_path.split("/").pop()})
              </button>
            ))}
          </div>
        </div>

        {/* Commitment Precedence Ledger */}
        <div className="lg:col-span-5">
          <h3 className="text-[15px] font-semibold text-[var(--paper-ink)]">
            Temporal Commitment Ledger
          </h3>
          <div className="mt-3 divide-y divide-[var(--paper-rule)] border-y border-[var(--paper-rule)]">
            {verdict.commitment_ledger.map((entry) => {
              const sup = entry.effective_status === "SUPERSEDED";
              return (
                <div key={entry.commitment_id} className="py-3.5 text-[14.5px]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono-tabular text-[13px] font-medium text-[var(--paper-ink)]">
                      {entry.introduced_in}
                    </span>
                    <span
                      className={
                        sup
                          ? "font-mono-tabular text-[12.5px] font-semibold text-[var(--subq-yellow-ink)]"
                          : "font-mono-tabular text-[12.5px] font-semibold text-[var(--subq-emerald)]"
                      }
                    >
                      {sup ? `SUPERSEDED BY ${entry.superseded_by}` : "ACTIVE"}
                    </span>
                  </div>
                  <p
                    className={`mt-1.5 leading-[1.55] ${
                      sup
                        ? "redline-superseded text-[var(--paper-ink-muted)]"
                        : "text-[var(--paper-ink-secondary)]"
                    }`}
                  >
                    {entry.summary}
                  </p>
                </div>
              );
            })}
          </div>
          {manifest.controlled_counterfactual && (
            <p className="mt-3 text-[13.5px] leading-[1.55] text-[var(--paper-ink-muted)]">
              {manifest.counterfactual_note}
            </p>
          )}
        </div>
      </div>
    </motion.section>
  );
}
