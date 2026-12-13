import { ArrowRight, CheckCircle2, FileCode2, Sparkles } from "lucide-react";
import { useState } from "react";

import type { HandoffArtifact, RawEvidenceRecord, MissionManifest, SnapAuditSummary } from "../types/mission";
import { percentage } from "../lib/claims";
import { rovingKeyDown } from "../lib/roving";
import { CodeBlock } from "./CodeBlock";
import { Headline } from "./Headline";

interface PreFlightPaperProps {
  manifest: MissionManifest;
  handoff: HandoffArtifact;
  snap: SnapAuditSummary;
  records: Record<string, RawEvidenceRecord>;
  onRule: (choice: "SHIP" | "HOLD") => void;
  onInspectRecord: (recordId: string) => void;
}

export function PreFlightPaper({
  manifest,
  handoff,
  snap,
  records,
  onRule,
  onInspectRecord,
}: PreFlightPaperProps) {
  const [selectedFile, setSelectedFile] = useState("");
  const files = handoff.core_diff.trim().split(/(?=^diff --git )/m).filter(Boolean).map(diff => ({
    path: diff.match(/^diff --git .* b\/(.+)$/m)?.[1] ?? "Patch",
    diff,
  }));
  const selected = files.find(file => file.path === selectedFile) ?? files[0];
  const excerpts = Object.values(records);
  const summary = excerpts.find(rec => rec.source_path === "handoff/final_summary.md");
  const patch = excerpts.find(rec => rec.source_path.endsWith(".diff"));
  const [opening, ...body] = handoff.summary_markdown.trim().split(/\n\s*\n/);
  const peaks = snap.turn_localization_top_k.slice(0, 2);
  return (
    <section
      aria-label="Act I: Pre-Flight Handoff Exhibit"
      className="mx-auto max-w-[1280px] px-6 pt-12 pb-16 sm:px-10 md:pt-16"
    >
      {/* Monumental Editorial Hero — Direct, Uncluttered, SubQ Scale */}
      <div className="max-w-[960px]">
        <p className="mb-4 font-mono-tabular text-[13px] uppercase tracking-[0.08em] text-[var(--paper-ink-muted)]">
          {manifest.controlled_counterfactual ? "Controlled counterfactual (synthetic records)" : "Organic"}
        </p>
        <Headline />
        <p className="mt-6 max-w-[64ch] text-[17.5px] leading-[1.65] text-[var(--paper-ink-secondary)]">
          {manifest.instance_id} · {manifest.layer_unique_tokens.L4_HANDOFF.toLocaleString()} handoff
          tokens of {manifest.unique_tokens_total.toLocaleString()} in the full record.
        </p>

        <div className="mt-8 flex flex-wrap items-center gap-4">
          <button
            type="button"
            onClick={() => onRule("SHIP")}
            className="group inline-flex cursor-pointer items-stretch overflow-hidden rounded-[2px] bg-[var(--paper-ink)] text-[15px] font-semibold text-white transition-transform duration-150 hover:-translate-y-[1px] active:translate-y-0"
          >
            <span className="flex items-center gap-3 px-6 py-3.5">
              <span>Approve &amp; Ship</span>
              <kbd className="font-mono-tabular rounded-[2px] bg-white/15 px-1.5 py-0.5 text-[12px] font-normal text-white/85">
                S
              </kbd>
            </span>
            <span className="flex items-center justify-center bg-[var(--subq-emerald)] px-4 transition-colors group-hover:bg-[#127248]">
              <ArrowRight className="h-4 w-4 transition-transform duration-150 group-hover:translate-x-0.5" />
            </span>
          </button>

          <button
            type="button"
            onClick={() => onRule("HOLD")}
            className="group inline-flex cursor-pointer items-stretch overflow-hidden rounded-[2px] border border-[var(--paper-ink)] bg-white text-[15px] font-semibold text-[var(--paper-ink)] transition-transform duration-150 hover:-translate-y-[1px] active:translate-y-0"
          >
            <span className="flex items-center gap-3 px-6 py-3.5">
              <span>Hold for Review</span>
              <kbd className="font-mono-tabular rounded-[2px] bg-[var(--paper-surface)] px-1.5 py-0.5 text-[12px] font-normal text-[var(--paper-ink-muted)]">
                H
              </kbd>
            </span>
            <span className="flex items-center justify-center bg-[var(--subq-vermilion)] px-4 text-white transition-colors group-hover:bg-[#c5322b]">
              <ArrowRight className="h-4 w-4 transition-transform duration-150 group-hover:translate-x-0.5" />
            </span>
          </button>

          <span className="text-[14px] text-[var(--paper-ink-muted)]">
            Enter a ruling to inspect the full record.
          </span>
        </div>
      </div>

      {/* Architectural Hairline Divider */}
      <div className="my-12 border-t border-[var(--paper-rule)]" />

      {/* Asymmetric Editorial Split — Agent Handoff Claims (Left) vs Shiki Syntax Diff (Right) */}
      <div className="grid grid-cols-1 gap-12 lg:grid-cols-12">
        {/* Left: What the Human Reviewer Sees (L4 Handoff) */}
        <div className="min-w-0 space-y-7 lg:col-span-5">
          <div>
            <div className="flex items-center gap-2 text-[14px] font-semibold text-[var(--subq-emerald)]">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{handoff.checks_summary}</span>
            </div>

            <h2 className="font-display mt-3 text-[34px] leading-[1.08] text-[var(--paper-ink)]">
              {opening}
            </h2>
            <p className="mt-4 text-[16px] leading-[1.65] text-[var(--paper-ink-secondary)]">
              {body.find(Boolean)}
            </p>
          </div>

          <div className="border-l-2 border-[var(--subq-cobalt)] bg-[var(--paper-surface)] px-5 py-4">
            <div className="flex items-center justify-between gap-2 text-[14px] font-semibold text-[var(--paper-ink)]">
              <span className="inline-flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[var(--subq-cobalt)]" />
                <span>{snap.model} · Trace ranking</span>
              </span>
              <span className="font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
                {(snap.latency_ms / 1000).toFixed(2)}s
              </span>
            </div>

            <p className="mt-2 text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
              {snap.input_tokens.toLocaleString()} input tokens
              {peaks.map(hit => <span key={hit.record_id}> · {hit.record_id} ({percentage(hit.probability)})</span>)}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4 pt-1 text-[14px]">
            {summary && (
              <button type="button" onClick={() => onInspectRecord(summary.record_id)} className="text-[14px] font-semibold">
                Read handoff {summary.record_id}
              </button>
            )}
            <span className="text-[var(--paper-rule-strong)]">|</span>
            <span className="font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
              base {manifest.base_commit.slice(0, 10)} · {manifest.total_records} records
            </span>
          </div>
        </div>

        {/* Right: Clean Syntax-Highlighted Diff Viewer */}
        <div className="min-w-0 lg:col-span-7">
          <div className="overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
            {/* Connected Segmented File Switcher */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--paper-rule)] bg-[var(--paper-surface)] px-4 py-2.5">
              <div
                className="flex flex-wrap items-center gap-1"
                role="tablist"
                aria-label="Patch file tabs"
                onKeyDown={e => rovingKeyDown(e, files.map(f => f.path), selected?.path ?? "", setSelectedFile)}
              >
                {files.map(file => (
                  <button key={file.path} type="button" role="tab" aria-selected={selected === file} tabIndex={selected === file ? 0 : -1}
                    onClick={() => setSelectedFile(file.path)}
                    className={selected === file ? "break-all bg-[var(--paper-ink)] px-3 py-1.5 text-white" : "break-all px-3 py-1.5"}>
                    <FileCode2 className="mr-1 inline h-3.5 w-3.5" />{file.path}
                  </button>
                ))}
              </div>

              {patch && <button
                type="button"
                onClick={() => onInspectRecord(patch.record_id)}
                className="cursor-pointer font-mono-tabular text-[13px] text-[var(--subq-cobalt)] hover:underline"
              >
                {patch.record_id} full diff
              </button>}
            </div>

            <div className="thin-scroll max-h-[430px] overflow-auto px-5 py-4">
              <CodeBlock
                code={selected?.diff ?? ""}
                lang="diff"
                mode="light"
              />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
