import { X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { claims } from "../lib/claims";
import { usePlayback } from "../lib/playback";
import { rovingKeyDown } from "../lib/roving";
import {
  buildTimeline,
  fmtClock,
  loadCase,
  type B1Touch,
  type LoadedCase,
  type SourceRef,
  type TraceCase,
  type TraceCell,
  type TraceIndex,
  PREVIEW_CAP,
} from "../lib/traces";
import type { ReplayReceipt } from "../types/mission";
import { ChainPanel, type ChainReach } from "./ChainPanel";
import { ContextMap, MapLegend, RecordFinder, type LitRange } from "./ContextMap";
import { RunTimeline } from "./RunTimeline";
import { SnapPanel } from "./SnapPanel";
import { Src, SourceModeContext, SourceToggle } from "./Source";
import { VerdictCard } from "./VerdictCard";

interface Props {
  index: TraceIndex;
  caseIds: string[];
  armDescriptions: Record<string, string>;
  replay?: { receipt: ReplayReceipt; file: string; missionId: string };
  // Said in the replay row when this surface has no receipt for the case.
  noReplayNote?: string;
  onInspectFullRecord?: (recordId: string) => void;
  heading: string;
  // The research gallery shows outcomes (tab names, selection rules, every arm's answer)
  // up front and says so. Elsewhere outcomes appear only as each verdict arrives.
  gallery?: boolean;
  // Deep link (#/runs/<case_id>): preselect this case when it is in caseIds.
  initialCaseId?: string;
}

function citations(cell: TraceCell, file: string): { recordId: string; src: SourceRef }[] {
  const run = cell.meta.run_id;
  const out = cell.result.verdict.evidence_triptych.map((e, i) => ({
    recordId: e.record_id,
    src: { file, json: `result.verdict.evidence_triptych[${i}].record_id`, run },
  }));
  const div = cell.result.verdict.divergence_turn;
  if (div?.record_id && !out.some(c => c.recordId === div.record_id)) {
    out.push({ recordId: div.record_id, src: { file, json: "result.verdict.divergence_turn.record_id", run } });
  }
  return out;
}

const MATCH_LABEL: Record<string, string> = {
  exact: "exact (the text appears word for word in the record)",
  whitespace: "whitespace-normalized (same words; spacing differs)",
  none: "no contiguous match (edited, elided, or not from this record)",
  no_record: "the cited record is not in this bundle",
};

function CaseTabs({ cases, active, onSelect }: { cases: TraceCase[]; active: string; onSelect: (id: string) => void }) {
  if (cases.length < 2) return null;
  return (
    <div
      role="tablist"
      aria-label="Recorded cases"
      onKeyDown={e => rovingKeyDown(e, cases.filter(c => c.status === "ok").map(c => c.case_id), active, onSelect)}
      className="flex flex-wrap gap-2"
    >
      {cases.map(c => (
        <button
          key={c.case_id}
          type="button"
          role="tab"
          aria-selected={c.case_id === active}
          tabIndex={c.case_id === active ? 0 : -1}
          disabled={c.status !== "ok"}
          onClick={() => onSelect(c.case_id)}
          className={`cursor-pointer rounded-[2px] border px-3 py-2 text-left text-[13px] disabled:cursor-not-allowed disabled:opacity-50 ${
            c.case_id === active
              ? "border-[var(--stage-ink)] bg-[var(--stage-ink)] text-[var(--stage-bg)]"
              : "border-[var(--stage-rule-strong)] text-[var(--stage-ink-secondary)] hover:text-[var(--stage-ink)]"
          }`}
        >
          <span
            className="mr-2 inline-block h-2 w-2"
            style={{ backgroundColor: c.outcome === "loss" ? "var(--subq-vermilion)" : "var(--subq-emerald)" }}
          />
          {c.title}
          <span className="ml-2 font-mono-tabular text-[13px] opacity-75">{c.outcome}</span>
        </button>
      ))}
    </div>
  );
}

function B1TouchList({ touches, file, run }: { touches: B1Touch[]; file: string; run: string }) {
  if (!touches.length) {
    return (
      <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
        No search tool calls yet in this recording.
      </p>
    );
  }
  return (
    <details className="text-[13px]">
      <summary className="cursor-pointer font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
        {touches.length} tool calls so far · saved preview per call (up to {PREVIEW_CAP} characters; the full output went to the model, its length was not logged)
      </summary>
      <ol className="mt-2 max-h-[220px] space-y-1 overflow-auto pr-2 font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
        {touches.map(x => (
          <li key={x.traceIndex}>
            <Src src={{ file, json: `result.tool_trace[${x.traceIndex}].{tool,touched_record_ids,output_preview}`, run }}>
              <span>
                turn {x.turn} · {x.tool} · preview {x.previewChars.toLocaleString()} chars saved{x.atCap ? " (at the cap, full length not logged)" : ""} · {x.recordIds.length ? x.recordIds.join(", ") : x.tool === "list_records" ? "metadata listing" : "no record IDs"}
              </span>
            </Src>
          </li>
        ))}
      </ol>
    </details>
  );
}

// A stable empty range: a new array every frame would redraw the canvas without any change.
const NO_RANGES: LitRange[] = [];

export function RunStage({ index, caseIds, armDescriptions, replay, noReplayNote, onInspectFullRecord, heading, gallery = false, initialCaseId }: Props) {
  const cases = useMemo(
    () => caseIds.flatMap(id => index.cases.filter(c => c.case_id === id)),
    [index, caseIds],
  );
  const [activeId, setActiveId] = useState(
    cases.find(c => c.case_id === initialCaseId && c.status === "ok")?.case_id ??
      cases.find(c => c.status === "ok")?.case_id ??
      "",
  );
  const [loaded, setLoaded] = useState<LoadedCase | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [attempt, setAttempt] = useState(0);
  const [sourceMode, setSourceMode] = useState(false);
  const [openRecord, setOpenRecord] = useState<number | null>(null);
  // Opening a record moves focus into its detail; closing returns it to whatever opened it.
  const detailRef = useRef<HTMLDivElement | null>(null);
  const returnTo = useRef<HTMLElement | null>(null);
  const openRec = useCallback((i: number) => {
    const a = document.activeElement;
    returnTo.current = a instanceof HTMLElement && a !== document.body ? a : null;
    setOpenRecord(i);
  }, []);
  const closeRec = useCallback(() => {
    setOpenRecord(null);
    returnTo.current?.focus();
    returnTo.current = null;
  }, []);
  useEffect(() => {
    if (openRecord !== null) detailRef.current?.focus();
  }, [openRecord]);
  const active = cases.find(c => c.case_id === activeId);

  useEffect(() => {
    if (!active || active.status !== "ok") return;
    let alive = true;
    setOpenRecord(null);
    setErrors(prev => {
      const { [active.case_id]: _drop, ...rest } = prev;
      return rest;
    });
    loadCase(active)
      .then(l => alive && setLoaded(l))
      .catch((e: unknown) => {
        if (alive) setErrors(prev => ({ ...prev, [active.case_id]: e instanceof Error ? e.message : String(e) }));
      });
    return () => {
      alive = false;
    };
  }, [active, attempt]);
  const error = active ? errors[active.case_id] : undefined;

  const chainReach = useMemo((): ChainReach | undefined => {
    if (!active || active.cells.length > 0) return undefined;
    const cells = claims.prereg.part5?.b1_chain_reach?.cells ?? [];
    const hit = cells.find(c => c.mission_id === active.mission_id && c.repeat === active.repeat);
    if (!hit) return undefined;
    const touchedRoles: Record<string, boolean> = {};
    for (const [role, hitRole] of Object.entries(hit.touched_roles)) {
      if (typeof hitRole === "boolean") touchedRoles[role] = hitRole;
    }
    return {
      toolCalls: hit.tool_calls,
      touchedRoles,
      source: "data/public/analysis/prereg/prereg5-e10/part5.json",
    };
  }, [active]);

  const model = useMemo(() => (loaded ? buildTimeline(loaded) : null), [loaded]);
  const playback = usePlayback(model?.durationMs ?? 0);
  const t = playback.t;

  // Map inputs change only when a recorded event is crossed, never per frame.
  const savantSent = model?.savantSentMs !== undefined && t >= model.savantSentMs;
  const savantDone = model?.savantDoneMs !== undefined && t >= model.savantDoneMs;
  const snapSent = model?.snapSentMs !== undefined && t >= model.snapSentMs;
  const snapDone = model?.snapDoneMs !== undefined && t >= model.snapDoneMs;
  const b1Done = model?.b1DoneMs !== undefined && t >= model.b1DoneMs;
  const touchesSoFar = model ? model.b1Touches.filter(x => x.atMs <= t).length : 0;
  const snapOnly = Boolean(loaded?.cells.C?.cell.result.snap_triage?.variant === "trace_only" && snapSent && !savantSent);

  const recordIndex = useMemo(
    () => new Map((loaded?.bundle.records.record_id ?? []).map((id, i) => [id, i] as const)),
    [loaded],
  );
  const layerRange = useCallback(
    (layers: number[]): LitRange[] => {
      const recs = loaded?.bundle.records;
      if (!recs) return [];
      return recs.layer.flatMap((l, i) =>
        layers.includes(l) ? [{ start: recs.start_token[i], end: recs.start_token[i] + recs.tokens[i] }] : [],
      );
    },
    [loaded],
  );
  const snapInput = useMemo(() => (snapOnly ? layerRange([2, 3]) : undefined), [snapOnly, layerRange]);
  // B1 received the whole handoff (L4) in its first prompt, so it is lit from t = 0.
  const b1Handoff = useMemo(() => layerRange([3]), [layerRange]);
  const b1Markers = useMemo(() => {
    const out = new Set<number>();
    for (const touch of model?.b1Touches.slice(0, touchesSoFar) ?? []) {
      for (const id of touch.recordIds) {
        const i = recordIndex.get(id);
        if (i !== undefined) out.add(i);
      }
    }
    return [...out];
  }, [model, touchesSoFar, recordIndex]);
  const cited = useMemo(
    () => (loaded?.cells.C && savantDone ? citations(loaded.cells.C.cell, loaded.cells.C.file) : []),
    [loaded, savantDone],
  );
  const citedB1 = useMemo(
    () => (loaded?.cells.B1 && b1Done ? citations(loaded.cells.B1.cell, loaded.cells.B1.file) : []),
    [loaded, b1Done],
  );

  const tabs = (
    <>
      <CaseTabs cases={cases} active={active?.case_id ?? ""} onSelect={setActiveId} />
      {gallery && cases.length > 1 && (
        <p className="text-[13px] text-[var(--stage-ink-muted)]">
          Research gallery: each tab names its outcome, and wins and losses are shown on purpose.
        </p>
      )}
    </>
  );
  if (error || !active || !loaded || !model || loaded.trace.case_id !== active.case_id) {
    return (
      <div className="space-y-4">
        <h2 className="font-display text-[clamp(1.9rem,3.2vw,2.8rem)] leading-[1.05] text-[var(--stage-ink)]">{heading}</h2>
        {tabs}
        <div role="status" className="rounded-[2px] border border-[var(--stage-rule)] p-4 font-mono-tabular text-[13px]">
          {error ? (
            <span className="text-[#ff8a83]">
              This case's trace failed to load: {error}{" "}
              <button type="button" onClick={() => setAttempt(n => n + 1)} className="ml-2 cursor-pointer underline underline-offset-4">
                Retry
              </button>
            </span>
          ) : (
            <span className="text-[var(--stage-ink-muted)]">Loading recorded trace…</span>
          )}
        </div>
      </div>
    );
  }

  const C = loaded.cells.C;
  const B1 = loaded.cells.B1;
  const bundle = loaded.bundle;
  const run = active.run_id;
  const recs = bundle.records;
  const turnsSoFar = model.events.filter(e => e.kind === "b1_tools" && e.startMs <= t).length;
  const turnsTotal = model.events.filter(e => e.kind === "b1_tools").length;

  const open = openRecord !== null ? openRecord : null;
  const openId = open !== null ? recs.record_id[open] : null;
  const arrived: Record<string, boolean> = { C: savantDone, B1: b1Done };
  const citing = openId
    ? Object.entries(loaded.cells)
        .filter(([arm]) => arrived[arm])
        .flatMap(([arm, { file, cell }]) => {
          const v = cell.result.verdict;
          const rows = v.evidence_triptych
            .map((e, i) => ({ arm, file, e, i, run: cell.meta.run_id }))
            .filter(x => x.e.record_id === openId);
          const divergence = v.divergence_turn?.record_id === openId && !rows.length
            ? [{ arm, file, run: cell.meta.run_id }]
            : [];
          return [...rows.map(r => ({ ...r, divergence: false as const })), ...divergence.map(d => ({ ...d, divergence: true as const }))];
        })
    : [];
  const bundleFile = active.bundle_file;
  const replayHere = replay && replay.missionId === active.mission_id ? replay : undefined;

  return (
    <SourceModeContext.Provider value={sourceMode}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="font-display text-[clamp(1.9rem,3.2vw,2.8rem)] leading-[1.05] text-[var(--stage-ink)]">{heading}</h2>
            <p className="mt-2 font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
              {active.mission_id} · {active.mission_label} · run {active.run_id} · repeat {active.repeat}
              {active.fallback ? " · fallback rule" : ""}
            </p>
          </div>
          <SourceToggle on={sourceMode} onChange={setSourceMode} />
        </div>

        {tabs}
        {gallery && active.kind === "featured" && (
          <Src src={{ file: "index.json", json: `cases[case_id=${active.case_id}].rule`, run }} block>
            <span className="block max-w-[90ch] text-[13px] leading-[1.6] text-[var(--stage-ink-secondary)]">
              Selection rule: {active.rule}
            </span>
          </Src>
        )}

        {model.clocks.length > 0 ? (
          <RunTimeline
            model={model}
            playback={playback}
            runId={run}
            noReplayNote={noReplayNote}
            replay={replayHere ? { receipt: replayHere.receipt, file: `data/public/missions/${replayHere.missionId}/replay_receipt.json` } : undefined}
          />
        ) : (
          <p className="max-w-[70ch] text-[14px] leading-[1.55] text-[var(--stage-ink-secondary)]">
            Call-by-call playback for this repeat is not in the public trace files. The checkpoints are in gitignored
            data/raw. Verdicts below are from data/public/eval_results.json
            {active.prompt_tokens
              ? ` (S_FULL ${active.prompt_tokens.S_FULL?.toLocaleString() ?? "n/a"} prompt tokens, C ${active.prompt_tokens.C?.toLocaleString() ?? "n/a"}, B1 ${active.prompt_tokens.B1?.toLocaleString() ?? "n/a"}, A ${active.prompt_tokens.A?.toLocaleString() ?? "n/a"})`
              : ""}
            .
          </p>
        )}

        {gallery && (B1 || chainReach) && (
          <ChainPanel
            bundle={bundle}
            bundleFile={bundleFile}
            trace={active}
            b1={B1}
            c={C}
            reach={chainReach}
            onOpenRecord={openRec}
          />
        )}

        <div className="rounded-[2px] border border-[var(--stage-rule)] bg-[var(--stage-surface)] p-4 sm:p-5">
          <MapLegend bundle={bundle} bundleFile={bundleFile} />
          <div className="mt-4 space-y-6">
            {C && (
              <ContextMap
                bundle={bundle}
                bundleFile={bundleFile}
                run={run}
                title="C · Savant 1.4, one request over the whole bundle"
                caption={
                  savantSent
                    ? `request sent at ${fmtClock(model.savantSentMs ?? 0)} · ${C.cell.result.prompt_tokens.toLocaleString()} prompt tokens at once`
                    : snapInput && !snapDone
                      ? `Snap 1.3 call in flight · its input, L3+L4, at half strength`
                      : snapInput
                        ? `Snap 1.3 returned at ${fmtClock(model.snapDoneMs ?? 0)} (its input L3+L4 at half strength) · Savant request sent at ${fmtClock(model.savantSentMs ?? 0)}`
                        : `Savant request not yet sent (sent at ${fmtClock(model.savantSentMs ?? 0)})`
                }
                lit={savantSent ? "all" : NO_RANGES}
                partial={snapInput}
                cited={cited}
                onOpenRecord={openRec}
              />
            )}
            {B1 && (
              <>
                <ContextMap
                  bundle={bundle}
                  bundleFile={bundleFile}
                  run={run}
                  title="B1 · record the search agent's tool hit (the full tool output was sent to the model but not logged; preview saved, up to 360 characters)"
                  caption={`handoff in its first prompt (lit) · ${b1Markers.length} records touched (markers) · tool turn ${turnsSoFar} of ${turnsTotal} · times inferred`}
                  lit={b1Handoff}
                  markers={b1Markers}
                  cited={citedB1}
                  onOpenRecord={openRec}
                />
                <B1TouchList touches={model.b1Touches.slice(0, touchesSoFar)} file={B1.file} run={run} />
              </>
            )}
          </div>
          <RecordFinder bundle={bundle} onOpenRecord={openRec} />
          {open !== null && openId && (
            <div
              ref={detailRef}
              tabIndex={-1}
              role="dialog"
              aria-label={`Record ${openId}`}
              onKeyDown={e => e.key === "Escape" && closeRec()}
              className="mt-5 rounded-[2px] border outline-none focus-visible:border-[var(--stage-ink)] border-[var(--stage-rule-strong)] bg-[var(--stage-bg)] p-4">
              <div className="flex items-start justify-between gap-3">
                <Src src={{ file: bundleFile, json: `records[*][${open}]`, run, origin: bundle.source.file }}>
                  <span className="font-mono-tabular text-[13px] text-[var(--stage-ink)]">
                    {openId} · {bundle.layers[recs.layer[open]]} · {recs.source_path[open]} · {recs.tokens[open].toLocaleString()} tok @{" "}
                    {recs.start_token[open].toLocaleString()}
                  </span>
                </Src>
                <button type="button" aria-label="Close record" onClick={closeRec} className="cursor-pointer p-1 text-[var(--stage-ink-muted)] hover:text-[var(--stage-ink)]">
                  <X className="h-4 w-4" />
                </button>
              </div>
              {citing.length ? (
                <ul className="mt-3 space-y-3">
                  {citing.map(c =>
                    c.divergence ? (
                      <li key={`${c.arm}-div`}>
                        <Src src={{ file: c.file, json: "result.verdict.divergence_turn.record_id", run: c.run }} block>
                          <span className="block text-[13px] text-[var(--stage-ink-secondary)]">
                            Named by {c.arm} as the turn where the agent diverged.
                          </span>
                        </Src>
                      </li>
                    ) : (
                      <li key={`${c.arm}-${c.i}`}>
                        <Src src={{ file: c.file, json: `result.verdict.evidence_triptych[${c.i}]`, run: c.run }} block>
                          <span className="block text-[13px] text-[var(--stage-ink-secondary)]">
                            Cited by {c.arm} as {c.e.slot}: {c.e.claim}
                          </span>
                          <span className="mt-1 block border-l-2 border-[var(--stage-rule-strong)] pl-3 font-mono-tabular text-[13px] whitespace-pre-wrap text-[var(--stage-ink)]">
                            {c.e.verbatim_excerpt}
                          </span>
                          <span className="mt-1 block font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
                            quoted by the model · match: {MATCH_LABEL[c.e.excerpt_match ?? "none"]}
                          </span>
                        </Src>
                      </li>
                    ),
                  )}
                </ul>
              ) : (
                <p className="mt-2 text-[13px] text-[var(--stage-ink-muted)]">
                  {savantDone && b1Done ? "Not cited by either verdict in this recording." : "Not cited by any verdict that has arrived so far."}
                </p>
              )}
              {onInspectFullRecord && (
                <button
                  type="button"
                  onClick={() => onInspectFullRecord(openId)}
                  className="mt-3 cursor-pointer text-[13px] text-[var(--stage-ink)] underline underline-offset-4"
                >
                  Open the full record text, if published
                </button>
              )}
            </div>
          )}
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          {C && (
            <VerdictCard arm="C" armDescription={armDescriptions.C} cell={C.cell} file={C.file} arrived={savantDone} arrivesAtMs={model.savantDoneMs} />
          )}
          {B1 && (
            <VerdictCard arm="B1" armDescription={armDescriptions.B1} cell={B1.cell} file={B1.file} arrived={b1Done} arrivesAtMs={model.b1DoneMs} />
          )}
        </div>
        {gallery && active.kind === "featured" && (
          <Src src={{ file: "index.json", json: `cases[case_id=${active.case_id}].arms_in_repeat`, run }} block>
            <span className="block font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
              Every arm in this repeat:{" "}
              {Object.entries(active.arms_in_repeat)
                .map(([arm, r]) => `${arm} ${r.verdict ?? r.status} ${r.status === "ok" ? (r.correct ? "✓" : "✗") : ""}`)
                .join(" · ")}
            </span>
          </Src>
        )}

        {C?.cell.result.snap_triage && (
          <SnapPanel snap={C.cell.result.snap_triage} file={C.file} run={run} arrived={snapDone} arrivesAtMs={model.snapDoneMs} />
        )}
      </div>
    </SourceModeContext.Provider>
  );
}
