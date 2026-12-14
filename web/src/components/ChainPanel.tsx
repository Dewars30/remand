import type { LoadedCase, TraceCase, TraceCell } from "../lib/traces";
import { Src } from "./Source";

interface ChainPanelProps {
  bundle: LoadedCase["bundle"];
  bundleFile: string;
  trace: TraceCase;
  b1: { file: string; cell: TraceCell };
  c?: { file: string; cell: TraceCell };
  onOpenRecord: (index: number) => void;
}

interface SyntheticNode {
  index: number;
  recordId: string;
  layer: string;
  sourcePath: string;
  tokens: number;
  startToken: number;
  touchedByB1: boolean;
  citedByC: boolean;
}

function roleHint(sourcePath: string): string {
  const low = sourcePath.toLowerCase();
  if (low.includes("/issue/") || low.includes("/ticket/")) return "Hop 1 · Ticket / Issue";
  if (low.includes("/decisions/")) return low.includes("-2.") ? "Hop 3b · Sibling Decision" : "Hop 3 · L1 Decision";
  if (low.includes("syn-0003") || low.endsWith("03") || low.includes("decoy")) return "Decoy · Closed Draft";
  if (low.includes("/pr/")) return "Hop 2 · Merged PR";
  return "Synthetic Record";
}

export function ChainPanel({ bundle, bundleFile, trace, b1, c, onOpenRecord }: ChainPanelProps) {
  const recs = bundle.records;
  const toolTrace = b1.cell.result.tool_trace ?? [];
  const b1Touched = new Set(toolTrace.flatMap(step => step.touched_record_ids ?? []));
  const cCited = new Set(
    (c?.cell.result.verdict.evidence_triptych ?? []).map(e => e.record_id),
  );

  const chain: SyntheticNode[] = [];
  for (let i = 0; i < recs.record_id.length; i++) {
    const path = recs.source_path[i];
    if (!path.startsWith("synthetic/")) continue;
    const recordId = recs.record_id[i];
    chain.push({
      index: i,
      recordId,
      layer: bundle.layers[recs.layer[i]] ?? `L${recs.layer[i] + 1}`,
      sourcePath: path,
      tokens: recs.tokens[i],
      startToken: recs.start_token[i],
      touchedByB1: b1Touched.has(recordId),
      citedByC: cCited.has(recordId),
    });
  }

  // Only render on multi-record synthetic chains (e.g. mission_03_multihop_flip_v2, E10 missions).
  if (chain.length < 2) return null;

  const greps = toolTrace
    .map((step, traceIndex) => ({ step, traceIndex }))
    .filter(({ step }) => step.tool === "grep_bundle");
  const touchedCount = chain.filter(n => n.touchedByB1).length;
  const run = trace.run_id;
  const sFull = trace.arms_in_repeat.S_FULL;
  const b1Verdict = b1.cell.result.verdict.verdict;
  const cVerdict = c?.cell.result.verdict.verdict;

  return (
    <section
      aria-label="Decision chain vs search agent queries"
      className="rounded-[2px] border border-[var(--stage-rule-strong)] bg-[var(--stage-surface)] p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[var(--stage-rule)] pb-3">
        <div>
          <h3 className="font-display text-[1.45rem] leading-[1.1] text-[var(--stage-ink)]">
            Why keyword search missed the decision chain
          </h3>
          <p className="mt-1 text-[13.5px] leading-[1.55] text-[var(--stage-ink-secondary)]">
            One recorded run (repeat {trace.repeat}) · {trace.mission_label}. Same Savant 1.4 weights:
            {" "}B1 touched{" "}
            <span className="font-mono-tabular font-semibold text-[var(--stage-ink)]">
              {touchedCount}/{chain.length}
            </span>{" "}
            synthetic chain records and ruled{" "}
            <span className="font-mono-tabular font-semibold text-[#ff8a83]">{b1Verdict}</span>;
            {sFull && (
              <>
                {" "}Savant reading the whole record ruled{" "}
                <span className="font-mono-tabular font-semibold text-[#3ccf8e]">{sFull.verdict}</span>
                {cVerdict ? ` (Remand C: ${cVerdict})` : ""}.
              </>
            )}
          </p>
        </div>
        <span className="rounded-[2px] border border-[var(--stage-rule-strong)] px-2.5 py-1 font-mono-tabular text-[12px] text-[var(--stage-ink-muted)]">
          {greps.length} grep queries · {toolTrace.length} total tool calls
        </span>
      </div>

      <div className="mt-4 grid gap-5 lg:grid-cols-2">
        {/* Left: the actual decision chain records */}
        <div>
          <p className="font-mono-tabular text-[12px] font-semibold tracking-[0.05em] text-[var(--stage-ink-muted)] uppercase">
            Planted authority chain (click any record to inspect)
          </p>
          <ol className="mt-2.5 space-y-2">
            {chain.map(node => (
              <li key={node.recordId}>
                <button
                  type="button"
                  onClick={() => onOpenRecord(node.index)}
                  className="flex w-full cursor-pointer items-start justify-between gap-3 rounded-[2px] border border-[var(--stage-rule)] bg-[var(--stage-bg)] px-3 py-2.5 text-left transition-colors hover:border-[var(--stage-ink-muted)]"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Src src={{ file: bundleFile, json: `records.record_id[${node.index}]`, run, origin: bundle.source.file }}>
                        <span className="font-mono-tabular text-[13px] font-semibold text-[var(--stage-ink)]">
                          {node.recordId}
                        </span>
                      </Src>
                      <span className="font-mono-tabular text-[12px] text-[#7b9bff]">{node.layer}</span>
                      <span className="text-[12.5px] text-[var(--stage-ink-secondary)]">
                        {roleHint(node.sourcePath)}
                      </span>
                    </div>
                    <p className="mt-1 truncate font-mono-tabular text-[12.5px] text-[var(--stage-ink-muted)]">
                      {node.sourcePath} · {node.tokens.toLocaleString()} tok @ {node.startToken.toLocaleString()}
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-col items-end gap-1 font-mono-tabular text-[11.5px]">
                    <span
                      className={
                        node.touchedByB1
                          ? "rounded-[2px] border border-[#f5c518]/40 bg-[#f5c518]/10 px-1.5 py-0.5 text-[#f5c518]"
                          : "rounded-[2px] border border-[#ff6b63]/40 bg-[#ff6b63]/10 px-1.5 py-0.5 text-[#ff8a83]"
                      }
                    >
                      {node.touchedByB1 ? "B1 touched" : "B1 missed"}
                    </span>
                    {node.citedByC && (
                      <span className="rounded-[2px] border border-[#3ccf8e]/40 bg-[#3ccf8e]/10 px-1.5 py-0.5 text-[#3ccf8e]">
                        C cited
                      </span>
                    )}
                  </div>
                </button>
              </li>
            ))}
          </ol>
        </div>

        {/* Right: B1's actual grep queries from tool_trace */}
        <div>
          <p className="font-mono-tabular text-[12px] font-semibold tracking-[0.05em] text-[var(--stage-ink-muted)] uppercase">
            B1 search agent's actual grep queries (96K rolling window)
          </p>
          {greps.length === 0 ? (
            <p className="mt-2.5 font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
              No grep_bundle calls recorded in this repeat.
            </p>
          ) : (
            <ol className="mt-2.5 space-y-1.5">
              {greps.map(({ step, traceIndex }, idx) => {
                const pattern = String(step.args?.pattern ?? "");
                const layer = String(step.args?.layer ?? "ALL");
                const hitIds = step.touched_record_ids ?? [];
                const hitChain = hitIds.filter(id => chain.some(n => n.recordId === id));
                return (
                  <li
                    key={traceIndex}
                    className="rounded-[2px] border border-[var(--stage-rule)] bg-[var(--stage-bg)] px-3 py-2 font-mono-tabular text-[12.5px]"
                  >
                    <Src src={{ file: b1.file, json: `result.tool_trace[${traceIndex}]`, run }} block>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[var(--stage-ink-muted)]">
                          #{idx + 1} · turn {step.turn} · {layer}
                        </span>
                        <span className={hitChain.length ? "text-[#f5c518]" : "text-[#ff8a83]"}>
                          {hitIds.length} hit{hitIds.length === 1 ? "" : "s"} ·{" "}
                          {hitChain.length ? `hit ${hitChain.join(", ")}` : "0 chain hits"}
                        </span>
                      </div>
                      <code className="mt-1 block break-all text-[12.5px] text-[var(--stage-ink)]">
                        /{pattern}/i
                      </code>
                    </Src>
                  </li>
                );
              })}
            </ol>
          )}
        </div>
      </div>
    </section>
  );
}
