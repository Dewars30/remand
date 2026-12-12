import { useEffect, useMemo, useRef, useState } from "react";
import { percentage } from "../lib/claims";
import type { SnapAuditSummary, TurnLocalizationHit } from "../types/mission";

interface Props {
  snap: SnapAuditSummary;
  onSelectRecord: (id: string) => void;
}

export function SnapWaveform({ snap, onSelectRecord }: Props) {
  const waveformCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const [waveHover, setWaveHover] = useState<TurnLocalizationHit>();
  const ranked = snap.turn_localization_top_k;
  const spikes = useMemo(() => {
    if (!ranked.length) return [];
    const offsets = ranked.map(hit => hit.token_offset);
    const first = Math.min(...offsets);
    const span = Math.max(...offsets) - first;
    return ranked.map(hit => ({ hit, fraction: span ? (hit.token_offset - first) / span : 0.5 }));
  }, [ranked]);

  // Reset sweep state when entering sweeping phase
  useEffect(() => {
    const canvas = waveformCanvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx || !spikes.length) return;
    const draw = () => {
      const { width, height } = canvas.getBoundingClientRect();
      const scale = window.devicePixelRatio || 1;
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      const floor = height - 18;
      const padding = 24;
      const max = Math.max(...ranked.map(hit => hit.probability));
      ctx.fillStyle = "#3F3F46";
      ctx.fillRect(padding, floor, width - padding * 2, 1);
      for (const { hit, fraction } of spikes) {
        const x = padding + fraction * (width - padding * 2);
        const bar = max ? (floor - 48) * hit.probability / max : 0;
        ctx.fillStyle = hit === ranked[0] ? "#E03E36" : "#F5C518";
        ctx.fillRect(x - 1, floor - bar, 2, bar);
      }
      ctx.font = '500 12px "Roboto Mono", monospace';
      ctx.fillStyle = "#F5F5F2";
      spikes.slice(0, 2).forEach(({ hit, fraction }, index) => {
        const label = `${hit.record_id} · ${percentage(hit.probability)}`;
        const x = padding + fraction * (width - padding * 2);
        ctx.fillText(label, Math.max(padding, Math.min(x, width - padding - ctx.measureText(label).width)), 16 + index * 16);
      });
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [ranked, spikes]);

  function waveHit(event: React.MouseEvent<HTMLCanvasElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const fraction = (event.clientX - rect.left - 24) / Math.max(1, rect.width - 48);
    return spikes.reduce<(typeof spikes)[number] | undefined>((nearest, spike) =>
      !nearest || Math.abs(spike.fraction - fraction) < Math.abs(nearest.fraction - fraction) ? spike : nearest,
    undefined)?.hit;
  }

  if (!ranked.length) return null;
  return (
    <div className="mt-6 border-t border-[var(--stage-rule)] pt-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div className="flex flex-wrap items-baseline gap-3">
          <h3 className="text-[15px] font-semibold text-[var(--stage-ink)]">
            {snap.model} · Trace ranking
          </h3>
          <span className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
            {snap.input_tokens.toLocaleString()} input tokens in{" "}
            {(snap.latency_ms / 1000).toFixed(2)}s
          </span>
        </div>

        <div className="font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
          {waveHover ? (
            <span>
              {waveHover.record_id} · {percentage(waveHover.probability)}
            </span>
          ) : (
            <span className="text-[var(--stage-ink-muted)]">
              Scrub waveform to inspect posterior peaks
            </span>
          )}
        </div>
      </div>

      <div className="mt-3 overflow-hidden rounded-[2px] border border-[var(--stage-rule)]">
        <p className="px-6 py-2 text-[14px] text-[var(--stage-ink-secondary)]">
          Snap’s turn ranking is computed from the trace and handoff only, so it is the same for every mission built from this trajectory.
        </p>
        <canvas
          ref={waveformCanvasRef}
          onMouseMove={event => setWaveHover(waveHit(event))}
          onMouseLeave={() => setWaveHover(undefined)}
          onClick={event => {
            const hit = waveHit(event);
            if (hit) onSelectRecord(hit.record_id);
          }}
          className="block h-[128px] w-full cursor-crosshair"
          aria-label="Published posterior peaks by trace token offset"
        />
      </div>
    </div>
  );
}
