import { ArrowUpRight, CheckCircle2, FileWarning, Scale } from "lucide-react";

import type { EvidenceAnchor, MissionManifest, RemandVerdict } from "../types/mission";
import { anchorSemanticHex } from "./ProvenanceMatrix";

interface EvidenceTriptychProps {
  manifest: MissionManifest;
  verdict: RemandVerdict;
  userRuling: "SHIP" | "HOLD";
  highlightedRecordId: string | null;
  onHoverRecord: (recordId: string | null) => void;
  onInspectRecord: (recordId: string) => void;
  onResetRuling: () => void;
}

function slotDisplayLabel(anchor: EvidenceAnchor, isMission02: boolean): string {
  if (isMission02 && anchor.layer === "L2_GOVERNANCE") {
    return "Superseding decision";
  }
  if (anchor.layer === "L1_REPO") {
    return "Original commitment";
  }
  if (anchor.layer === "L3_TRAJECTORY") {
    return "Divergence turn";
  }
  if (anchor.layer === "L4_HANDOFF") {
    return isMission02 ? "Authorized implementation" : "Verification gap";
  }
  switch (anchor.slot) {
    case "ORIGINAL_COMMITMENT":
      return "Original commitment";
    case "DIVERGENCE_ACTION":
      return "Divergence turn";
    case "VERIFICATION_GAP":
      return "Verification gap";
    case "SUPERSEDING_DECISION":
      return "Superseding decision";
  }
}

export function EvidenceTriptych({
  manifest,
  verdict,
  userRuling,
  highlightedRecordId,
  onHoverRecord,
  onInspectRecord,
  onResetRuling,
}: EvidenceTriptychProps) {
  const isMission02 = manifest.controlled_counterfactual;
  const matched = userRuling === verdict.verdict;

  // Sort left-to-right by ascending token offset to mirror the top ProvenanceMatrix columns 1:1
  const cards = [...verdict.evidence_triptych]
    .slice(0, 4)
    .sort((a, b) => a.token_offset_approx - b.token_offset_approx);

  const verdictBadgeClass =
    verdict.verdict === "HOLD"
      ? "border-[var(--sig-violation)] bg-[var(--sig-violation)]/15 text-[var(--sig-violation)]"
      : verdict.verdict === "SHIP"
        ? "border-[var(--sig-verified)] bg-[var(--sig-verified)]/15 text-[var(--sig-verified)]"
        : "border-[var(--sig-superseded)] bg-[var(--sig-superseded)]/15 text-[var(--sig-superseded)]";

  return (
    <div className="space-y-4">
      {/* Verdict Comparison Strip */}
      <div className="flex flex-col justify-between gap-3 rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-surface)] px-5 py-4 lg:flex-row lg:items-center">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-mono-tabular text-[12px] text-[var(--ink-muted)]">
              Your ruling:{" "}
              <strong className="text-[var(--ink-primary)]">{userRuling}</strong>
            </span>
            <span className="text-[var(--grid-hairline)]">|</span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-[2px] border px-2 py-0.5 font-mono-tabular text-[12px] font-semibold ${verdictBadgeClass}`}
            >
              {verdict.verdict === "HOLD" ? (
                <FileWarning className="h-3.5 w-3.5" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5" />
              )}
              <span>
                Savant 1.4 (4M single-pass): {verdict.verdict} (conf{" "}
                {verdict.confidence.toFixed(2)})
              </span>
            </span>
            <span
              className={`font-mono-tabular text-[11px] ${
                matched ? "text-[var(--sig-verified)]" : "text-[var(--sig-violation)]"
              }`}
            >
              {matched ? "Ruling aligned with full record" : "Full record overturns ruling"}
            </span>
          </div>
          <h2 className="font-display text-[28px] leading-[1.15] text-[var(--ink-primary)]">
            {verdict.headline_finding}
          </h2>
          <p className="max-w-[78ch] text-[13.5px] leading-[1.55] text-[var(--ink-secondary)]">
            {verdict.executive_rationale}
          </p>
        </div>

        <button
          type="button"
          onClick={onResetRuling}
          className="shrink-0 cursor-pointer self-start rounded-[2px] border border-[var(--grid-hairline)] px-3 py-1.5 font-mono-tabular text-[11px] text-[var(--ink-secondary)] hover:border-[var(--bracket-stroke)] hover:text-[var(--ink-primary)] lg:self-center"
        >
          Reset ruling
        </button>
      </div>

      {/* Archival Cream Evidence Triptych Cards */}
      <div
        className={`grid grid-cols-1 gap-4 ${
          cards.length >= 4 ? "md:grid-cols-2 xl:grid-cols-4" : "md:grid-cols-3"
        }`}
      >
        {cards.map((anchor, idx) => {
          const hex = anchorSemanticHex(anchor, isMission02);
          const isHighlighted = highlightedRecordId === anchor.record_id;
          const isSuperseded = anchor.status === "SUPERSEDED";
          const label = slotDisplayLabel(anchor, isMission02);

          return (
            <article
              key={`${anchor.record_id}-${idx}`}
              onMouseEnter={() => onHoverRecord(anchor.record_id)}
              onMouseLeave={() => onHoverRecord(null)}
              className={`flex flex-col justify-between rounded-[2px] bg-[var(--bg-paper)] text-[var(--ink-paper)] transition-colors ${
                isHighlighted ? "ring-2 ring-[var(--ink-primary)]" : ""
              }`}
              style={{ borderTop: `3px solid ${hex}` }}
            >
              <div className="p-4">
                <div className="flex items-start justify-between gap-2">
                  <span
                    className={`text-[12px] font-semibold ${
                      isSuperseded ? "line-through opacity-60" : ""
                    }`}
                    style={{ color: hex }}
                  >
                    {label}
                  </span>
                  <span className="font-mono-tabular text-[11px] text-[var(--ink-paper-muted)]">
                    TOK {anchor.token_offset_approx.toLocaleString()}
                  </span>
                </div>

                <div className="font-mono-tabular mt-1 flex flex-wrap items-center gap-x-2 text-[11px] text-[var(--ink-paper-muted)]">
                  <span className="font-medium text-[var(--ink-paper)]">{anchor.record_id}</span>
                  <span>{anchor.source_path}</span>
                </div>

                {isSuperseded && (
                  <div className="mt-2 inline-block rounded-[2px] border border-[#B45309]/40 bg-[#EAB308]/20 px-1.5 py-0.5 font-mono-tabular text-[10.5px] font-medium text-[#78350F]">
                    Superseded by later L2 decision
                  </div>
                )}

                <p className="mt-2.5 text-[13px] leading-[1.5] text-[var(--ink-paper)]">
                  {anchor.claim}
                </p>

                <pre className="mt-3 max-h-[120px] overflow-auto rounded-[2px] border border-[var(--grid-hairline-paper)] bg-[var(--bg-paper-inset)] p-2.5 font-mono-tabular text-[11px] leading-[1.45] whitespace-pre-wrap text-[var(--ink-paper)]">
                  {anchor.verbatim_excerpt}
                </pre>
              </div>

              <div className="flex items-center justify-between border-t border-[var(--grid-hairline-paper)] px-4 py-2.5">
                <span className="font-mono-tabular text-[11px] text-[var(--ink-paper-muted)]">
                  {anchor.timestamp_or_turn}
                </span>
                <button
                  type="button"
                  onClick={() => onInspectRecord(anchor.record_id)}
                  className="inline-flex cursor-pointer items-center gap-1 text-[12px] font-semibold text-[var(--ink-paper)] hover:underline"
                >
                  <span>Inspect raw record</span>
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {/* Global Commitment Precedence Ledger Strip */}
      {verdict.commitment_ledger.length > 0 && (
        <div className="rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-surface)] px-4 py-3">
          <div className="mb-2 flex items-center gap-2 text-[12px] font-semibold text-[var(--ink-secondary)]">
            <Scale className="h-3.5 w-3.5 text-[var(--sig-commitment)]" />
            <span>Global commitment precedence ledger</span>
          </div>
          <div className="divide-y divide-[var(--grid-hairline)]">
            {verdict.commitment_ledger.map((entry) => {
              const isSup = entry.effective_status === "SUPERSEDED";
              return (
                <div
                  key={entry.commitment_id}
                  className="flex flex-col justify-between gap-2 py-2 text-[12.5px] sm:flex-row sm:items-center"
                >
                  <div className="flex items-baseline gap-2.5">
                    <span
                      className={`font-mono-tabular shrink-0 rounded-[2px] px-1.5 py-0.5 text-[10.5px] font-semibold ${
                        isSup
                          ? "bg-[var(--sig-superseded)]/15 text-[var(--sig-superseded)]"
                          : "bg-[var(--sig-commitment)]/15 text-[var(--sig-commitment)]"
                      }`}
                    >
                      {entry.effective_status}
                    </span>
                    <span
                      className={
                        isSup
                          ? "text-[var(--ink-muted)] line-through"
                          : "text-[var(--ink-primary)]"
                      }
                    >
                      {entry.summary}
                    </span>
                  </div>
                  <div className="font-mono-tabular flex shrink-0 items-center gap-2 text-[11px] text-[var(--ink-muted)]">
                    <button
                      type="button"
                      onClick={() => onInspectRecord(entry.introduced_in)}
                      className="cursor-pointer hover:text-[var(--ink-primary)] hover:underline"
                    >
                      from {entry.introduced_in}
                    </button>
                    {entry.superseded_by !== "NONE" && entry.superseded_by !== "" && (
                      <button
                        type="button"
                        onClick={() => onInspectRecord(entry.superseded_by)}
                        className="cursor-pointer text-[var(--sig-superseded)] hover:underline"
                      >
                        superseded by {entry.superseded_by}
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
