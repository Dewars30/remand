import { Pause, Play, RotateCcw } from "lucide-react";
import { useContext } from "react";

import { SPEEDS, type Playback } from "../lib/playback";
import { fmtClock, fmtUtc, type TimelineEvent, type TimelineModel } from "../lib/traces";
import type { ReplayReceipt } from "../types/mission";
import { rovingKeyDown } from "../lib/roving";
import { sourceLines, Src, SourceModeContext } from "./Source";

// Lanes positioned by recorded timestamps and latencies. Each arm runs on its own
// recorded clock, aligned at its first call; the label names the real start times.

const LANE_COLOR: Record<TimelineEvent["kind"], string> = {
  snap: "var(--arm-remand-stage)",
  savant: "var(--subq-cobalt)",
  b1_call: "var(--arm-search)",
  b1_tools: "var(--arm-search-stage)",
};

interface Props {
  model: TimelineModel;
  playback: Playback;
  runId: string;
  live?: boolean;
  replay?: { receipt: ReplayReceipt; file: string };
  // What to say when no receipt is attached. Absent means this surface publishes none.
  noReplayNote?: string;
}

export function PlaybackLabel({ model, playback, runId, live }: Omit<Props, "replay" | "noReplayNote">) {
  const start = model.clocks.map(c => c.t0).sort()[0];
  const state = playback.reduced
    ? "reduced motion: static timeline"
    : playback.playing
      ? `playing at ${playback.speed}x`
      : `paused at ${playback.speed}x`;
  return (
    <p
      aria-live="polite"
      className="font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]"
      data-testid="playback-label"
    >
      {live ? "Live request" : "Recorded"} {start ? fmtUtc(start) : "—"} · run {runId} · {state}
    </p>
  );
}

export function PlaybackControls({ playback, durationMs }: { playback: Playback; durationMs: number }) {
  const { t, playing, reduced } = playback;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <button
        type="button"
        disabled={reduced}
        onClick={playing ? playback.pause : playback.play}
        aria-label={playing ? "Pause recorded playback" : "Play recorded playback"}
        className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] bg-[var(--stage-ink)] px-3.5 py-2 text-[13.5px] font-semibold text-[var(--stage-bg)] disabled:cursor-not-allowed disabled:opacity-50"
      >
        {playing ? <Pause className="h-3.5 w-3.5" /> : t >= durationMs && t > 0 && !reduced ? <RotateCcw className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
        {playing ? "Pause" : t >= durationMs && t > 0 && !reduced ? "Replay" : "Play recording"}
      </button>
      <div
        role="radiogroup"
        aria-label="Playback speed"
        onKeyDown={e => !reduced && rovingKeyDown(e, SPEEDS, playback.speed, playback.setSpeed)}
        className="inline-flex rounded-[2px] border border-[var(--stage-rule-strong)] p-0.5"
      >
        {SPEEDS.map(s => (
          <button
            key={s}
            type="button"
            role="radio"
            aria-checked={playback.speed === s}
            tabIndex={playback.speed === s ? 0 : -1}
            disabled={reduced}
            onClick={() => playback.setSpeed(s)}
            className={`cursor-pointer rounded-[2px] px-2.5 py-1 font-mono-tabular text-[13px] disabled:cursor-not-allowed ${
              playback.speed === s
                ? "bg-[var(--stage-ink)] font-semibold text-[var(--stage-bg)]"
                : "text-[var(--stage-ink-secondary)] hover:text-[var(--stage-ink)]"
            }`}
          >
            {s}x
          </button>
        ))}
      </div>
      <label className="flex min-w-[200px] flex-1 items-center gap-3 font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
        <span className="sr-only">Seek recorded time</span>
        <input
          type="range"
          min={0}
          max={Math.max(1, Math.round(durationMs))}
          step="any"
          value={Math.round(t)}
          onChange={e => {
            const v = Number(e.target.value);
            playback.seek(v >= Math.round(durationMs) ? durationMs : v);
          }}
          className="w-full accent-[var(--stage-ink)]"
        />
        <span className="shrink-0 tabular-nums">
          {fmtClock(t)} / {fmtClock(durationMs)}
        </span>
      </label>
    </div>
  );
}

function Bar({ ev, t, duration }: { ev: TimelineEvent; t: number; duration: number }) {
  if (t < ev.startMs) return null;
  const left = (ev.startMs / duration) * 100;
  const point = ev.endMs === ev.startMs;
  const shown = Math.min(t, ev.endMs) - ev.startMs;
  const width = point ? 0 : (shown / duration) * 100;
  const done = t >= ev.endMs;
  const title = `${ev.label} · ${fmtClock(ev.startMs)}${point ? "" : `–${fmtClock(ev.endMs)}`}`;
  return (
    <div
      className="absolute top-1/2 -translate-y-1/2"
      style={{ left: `${left}%`, width: point ? 3 : `max(3px, ${width}%)` }}
    >
      <Src src={ev.source} block noInline>
        <span
          aria-label={title}
          title={title}
          className={`block rounded-[1px] ${point ? "h-4 w-[3px]" : "h-3.5 w-full"}`}
          style={{ backgroundColor: LANE_COLOR[ev.kind], opacity: done || point ? 1 : 0.7 }}
        />
      </Src>
    </div>
  );
}

function SourceList({ events }: { events: TimelineEvent[] }) {
  return (
    <div className="border-t border-[var(--stage-rule)] pt-3">
      <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">Sources for the bars above</p>
      <ol className="mt-1.5 space-y-1.5 font-mono-tabular text-[13px] leading-[1.45] break-all text-[var(--stage-ink-secondary)]">
        {events.map(ev => (
          <li key={ev.id}>
            <span className="text-[var(--stage-ink)]">{ev.arm} · {ev.label}</span> · {sourceLines(ev.source).slice(0, 2).join(" ")}
          </li>
        ))}
      </ol>
    </div>
  );
}

export function RunTimeline({ model, playback, runId, live, replay, noReplayNote }: Props) {
  const { t } = playback;
  const sourceMode = useContext(SourceModeContext);
  const duration = Math.max(1, model.durationMs);
  const arms = model.clocks.map(c => c.arm);
  return (
    <div className="rounded-[2px] border border-[var(--stage-rule)] bg-[var(--stage-surface)] p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <PlaybackLabel model={model} playback={playback} runId={runId} live={live} />
        <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
          {arms.length > 1 ? "Each arm on its own recorded clock, aligned at its first call" : "One recorded clock"}
          {!live && " · ledger start times are whole seconds; latencies are measured. A dependent request is drawn no earlier than the call it waited for"}
        </p>
      </div>
      <div className="mt-3">
        <PlaybackControls playback={playback} durationMs={duration} />
      </div>
      <div className="mt-4 space-y-4">
        {arms.map(arm => {
          const clock = model.clocks.find(c => c.arm === arm);
          const lanes = [...new Set(model.events.filter(e => e.arm === arm).map(e => e.lane))];
          return (
            <div key={arm}>
              <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
                {arm} · clock 0:00.0 = {clock ? fmtUtc(clock.t0) : "—"}
              </p>
              {lanes.map(lane => (
                <div key={lane} className="mt-1.5 grid grid-cols-[minmax(96px,150px)_1fr] items-center gap-3">
                  <span className="truncate text-[13px] text-[var(--stage-ink-secondary)]">{lane}</span>
                  <div className="relative h-6 border-b border-[var(--stage-rule)]">
                    {model.events
                      .filter(e => e.arm === arm && e.lane === lane)
                      .map(ev => (
                        <Bar key={ev.id} ev={ev} t={t} duration={duration} />
                      ))}
                    <span
                      aria-hidden
                      className="absolute top-0 bottom-0 w-px bg-[var(--stage-ink)]"
                      style={{ left: `${(Math.min(t, duration) / duration) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          );
        })}
        {sourceMode && <SourceList events={model.events.filter(e => e.startMs <= t)} />}
        {live ? null : replay ? (
          <div>
            <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
              Docker replay · receipt records durations, not timestamps, so it is not on the clock above
            </p>
            <div className="mt-1.5 flex flex-wrap gap-2">
              {replay.receipt.steps.map((step, i) => (
                <Src
                  key={step.step_id}
                  src={{ file: replay.file, json: `steps[${i}].status, steps[${i}].duration_ms`, run: "replay receipt" }}
                >
                  <span className="inline-flex items-center gap-2 rounded-[2px] border border-[var(--stage-rule)] px-2 py-1 font-mono-tabular text-[13px]">
                    <span style={{ color: step.status === "PASS" ? "#3ccf8e" : "#ff6b63" }}>
                      {step.status}
                    </span>
                    <span className="text-[var(--stage-ink-secondary)]">{(step.duration_ms / 1000).toFixed(1)}s</span>
                  </span>
                </Src>
              ))}
            </div>
          </div>
        ) : (
          <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
            {noReplayNote ?? "Docker replay · no replay receipt is published for this mission"}
          </p>
        )}
      </div>
    </div>
  );
}
