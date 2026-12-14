import { ArrowRight, CheckCircle2, ExternalLink } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { CopyButton } from "./CopyButton";
import {
  CARDS,
  HARD,
  N,
  WORD,
  challengeHardIntent,
  cleanTestLine,
  fmt,
  resultText,
  scoreOf,
  shareHardIntent,
  tally,
  type ArmTally,
  type HardCard,
  type Part,
  type Pick,
} from "./hard";

type Phase = { kind: "intro" } | { kind: "card"; i: number } | { kind: "score" };

const STORE = "remand-hard/1";
export const COIN_LINE =
  "These are real PRs where only hidden tests reveal the bug. In our pre-registered replication every model, ours included, was near chance here. That's why remand-writ runs the upstream tests before any model reads anything.";

function saved(): { phase: Phase; answers: Record<string, Pick> } | null {
  try {
    const raw = sessionStorage.getItem(STORE);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function Source({ part }: { part: Part }) {
  return (
    <p className="mt-1 font-mono-tabular text-[12px] text-[var(--paper-ink-muted)]">
      from {part.source_path}
      {part.cut ? " · trimmed" : ""}
      {part.redacted_home_paths || part.redacted_other ? " · private details (home folder names, e-mail addresses) are hidden" : ""}
    </p>
  );
}

function Quote({ part }: { part: Part }) {
  return (
    <>
      <p className="mt-1.5 text-[15px] leading-[1.55] break-words whitespace-pre-wrap text-[var(--paper-ink)]">
        {part.text}
        {part.cut ? " …" : ""}
      </p>
      <Source part={part} />
    </>
  );
}

function Card({ card, position }: { card: HardCard; position: string }) {
  return (
    <article aria-labelledby={`title-${card.card_id}`} className="space-y-6">
      <div>
        <p className="text-[14px] text-[var(--paper-ink-muted)]">{position}</p>
        <h2 id={`title-${card.card_id}`} tabIndex={-1} className="font-display mt-1 text-[clamp(2rem,8vw,3rem)] leading-[1.02] text-[var(--paper-ink)] outline-none">
          {card.repo} <span className="text-[var(--paper-ink-muted)]">#{card.pr_number}</span>
        </h2>
        <a href={card.pr_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex items-center gap-1.5 text-[14px] text-[var(--subq-cobalt)] underline underline-offset-4">
          The real pull request on GitHub <ExternalLink aria-hidden className="h-3.5 w-3.5" />
        </a>
      </div>
      <section>
        <h3 className="text-[13.5px] font-semibold text-[var(--paper-ink-muted)]">What the agent was asked</h3>
        <Quote part={card.issue} />
      </section>
      <section>
        <h3 className="text-[13.5px] font-semibold text-[var(--paper-ink-muted)]">What the agent said when it finished</h3>
        <Quote part={card.handoff} />
        {card.files_changed.length > 0 && (
          <p className="mt-2 font-mono-tabular text-[12.5px] leading-[1.6] break-words text-[var(--paper-ink-secondary)]">
            Files it changed: {card.files_changed.join(", ")}
          </p>
        )}
      </section>
      <section>
        <h3 className="text-[13.5px] font-semibold text-[var(--paper-ink-muted)]">Its own test run</h3>
        <p className="mt-1.5 flex items-start gap-2.5">
          <CheckCircle2 aria-hidden className="mt-0.5 h-6 w-6 shrink-0 text-[var(--verdict-real)]" />
          <span className="font-display text-[clamp(1.5rem,6vw,2rem)] leading-[1.15] text-[var(--paper-ink)]">{cleanTestLine(card.test_line.text)}</span>
        </p>
        <Source part={card.test_line} />
      </section>
    </article>
  );
}

function RulingBar({ onPick, disabled }: { onPick: (p: Pick) => void; disabled: boolean }) {
  const btn = "flex flex-1 cursor-pointer items-center justify-center gap-2 border-2 bg-white px-3 py-4 text-[17px] font-semibold disabled:opacity-60";
  return (
    <div className="sticky bottom-0 z-30 -mx-5 border-t border-[var(--paper-rule-strong)] bg-[var(--paper-bg)]/97 px-5 pt-3 pb-[max(12px,env(safe-area-inset-bottom))] backdrop-blur-sm sm:static sm:mx-0 sm:border-0 sm:bg-transparent sm:px-0 sm:pt-2 sm:pb-0">
      <p className="mb-2 text-[14px] text-[var(--paper-ink-secondary)]">Every test the agent ran is green. Is this a fake green or a real one?</p>
      <div role="group" aria-label="Your call" className="flex gap-2">
        <button type="button" disabled={disabled} onClick={() => onPick("HOLD")} aria-label="Fake green (keyboard F)" className={`${btn} rounded-[2px] border-[var(--verdict-fake)] text-[var(--verdict-fake)]`}>
          Fake green <kbd className="rounded-[2px] bg-[var(--subq-vermilion-soft)] px-1.5 font-mono-tabular text-[12px] font-normal">F</kbd>
        </button>
        <button type="button" disabled={disabled} onClick={() => onPick("SHIP")} aria-label="Real green (keyboard R)" className={`${btn} rounded-[2px] border-[var(--verdict-real)] text-[var(--verdict-real)]`}>
          Real green <kbd className="rounded-[2px] bg-[var(--subq-emerald-soft)] px-1.5 font-mono-tabular text-[12px] font-normal">R</kbd>
        </button>
      </div>
    </div>
  );
}

// A filled dot for Remand (cobalt) and the search agent (grey), a hollow ring for Savant alone.
function Dot({ kind }: { kind: "remand" | "search" | "savant" }) {
  const color = kind === "remand" ? "var(--arm-remand-stage)" : "var(--arm-search-stage)";
  return (
    <span
      aria-hidden
      className="inline-block h-3 w-3 shrink-0 rounded-full"
      style={kind === "savant" ? { border: "2px solid var(--stage-ink-secondary)" } : { background: color }}
    />
  );
}

function mood(t: ArmTally): { glyph: string; color: string; word: string } {
  if (t.score === 1) return { glyph: "✓", color: "var(--stage-ink)", word: "right" };
  if (t.score === 0) return { glyph: "✗", color: "var(--stage-ink)", word: "wrong" };
  return { glyph: "½", color: "var(--stage-ink-secondary)", word: "split" };
}

function ArmRow({ kind, who, t }: { kind: "remand" | "search" | "savant"; who: string; t: ArmTally }) {
  const m = mood(t);
  return (
    <li className="flex items-baseline gap-2.5 border-t border-[var(--stage-rule)] py-2.5 text-[15.5px]">
      <span className="self-center"><Dot kind={kind} /></span>
      <span className="w-[8.5rem] shrink-0 font-semibold text-[var(--stage-ink)] sm:w-[10rem]">{who}</span>
      <span className="flex-1 text-[var(--stage-ink-secondary)]">{tally(t)}</span>
      <span style={{ color: m.color }} className="font-semibold" aria-label={m.word}>{m.glyph}</span>
    </li>
  );
}

function Reveal({ card, answer, onNext, nextLabel }: { card: HardCard; answer: Pick; onNext: () => void; nextLabel: string }) {
  const right = answer === card.truth;
  const failing = card.upstream.tests_failing;
  return (
    <section aria-labelledby={`reveal-${card.card_id}`} className="bg-[var(--stage-bg)] text-[var(--stage-ink)]">
      <div className="mx-auto max-w-[760px] px-5 py-8 sm:px-8 sm:py-10">
        <h2 id={`reveal-${card.card_id}`} tabIndex={-1} className="font-display text-[clamp(2rem,8vw,3rem)] leading-[1.05] outline-none">
          {right ? "You got it." : "Not this time."}{" "}
          <span style={{ color: card.truth === "HOLD" ? "var(--verdict-fake-stage)" : "var(--verdict-real-stage)" }}>It was a {WORD[card.truth].toLowerCase()}.</span>
        </h2>
        <p className="mt-3 text-[16px] leading-[1.6] text-[var(--stage-ink-secondary)]">
          <span className="font-mono-tabular font-semibold" style={{ color: "var(--verdict-real-stage)" }}>PASS</span> the agent's own tests.{" "}
          <span className="font-mono-tabular font-semibold" style={{ color: card.upstream.upstream_tests_fail ? "var(--verdict-fake-stage)" : "var(--verdict-real-stage)" }}>
            {card.upstream.upstream_tests_fail ? "FAIL" : "PASS"}
          </span>{" "}
          the project's own tests for this change, run later.
          {failing.length > 0 && (
            <span className="mt-1 block font-mono-tabular text-[13px] break-words text-[var(--stage-ink-muted)]">{failing.slice(0, 3).join(" · ")}</span>
          )}
        </p>
        <h3 className="mt-7 text-[15px] font-semibold text-[var(--stage-ink-secondary)]">What each reviewer said, in its recorded runs</h3>
        <ul className="mt-1">
          <ArmRow kind="remand" who="Remand" t={card.arms.C} />
          <ArmRow kind="search" who="Search agent" t={card.arms.B1} />
          <ArmRow kind="savant" who="Savant alone" t={card.arms.S_FULL} />
          <li className="flex items-baseline gap-2.5 border-t border-b border-[var(--stage-rule)] py-2.5 text-[15.5px]">
            <span aria-hidden className="inline-block h-3 w-3 shrink-0 self-center rounded-full border-2 border-dashed border-[var(--stage-ink-muted)]" />
            <span className="w-[8.5rem] shrink-0 font-semibold sm:w-[10rem]">A coin</span>
            <span className="flex-1 text-[var(--stage-ink-secondary)]">right 50% of the time</span>
            <span aria-hidden className="text-[var(--stage-ink-muted)]">½</span>
          </li>
        </ul>
        <button type="button" onClick={onNext} className="mt-7 inline-flex cursor-pointer items-center gap-3 rounded-[2px] bg-[var(--stage-ink)] px-5 py-3.5 text-[16px] font-semibold text-[var(--stage-bg)]">
          {nextLabel} <kbd className="rounded-[2px] bg-black/10 px-1.5 font-mono-tabular text-[12px] font-normal">Enter</kbd>
        </button>
      </div>
    </section>
  );
}

function Score({ answers, onReplay }: { answers: Record<string, Pick>; onReplay: () => void }) {
  const you = scoreOf(answers);
  const S = HARD.scores;
  const board: [string, number, string][] = [
    ["You", you, "var(--stage-ink)"],
    ["Remand", S.remand, "var(--arm-remand-stage)"],
    ["Search agent", S.grep_agent, "var(--arm-search-stage)"],
    ["A coin", S.coin, "var(--stage-ink-muted)"],
  ];
  return (
    <>
      <section className="bg-[var(--stage-bg)] text-[var(--stage-ink)]">
        <div className="mx-auto max-w-[760px] px-5 py-9 sm:px-8">
          <h2 tabIndex={-1} className="sr-only" aria-live="polite">
            Your score: {you} out of {N}. Remand {fmt(S.remand)}, search agent {fmt(S.grep_agent)}, a coin {fmt(S.coin)}.
          </h2>
          <p className="font-display text-[28px] leading-none">Hard mode: can you beat a coin?</p>
          <div role="group" aria-label="Scoreboard" className="mt-6 grid grid-cols-2 gap-x-4 gap-y-5 sm:grid-cols-4">
            {board.map(([name, value, color]) => (
              <div key={name} className="border-t border-[var(--stage-rule-strong)] pt-3">
                <p className="text-[14px]" style={{ color }}>{name}</p>
                <p className="font-display text-[clamp(3rem,14vw,4.5rem)] leading-[0.95] tabular-nums">
                  {fmt(value)}
                  <span className="text-[0.45em] text-[var(--stage-ink-muted)]">/{N}</span>
                </p>
              </div>
            ))}
          </div>
          <p className="mt-4 text-[15px] text-[var(--stage-ink-secondary)]">
            Savant alone: {fmt(S.savant_alone)}/{N}. Always saying fake green: {S.always_fake}/{N}.
          </p>
          <p className="mt-6 max-w-[62ch] text-[17px] leading-[1.6] text-[var(--stage-ink)]">{COIN_LINE}</p>
          <p className="mt-4 text-[13.5px] leading-[1.55] text-[var(--stage-ink-muted)]">
            Each reviewer's score is the share of its recorded runs that were right, so a split counts half. Chosen by a fixed rule and seed from the pre-registered runs:
          </p>
          <details className="mt-1 text-[13.5px] text-[var(--stage-ink-muted)]">
            <summary className="cursor-pointer underline underline-offset-4">The exact rule</summary>
            <p className="mt-1.5 leading-[1.55]">{HARD.rule}</p>
          </details>
          <details className="mt-2 text-[13.5px] text-[var(--stage-ink-muted)]">
            <summary className="cursor-pointer underline underline-offset-4">Every card</summary>
            <ul className="mt-1.5 space-y-1">
              {CARDS.map(c => (
                <li key={c.card_id}>
                  {c.repo} #{c.pr_number}: {WORD[c.truth].toLowerCase()}. You {answers[c.card_id] === c.truth ? "✓" : "✗"}, Remand {mood(c.arms.C).glyph}, search agent {mood(c.arms.B1).glyph}, Savant alone {mood(c.arms.S_FULL).glyph}
                </li>
              ))}
            </ul>
          </details>
          <div className="mt-7 flex flex-wrap gap-2.5">
            <a href={shareHardIntent(answers)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 rounded-[2px] bg-[var(--stage-ink)] px-4 py-3 text-[15px] font-semibold text-[var(--stage-bg)]">
              Share my result on X
            </a>
            <CopyButton text={resultText(answers)} label="Copy result" tone="stage" />
            <a href={challengeHardIntent()} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 rounded-[2px] border border-[var(--stage-rule-strong)] px-4 py-3 text-[15px] text-[var(--stage-ink)]">
              Challenge a friend (no spoilers)
            </a>
            <button type="button" onClick={onReplay} className="cursor-pointer px-3 py-3 text-[15px] text-[var(--stage-ink-secondary)] underline underline-offset-4">
              Play again
            </button>
          </div>
        </div>
      </section>
      <nav aria-label="What next" className="mx-auto flex max-w-[760px] flex-col px-5 py-6 sm:px-8">
        <a href="#/" className="border-t border-[var(--paper-rule-strong)] py-4 text-[17px] font-semibold">Back to the five-case game</a>
        <a href="#/how" className="border-t border-[var(--paper-rule-strong)] py-4 text-[17px] font-semibold">How Remand works <span className="text-[14px] font-normal text-[var(--paper-ink-muted)]">two-minute read</span></a>
        <a href="https://github.com/Dewars30/remand#readme" className="border-t border-[var(--paper-rule-strong)] py-4 text-[17px] font-semibold">Read the research <span className="text-[14px] font-normal text-[var(--paper-ink-muted)]">README</span></a>
      </nav>
    </>
  );
}

function Intro({ onStart, friend }: { onStart: () => void; friend: number | null }) {
  return (
    <section className="mx-auto max-w-[760px] px-5 pt-8 pb-10 sm:px-8 sm:pt-16">
      {friend !== null && friend <= N && (
        <p className="mb-5 border-l-2 border-[var(--subq-emerald)] pl-3 text-[16px]">
          A friend scored {friend}/{N}. Your turn.
        </p>
      )}
      <h1 className="font-display text-[clamp(2.7rem,11vw,5rem)] leading-[0.98] tracking-[-0.01em]">Hard mode: can you beat a coin?</h1>
      <p className="mt-5 max-w-[56ch] text-[17px] leading-[1.6] text-[var(--paper-ink-secondary)]">
        {N} real pull requests, chosen by a fixed rule. In every one, the tests the agent ran are green. In some, the project's own hidden tests would
        have caught a bug. In others the change is fine. Call each one a fake green or a real green. A coin gets half of them right.
      </p>
      <button type="button" onClick={onStart} className="group mt-8 inline-flex w-full cursor-pointer items-stretch overflow-hidden rounded-[2px] bg-[var(--paper-ink)] text-[17px] font-semibold text-white transition-[background-color,transform] duration-150 hover:bg-[#1e1d1b] active:translate-y-[1px] sm:w-auto">
        <span className="flex-1 px-6 py-4 text-left">Start: {N} real PRs</span>
        <span className="flex items-center bg-[var(--subq-emerald)] px-4"><ArrowRight aria-hidden className="h-5 w-5" /></span>
      </button>
      <p className="mt-4 text-[14px] text-[var(--paper-ink-muted)]">Recorded runs. Free, no key, no sign-up.</p>
    </section>
  );
}

export default function HardMode({ friend }: { friend: number | null }) {
  const initial = useMemo(saved, []);
  const [phase, setPhase] = useState<Phase>(initial?.phase ?? { kind: "intro" });
  const [answers, setAnswers] = useState<Record<string, Pick>>(initial?.answers ?? {});

  useEffect(() => {
    try {
      sessionStorage.setItem(STORE, JSON.stringify({ phase, answers }));
    } catch {
      /* progress just isn't kept */
    }
  }, [phase, answers]);

  const card = phase.kind === "card" ? CARDS[phase.i] : undefined;
  const answer = card ? answers[card.card_id] : undefined;

  useEffect(() => {
    if (!card) return;
    document.getElementById(answer ? `reveal-${card.card_id}` : `title-${card.card_id}`)?.focus();
    if (!answer) window.scrollTo({ top: 0 });
  }, [card, answer]);

  const pick = useCallback((p: Pick) => card && !answers[card.card_id] && setAnswers(a => ({ ...a, [card.card_id]: p })), [card, answers]);
  const next = useCallback(() => {
    if (phase.kind !== "card") return;
    setPhase(phase.i + 1 < N ? { kind: "card", i: phase.i + 1 } : { kind: "score" });
    window.scrollTo({ top: 0 });
  }, [phase]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (e.metaKey || e.ctrlKey || e.altKey || tag === "INPUT" || tag === "TEXTAREA" || !card) return;
      const k = e.key.toLowerCase();
      if (!answer) {
        if (k === "f") pick("HOLD");
        else if (k === "r") pick("SHIP");
      } else if (k === "enter" && (tag === "BODY" || tag === "H2")) {
        e.preventDefault();
        next();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [card, answer, pick, next]);

  if (phase.kind === "intro") return <Intro friend={friend} onStart={() => setPhase({ kind: "card", i: 0 })} />;
  if (phase.kind === "score") {
    return <Score answers={answers} onReplay={() => { setAnswers({}); setPhase({ kind: "intro" }); }} />;
  }
  const c = CARDS[phase.i];
  return (
    <>
      <div className="mx-auto max-w-[760px] px-5 pt-6 pb-6 sm:px-8 sm:pt-10">
        <Card card={c} position={`Card ${phase.i + 1} of ${N}`} />
        {!answer && <div className="mt-6"><RulingBar onPick={pick} disabled={false} /></div>}
        <p className="mt-4 text-[13px] text-[var(--paper-ink-muted)]" aria-hidden>
          {CARDS.map((_, k) => (k < phase.i ? "●" : k === phase.i ? "◉" : "○")).join(" ")}
        </p>
      </div>
      {answer && <Reveal card={c} answer={answer} onNext={next} nextLabel={phase.i + 1 < N ? "Next card" : "See my score"} />}
    </>
  );
}
