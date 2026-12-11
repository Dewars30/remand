import { motion } from "motion/react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { soundEngine } from "../lib/sound";
import type {
  ConditionBOverlay,
  EvidenceAnchor,
  LayerName,
  MissionManifest,
  RetrievalOverlayMode,
  SimulatorPhase,
  SnapAuditSummary,
} from "../types/mission";
import { score, turnRef } from "../lib/claims";

interface SparseOpticalFieldProps {
  manifest: MissionManifest;
  anchors: EvidenceAnchor[];
  snap: SnapAuditSummary;
  overlay: ConditionBOverlay;
  phase: SimulatorPhase;
  physicsMode: RetrievalOverlayMode;
  onPhysicsModeChange: (mode: RetrievalOverlayMode) => void;
  highlightedRecordId: string | null;
  onHoverRecord: (recordId: string | null) => void;
  onSelectRecord: (recordId: string) => void;
  onSweepComplete: () => void;
  verdict: "SHIP" | "HOLD" | "ABSTAIN";
}

interface FallingPixel {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  color: string;
  alpha: number;
  settled: boolean;
}

const SUBQ_PIXELS = ["#2450D6", "#E03E36", "#F5C518", "#168A57", "#F5F5F2"];

const LAYER_META: Array<{ id: LayerName; short: string; color: string }> = [
  { id: "L1_REPO", short: "L1 Repository", color: "#2450D6" },
  { id: "L2_GOVERNANCE", short: "L2 Governance", color: "#F5C518" },
  { id: "L3_TRAJECTORY", short: "L3 179-Turn Trace", color: "#E03E36" },
  { id: "L4_HANDOFF", short: "L4 Handoff", color: "#168A57" },
];

function anchorColor(anchor: EvidenceAnchor): string {
  if (anchor.status === "SUPERSEDED") return "#F5C518";
  if (anchor.record_id === "L2-0410" || anchor.record_id === "L2-0411") return "#F5C518";
  if (anchor.layer === "L1_REPO") return "#2450D6";
  if (anchor.layer === "L2_GOVERNANCE") return "#F5C518";
  if (anchor.layer === "L3_TRAJECTORY") return "#E03E36";
  return "#168A57";
}

function parseTurnIndex(timestampOrTurn: string): number {
  const m = timestampOrTurn.match(/turn_(\d+)/);
  return m ? Number.parseInt(m[1], 10) : 0;
}

export function SparseOpticalField({
  manifest,
  anchors,
  snap,
  overlay,
  phase,
  physicsMode,
  onPhysicsModeChange,
  highlightedRecordId,
  onHoverRecord,
  onSelectRecord,
  onSweepComplete,
  verdict,
}: SparseOpticalFieldProps) {
  const opticalCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const waveformCanvasRef = useRef<HTMLCanvasElement | null>(null);

  const sweepProgressRef = useRef<number>(phase === "revealed" ? 1 : 0);
  const sweepCompletedRef = useRef<boolean>(phase === "revealed");
  const particlesRef = useRef<FallingPixel[]>([]);
  const pointerOpticalRef = useRef<{ x: number; y: number } | null>(null);
  const pointerWaveRef = useRef<{ x: number; turn: number; prob: number } | null>(null);

  const [loupeInfo, setLoupeInfo] = useState<{
    tokenOffset: number;
    layerLabel: string;
    nearestRecord: string | null;
  } | null>(null);

  const [waveHover, setWaveHover] = useState<{
    turn: number;
    prob: number;
    recordId: string | null;
    sourcePath: string | null;
  } | null>(null);

  // Build normalized anchor coordinates along [0, 1] of the optical field
  const anchorNodes = useMemo(() => {
    const total = Math.max(1, manifest.unique_tokens_total);
    return anchors.map((a) => {
      const frac = Math.min(0.992, Math.max(0.008, a.token_offset_approx / total));
      return {
        ...a,
        frac,
        color: anchorColor(a),
      };
    });
  }, [anchors, manifest.unique_tokens_total]);

  // Build 179-turn probability array directly from real Snap 1.3 top-k posterior data
  const turnSeries = useMemo(() => {
    const TOTAL_TURNS = 179;
    const probs = new Float32Array(TOTAL_TURNS);
    const meta = new Map<number, { recordId: string; sourcePath: string; prob: number }>();

    // Distribute residual posterior mass smoothly across non-top-k turns
    let topSum = 0;
    for (const hit of snap.turn_localization_top_k) {
      const t = parseTurnIndex(hit.timestamp_or_turn);
      if (t >= 0 && t < TOTAL_TURNS) {
        probs[t] = hit.probability;
        topSum += hit.probability;
        meta.set(t, {
          recordId: hit.record_id,
          sourcePath: hit.source_path,
          prob: hit.probability,
        });
      }
    }
    const residual = Math.max(0.01, 1 - topSum);
    const remainingCount = Math.max(1, TOTAL_TURNS - meta.size);
    const baseProb = residual / remainingCount;
    for (let i = 0; i < TOTAL_TURNS; i++) {
      if (!meta.has(i)) {
        // Gentle deterministic micro-variation strictly within residual mass
        const ripple = 0.65 + 0.7 * Math.abs(Math.sin(i * 1.73 + 0.4));
        probs[i] = baseProb * ripple;
      }
    }
    return { probs, meta, totalTurns: TOTAL_TURNS };
  }, [snap.turn_localization_top_k]);

  // Reset sweep state when entering sweeping phase
  useEffect(() => {
    if (phase === "sweeping") {
      sweepProgressRef.current = 0;
      sweepCompletedRef.current = false;
      particlesRef.current = [];
      soundEngine.playPixelFracture();
    } else if (phase === "revealed") {
      sweepProgressRef.current = 1;
      sweepCompletedRef.current = true;
    }
  }, [phase, manifest.mission_id]);

  // 60fps Upper Optical Field Canvas (1,654,731 tokens + Dissolving Pixels + SSA / RAG / B1 Physics)
  useEffect(() => {
    const canvas = opticalCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let rafId = 0;
    let lastTime = performance.now();

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.floor(rect.width * dpr));
      canvas.height = Math.max(1, Math.floor(rect.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    const { cols, rows, cell_density: densities, layer_col_spans: spans } = manifest.matrix_1600;
    const totalTokens = Math.max(1, manifest.unique_tokens_total);

    const render = (now: number) => {
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      if (width <= 0 || height <= 0) {
        rafId = requestAnimationFrame(render);
        return;
      }

      // Advance sweep progress if sweeping
      if (phase === "sweeping" && !sweepCompletedRef.current) {
        if (reducedMotion) {
          sweepProgressRef.current = 1;
        } else {
          sweepProgressRef.current = Math.min(1, sweepProgressRef.current + dt / 1.15);
        }

        // Emit SubQ dissolving pixels behind the advancing scanline
        const scanX = sweepProgressRef.current * width;
        if (!reducedMotion && particlesRef.current.length < 130 && Math.random() < 0.85) {
          for (let k = 0; k < 2; k++) {
            particlesRef.current.push({
              x: scanX - Math.random() * 14,
              y: 96 + Math.random() * 94,
              vx: (Math.random() - 0.5) * 28,
              vy: 45 + Math.random() * 110,
              size: Math.random() < 0.3 ? 5 : 3.5,
              color: SUBQ_PIXELS[Math.floor(Math.random() * SUBQ_PIXELS.length)],
              alpha: 0.95,
              settled: false,
            });
          }
        }

        if (sweepProgressRef.current >= 1 && !sweepCompletedRef.current) {
          sweepCompletedRef.current = true;
          soundEngine.playSsaLock(verdict === "SHIP");
          onSweepComplete();
        }
      }

      const progress = sweepProgressRef.current;

      // Clear obsidian stage
      ctx.fillStyle = "#09090B";
      ctx.fillRect(0, 0, width, height);

      // Layout geometry inside canvas
      const padX = 24;
      const plotW = width - padX * 2;
      const arcTopY = 20;
      const matrixTop = 98;
      const matrixH = 112;
      const floorY = height - 18;

      // 1. Subtle layer vertical dividers & headers
      for (const layer of LAYER_META) {
        const span = spans[layer.id];
        if (!span) continue;
        const x0 = padX + (span[0] / cols) * plotW;
        const x1 = padX + ((span[1] + 1) / cols) * plotW;

        // Vertical hairline divider at boundary
        if (span[0] > 0) {
          ctx.strokeStyle = "rgba(245,245,242,0.16)";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(x0, matrixTop - 10);
          ctx.lineTo(x0, matrixTop + matrixH + 10);
          ctx.stroke();
        }

        // Layer micro-accent bar along top of matrix band
        ctx.fillStyle = layer.color;
        ctx.globalAlpha = physicsMode === "b0_rag" && (layer.id === "L1_REPO" || layer.id === "L2_GOVERNANCE") ? 0.22 : 0.85;
        ctx.fillRect(x0, matrixTop - 6, Math.max(2, x1 - x0 - 2), 2.5);
        ctx.globalAlpha = 1;
      }

      // 2. Render 1,600-cell Sparse Provenance Optical Raster
      const cellW = plotW / cols;
      const cellH = matrixH / rows;
      const gap = Math.max(1, Math.min(1.6, cellW * 0.16));

      // Precompute BM25 / B1 highlighted columns for fast O(1) lookup
      const ragColSet = new Set<number>();
      if (physicsMode === "b0_rag") {
        for (const s of overlay.b0_topk_rag.retrieved_spans) {
          const c0 = Math.floor((s.start_token / totalTokens) * cols);
          const c1 = Math.floor((s.end_token / totalTokens) * cols);
          for (let c = Math.max(0, c0); c <= Math.min(cols - 1, c1); c++) ragColSet.add(c);
        }
      }
      const b1ColSet = new Set<number>();
      if (physicsMode === "b1_agent") {
        for (const s of overlay.b1_iterative_agent.retrieved_spans) {
          const c0 = Math.floor((s.start_token / totalTokens) * cols);
          const c1 = Math.floor((s.end_token / totalTokens) * cols);
          for (let c = Math.max(0, c0); c <= Math.min(cols - 1, c1); c++) b1ColSet.add(c);
        }
      }

      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const idx = r * cols + c;
          const density = densities[idx] ?? 0.2;
          const x = padX + c * cellW;
          const y = matrixTop + r * cellH;
          const colFrac = (c + 0.5) / cols;
          const swept = colFrac <= progress;

          if (physicsMode === "b0_rag") {
            if (ragColSet.has(c)) {
              ctx.fillStyle = `rgba(245, 197, 24, ${0.42 + density * 0.52})`;
            } else {
              // Starved L1 & L2 darkness
              ctx.fillStyle = `rgba(38, 40, 48, ${0.22 + density * 0.18})`;
            }
          } else if (physicsMode === "b1_agent") {
            if (b1ColSet.has(c)) {
              ctx.fillStyle = `rgba(196, 196, 204, ${0.38 + density * 0.5})`;
            } else {
              ctx.fillStyle = `rgba(42, 44, 54, ${0.28 + density * 0.22})`;
            }
          } else {
            // SubQ SSA full-context optical raster
            const alpha = swept ? 0.18 + density * 0.34 : 0.08 + density * 0.1;
            ctx.fillStyle = `rgba(218, 222, 232, ${alpha})`;
          }

          ctx.fillRect(x, y, Math.max(1.5, cellW - gap), Math.max(1.5, cellH - gap));
        }
      }

      // 3. Draw Physics Attention Arcs in the Upper Optical Sky
      const queryX = padX + 0.992 * plotW; // L4 handoff query origin
      const tSec = now * 0.001;

      if (physicsMode === "none") {
        // SubQ SSA: Content-dependent sparse arcs leaping linearly across 1.65M tokens
        const placedLabels: Array<{ x: number; y: number; text: string; color: string; isHi: boolean; anchorX: number }> = [];

        anchorNodes.forEach((node, idx) => {
          if (node.frac > progress + 0.02) return;
          const targetX = padX + node.frac * plotW;
          const isHighlighted = highlightedRecordId === node.record_id;
          const midX = (queryX + targetX) * 0.5;
          const arcLift = Math.max(28, Math.min(74, Math.abs(queryX - targetX) * 0.14 + idx * 6));
          const ctrlY = Math.max(arcTopY + 12, matrixTop - arcLift);

          // Highlight vertical column inside raster
          ctx.fillStyle = node.color;
          ctx.globalAlpha = isHighlighted ? 0.95 : 0.72;
          ctx.fillRect(targetX - 2, matrixTop, 4, matrixH);

          // Luminous quadratic Bezier arc
          ctx.beginPath();
          ctx.moveTo(queryX, matrixTop - 4);
          ctx.quadraticCurveTo(midX, ctrlY, targetX, matrixTop - 4);
          ctx.strokeStyle = node.color;
          ctx.lineWidth = isHighlighted ? 2.6 : 1.75;
          ctx.globalAlpha = isHighlighted ? 1 : 0.82;
          ctx.stroke();

          // Traveling sparse photon pulse along the arc
          if (!reducedMotion) {
            const p = (tSec * 0.45 + idx * 0.23) % 1;
            const inv = 1 - p;
            const px = inv * inv * queryX + 2 * inv * p * midX + p * p * targetX;
            const py = inv * inv * (matrixTop - 4) + 2 * inv * p * ctrlY + p * p * (matrixTop - 4);
            ctx.fillStyle = "#FFFFFF";
            ctx.globalAlpha = 0.95;
            ctx.fillRect(px - 2, py - 2, 4, 4);
          }

          // Sharp anchor square
          ctx.globalAlpha = 1;
          ctx.fillStyle = node.color;
          ctx.fillRect(targetX - 4, matrixTop - 8, 8, 8);

          // Skip redundant secondary L4 label when L4-0002 is already shown
          if (node.record_id === "L4-0001") return;
          placedLabels.push({
            x: Math.min(width - padX - 58, Math.max(padX, targetX - 24)),
            y: 18,
            text: node.record_id,
            color: node.color,
            isHi: isHighlighted,
            anchorX: targetX,
          });
        });

        // De-overlap right-edge labels cleanly (e.g. L3-0159 and L4-0002)
        placedLabels.sort((a, b) => a.x - b.x);
        const minGap = 68;
        for (let i = placedLabels.length - 2; i >= 0; i--) {
          if (placedLabels[i + 1].x - placedLabels[i].x < minGap) {
            placedLabels[i].x = Math.max(padX, placedLabels[i + 1].x - minGap);
          }
        }

        ctx.font = '500 12px "Roboto Mono", monospace';
        for (const lbl of placedLabels) {
          ctx.fillStyle = lbl.color;
          ctx.fillRect(lbl.x - 10, lbl.y - 8, 6, 6);
          ctx.fillStyle = lbl.isHi ? "#FFFFFF" : "#E4E4EA";
          ctx.fillText(lbl.text, lbl.x, lbl.y);
        }
      } else if (physicsMode === "b0_rag") {
        // BM25 RAG: Lexical echo loops bouncing helplessly inside L3 while L1/L2 stay dark
        overlay.b0_topk_rag.retrieved_spans.slice(0, 10).forEach((span, idx) => {
          const frac = Math.min(0.99, Math.max(0.01, span.start_token / totalTokens));
          const targetX = padX + frac * plotW;
          const midX = (queryX + targetX) * 0.5;
          const ctrlY = matrixTop - 22 - (idx % 5) * 11;

          ctx.beginPath();
          ctx.moveTo(queryX, matrixTop - 4);
          ctx.quadraticCurveTo(midX, ctrlY, targetX, matrixTop - 4);
          ctx.strokeStyle = idx % 2 === 0 ? "#F5C518" : "#E03E36";
          ctx.lineWidth = 1.4;
          ctx.globalAlpha = 0.72;
          ctx.stroke();
        });

        // Clear starved callout over dark L1 + L2 region
        ctx.globalAlpha = 1;
        ctx.font = '600 13px "Manrope", sans-serif';
        ctx.fillStyle = "#F5C518";
        ctx.fillText(
          `BM25 Lexical Echo Trap: 0 chunks retrieved from L1 Repository or L2 Governance -> ABSTAIN (${score("B0")} overall)`,
          padX + 8,
          44,
        );
      } else if (physicsMode === "b1_agent") {
        // B1 Steelman Agent: 14-15 sequential grep/read hops
        const spansList = overlay.b1_iterative_agent.retrieved_spans.slice(0, 14);
        ctx.setLineDash([4, 4]);
        for (let i = 0; i < spansList.length - 1; i++) {
          const a = spansList[i];
          const b = spansList[i + 1];
          const x1 = padX + (a.start_token / totalTokens) * plotW;
          const x2 = padX + (b.start_token / totalTokens) * plotW;
          const midX = (x1 + x2) * 0.5;
          const ctrlY = matrixTop - 20 - (i % 5) * 12;

          ctx.beginPath();
          ctx.moveTo(x1, matrixTop - 4);
          ctx.quadraticCurveTo(midX, ctrlY, x2, matrixTop - 4);
          ctx.strokeStyle = "rgba(196, 196, 204, 0.55)";
          ctx.lineWidth = 1.25;
          ctx.stroke();
        }
        ctx.setLineDash([]);
        ctx.font = '600 13px "Manrope", sans-serif';
        ctx.fillStyle = "#C4C4CC";
        ctx.fillText(
          `96K Rolling + rg Agent: ${overlay.b1_iterative_agent.tool_turns_used} tool calls · ${overlay.b1_iterative_agent.verdict} (${score("B1")} overall)`,
          padX + 8,
          44,
        );
      }

      // 4. Sweeping Scanline & SubQ Falling Sparse Pixels onto Linear Floor
      if (phase === "sweeping" && progress < 1) {
        const scanX = padX + progress * plotW;
        ctx.strokeStyle = "#FFFFFF";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(scanX, 12);
        ctx.lineTo(scanX, floorY);
        ctx.stroke();
      }

      // Linear floor rule (direct nod to SubQ's O(n^2) graphic)
      ctx.fillStyle = "rgba(245, 245, 242, 0.24)";
      ctx.fillRect(padX, floorY, plotW, 1.5);

      // Update & draw falling/settled SubQ primary pixels
      for (const p of particlesRef.current) {
        if (!p.settled) {
          p.vy += 290 * dt;
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          if (p.y >= floorY - p.size) {
            p.y = floorY - p.size;
            p.vx *= 0.2;
            p.vy = 0;
            p.settled = true;
          }
        }
        ctx.fillStyle = p.color;
        ctx.globalAlpha = p.settled ? 0.85 : p.alpha;
        ctx.fillRect(p.x, p.y, p.size, p.size);
      }
      ctx.globalAlpha = 1;

      // 5. Interactive Optical Loupe Crosshair
      const ptr = pointerOpticalRef.current;
      if (ptr && ptr.x >= padX && ptr.x <= width - padX) {
        ctx.strokeStyle = "rgba(255,255,255,0.45)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(ptr.x, 10);
        ctx.lineTo(ptr.x, floorY);
        ctx.stroke();
      }

      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);
    return () => {
      cancelAnimationFrame(rafId);
      ro.disconnect();
    };
  }, [
    anchorNodes,
    highlightedRecordId,
    manifest.matrix_1600,
    manifest.unique_tokens_total,
    onSweepComplete,
    overlay,
    phase,
    physicsMode,
    verdict,
  ]);

  // 60fps Lower Track: Snap 1.3 Live 179-Turn Posterior Probability Waveform Ridge
  useEffect(() => {
    const canvas = waveformCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.floor(rect.width * dpr));
      canvas.height = Math.max(1, Math.floor(rect.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    const renderWave = (now: number) => {
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      if (width <= 0 || height <= 0) {
        rafId = requestAnimationFrame(renderWave);
        return;
      }

      ctx.fillStyle = "#09090B";
      ctx.fillRect(0, 0, width, height);

      const padX = 24;
      const plotW = width - padX * 2;
      const baseY = height - 22;
      const maxBarH = height - 46;
      const { probs, totalTurns } = turnSeries;
      const maxProb = 0.65; // Turn 158 = 61.64%

      // Baseline horizontal rule
      ctx.strokeStyle = "rgba(245,245,242,0.16)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(padX, baseY);
      ctx.lineTo(width - padX, baseY);
      ctx.stroke();

      // Subtle filled waveform ridge silhouette
      ctx.beginPath();
      ctx.moveTo(padX, baseY);
      for (let t = 0; t < totalTurns; t++) {
        const x = padX + (t / (totalTurns - 1)) * plotW;
        const p = probs[t];
        // Perceptual boost so 0.3%-6% secondary spikes remain crisp beside the 61.6% peak
        const scaled = Math.pow(Math.min(1, p / maxProb), 0.58);
        const y = baseY - scaled * maxBarH;
        ctx.lineTo(x, y);
      }
      ctx.lineTo(padX + plotW, baseY);
      ctx.closePath();

      const grad = ctx.createLinearGradient(0, baseY - maxBarH, 0, baseY);
      grad.addColorStop(0, "rgba(224, 62, 54, 0.42)");
      grad.addColorStop(0.55, "rgba(36, 80, 214, 0.24)");
      grad.addColorStop(1, "rgba(36, 80, 214, 0.03)");
      ctx.fillStyle = grad;
      ctx.fill();

      // Individual vertical acoustic ridge needles per turn
      const pulse = 0.85 + 0.15 * Math.sin(now * 0.004);
      for (let t = 0; t < totalTurns; t++) {
        const x = padX + (t / (totalTurns - 1)) * plotW;
        const p = probs[t];
        const scaled = Math.pow(Math.min(1, p / maxProb), 0.58);
        const barH = Math.max(2, scaled * maxBarH);

        if (p >= 0.2) {
          ctx.fillStyle = "#E03E36";
          ctx.globalAlpha = pulse;
          ctx.fillRect(x - 1.5, baseY - barH, 3.2, barH);
        } else if (p >= 0.03) {
          ctx.fillStyle = "#F5C518";
          ctx.globalAlpha = 0.9;
          ctx.fillRect(x - 1, baseY - barH, 2.2, barH);
        } else if (p >= 0.0025) {
          ctx.fillStyle = "#2450D6";
          ctx.globalAlpha = 0.78;
          ctx.fillRect(x - 0.8, baseY - barH, 1.6, barH);
        } else {
          ctx.fillStyle = "rgba(196, 196, 204, 0.28)";
          ctx.globalAlpha = 1;
          ctx.fillRect(x - 0.5, baseY - barH, 1, barH);
        }
      }
      ctx.globalAlpha = 1;

      // Label the two highest-probability turns from this mission's Snap posterior
      const [top1, top2] = snap.turn_localization_top_k;
      const peakTurn = top1 ? Number(top1.record_id.split("-")[1]) - 1 : 0;
      const peakX = padX + (peakTurn / (totalTurns - 1)) * plotW;
      ctx.font = '500 12px "Roboto Mono", monospace';
      ctx.fillStyle = "#F5F5F2";
      const labelText = [top1, top2]
        .filter(Boolean)
        .map((t) => `${turnRef(t.record_id)} · ${(t.probability * 100).toFixed(1)}%`)
        .join("  |  ");
      const textW = ctx.measureText(labelText).width;
      ctx.fillText(labelText, Math.max(padX, Math.min(width - padX - textW, peakX - textW + 14)), 16);

      // Axis turn ticks
      ctx.fillStyle = "#8E8E98";
      ctx.font = '400 11.5px "Roboto Mono", monospace';
      [0, 45, 90, 135, 178].forEach((tick) => {
        const tx = padX + (tick / (totalTurns - 1)) * plotW;
        ctx.fillText(`T${tick}`, Math.min(width - 42, tx - 6), height - 5);
      });

      // Scrubbing crosshair
      const hover = pointerWaveRef.current;
      if (hover) {
        ctx.strokeStyle = "#FFFFFF";
        ctx.lineWidth = 1.25;
        ctx.beginPath();
        ctx.moveTo(hover.x, 20);
        ctx.lineTo(hover.x, baseY);
        ctx.stroke();
      }

      rafId = requestAnimationFrame(renderWave);
    };

    rafId = requestAnimationFrame(renderWave);
    return () => {
      cancelAnimationFrame(rafId);
      ro.disconnect();
    };
  }, [turnSeries]);

  const handleOpticalMove = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      const rect = e.currentTarget.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      pointerOpticalRef.current = { x, y };

      const padX = 24;
      const plotW = Math.max(1, rect.width - padX * 2);
      const frac = Math.min(1, Math.max(0, (x - padX) / plotW));
      const tokenOffset = Math.round(frac * manifest.unique_tokens_total);

      // Determine layer
      const col = Math.floor(frac * manifest.matrix_1600.cols);
      let layerLabel = "L1 Repository";
      for (const layer of LAYER_META) {
        const span = manifest.matrix_1600.layer_col_spans[layer.id];
        if (span && col >= span[0] && col <= span[1]) {
          layerLabel = layer.short;
          break;
        }
      }

      // Snap to nearest evidence anchor within 3.5% horizontal radius
      let nearest: string | null = null;
      let bestDist = 0.035;
      for (const node of anchorNodes) {
        const d = Math.abs(node.frac - frac);
        if (d < bestDist) {
          bestDist = d;
          nearest = node.record_id;
        }
      }

      onHoverRecord(nearest);
      setLoupeInfo({ tokenOffset, layerLabel, nearestRecord: nearest });
      soundEngine.playLoupeTick(nearest ? 0.85 : 0.2);
    },
    [anchorNodes, manifest.matrix_1600, manifest.unique_tokens_total, onHoverRecord],
  );

  const handleOpticalClick = useCallback(() => {
    if (loupeInfo?.nearestRecord) {
      onSelectRecord(loupeInfo.nearestRecord);
    }
  }, [loupeInfo, onSelectRecord]);

  const handleWaveMove = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      const rect = e.currentTarget.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const padX = 24;
      const plotW = Math.max(1, rect.width - padX * 2);
      const frac = Math.min(1, Math.max(0, (x - padX) / plotW));
      const turn = Math.round(frac * (turnSeries.totalTurns - 1));
      const prob = turnSeries.probs[turn] ?? 0;
      const info = turnSeries.meta.get(turn);

      pointerWaveRef.current = { x, turn, prob };
      setWaveHover({
        turn,
        prob,
        recordId: info?.recordId ?? null,
        sourcePath: info?.sourcePath ?? null,
      });
      soundEngine.playLoupeTick(Math.min(1, prob * 1.6));
    },
    [turnSeries],
  );

  const handleWaveClick = useCallback(() => {
    if (waveHover?.recordId) {
      onSelectRecord(waveHover.recordId);
    } else {
      // Jump straight to top Snap spike (L3-0159) if user clicks near it
      onSelectRecord(snap.turn_localization_top_k[0]?.record_id ?? "L3-0159");
    }
  }, [onSelectRecord, snap.turn_localization_top_k, waveHover]);

  const handlePhysicsSwitch = (nextMode: RetrievalOverlayMode) => {
    onPhysicsModeChange(nextMode);
    if (nextMode === "b0_rag") {
      soundEngine.playRagEcho();
    } else if (nextMode === "none") {
      soundEngine.playSsaLock(verdict === "SHIP");
    } else {
      soundEngine.playLoupeTick(0.5);
    }
  };

  return (
    <motion.section
      aria-label="Act II: 1.65M-Token Sparse Attention Optical Field and Snap 1.3 Posterior Waveform"
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
      className="w-full bg-[var(--stage-bg)] text-[var(--stage-ink)]"
    >
      <div className="mx-auto max-w-[1320px] px-6 py-10 sm:px-10">
        {/* Stage Header & Interactive Physics Segmented Switch */}
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div>
            <h2 className="font-display text-[clamp(2rem,3.4vw,3rem)] leading-[1.04] text-[var(--stage-ink)]">
              {manifest.unique_tokens_total.toLocaleString()} tokens. One sparse pass.
            </h2>
            <p className="mt-2 max-w-[64ch] text-[15.5px] text-[var(--stage-ink-secondary)]">
              Scrub the optical field or click any glowing node to open its verbatim record. Toggle
              attention physics to compare SubQ SSA against BM25 RAG’s lexical echo trap.
            </p>
          </div>

          {/* Connected Segmented Physics Toggle (Zero Button Wall) */}
          <div
            role="radiogroup"
            aria-label="Attention retrieval physics mode"
            className="inline-flex rounded-[2px] border border-[var(--stage-rule-strong)] bg-[var(--stage-surface)] p-1"
          >
            {(
              [
                ["none", `SubQ SSA (${score("C")})`],
                ["b0_rag", `BM25 RAG (${score("B0")})`],
                ["b1_agent", `96K + rg (${score("B1")})`],
              ] as [RetrievalOverlayMode, string][]
            ).map(([mode, label]) => {
              const active = physicsMode === mode;
              return (
                <button
                  key={mode}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => handlePhysicsSwitch(mode)}
                  className="relative cursor-pointer rounded-[2px] px-3.5 py-2 text-[13.5px] font-medium transition-colors"
                >
                  {active && (
                    <motion.span
                      layoutId="physics-pill"
                      transition={{ type: "spring", stiffness: 420, damping: 32 }}
                      className="absolute inset-0 rounded-[2px] bg-[var(--stage-ink)]"
                    />
                  )}
                  <span
                    className={
                      active
                        ? "relative z-10 font-semibold text-[var(--stage-bg)]"
                        : "relative z-10 text-[var(--stage-ink-secondary)] hover:text-white"
                    }
                  >
                    {label}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Layer Legend & Live Optical Loupe Coordinate Readout */}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t border-[var(--stage-rule)] pt-4 text-[13.5px]">
          <div className="flex flex-wrap items-center gap-5">
            {LAYER_META.map((layer) => {
              const tok = manifest.layer_unique_tokens[layer.id] ?? 0;
              return (
                <div key={layer.id} className="inline-flex items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 shrink-0"
                    style={{ backgroundColor: layer.color }}
                  />
                  <span className="text-[var(--stage-ink-secondary)]">{layer.short}</span>
                  <span className="font-mono-tabular text-[var(--stage-ink-muted)]">
                    {tok >= 1_000_000
                      ? `${(tok / 1_000_000).toFixed(2)}M`
                      : `${(tok / 1_000).toFixed(1)}K`}
                  </span>
                </div>
              );
            })}
          </div>

          <div className="font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
            {loupeInfo ? (
              <span>
                {loupeInfo.layerLabel} · tok {loupeInfo.tokenOffset.toLocaleString()}
                {loupeInfo.nearestRecord ? (
                  <span className="ml-2 text-[var(--subq-yellow)]">
                    [{loupeInfo.nearestRecord} — click to inspect]
                  </span>
                ) : null}
              </span>
            ) : (
              <span className="text-[var(--stage-ink-muted)]">
                Move cursor across field to scrub 1.65M tokens
              </span>
            )}
          </div>
        </div>

        {/* Upper 60fps Canvas: 1.65M-Token Sparse Provenance Optical Field */}
        <div className="mt-3 overflow-hidden rounded-[2px] border border-[var(--stage-rule)]">
          <canvas
            ref={opticalCanvasRef}
            onMouseMove={handleOpticalMove}
            onMouseLeave={() => {
              pointerOpticalRef.current = null;
              setLoupeInfo(null);
              onHoverRecord(null);
            }}
            onClick={handleOpticalClick}
            className="block h-[242px] w-full cursor-crosshair"
            aria-label="Interactive 1.65M-token sparse attention optical field"
          />
        </div>

        {/* Lower Track: Live Snap 1.3 179-Turn Posterior Probability Waveform Ridge */}
        <div className="mt-6 border-t border-[var(--stage-rule)] pt-5">
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <div className="flex flex-wrap items-baseline gap-3">
              <h3 className="text-[15px] font-semibold text-[var(--stage-ink)]">
                Snap 1.3 Turn-Localization Waveform
              </h3>
              <span className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
                179 uncompacted turns · {snap.input_tokens.toLocaleString()} tok in{" "}
                {(snap.latency_ms / 1000).toFixed(2)}s · $0 output · 85.7% mass on Turns 158–159
              </span>
            </div>

            <div className="font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
              {waveHover ? (
                <span>
                  Turn {waveHover.turn} · posterior{" "}
                  <strong className="text-white">{(waveHover.prob * 100).toFixed(2)}%</strong>
                  {waveHover.recordId ? (
                    <span className="ml-2 text-[var(--subq-vermilion)]">
                      [{waveHover.recordId} — click to open]
                    </span>
                  ) : null}
                </span>
              ) : (
                <span className="text-[var(--stage-ink-muted)]">
                  Scrub waveform to inspect posterior peaks
                </span>
              )}
            </div>
          </div>

          <div className="mt-3 overflow-hidden rounded-[2px] border border-[var(--stage-rule)]">
            <canvas
              ref={waveformCanvasRef}
              onMouseMove={handleWaveMove}
              onMouseLeave={() => {
                pointerWaveRef.current = null;
                setWaveHover(null);
              }}
              onClick={handleWaveClick}
              className="block h-[126px] w-full cursor-crosshair"
              aria-label="Snap 1.3 179-turn posterior probability waveform"
            />
          </div>
        </div>
      </div>
    </motion.section>
  );
}
