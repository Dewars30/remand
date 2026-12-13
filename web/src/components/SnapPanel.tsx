import { fmtClock, type SnapTriage } from "../lib/traces";
import { Src } from "./Source";

// Bars from the cell's real snap_triage values. No smoothing, no invented variance:
// if Snap returned the same numbers for two missions, they render the same.

interface Props {
  snap: SnapTriage;
  file: string;
  run: string;
  arrived: boolean;
  arrivesAtMs?: number;
}

function Bars({
  title,
  entries,
  path,
  file,
  run,
  highlight,
}: {
  title: string;
  entries: [string, number][];
  path: (key: string, i: number) => string;
  file: string;
  run: string;
  highlight?: string;
}) {
  return (
    <div>
      <p className="text-[12.5px] font-semibold text-[var(--stage-ink)]">{title}</p>
      <ul className="mt-2 space-y-1">
        {entries.map(([key, p], i) => (
          <li key={key}>
            <Src src={{ file, json: path(key, i), run }} block>
              <span className="grid grid-cols-[minmax(0,1fr)_64px] items-center gap-3 text-[12px]">
                <span className="min-w-0">
                  <span
                    className={`block truncate font-mono-tabular ${key === highlight ? "text-[var(--stage-ink)]" : "text-[var(--stage-ink-secondary)]"}`}
                  >
                    {key}
                  </span>
                  <span className="mt-0.5 block h-1.5 bg-[var(--stage-rule)]">
                    <span
                      className="block h-full"
                      style={{
                        width: `${Math.max(0, Math.min(1, p)) * 100}%`,
                        backgroundColor: key === highlight ? "var(--subq-vermilion)" : "var(--stage-ink-secondary)",
                      }}
                    />
                  </span>
                </span>
                <span className="text-right font-mono-tabular text-[var(--stage-ink)] tabular-nums">{p.toFixed(4)}</span>
              </span>
            </Src>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function SnapPanel({ snap, file, run, arrived, arrivesAtMs }: Props) {
  if (!arrived) {
    return (
      <div className="rounded-[2px] border border-dashed border-[var(--stage-rule-strong)] p-4 font-mono-tabular text-[12.5px] text-[var(--stage-ink-muted)]">
        Snap 1.3 response not yet returned in this recording
        {arrivesAtMs !== undefined ? ` (returns at ${fmtClock(arrivesAtMs)})` : ""}.
      </div>
    );
  }
  const hyp = Object.entries(snap.hypothesis_probabilities).sort((a, b) => b[1] - a[1]);
  const risk = Object.entries(snap.risk_probabilities);
  const noul = Object.entries(snap.noul_predicates);
  const turns = snap.turn_localization_top_k.map((h): [string, number] => [h.record_id, h.probability]);
  return (
    <div className="rounded-[2px] border border-[var(--stage-rule)] bg-[var(--stage-surface)] p-4 sm:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-[14px] font-semibold text-[var(--stage-ink)]">{snap.model} · trace triage</p>
        <Src src={{ file, json: "result.snap_triage.{input_tokens,latency_ms,total_questions_evaluated,total_options_evaluated}", run }}>
          <span className="font-mono-tabular text-[11.5px] text-[var(--stage-ink-muted)]">
            {snap.input_tokens.toLocaleString()} input tok · {snap.latency_ms.toLocaleString()} ms ·{" "}
            {snap.total_questions_evaluated} questions · {snap.total_options_evaluated} options · variant {snap.variant}
          </span>
        </Src>
      </div>
      <div className="mt-4 grid gap-6 lg:grid-cols-2">
        <Bars
          title="Hypothesis probabilities"
          entries={hyp}
          path={k => `result.snap_triage.hypothesis_probabilities.${k}`}
          file={file}
          run={run}
          highlight={snap.top_hypothesis}
        />
        <Bars
          title="Turn localization, ranked records"
          entries={turns}
          path={(_k, i) => `result.snap_triage.turn_localization_top_k[${i}].probability`}
          file={file}
          run={run}
          highlight={turns[0]?.[0]}
        />
        <Bars
          title="Release-safety predicates (noul)"
          entries={noul}
          path={k => `result.snap_triage.noul_predicates.${k}`}
          file={file}
          run={run}
        />
        <Bars
          title={`Risk score distribution (score ${snap.risk_score})`}
          entries={risk}
          path={k => `result.snap_triage.risk_probabilities["${k}"]`}
          file={file}
          run={run}
        />
      </div>
    </div>
  );
}
