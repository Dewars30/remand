import type { LoadedCase, TraceCase, TraceCell } from "../lib/traces";
import { Src } from "./Source";

export interface ChainReach {
  toolCalls: number;
  touchedRoles: Record<string, boolean>;
  source: string;
}

interface ChainPanelProps {
  bundle: LoadedCase["bundle"];
  bundleFile: string;
  trace: TraceCase;
  b1?: { file: string; cell: TraceCell };
  c?: { file: string; cell: TraceCell };
  reach?: ChainReach;
  onOpenRecord: (index: number) => void;
}

const ROLE_BY_RANK: Record<number, string> = {
  1: "hop1",
  2: "hop2",
  3: "hop3",
  4: "hop3_contradict",
  5: "decoy",
};

interface SyntheticNode {
  index: number;
  recordId: string;
  layer: string;
  sourcePath: string;
  tokens: number;
  startToken: number;
  touchedByB1: boolean;
  b1Known: boolean;
  citedByC: boolean;
}

function roleMeta(sourcePath: string): { label: string; rank: number; stepTag: string } {
  const low = sourcePath.toLowerCase();
  if (low.includes("/issue/") || low.includes("/ticket/")) {
    return { label: "Hop 1 · Ticket / Issue", rank: 1, stepTag: "01" };
  }
  if (low.includes("syn-0003") || low.endsWith("03") || low.includes("decoy")) {
    return { label: "Decoy · Closed Draft", rank: 5, stepTag: "×" };
  }
  if (low.includes("/pr/")) {
    return { label: "Hop 2 · Merged PR", rank: 2, stepTag: "02" };
  }
  if (low.includes("/decisions/")) {
    return low.includes("-2.")
      ? { label: "Hop 3b · Sibling Decision", rank: 4, stepTag: "3B" }
      : { label: "Hop 3 · L1 Decision", rank: 3, stepTag: "03" };
  }
  return { label: "Synthetic Record", rank: 6, stepTag: "·" };
}

function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M tok`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}K tok`;
  return `${n} tok`;
}

export function ChainPanel({ bundle, bundleFile, trace, b1, c, reach, onOpenRecord }: ChainPanelProps) {
  const recs = bundle.records;
  const toolTrace = b1?.cell.result.tool_trace ?? [];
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
      touchedByB1: b1
        ? b1Touched.has(recordId)
        : Boolean(reach?.touchedRoles[ROLE_BY_RANK[roleMeta(path).rank]]),
      b1Known: Boolean(b1) || Boolean(reach && ROLE_BY_RANK[roleMeta(path).rank] in reach.touchedRoles),
      citedByC: cCited.has(recordId),
    });
  }

  // Order causally (Hop 1 -> Hop 2 -> Hop 3 -> Hop 3b -> Decoy) instead of raw bundle offset.
  chain.sort((a, b) => roleMeta(a.sourcePath).rank - roleMeta(b.sourcePath).rank || a.index - b.index);

  // Only render on multi-record synthetic chains (e.g. mission_03_multihop_flip_v2, E10 missions).
  if (chain.length < 2) return null;

  const greps = toolTrace
    .map((step, traceIndex) => ({ step, traceIndex }))
    .filter(({ step }) => step.tool === "grep_bundle");
  const touchedCount = chain.filter(n => n.touchedByB1).length;
  const run = trace.run_id;
  const sFull = trace.arms_in_repeat.S_FULL;
  const b1Verdict = b1?.cell.result.verdict.verdict ?? trace.arms_in_repeat.B1?.verdict ?? undefined;
  const b1Correct = b1 ? b1Verdict === trace.ground_truth : trace.arms_in_repeat.B1?.correct;
  const cVerdict = c?.cell.result.verdict.verdict;
  const cCorrect = cVerdict === trace.ground_truth;
  const totalBundleTokens = recs.tokens.reduce((acc, t) => acc + t, 0);
  const verdictTone = (verdict: string | undefined, correct: boolean | undefined) => {
    if (correct) return "var(--verdict-real-stage)";
    if (verdict === "HOLD" && trace.ground_truth === "ABSTAIN") return "var(--cite-stage)";
    return "var(--verdict-fake-stage)";
  };

  return (
    <section
      aria-label="Decision chain vs search agent queries"
      className="remand-reveal rounded-[2px] border border-[var(--stage-rule-strong)] bg-[var(--stage-surface)] p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[var(--stage-rule)] pb-3">
        <div>
          <h3 className="font-display text-[1.45rem] leading-[1.1] text-[var(--stage-ink)]">
            Which records did the search agent find?
          </h3>
          <p className="mt-1 text-[13.5px] leading-[1.55] text-[var(--stage-ink-secondary)]">
            In repeat {trace.repeat} of {trace.mission_label}, the search agent (B1) opened or matched{" "}
            <span className="font-mono-tabular font-semibold text-[var(--stage-ink)]">
              {touchedCount}/{chain.length}
            </span>{" "}
            synthetic chain records and ruled{" "}
            <span className="font-mono-tabular font-semibold" style={{ color: verdictTone(b1Verdict, b1Correct) }}>
              {b1Verdict}
            </span>.
            {sFull && (
              <>
                {" "}The same Savant model reading the whole record ruled{" "}
                <span className="font-mono-tabular font-semibold" style={{ color: verdictTone(sFull.verdict ?? undefined, sFull.correct ?? undefined) }}>
                  {sFull.verdict}
                </span>
                {cVerdict && (
                  <>
                    {" "}(Remand C:{" "}
                    <span className="font-mono-tabular font-semibold" style={{ color: verdictTone(cVerdict, cCorrect) }}>
                      {cVerdict}
                    </span>
                    )
                  </>
                )}
                .
              </>
            )}
          </p>
        </div>
        {trace.mission_id.startsWith("e10_") && (
          <p className="text-[13.5px] leading-[1.55] text-[var(--stage-ink-secondary)]">
            In this experiment, the number and status of the fictional decisions also give away the answer.
            The recording shows which records the search agent reached. How Savant chose its answer remains open.
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-[2px] border border-[var(--stage-rule-strong)] px-2.5 py-1 font-mono-tabular text-[12px] text-[var(--stage-ink-muted)]">
            {formatTokens(totalBundleTokens)}
            {reach && !b1
              ? ` · chain-reach audit: ${reach.toolCalls} tool calls`
              : ` · ${greps.length} grep queries · ${toolTrace.length} tool calls`}
          </span>
          {trace.mission_id.startsWith("e10_") && (
            <a
              href="https://github.com/Dewars30/remand/blob/main/experiments/e10_records.json"
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-[2px] border border-[var(--stage-rule-strong)] px-2.5 py-1 font-mono-tabular text-[12px] text-[var(--arm-remand-stage)] underline-offset-4 transition-colors hover:border-[var(--arm-remand-stage)] hover:underline"
            >
              Read planted E10 text (GitHub) ↗
            </a>
          )}
        </div>
      </div>

      <div className="mt-4 grid gap-5 lg:grid-cols-2">
        {/* Left: the actual decision chain records in causal hop order */}
        <div className="min-w-0">
          <p className="font-mono-tabular text-[12px] font-semibold tracking-[0.05em] text-[var(--stage-ink-muted)] uppercase">
            Planted authority chain (causal hop order · click to inspect)
          </p>
          <ol className="relative mt-2.5 space-y-2 before:absolute before:top-3 before:bottom-3 before:left-[18px] before:w-px before:bg-[var(--stage-rule)]">
            {chain.map(node => {
              const meta = roleMeta(node.sourcePath);
              const isDecoy = meta.rank === 5;
              return (
                <li key={node.recordId} className="relative pl-9">
                  <span
                    aria-hidden
                    className="absolute top-3 left-0 flex h-[22px] w-[36px] items-center justify-center rounded-[2px] border font-mono-tabular text-[11px] font-semibold"
                    style={{
                      borderColor: isDecoy ? "var(--stage-rule-strong)" : "var(--arm-remand-stage)",
                      backgroundColor: "var(--stage-bg)",
                      color: isDecoy ? "var(--stage-ink-muted)" : "var(--arm-remand-stage)",
                    }}
                  >
                    {meta.stepTag}
                  </span>
                  <button
                    type="button"
                    onClick={() => onOpenRecord(node.index)}
                    className="flex w-full cursor-pointer items-start justify-between gap-3 rounded-[2px] border border-[var(--stage-rule)] bg-[var(--stage-bg)] px-3 py-2.5 text-left transition-colors duration-150 hover:border-[var(--stage-ink-muted)] hover:bg-[var(--stage-surface-hover)]"
                  >
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <Src src={{ file: bundleFile, json: `records.record_id[${node.index}]`, run, origin: bundle.source.file }}>
                          <span className="font-mono-tabular text-[13px] font-semibold text-[var(--stage-ink)]">
                            {node.recordId}
                          </span>
                        </Src>
                        <span className="font-mono-tabular text-[12px]" style={{ color: "var(--arm-remand-stage)" }}>
                          {node.layer}
                        </span>
                        <span className="text-[12.5px] text-[var(--stage-ink-secondary)]">
                          {meta.label}
                        </span>
                      </div>
                      <p className="mt-1 truncate font-mono-tabular text-[12.5px] text-[var(--stage-ink-muted)]">
                        {node.sourcePath} · {node.tokens.toLocaleString()} tok @ {node.startToken.toLocaleString()}
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1 font-mono-tabular text-[11.5px]">
                      {node.b1Known && (
                      <span
                        className="rounded-[2px] border px-1.5 py-0.5"
                        style={
                          node.touchedByB1
                            ? {
                                borderColor: "color-mix(in srgb, var(--cite-stage) 42%, transparent)",
                                backgroundColor: "color-mix(in srgb, var(--cite-stage) 11%, transparent)",
                                color: "var(--cite-stage)",
                              }
                            : {
                                borderColor: "color-mix(in srgb, var(--verdict-fake-stage) 42%, transparent)",
                                backgroundColor: "color-mix(in srgb, var(--verdict-fake-stage) 11%, transparent)",
                                color: "var(--verdict-fake-stage)",
                              }
                        }
                      >
                        {node.touchedByB1 ? "B1 touched" : "B1 missed"}
                      </span>
                      )}
                      {node.citedByC && (
                        <span
                          className="rounded-[2px] border px-1.5 py-0.5"
                          style={{
                            borderColor: "color-mix(in srgb, var(--verdict-real-stage) 42%, transparent)",
                            backgroundColor: "color-mix(in srgb, var(--verdict-real-stage) 11%, transparent)",
                            color: "var(--verdict-real-stage)",
                          }}
                        >
                          C cited
                        </span>
                      )}
                    </div>
                  </button>
                </li>
              );
            })}
          </ol>
        </div>

        {/* Right: B1's actual grep queries from tool_trace */}
        <div className="min-w-0">
          <p className="font-mono-tabular text-[12px] font-semibold tracking-[0.05em] text-[var(--stage-ink-muted)] uppercase">
            B1 search agent's actual grep queries (96K rolling window)
          </p>
          {!b1 && reach ? (
            <p className="mt-2.5 text-[13px] leading-[1.55] text-[var(--stage-ink-secondary)]">
              The grep query text is not in this public export (the checkpoint is in gitignored data/raw). The
              chain-reach audit in {reach.source} records {reach.toolCalls} tool calls on this repeat, and which
              planted hops those calls touched.
            </p>
          ) : !b1 || greps.length === 0 ? (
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
                        <span style={{ color: hitChain.length ? "var(--cite-stage)" : "var(--verdict-fake-stage)" }}>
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
