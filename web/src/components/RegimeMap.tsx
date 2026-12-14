import { useState } from "react";

import { claims } from "../lib/claims";

// The regime map as a dot plot, drawn from claims.generated.json (so the claims drift check
// covers it): one row per regime, a track from none right to all right, a dashed chance line,
// a filled dot for Remand (cobalt) and the search agent (grey), a hollow ring for Savant alone,
// each labelled with its own fraction. Nothing here is typed; every value and label is computed.

const CHANCE = 0.5;
type Arm = "remand" | "search" | "savant";
const ARMS: { arm: Arm; who: string }[] = [
  { arm: "remand", who: "Remand" },
  { arm: "search", who: "Search agent" },
  { arm: "savant", who: "Savant alone" },
];

interface Cell {
  k?: number;
  n?: number;
  balanced_accuracy?: number;
  n_scored?: number;
}
interface Dot {
  value: number;
  label: string;
}
interface Row {
  key: string;
  regime: string;
  evidence: string;
  wins: string;
  metric: string;
  n: string;
  dots: Record<Arm, Dot> | null;
  text?: string;
}

const prereg = claims.prereg;
const frac = (c: Cell): Dot => ({ value: (c.k ?? 0) / (c.n ?? 1), label: `${c.k}/${c.n}` });
const bal = (c: Cell): Dot => ({ value: c.balanced_accuracy ?? 0, label: (c.balanced_accuracy ?? 0).toFixed(2) });

function pick(match: (evidence: string) => boolean) {
  return (claims.regime_map ?? []).find(r => match(r.evidence)) as
    | { regime: string; evidence: string; wins?: string }
    | undefined;
}

function rows(): Row[] {
  const out: Row[] = [];
  const add = (key: string, src: ReturnType<typeof pick>, r: Omit<Row, "key" | "regime" | "evidence" | "wins">) => {
    if (src) out.push({ key, regime: src.regime, evidence: src.evidence, wins: src.wins ?? "", ...r });
  };
  const p5 = prereg.part5;
  if (p5?.scorecard) {
    const byArm = Object.fromEntries(p5.scorecard.map(row => [row.arm, row]));
    const c = byArm.C;
    const b1 = byArm.B1;
    const sf = byArm.S_FULL;
    if (c && b1 && sf) {
      add("part5", pick(e => e.startsWith("Part 5")), {
        metric: "share of runs right",
        n: `n = ${sf.n_scored} (Savant alone & search), ${c.n_scored} (Remand)`,
        dots: {
          remand: { value: c.k_correct / c.n_scored, label: `${c.k_correct}/${c.n_scored}` },
          search: { value: b1.k_correct / b1.n_scored, label: `${b1.k_correct}/${b1.n_scored}` },
          savant: { value: sf.k_correct / sf.n_scored, label: `${sf.k_correct}/${sf.n_scored}` },
        },
      });
    }
  }
  const p1 = prereg.prereg1.arms;
  add("part1", pick(e => e.startsWith("Part 1")), {
    metric: "share of runs right",
    n: `n = ${p1.C.n} runs`,
    dots: { remand: frac(p1.C), search: frac(p1.B1), savant: frac(p1.S_FULL) },
  });
  const e8 = prereg.e8;
  add("e8", pick(e => e.includes("E8")), {
    metric: "abstained on a contradiction",
    n: `n = ${e8.C.abstain_recall_n} runs`,
    dots: null,
    text: `Remand abstained ${e8.C.abstain_recall_k}/${e8.C.abstain_recall_n} vs Snap alone ${e8.SNAP_L234.abstain_recall_k}/${e8.SNAP_L234.abstain_recall_n}`,
  });
  const balRow = (key: string, src: ReturnType<typeof pick>, d: { C: Cell; B1: Cell; S_FULL: Cell }) =>
    add(key, src, {
      metric: "balanced accuracy",
      n: `n = ${d.C.n_scored} runs`,
      dots: { remand: bal(d.C), search: bal(d.B1), savant: bal(d.S_FULL) },
    });
  balRow("part4", pick(e => e.startsWith("Part 4")), prereg.part4);
  balRow("e6", pick(e => e.includes("E6")), prereg.e6);
  balRow("e9", pick(e => e.includes("E9")), prereg.e9_over_384k);
  return out;
}

const ROWS = rows();

const color = (arm: Arm) => (arm === "remand" ? "var(--arm-remand)" : arm === "search" ? "var(--arm-search)" : "var(--paper-ink)");

function Mark({ arm, size = 14 }: { arm: Arm; size?: number }) {
  return (
    <span
      aria-hidden
      className="inline-block shrink-0 rounded-full"
      style={{
        width: size,
        height: size,
        background: arm === "savant" ? "var(--paper-bg)" : color(arm),
        border: arm === "savant" ? `2px solid ${color(arm)}` : "none",
      }}
    />
  );
}

function Track({ dots }: { dots: Record<Arm, Dot> }) {
  return (
    <div aria-hidden className="relative" style={{ height: ARMS.length * 24 }}>
      <div className="absolute inset-y-0 left-0 w-px bg-[var(--paper-rule-strong)]" />
      <div className="absolute inset-y-0 right-0 w-px bg-[var(--paper-rule-strong)]" />
      <div className="absolute inset-y-0 border-l border-dashed border-[var(--paper-ink-muted)]" style={{ left: `${CHANCE * 100}%` }} />
      {ARMS.map(({ arm }, lane) => {
        const d = dots[arm];
        const flip = d.value > 0.7;
        return (
          <div key={arm} className="absolute inset-x-0 flex items-center" style={{ top: lane * 24, height: 24 }}>
            <div className="absolute inset-x-0 top-1/2 h-px bg-[var(--paper-rule)]" />
            <div className="absolute flex -translate-x-1/2 items-center" style={{ left: `${d.value * 100}%` }}>
              <Mark arm={arm} />
              <span
                className="absolute font-mono-tabular text-[12.5px] whitespace-nowrap text-[var(--paper-ink)]"
                style={flip ? { right: 20 } : { left: 20 }}
              >
                {d.label}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Hypotheses() {
  const [open, setOpen] = useState(false);
  const list = prereg.hypotheses as { id: string; prediction: string; observed: string; outcome: string }[];
  const plain = (s: string) => s.replace(/[*`]/g, "");
  return (
    <div className="mt-6">
      <button
        type="button"
        aria-expanded={open}
        aria-controls="all-hypotheses"
        onClick={() => setOpen(o => !o)}
        className="cursor-pointer text-[14.5px] font-semibold text-[var(--subq-cobalt)] underline underline-offset-4"
      >
        {open ? "Hide the hypotheses" : "Show all hypotheses"}
      </button>
      {open && (
        <ol id="all-hypotheses" className="mt-3 space-y-3">
          {list.map(h => (
            <li key={h.id} className="border-t border-[var(--paper-rule)] pt-3 text-[14.5px] leading-[1.55]">
              <p className="font-semibold">
                {plain(h.id)}: <span className="font-normal text-[var(--paper-ink-secondary)]">{plain(h.prediction)}</span>
              </p>
              <p className="mt-0.5 text-[var(--paper-ink-secondary)]">
                Observed {plain(h.observed)}. <strong className="text-[var(--paper-ink)]">{plain(h.outcome)}.</strong>
              </p>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

export function RegimeMap() {
  return (
    <div>
      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-[14px] text-[var(--paper-ink-secondary)]" aria-label="Key">
        {ARMS.map(({ arm, who }) => (
          <li key={arm} className="inline-flex items-center gap-2">
            <Mark arm={arm} size={12} /> {who}
          </li>
        ))}
        <li className="inline-flex items-center gap-2">
          <span aria-hidden className="inline-block h-3.5 border-l border-dashed border-[var(--paper-ink-muted)]" /> chance
        </li>
      </ul>
      <ol className="mt-4 overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
        {ROWS.map((r, idx) => {
          const highlight = r.key === "part5" || r.key === "part1" || r.key === "e8";
          return (
            <li
              key={r.key}
              className={`grid gap-x-8 gap-y-2 px-5 py-5 md:grid-cols-[minmax(0,15rem)_minmax(0,1fr)_minmax(0,18rem)] ${
                idx > 0 ? "border-t border-[var(--paper-rule)]" : ""
              } ${highlight ? "bg-[var(--subq-cobalt-soft)]/55" : ""}`}
            >
            <div>
              <h3 className="text-[15.5px] leading-[1.35] font-semibold">{r.regime}</h3>
              <p className="mt-1 text-[13.5px] leading-[1.45] text-[var(--paper-ink-muted)]">{r.evidence}</p>
            </div>
            <div className="min-w-0 self-center">
              {r.dots ? (
                <>
                  <Track dots={r.dots} />
                  <p aria-hidden className="mt-1 flex justify-between font-mono-tabular text-[12px] text-[var(--paper-ink-muted)]">
                    <span>none right</span>
                    <span>all right</span>
                  </p>
                  <p className="font-mono-tabular text-[12px] text-[var(--paper-ink-muted)]">{r.metric} · {r.n}</p>
                  <p className="sr-only">
                    {ARMS.map(({ arm, who }) => `${who} ${r.dots?.[arm].label}`).join(", ")}; {r.metric}; chance line shown.
                  </p>
                </>
              ) : (
                <p className="text-[17px] font-semibold text-[var(--paper-ink)]">
                  {r.text} <span className="block font-mono-tabular text-[12px] font-normal text-[var(--paper-ink-muted)]">{r.metric} · {r.n}</span>
                </p>
              )}
            </div>
            <p className="text-[14.5px] leading-[1.5] text-[var(--paper-ink-secondary)]">
              <strong className="text-[var(--paper-ink)]">What wins: </strong>
              {r.wins}
            </p>
            </li>
          );
        })}
      </ol>
      <Hypotheses />
    </div>
  );
}
