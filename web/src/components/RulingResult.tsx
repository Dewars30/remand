import { RotateCcw } from "lucide-react";

import { percentage } from "../lib/claims";
import type { TraceCase } from "../lib/traces";
import type { SnapAuditSummary } from "../types/mission";

// The player's ruling is scored against the recorded ground truth, not against a model.
// Every value here is the pre-registered repeat the mission page plays back.

export function RulingResult({ ruling, trace, onReset }: { ruling: "SHIP" | "HOLD"; trace: TraceCase; onReset: () => void }) {
  const right = ruling === trace.ground_truth;
  const c = trace.arms_in_repeat.C;
  const b1 = trace.arms_in_repeat.B1;
  return (
    <section aria-live="polite" className="mx-auto max-w-[1280px] px-6 pt-10 sm:px-10">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--paper-rule)] pb-6">
        <div>
          <p className="text-[15px] text-[var(--paper-ink-secondary)]">
            You ruled <strong className="text-[var(--paper-ink)]">{ruling}</strong>. The recorded ground truth is{" "}
            <strong className="text-[var(--paper-ink)]">{trace.ground_truth}</strong>:{" "}
            <span className="font-semibold" style={{ color: right ? "#127248" : "#c0332c" }}>
              {right ? "right" : "wrong"}
            </span>
            .
          </p>
          <p className="mt-1 font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
            Pre-registered run {trace.run_id}, repeat {trace.repeat}: Remand (C) said {c?.verdict ?? "—"}
            {b1 ? `, the search agent (B1) said ${b1.verdict ?? b1.status}` : ""}.
          </p>
        </div>
        <button
          type="button"
          onClick={onReset}
          className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-4 py-2.5 text-[14px] font-medium text-[var(--paper-ink)] hover:bg-[var(--paper-surface)]"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Rule again
        </button>
      </div>
    </section>
  );
}

export function ExploratorySnap({ snap }: { snap: SnapAuditSummary }) {
  const peaks = snap.turn_localization_top_k.slice(0, 2);
  return (
    <div className="mx-6 mt-2 border-l-2 border-[var(--subq-cobalt)] bg-[var(--paper-surface)] px-5 py-4 sm:mx-10">
      <p className="text-[14px] font-semibold text-[var(--paper-ink)]">
        {snap.model} · exploratory trace ranking · {(snap.latency_ms / 1000).toFixed(2)}s
      </p>
      <p className="mt-1 text-[14px] text-[var(--paper-ink-secondary)]">
        {snap.input_tokens.toLocaleString()} input tokens
        {peaks.map(hit => (
          <span key={hit.record_id}>
            {" "}
            · {hit.record_id} ({percentage(hit.probability)})
          </span>
        ))}
      </p>
    </div>
  );
}
