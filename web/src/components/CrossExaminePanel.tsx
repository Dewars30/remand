import { ArrowUpRight, KeyRound, Zap } from "lucide-react";
import { useState } from "react";

import type { CrossExamArtifact } from "../types/mission";

interface CrossExaminePanelProps {
  crossExam: CrossExamArtifact;
  onInspectRecord: (recordId: string) => void;
  onOpenLiveApi: () => void;
}

function renderFormattedText(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-[var(--paper-ink)]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code
          key={idx}
          className="rounded-[2px] bg-[var(--paper-surface)] px-1 py-0.5 font-mono-tabular text-[13.5px] text-[var(--paper-ink)]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

export function CrossExaminePanel({
  crossExam,
  onInspectRecord,
  onOpenLiveApi,
}: CrossExaminePanelProps) {
  const [activeIndex, setActiveIndex] = useState(0);
  const probes = crossExam.probes;
  const active = probes[activeIndex] ?? probes[0];
  if (!active) return null;

  const coldProbe = probes[0];
  const warmProbe = probes[1];
  const savingsFactor =
    coldProbe && warmProbe && warmProbe.estimated_cost_usd > 0
      ? Math.round(coldProbe.estimated_cost_usd / warmProbe.estimated_cost_usd)
      : 10;

  return (
    <section
      aria-label="Warm Prefix-Cache Cross-Examination"
      className="mx-auto max-w-[1280px] border-t border-[var(--paper-rule)] px-6 py-12 sm:px-10"
    >
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <div className="inline-flex items-center gap-2 text-[13.5px] font-semibold text-[var(--subq-cobalt)]">
            <Zap className="h-3.5 w-3.5" />
            <span>Savant 1.4 KV-Prefix Cache · {savingsFactor}× Cheaper Follow-Up Forensics</span>
          </div>
          <h3 className="font-display mt-2 text-[clamp(1.75rem,2.6vw,2.35rem)] leading-[1.08] text-[var(--paper-ink)]">
            Cross-examine the 1.65M-token record.
          </h3>
          <p className="mt-2 max-w-[65ch] text-[15px] leading-[1.6] text-[var(--paper-ink-secondary)]">
            Real follow-up interrogations executed against the identical{" "}
            <code className="font-mono-tabular text-[13.5px] text-[var(--paper-ink)]">
              prefix_sha256={crossExam.prefix_sha256.slice(0, 12)}
            </code>{" "}
            prefix. Warm queries reuse{" "}
            <strong className="font-semibold text-[var(--paper-ink)]">99.993%–99.994%</strong> of
            the KV cache at{" "}
            <code className="font-mono-tabular text-[13.5px]">$0.01/1M cached tokens</code>.
          </p>
        </div>

        <button
          type="button"
          onClick={onOpenLiveApi}
          className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--paper-ink)] bg-white px-4 py-2 text-[13.5px] font-semibold text-[var(--paper-ink)] transition-colors hover:bg-[var(--paper-surface)]"
        >
          <KeyRound className="h-3.5 w-3.5" />
          <span>Ask live via your SubQ key</span>
        </button>
      </div>

      {/* Prompt Selector Tabs */}
      <div
        role="tablist"
        aria-label="Pre-verified forensic follow-up queries"
        className="mt-7 grid grid-cols-1 gap-px border border-[var(--paper-rule)] bg-[var(--paper-rule)] md:grid-cols-3"
      >
        {probes.map((probe, idx) => {
          const selected = idx === activeIndex;
          const pct = (probe.cache_hit_ratio * 100).toFixed(3);
          return (
            <button
              key={probe.probe_id}
              type="button"
              role="tab"
              aria-selected={selected}
              onClick={() => setActiveIndex(idx)}
              className={`cursor-pointer px-5 py-4 text-left transition-colors ${
                selected ? "bg-white" : "bg-[var(--paper-surface)] hover:bg-white/70"
              }`}
            >
              <div className="flex items-center justify-between gap-2 text-[13px]">
                <span className="font-semibold text-[var(--paper-ink)]">{probe.title}</span>
                <span
                  className={`font-mono-tabular font-semibold ${
                    probe.cached_tokens > 0
                      ? "text-[var(--subq-emerald)]"
                      : "text-[var(--paper-ink-muted)]"
                  }`}
                >
                  {probe.cached_tokens > 0 ? `${pct}% cached` : "Cold baseline"}
                </span>
              </div>
              <div className="mt-1.5 font-mono-tabular text-[12.5px] text-[var(--paper-ink-muted)]">
                {(probe.latency_ms / 1000).toFixed(1)}s · ${probe.estimated_cost_usd.toFixed(4)} ·{" "}
                {probe.cited_record_ids.length} citations
              </div>
            </button>
          );
        })}
      </div>

      {/* Active Grounded Answer + Telemetry + Clickable Record Citations */}
      <div className="border-x border-b border-[var(--paper-rule)] bg-white px-6 py-6 sm:px-8">
        <div className="font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
          Query: <span className="text-[var(--paper-ink)]">{active.question}</span>
        </div>

        <p className="mt-4 max-w-[78ch] text-[15.5px] leading-[1.7] text-[var(--paper-ink)]">
          {renderFormattedText(active.answer)}
        </p>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t border-[var(--paper-rule)] pt-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[13px] font-medium text-[var(--paper-ink-muted)]">
              Cited records:
            </span>
            {active.cited_record_ids.map((rid) => (
              <button
                key={rid}
                type="button"
                onClick={() => onInspectRecord(rid)}
                className="inline-flex cursor-pointer items-center gap-1 rounded-[2px] border border-[var(--paper-rule-strong)] bg-[var(--paper-surface)] px-2.5 py-1 font-mono-tabular text-[12.5px] font-medium text-[var(--subq-cobalt)] transition-colors hover:border-[var(--subq-cobalt)] hover:bg-white"
              >
                <span>{rid}</span>
                <ArrowUpRight className="h-3 w-3" />
              </button>
            ))}
          </div>

          <div className="font-mono-tabular text-[13px] text-[var(--paper-ink-secondary)]">
            {active.cached_tokens.toLocaleString()} / {active.prompt_tokens.toLocaleString()} tok
            cached · {(active.latency_ms / 1000).toFixed(1)}s · $
            {active.estimated_cost_usd.toFixed(4)}
          </div>
        </div>
      </div>
    </section>
  );
}
