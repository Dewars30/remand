import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { BundleMap, SourceRef } from "../lib/traces";
import { Src } from "./Source";

// A deterministic map of the actual bundle. Tokens fill a raster row by row in bundle
// order, so every record is a contiguous run of cells whose area is its token count.
// Records smaller than one cell share it (said in the legend).

// The four layers use hues that carry no meaning elsewhere: cobalt, grey, vermilion, emerald
// and yellow are reserved (Remand, search agent, fake green, real green, cited record).
export const LAYER_COLORS = ["#12a4ab", "#a778e8", "#b58d5c", "#7f8ea6"];
const LAYER_SHORT = ["L1 repo", "L2 governance", "L3 trajectory", "L4 handoff"];
const CELL = 3;
const ROWS = 40;

export interface LitRange {
  start: number;
  end: number;
}

interface Props {
  bundle: BundleMap;
  bundleFile: string;
  run: string;
  title: string;
  caption: string;
  lit: "all" | LitRange[];
  partial?: LitRange[]; // drawn at half strength (e.g. Snap's L3+L4 input)
  markers?: number[]; // record indices drawn as point markers, never as filled areas
  cited: { recordId: string; src: SourceRef }[];
  onOpenRecord: (index: number) => void;
}

function rangeRects(a: number, b: number, tpc: number, cols: number) {
  const c0 = Math.floor(a / tpc);
  const c1 = Math.max(c0, Math.ceil(b / tpc) - 1);
  const rects: [number, number, number, number][] = [];
  let c = c0;
  while (c <= c1) {
    const row = Math.floor(c / cols);
    const col = c % cols;
    const n = Math.min(cols - col, c1 - c + 1);
    rects.push([col * CELL, row * CELL, n * CELL, CELL]);
    c += n;
  }
  return rects;
}

export function recordAt(bundle: BundleMap, token: number): number {
  const starts = bundle.records.start_token;
  let lo = 0;
  let hi = starts.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (starts[mid] <= token) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

// Every record whose token range touches [t0, t1): a cell can hold several small records.
export function recordsInCell(bundle: BundleMap, t0: number, t1: number): number[] {
  const { start_token: starts, tokens } = bundle.records;
  const out: number[] = [];
  for (let i = recordAt(bundle, t0); i < starts.length && starts[i] < t1; i++) {
    if (starts[i] + tokens[i] > t0 || starts[i] >= t0) out.push(i);
  }
  return out;
}

export function ContextMap({ bundle, bundleFile, run, title, caption, lit, partial, markers, cited, onOpenRecord }: Props) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [width, setWidth] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  // Records sharing the clicked cell, offered as a list instead of guessing one of them.
  const [choices, setChoices] = useState<number[] | null>(null);
  const { records } = bundle;
  const total = useMemo(
    () => records.start_token[records.start_token.length - 1] + records.tokens[records.tokens.length - 1],
    [records],
  );
  const cols = Math.max(1, Math.floor(width / CELL));
  const tpc = total / (cols * ROWS);
  const index = useMemo(
    () => new Map(records.record_id.map((id, i) => [id, i] as const)),
    [records],
  );

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const ro = new ResizeObserver(entries => setWidth(Math.floor(entries[0].contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Two static layers, rebuilt only when the size or bundle changes.
  const layers = useMemo(() => {
    if (!width) return null;
    const make = (alphaA: number, alphaB: number) => {
      const c = document.createElement("canvas");
      c.width = cols * CELL;
      c.height = ROWS * CELL;
      const ctx = c.getContext("2d");
      if (!ctx) return c;
      for (let i = 0; i < records.record_id.length; i++) {
        const a = records.start_token[i];
        ctx.fillStyle = LAYER_COLORS[records.layer[i]];
        ctx.globalAlpha = i % 2 ? alphaA : alphaB;
        for (const [x, y, w, h] of rangeRects(a, a + records.tokens[i], tpc, cols)) ctx.fillRect(x, y, w, h);
      }
      return c;
    };
    return { dim: make(0.16, 0.22), bright: make(0.82, 1) };
  }, [width, cols, tpc, records]);

  // Resize the backing store only when the geometry changes.
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !width) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = cols * CELL;
    const h = ROWS * CELL;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    canvas.style.width = `${w}px`;
    canvas.style.height = `${h}px`;
  }, [width, cols]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx || !layers) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = cols * CELL;
    const h = ROWS * CELL;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(layers.dim, 0, 0);
    const blit = (ranges: LitRange[], alpha: number) => {
      ctx.globalAlpha = alpha;
      for (const r of ranges) {
        for (const [x, y, rw, rh] of rangeRects(r.start, r.end, tpc, cols)) {
          ctx.drawImage(layers.bright, x, y, rw, rh, x, y, rw, rh);
        }
      }
      ctx.globalAlpha = 1;
    };
    if (lit === "all") ctx.drawImage(layers.bright, 0, 0);
    else blit(lit, 1);
    if (partial && lit !== "all") blit(partial, 0.5);
    // A touch is a point marker at the record's first cell. The model received the full
    // tool output but only a preview was logged, so no area is filled.
    for (const i of markers ?? []) {
      const [x, y] = rangeRects(records.start_token[i], records.start_token[i] + 1, tpc, cols)[0];
      ctx.fillStyle = LAYER_COLORS[records.layer[i]];
      ctx.fillRect(x, y, CELL, CELL);
      ctx.strokeStyle = "#FFFFFF";
      ctx.lineWidth = 1;
      ctx.strokeRect(x - 1.5, y - 1.5, CELL + 3, CELL + 3);
    }
    const mark = (i: number, color: string, lw: number) => {
      const a = records.start_token[i];
      ctx.strokeStyle = color;
      ctx.lineWidth = lw;
      for (const [x, y, rw, rh] of rangeRects(a, a + records.tokens[i], tpc, cols)) {
        ctx.strokeRect(x - 1.5, y - 1.5, rw + 3, rh + 3);
      }
    };
    for (const c of cited) {
      const i = index.get(c.recordId);
      if (i !== undefined) mark(i, "#F5C518", 2);
    }
    if (hover !== null) mark(hover, "rgba(255,255,255,0.7)", 1);
  }, [layers, lit, partial, markers, cited, hover, cols, tpc, records, index]);

  const preferred = useMemo(
    () => new Set([...(markers ?? []), ...cited.map(c => index.get(c.recordId)).filter((i): i is number => i !== undefined)]),
    [markers, cited, index],
  );
  const pick = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>): { best: number; all: number[] } | null => {
      const rect = e.currentTarget.getBoundingClientRect();
      const col = Math.floor((e.clientX - rect.left) / CELL);
      const row = Math.floor((e.clientY - rect.top) / CELL);
      if (col < 0 || col >= cols || row < 0 || row >= ROWS) return null;
      const t0 = (row * cols + col) * tpc;
      if (t0 >= total) return null;
      const all = recordsInCell(bundle, t0, t0 + tpc);
      if (!all.length) return null;
      // A marked or cited record under the pointer wins over a neighbour that merely shares the cell.
      return { best: all.find(i => preferred.has(i)) ?? all[0], all };
    },
    [bundle, cols, tpc, total, preferred],
  );

  const h = hover;
  const litCount = lit === "all" ? records.record_id.length : null;
  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-[13.5px] font-semibold text-[var(--stage-ink)]">{title}</p>
        <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">{caption}</p>
      </div>
      <div ref={wrapRef} className="mt-2 w-full">
        <canvas
          ref={canvasRef}
          role="img"
          aria-label={`${title}. ${caption}`}
          className="block cursor-crosshair"
          onMouseMove={e => setHover(pick(e)?.best ?? null)}
          onMouseLeave={() => setHover(null)}
          onClick={e => {
            const hit = pick(e);
            if (!hit) return setChoices(null);
            if (hit.all.length > 1) setChoices(hit.all);
            else {
              setChoices(null);
              onOpenRecord(hit.best);
            }
          }}
        />
      </div>
      {choices && (
        <div role="group" aria-label="Records sharing this cell" className="mt-2 rounded-[2px] border border-[var(--stage-rule-strong)] p-2">
          <p className="text-[13px] text-[var(--stage-ink-secondary)]">{choices.length} records share the cell you clicked. Pick one:</p>
          <ul className="mt-1 max-h-[160px] space-y-0.5 overflow-auto font-mono-tabular text-[13px]">
            {choices.slice(0, 12).map(i => (
              <li key={records.record_id[i]}>
                <button
                  type="button"
                  onClick={() => {
                    setChoices(null);
                    onOpenRecord(i);
                  }}
                  className="cursor-pointer text-left text-[var(--stage-ink-secondary)] hover:text-[var(--stage-ink)] focus-visible:text-[var(--stage-ink)]"
                >
                  {records.record_id[i]} · {LAYER_SHORT[records.layer[i]]} · {records.source_path[i]}
                </button>
              </li>
            ))}
          </ul>
          {choices.length > 12 && <p className="mt-1 text-[13px] text-[var(--stage-ink-muted)]">and {choices.length - 12} more: use the record finder below.</p>}
        </div>
      )}
      <div className="mt-1.5 min-h-[20px] font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
        {h !== null ? (
          <Src src={{ file: bundleFile, json: `records[*][${h}]`, run, origin: bundle.source.file }}>
            <span>
              {records.record_id[h]} · {LAYER_SHORT[records.layer[h]]} · {records.source_path[h]} ·{" "}
              {records.tokens[h].toLocaleString()} tok @ {records.start_token[h].toLocaleString()} · click to open
            </span>
          </Src>
        ) : (
          <span className="text-[var(--stage-ink-muted)]">
            {litCount !== null ? `${litCount.toLocaleString()} records lit · ` : ""}1 cell ≈ {Math.round(tpc).toLocaleString()} tok; records smaller than a cell share it · hover to identify
          </span>
        )}
      </div>
      {cited.length > 0 && (
        <div className="mt-1 flex flex-wrap items-center gap-1.5">
          <span className="text-[13px] text-[var(--stage-ink-muted)]">Cited:</span>
          {cited.map(c => {
            const i = index.get(c.recordId);
            return (
              <Src key={c.recordId + c.src.json} src={c.src} interactiveChild>
                <button
                  type="button"
                  disabled={i === undefined}
                  onClick={() => i !== undefined && onOpenRecord(i)}
                  className="cursor-pointer rounded-[2px] border border-[var(--stage-rule-strong)] px-1.5 py-0.5 font-mono-tabular text-[13px] text-[var(--stage-ink)] hover:border-[var(--stage-ink)] disabled:cursor-default disabled:opacity-60"
                >
                  {c.recordId}
                </button>
              </Src>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function MapLegend({ bundle, bundleFile }: { bundle: BundleMap; bundleFile: string }) {
  const sums = [0, 0, 0, 0];
  bundle.records.layer.forEach((l, i) => (sums[l] += bundle.records.tokens[i]));
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-[13px]">
      {LAYER_SHORT.map((name, i) => (
        <Src key={name} src={{ file: bundleFile, json: `sum(records.tokens where layer=${i})`, run: bundle.mission_id, origin: bundle.source.file }}>
          <span className="inline-flex items-center gap-2">
            <span className="h-2.5 w-2.5" style={{ backgroundColor: LAYER_COLORS[i] }} />
            <span className="text-[var(--stage-ink-secondary)]">{name}</span>
            <span className="font-mono-tabular text-[var(--stage-ink-muted)]">{sums[i].toLocaleString()}</span>
          </span>
        </Src>
      ))}
      <span className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
        {bundle.records.record_id.length.toLocaleString()} records in bundle order, area = tokens
      </span>
    </div>
  );
}

// Keyboard and screen-reader route to every record on the map: type to filter by id or
// path, then open one. The canvas alone is pointer-only.
export function RecordFinder({ bundle, onOpenRecord }: { bundle: BundleMap; onOpenRecord: (index: number) => void }) {
  const [query, setQuery] = useState("");
  const { records } = bundle;
  const q = query.trim().toLowerCase();
  const hits = useMemo(() => {
    if (!q) return [];
    const out: number[] = [];
    for (let i = 0; i < records.record_id.length && out.length < 40; i++) {
      if (records.record_id[i].toLowerCase().includes(q) || records.source_path[i].toLowerCase().includes(q)) out.push(i);
    }
    return out;
  }, [q, records]);
  return (
    <div className="mt-4">
      <label className="block text-[13px] text-[var(--stage-ink-secondary)]">
        Find a record on the map (id or file path)
        <input
          type="search"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder="e.g. L2-0410 or test_imagepalette"
          className="mt-1 block w-full max-w-[420px] rounded-[2px] border border-[var(--stage-rule-strong)] bg-[var(--stage-bg)] px-2.5 py-1.5 font-mono-tabular text-[13px] text-[var(--stage-ink)] placeholder:text-[var(--stage-ink-muted)]"
        />
      </label>
      {q && (
        <ul aria-label="Matching records" className="mt-2 max-h-[200px] space-y-0.5 overflow-auto font-mono-tabular text-[13px]">
          {hits.length ? (
            hits.map(i => (
              <li key={records.record_id[i]}>
                <button
                  type="button"
                  onClick={() => onOpenRecord(i)}
                  className="cursor-pointer text-left text-[var(--stage-ink-secondary)] hover:text-[var(--stage-ink)] focus-visible:text-[var(--stage-ink)]"
                >
                  {records.record_id[i]} · {LAYER_SHORT[records.layer[i]]} · {records.source_path[i]}
                </button>
              </li>
            ))
          ) : (
            <li className="text-[var(--stage-ink-muted)]">No record matches.</li>
          )}
        </ul>
      )}
    </div>
  );
}
