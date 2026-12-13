import { fmtClock, type TraceCell } from "../lib/traces";
import { Src } from "./Source";

// Real verdict, confidence and ground truth from the trace file, with a right/wrong badge.
// Losses render exactly like wins.

interface Props {
  arm: string;
  armDescription?: string;
  cell: TraceCell;
  file: string;
  arrived: boolean;
  arrivesAtMs?: number;
}

export function VerdictCard({ arm, armDescription, cell, file, arrived, arrivesAtMs }: Props) {
  const run = cell.meta.run_id;
  const v = cell.result.verdict;
  const right = v.verdict === cell.meta.ground_truth;
  return (
    <div className="rounded-[2px] border border-[var(--stage-rule)] bg-[var(--stage-surface)] p-4 sm:p-5">
      <p className="text-[12.5px] text-[var(--stage-ink-muted)]" title={armDescription}>
        Arm {arm}
        {armDescription ? ` · ${armDescription}` : ""}
      </p>
      {arrived ? (
        <>
          <div className="mt-3 flex flex-wrap items-end gap-x-6 gap-y-3">
            <Src src={{ file, json: "result.verdict.verdict", run }}>
              <span className="block font-display text-[40px] leading-none text-[var(--stage-ink)]">{v.verdict}</span>
            </Src>
            <Src src={{ file, json: "result.verdict.confidence", run }}>
              <span className="block font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
                confidence {v.confidence}
              </span>
            </Src>
            <Src src={{ file, json: "meta.ground_truth", run }}>
              <span className="block font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
                ground truth {cell.meta.ground_truth}
              </span>
            </Src>
            <Src src={{ file, json: "result.verdict.verdict == meta.ground_truth", run }}>
              <span
                className="inline-block rounded-[2px] px-2 py-0.5 text-[12.5px] font-semibold"
                style={{
                  backgroundColor: right ? "var(--subq-emerald)" : "var(--subq-vermilion)",
                  color: "#fff",
                }}
              >
                {right ? "Right" : "Wrong"}
              </span>
            </Src>
          </div>
          {v.verdict === "ABSTAIN" && v.abstention_reason && v.abstention_reason !== "NONE" && (
            <Src src={{ file, json: "result.verdict.abstention_reason", run }}>
              <span className="mt-2 block font-mono-tabular text-[12px] text-[var(--stage-ink-secondary)]">
                abstention reason {v.abstention_reason}
              </span>
            </Src>
          )}
          <Src src={{ file, json: "result.verdict.headline_finding", run }} block className="mt-3">
            <span className="block text-[13.5px] leading-[1.55] text-[var(--stage-ink-secondary)]">
              Model output: “{v.headline_finding}”
            </span>
          </Src>
          <Src
            src={{ file, json: "result.{prompt_tokens,cached_tokens,completion_tokens,latency_ms}", run, origin: cell.source.checkpoint }}
            block
            className="mt-3"
          >
            <span className="block font-mono-tabular text-[11.5px] text-[var(--stage-ink-muted)]">
              {cell.result.prompt_tokens.toLocaleString()} prompt tok · {cell.result.cached_tokens.toLocaleString()} cached ·{" "}
              {cell.result.completion_tokens.toLocaleString()} completion · {(cell.result.latency_ms / 1000).toFixed(1)} s
              {cell.meta.harness_dirty ? " · harness commit had uncommitted changes (+dirty)" : ""}
            </span>
          </Src>
        </>
      ) : (
        <p className="mt-3 font-mono-tabular text-[12.5px] text-[var(--stage-ink-muted)]">
          Verdict not yet returned in this recording
          {arrivesAtMs !== undefined ? ` (returns at ${fmtClock(arrivesAtMs)} on the ${arm} clock)` : ""}.
        </p>
      )}
    </div>
  );
}
