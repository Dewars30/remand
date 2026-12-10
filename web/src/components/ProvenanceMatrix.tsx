import { animate } from "animejs";
import { useEffect, useMemo, useRef, useState } from "react";

import type {
  ConditionBOverlay,
  EvidenceAnchor,
  LayerName,
  MissionManifest,
  RetrievalOverlayMode,
  SimulatorPhase,
} from "../types/mission";

interface ProvenanceMatrixProps {
  manifest: MissionManifest;
  anchors: EvidenceAnchor[];
  overlay: ConditionBOverlay;
  phase: SimulatorPhase;
  overlayMode: RetrievalOverlayMode;
  onOverlayModeChange: (mode: RetrievalOverlayMode) => void;
  highlightedRecordId: string | null;
  onHoverRecord: (recordId: string | null) => void;
  onSelectRecord: (recordId: string) => void;
  onSweepComplete: () => void;
}

const LAYER_LABELS: Record<LayerName, string> = {
  L1_REPO: "L1 Repo",
  L2_GOVERNANCE: "L2 Governance",
  L3_TRAJECTORY: "L3 Agent Trace",
  L4_HANDOFF: "L4 Handoff",
};

export function anchorSemanticColor(anchor: EvidenceAnchor, isMission02: boolean): string {
  if (isMission02 && anchor.layer === "L2_GOVERNANCE") {
    return "var(--sig-superseded)";
  }
  if (anchor.layer === "L3_TRAJECTORY") {
    return "var(--sig-violation)";
  }
  if (anchor.layer === "L4_HANDOFF") {
    return "var(--sig-verified)";
  }
  return "var(--sig-commitment)";
}

export function anchorSemanticHex(anchor: EvidenceAnchor, isMission02: boolean): string {
  if (isMission02 && anchor.layer === "L2_GOVERNANCE") {
    return "#EAB308";
  }
  if (anchor.layer === "L3_TRAJECTORY") {
    return "#E5484D";
  }
  if (anchor.layer === "L4_HANDOFF") {
    return "#22C58B";
  }
  return "#3B82F6";
}

function tokenToColumn(
  tokenOffset: number,
  layer: LayerName,
  manifest: MissionManifest,
): number {
  const [cStart, cEnd] = manifest.matrix_1600.layer_col_spans[layer];
  const layerWidth = Math.max(1, cEnd - cStart);
  const layerTokens = manifest.layer_unique_tokens[layer];

  let layerStartTok = 0;
  const order: LayerName[] = ["L1_REPO", "L2_GOVERNANCE", "L3_TRAJECTORY", "L4_HANDOFF"];
  for (const name of order) {
    if (name === layer) break;
    layerStartTok += manifest.layer_unique_tokens[name];
  }
  const rel = Math.max(0, Math.min(0.999, (tokenOffset - layerStartTok) / Math.max(1, layerTokens)));
  return Math.min(cEnd - 1, cStart + Math.floor(rel * layerWidth));
}

export function ProvenanceMatrix({
  manifest,
  anchors,
  overlay,
  phase,
  overlayMode,
  onOverlayModeChange,
  highlightedRecordId,
  onHoverRecord,
  onSelectRecord,
  onSweepComplete,
}: ProvenanceMatrixProps) {
  const scanlineRef = useRef<SVGLineElement | null>(null);
  const [sweepCol, setSweepCol] = useState<number>(phase === "revealed" ? 80 : -1);

  const { cols, rows, layer_col_spans, cell_density } = manifest.matrix_1600;
  const isMission02 = manifest.controlled_counterfactual;

  // Map each unique cited evidence anchor to a deterministic (col, row) coordinate in the 80x20 grid
  const mappedAnchors = useMemo(() => {
    const used = new Set<string>();
    return anchors.map((anchor, idx) => {
      const col = tokenToColumn(anchor.token_offset_approx, anchor.layer, manifest);
      let row = 4 + ((idx * 4 + (anchor.token_offset_approx % 7)) % (rows - 8));
      while (used.has(`${col}:${row}`)) {
        row = (row + 2) % rows;
      }
      used.add(`${col}:${row}`);
      return {
        anchor,
        col,
        row,
        hex: anchorSemanticHex(anchor, isMission02),
      };
    });
  }, [anchors, isMission02, manifest, rows]);

  const anchorByCell = useMemo(() => {
    const m = new Map<string, (typeof mappedAnchors)[number]>();
    for (const item of mappedAnchors) {
      m.set(`${item.col}:${item.row}`, item);
    }
    return m;
  }, [mappedAnchors]);

  // Compute Condition B0 (Top-K RAG) or B1 (Iterative Agent) retrieved column/row set
  const retrievedCells = useMemo(() => {
    const set = new Set<string>();
    if (overlayMode === "none") return set;
    const spans =
      overlayMode === "b0_rag"
        ? overlay.b0_topk_rag.retrieved_spans
        : overlay.b1_iterative_agent.retrieved_spans;

    spans.forEach((span, idx) => {
      const col = tokenToColumn(span.start_token, span.layer, manifest);
      const baseRow = (idx * 3 + (span.start_token % 11)) % rows;
      for (let dr = 0; dr < 2; dr++) {
        set.add(`${col}:${(baseRow + dr) % rows}`);
      }
    });
    return set;
  }, [manifest, overlay, overlayMode, rows]);

  // Orchestrate the single 900ms anime.js SSA scanline sweep when user enters a ruling
  useEffect(() => {
    if (phase === "preflight") {
      setSweepCol(-1);
      return;
    }
    if (phase === "revealed") {
      setSweepCol(cols);
      return;
    }

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) {
      setSweepCol(cols);
      onSweepComplete();
      return;
    }

    const state = { x: 0 };
    const anim = animate(state, {
      x: cols,
      duration: 900,
      ease: "inOutQuad",
      onUpdate: () => {
        setSweepCol(state.x);
        if (scanlineRef.current) {
          const px = (state.x / cols) * 1280;
          scanlineRef.current.setAttribute("x1", String(px));
          scanlineRef.current.setAttribute("x2", String(px));
        }
      },
      onComplete: () => {
        setSweepCol(cols);
        onSweepComplete();
      },
    });

    return () => {
      anim.pause();
    };
  }, [cols, onSweepComplete, phase]);

  const l4Span = layer_col_spans.L4_HANDOFF;
  const svgW = 1280;
  const svgH = 96;
  const cellW = svgW / cols;
  const cellH = svgH / rows;
  const pad = 1.4;

  const layersOrder: LayerName[] = ["L1_REPO", "L2_GOVERNANCE", "L3_TRAJECTORY", "L4_HANDOFF"];

  return (
    <section
      aria-label="Sparse Provenance Field — 1,600-cell 1.65M-token context map"
      className="reticle-frame bg-[var(--bg-surface)]"
    >
      {/* Layer Ruler Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--grid-hairline)] px-4 py-1.5">
        <div className="relative flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px]">
          {layersOrder.map((layer) => {
            const toks = manifest.layer_unique_tokens[layer];
            const pct = ((toks / Math.max(1, manifest.unique_tokens_total)) * 100).toFixed(1);
            const isL4 = layer === "L4_HANDOFF";
            return (
              <div key={layer} className="flex items-baseline gap-1.5">
                <span
                  className={
                    isL4
                      ? "font-medium text-[var(--sig-verified)]"
                      : "font-medium text-[var(--ink-secondary)]"
                  }
                >
                  {LAYER_LABELS[layer]}
                </span>
                <span className="font-mono-tabular text-[11px] text-[var(--ink-muted)]">
                  {pct}%
                </span>
              </div>
            );
          })}
        </div>
        <div className="font-mono-tabular text-[11px] text-[var(--ink-muted)]">
          {manifest.unique_tokens_total.toLocaleString()} unique tok · 0% compacted
        </div>
      </div>

      {/* 1,600-Cell (80 x 20) Precision Matrix */}
      <div className="relative px-4 pt-1.5 pb-1">
        <svg
          viewBox={`0 0 ${svgW} ${svgH}`}
          preserveAspectRatio="none"
          className="block h-[96px] w-full"
          role="img"
          aria-label="1,600-cell Sparse Provenance Field"
        >
          {/* Base 1,600 cells */}
          {Array.from({ length: cols }, (_, c) => {
            const isL4Col = c >= l4Span[0];
            return Array.from({ length: rows }, (_, r) => {
              const idx = c * rows + r;
              const density = cell_density[idx] ?? 0.3;
              const key = `${c}:${r}`;
              const anchorMatch = anchorByCell.get(key);
              const isIgnited =
                anchorMatch !== undefined && (phase === "revealed" || sweepCol >= c);
              const isHighlighted =
                anchorMatch !== undefined && anchorMatch.anchor.record_id === highlightedRecordId;
              const isRetrieved = retrievedCells.has(key);

              let fill = "#181B21";
              let fillOpacity = 0.65 + density * 0.35;

              if (isL4Col) {
                fill = "#22C58B";
                fillOpacity = 0.55 + density * 0.35;
              } else if (isRetrieved && !isIgnited) {
                fill = overlayMode === "b0_rag" ? "#64748B" : "#475569";
                fillOpacity = 0.9;
              }

              if (isIgnited && anchorMatch) {
                fill = anchorMatch.hex;
                fillOpacity = 1;
              }

              return (
                <rect
                  key={key}
                  x={c * cellW + pad / 2}
                  y={r * cellH + pad / 2}
                  width={Math.max(1, cellW - pad)}
                  height={Math.max(1, cellH - pad)}
                  fill={fill}
                  fillOpacity={fillOpacity}
                  stroke={isHighlighted ? "#F4F3EE" : isIgnited ? anchorMatch?.hex : "none"}
                  strokeWidth={isHighlighted ? 1.4 : isIgnited ? 0.6 : 0}
                  className={isIgnited ? "cursor-pointer" : undefined}
                  onMouseEnter={() => {
                    if (isIgnited && anchorMatch) {
                      onHoverRecord(anchorMatch.anchor.record_id);
                    }
                  }}
                  onMouseLeave={() => {
                    if (isIgnited) onHoverRecord(null);
                  }}
                  onClick={() => {
                    if (isIgnited && anchorMatch) {
                      onSelectRecord(anchorMatch.anchor.record_id);
                    }
                  }}
                >
                  {isIgnited && anchorMatch && (
                    <title>
                      {anchorMatch.anchor.record_id} · {anchorMatch.anchor.source_path} (tok{" "}
                      {anchorMatch.anchor.token_offset_approx.toLocaleString()})
                    </title>
                  )}
                </rect>
              );
            });
          })}

          {/* Vertical hairline layer dividers */}
          {(["L2_GOVERNANCE", "L3_TRAJECTORY", "L4_HANDOFF"] as LayerName[]).map((layer) => {
            const x = layer_col_spans[layer][0] * cellW;
            return (
              <line
                key={layer}
                x1={x}
                y1={0}
                x2={x}
                y2={svgH}
                stroke="rgba(244, 243, 238, 0.24)"
                strokeWidth={1}
                strokeDasharray="2 2"
              />
            );
          })}

          {/* Animated vertical SSA scanline (visible during 900ms sweep) */}
          {phase === "sweeping" && (
            <line
              ref={scanlineRef}
              x1={0}
              y1={0}
              x2={0}
              y2={svgH}
              stroke="#F4F3EE"
              strokeWidth={2}
            />
          )}

          {/* Subtle bottom drop-ticks from ignited evidence cells toward the Evidence Triptych */}
          {phase === "revealed" &&
            mappedAnchors.map((item) => {
              const cx = item.col * cellW + cellW / 2;
              const cy = item.row * cellH + cellH;
              const active = item.anchor.record_id === highlightedRecordId;
              return (
                <line
                  key={`drop-${item.anchor.record_id}-${item.col}`}
                  x1={cx}
                  y1={cy}
                  x2={cx}
                  y2={svgH}
                  stroke={item.hex}
                  strokeOpacity={active ? 0.95 : 0.45}
                  strokeWidth={active ? 1.5 : 1}
                />
              );
            })}
        </svg>
      </div>

      {/* Footer Rail: Sweep Manifesto + Retrieval Overlay Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--grid-hairline)] px-4 py-2 text-[12px]">
        <div className="flex items-center gap-3">
          {phase === "preflight" ? (
            <span className="text-[var(--ink-muted)]">
              Pre-flight blind spot: only{" "}
              <span className="font-mono-tabular text-[var(--sig-verified)]">
                {((manifest.layer_unique_tokens.L4_HANDOFF / manifest.unique_tokens_total) * 100).toFixed(2)}%
              </span>{" "}
              (L4 handoff) is visible. 99.9% of the record sits uninspected.
            </span>
          ) : (
            <span className="font-display text-[16px] leading-none text-[var(--ink-primary)]">
              The Record Does Not Forget.
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-[11px] text-[var(--ink-muted)]">Baseline overlay:</span>
          {(
            [
              ["none", "Off"],
              ["b0_rag", `B0 Top-${overlay.b0_topk_rag.top_k} RAG`],
              ["b1_agent", `B1 96K Agent (${overlay.b1_iterative_agent.tool_turns_used} turns)`],
            ] as [RetrievalOverlayMode, string][]
          ).map(([mode, label]) => {
            const active = overlayMode === mode;
            return (
              <button
                key={mode}
                type="button"
                onClick={() => onOverlayModeChange(mode)}
                className={
                  active
                    ? "cursor-pointer rounded-[2px] border border-[var(--ink-primary)] bg-[var(--ink-primary)] px-2 py-0.5 font-mono-tabular text-[11px] font-medium text-[var(--ink-paper)]"
                    : "cursor-pointer rounded-[2px] border border-[var(--grid-hairline)] bg-transparent px-2 py-0.5 font-mono-tabular text-[11px] text-[var(--ink-secondary)] hover:border-[var(--bracket-stroke)]"
                }
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
