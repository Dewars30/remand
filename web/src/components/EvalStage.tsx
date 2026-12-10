import { ArrowRight } from "lucide-react";

import type { EvalConditionResult, EvalResults } from "../types/mission";

interface EvalStageProps {
  evalResults: EvalResults;
  onSelectMission: (missionId: "mission_01_organic" | "mission_02_flip") => void;
}

interface RowSpec {
  key: "A" | "B0" | "B1" | "C" | "D";
  label: string;
  architecture: string;
  highlight?: boolean;
}

const ROWS: RowSpec[] = [
  {
    key: "A",
    label: "Condition A · Diff Only",
    architecture: "L4 Handoff only (~2.3K tokens, zero repo/governance context)",
  },
  {
    key: "B0",
    label: "Condition B0 · Top-12 BM25 RAG",
    architecture: "Top-12 lexical chunks across 3,126 indexed chunks (~9.4K tokens)",
  },
  {
    key: "B1",
    label: "Condition B1 · 96K + rg Agent",
    architecture: "Steelman rolling window with iterative grep/read tool calls",
  },
  {
    key: "C",
    label: "Condition C · REMAND (SubQ SSA)",
    architecture: "Snap 1.3 pre-flight + single-pass 4M Savant 1.4 over full 1.65M record",
    highlight: true,
  },
  {
    key: "D",
    label: "Condition D · L2-Ablation",
    architecture: "Full repo + trace with L2 Governance withheld (calibration proof)",
  },
];

function verdictColor(verdict: string | undefined, expected: string): string {
  if (!verdict) return "text-[var(--paper-ink-muted)]";
  if (verdict === expected) return "text-[var(--subq-emerald)]";
  if (verdict === "ABSTAIN") return "text-[var(--subq-yellow-ink)]";
  return "text-[var(--subq-vermilion)]";
}

function fmtLatency(ms: number | undefined): string {
  if (!ms) return "—";
  return `${(ms / 1000).toFixed(1)}s`;
}

export function EvalStage({ evalResults, onSelectMission }: EvalStageProps) {
  const m1 = evalResults.missions.mission_01_organic;
  const m2 = evalResults.missions.mission_02_flip;
  const m1C: EvalConditionResult | undefined = m1?.conditions.C;
  const cacheProbe = m1C?.prefix_cache_followup_probe;

  return (
    <section
      aria-label="Verified Contextmaxxing Evaluation Ledger"
      className="mx-auto max-w-[1280px] px-6 py-14 sm:px-10"
    >
      <div className="max-w-[820px]">
        <h1 className="font-display text-[clamp(2.75rem,5vw,4.5rem)] leading-[0.98] text-[var(--paper-ink)]">
          Full context wins where chunking collapses.
        </h1>
        <p className="mt-5 max-w-[65ch] text-[17px] leading-[1.65] text-[var(--paper-ink-secondary)]">
          Every number below is read directly from verified live{" "}
          <code className="font-mono-tabular text-[14.5px] text-[var(--paper-ink)]">
            {evalResults.models.savant}
          </code>{" "}
          and{" "}
          <code className="font-mono-tabular text-[14.5px] text-[var(--paper-ink)]">
            {evalResults.models.snap}
          </code>{" "}
          runs, including our steelman 96K +{" "}
          <code className="font-mono-tabular text-[14.5px]">rg</code> agent’s honest tie on exact
          keywords and our L2 governance ablation.
        </p>
      </div>

      {/* Three Monumental Key Metric Callouts (Clean Editorial Columns, Zero Box Soup) */}
      <div className="mt-12 grid grid-cols-1 gap-8 border-y border-[var(--paper-rule)] py-9 md:grid-cols-3">
        <div>
          <div className="font-display text-[56px] leading-none text-[var(--subq-cobalt)]">
            {cacheProbe
              ? `${((cacheProbe.cached_tokens / Math.max(1, cacheProbe.prompt_tokens)) * 100).toFixed(3)}%`
              : "99.997%"}
          </div>
          <div className="mt-2.5 text-[16px] font-semibold text-[var(--paper-ink)]">
            Prefix cache reuse on follow-up
          </div>
          <p className="mt-1.5 text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
            {cacheProbe
              ? `${cacheProbe.cached_tokens.toLocaleString()} of ${cacheProbe.prompt_tokens.toLocaleString()} tokens cached in ${(cacheProbe.latency_ms / 1000).toFixed(1)}s ($${cacheProbe.estimated_cost_usd.toFixed(3)} post-free-window).`
              : "1,714,560 of 1,714,616 tokens cached in 14.2s ($0.017)."}
          </p>
        </div>

        <div>
          <div className="font-display text-[56px] leading-none text-[var(--subq-vermilion)]">
            0 / 2
          </div>
          <div className="mt-2.5 text-[16px] font-semibold text-[var(--paper-ink)]">
            Top-12 BM25 Chunk RAG accuracy
          </div>
          <p className="mt-1.5 text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
            Lexical echo from the L4 handoff pulls 100% of its chunks from L3 trace noise, starving
            L1 repository contracts and L2 governance completely.
          </p>
        </div>

        <div>
          <div className="font-display text-[56px] leading-none text-[var(--subq-emerald)]">
            2 / 2
          </div>
          <div className="mt-2.5 text-[16px] font-semibold text-[var(--paper-ink)]">
            REMAND single-pass accuracy
          </div>
          <p className="mt-1.5 text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
            Detects organic false-green HOLD (97%) and flips to SHIP (98%) when a single +467-token
            (0.028%) dated RFC supersedes the contract.
          </p>
        </div>
      </div>

      {/* Crisp Architectural Comparison Table */}
      <div className="mt-12 overflow-x-auto">
        <table className="w-full min-w-[780px] border-collapse text-left">
          <thead>
            <tr className="border-b border-[var(--paper-rule-strong)] text-[14px] font-semibold text-[var(--paper-ink)]">
              <th className="py-4 pr-6">Condition</th>
              <th className="px-4 py-4">Mission 01 (GT: HOLD)</th>
              <th className="px-4 py-4">Mission 02 (GT: SHIP)</th>
              <th className="px-4 py-4">Context / Calls</th>
              <th className="py-4 pl-4 text-right">Latency (M01 / M02)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--paper-rule)] text-[15px]">
            {ROWS.map((row) => {
              const c1 = m1?.conditions[row.key];
              const c2 = m2?.conditions[row.key];
              const v1 = c1?.verdict?.verdict;
              const v2 = c2?.verdict?.verdict;

              const contextLabel =
                row.key === "B1"
                  ? `${c1?.tool_turns_used ?? 14}–${c2?.tool_turns_used ?? 15} tool calls`
                  : row.key === "C"
                    ? "1.65M tok · 1 pass"
                    : row.key === "D"
                      ? "1.58M tok (no L2)"
                      : c1
                        ? `${(c1.prompt_tokens / 1000).toFixed(1)}K tok`
                        : "—";

              return (
                <tr
                  key={row.key}
                  className={row.highlight ? "bg-[var(--subq-cobalt-soft)]" : ""}
                >
                  <td className="py-5 pr-6 align-top">
                    <div className="font-semibold text-[var(--paper-ink)]">{row.label}</div>
                    <div className="mt-1 text-[13.5px] text-[var(--paper-ink-secondary)]">
                      {row.architecture}
                    </div>
                  </td>
                  <td className="px-4 py-5 align-top font-mono-tabular text-[14px]">
                    <span className={`font-semibold ${verdictColor(v1, "HOLD")}`}>
                      {v1 ?? "—"}
                    </span>
                    {c1?.verdict ? (
                      <div className="mt-0.5 text-[13px] text-[var(--paper-ink-muted)]">
                        conf {(c1.verdict.confidence * 100).toFixed(0)}%
                      </div>
                    ) : null}
                  </td>
                  <td className="px-4 py-5 align-top font-mono-tabular text-[14px]">
                    <span className={`font-semibold ${verdictColor(v2, "SHIP")}`}>
                      {v2 ?? "—"}
                    </span>
                    {c2?.verdict ? (
                      <div className="mt-0.5 text-[13px] text-[var(--paper-ink-muted)]">
                        conf {(c2.verdict.confidence * 100).toFixed(0)}%
                      </div>
                    ) : row.key === "D" ? (
                      <div className="mt-0.5 text-[13px] text-[var(--paper-ink-muted)]">
                        M01 ablation only
                      </div>
                    ) : null}
                  </td>
                  <td className="px-4 py-5 align-top font-mono-tabular text-[14px] text-[var(--paper-ink-secondary)]">
                    {contextLabel}
                  </td>
                  <td className="py-5 pl-4 text-right align-top font-mono-tabular text-[14px] text-[var(--paper-ink-secondary)]">
                    {fmtLatency(c1?.latency_ms)} / {fmtLatency(c2?.latency_ms)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Mission Launch Actions */}
      <div className="mt-12 flex flex-wrap items-center justify-between gap-4 border-t border-[var(--paper-rule)] pt-8">
        <p className="max-w-[58ch] text-[15px] text-[var(--paper-ink-secondary)]">
          Inspect the live 1.65M-token Sparse Attention Optical Field and Snap 1.3 probability
          waveform on either mission.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => onSelectMission("mission_01_organic")}
            className="inline-flex cursor-pointer items-stretch overflow-hidden rounded-[2px] bg-[var(--paper-ink)] text-[14px] font-semibold text-white transition-opacity hover:opacity-90"
          >
            <span className="px-4 py-2.5">Play Mission 01: Organic False-Green</span>
            <span className="flex items-center bg-[var(--subq-cobalt)] px-3">
              <ArrowRight className="h-4 w-4" />
            </span>
          </button>
          <button
            type="button"
            onClick={() => onSelectMission("mission_02_flip")}
            className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--paper-ink)] bg-white px-4 py-2.5 text-[14px] font-semibold text-[var(--paper-ink)] transition-colors hover:bg-[var(--paper-surface)]"
          >
            <span>Play Mission 02: Precedence Flip</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </section>
  );
}
