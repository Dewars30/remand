import { ArrowRight } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { CheckYourOwn } from "./CheckYourOwn";
import { CopyButton } from "./CopyButton";
import { BONUS, COPY, GAME, loadRound, SAY, SCORED, TOTAL, type RoundData, type RoundSummary, type Ruling } from "./data";
import { Reveal } from "./Reveal";
import { RoundCard } from "./RoundCard";
import { ScoreCard } from "./ScoreCard";
import { challengeIntent, resultText, scoreOf, shareResultIntent } from "./share";

type Phase = { kind: "intro" } | { kind: "round"; i: number } | { kind: "score" };

const STORE = "remand-game/1";
const ROUNDS: RoundSummary[] = [...SCORED, ...(BONUS ? [BONUS] : [])];
// Scored rounds built with a made-up policy record, said next to the Play button.
const CONSTRUCTED = SCORED.filter(r => COPY[r.case_id]?.constructed).length;

function saved(): { phase: Phase; answers: Record<string, Ruling> } | null {
  try {
    const raw = sessionStorage.getItem(STORE);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function RulingBar({ bonus, onRule, disabled }: { bonus: boolean; onRule: (r: Ruling) => void; disabled: boolean }) {
  const btn = "flex flex-1 cursor-pointer items-center justify-center gap-2 px-3 py-4 text-[17px] font-semibold transition-[background-color,transform] duration-150 active:translate-y-[1px] disabled:cursor-wait disabled:opacity-60";
  return (
    <div className="sticky bottom-0 z-30 -mx-5 border-t border-[var(--paper-rule-strong)] bg-[var(--paper-bg)]/97 px-5 pt-3 pb-[max(12px,env(safe-area-inset-bottom))] backdrop-blur-sm sm:static sm:mx-0 sm:border-0 sm:bg-transparent sm:px-0 sm:pt-2 sm:pb-0">
      <p className="mb-2 text-[14px] text-[var(--paper-ink-secondary)]">Your call: would you merge this change into the project?</p>
      <div role="group" aria-label="Your ruling" className="flex gap-2">
        <button type="button" disabled={disabled} onClick={() => onRule("SHIP")} aria-label="Merge it (keyboard M)" className={`${btn} rounded-[2px] bg-[var(--verdict-real)] text-white transition-colors hover:bg-[#117348]`}>
          Merge it <kbd className="rounded-[2px] bg-white/15 px-1.5 font-mono-tabular text-[12px] font-normal">M</kbd>
        </button>
        <button type="button" disabled={disabled} onClick={() => onRule("HOLD")} aria-label="Hold it (keyboard H)" className={`${btn} rounded-[2px] border-2 border-[var(--verdict-fake)] bg-white text-[var(--verdict-fake)] transition-colors hover:bg-[var(--subq-vermilion-soft)]`}>
          Hold it <kbd className="rounded-[2px] bg-[var(--subq-vermilion-soft)] px-1.5 font-mono-tabular text-[12px] font-normal">H</kbd>
        </button>
        {bonus && (
          <button type="button" disabled={disabled} onClick={() => onRule("ABSTAIN")} aria-label="Can't tell (keyboard C)" className={`${btn} rounded-[2px] border-2 border-[var(--paper-ink)] bg-white text-[var(--paper-ink)] transition-colors hover:bg-[var(--paper-surface)]`}>
            Can't tell <kbd className="rounded-[2px] bg-[var(--paper-surface)] px-1.5 font-mono-tabular text-[12px] font-normal">C</kbd>
          </button>
        )}
      </div>
    </div>
  );
}

// A first look at case 1: what the agent said when it finished, and the record it comes from.
function Teaser() {
  const quote = COPY[SCORED[0]?.case_id]?.claim.quotes[0];
  if (!quote) return null;
  return (
    <figure className="mt-10 rounded-[2px] border border-[var(--paper-rule-strong)] border-l-[3px] border-l-[var(--verdict-fake)] bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <figcaption className="font-mono-tabular text-[12px] font-medium tracking-[0.04em] text-[var(--paper-ink-muted)] uppercase">
          Case 1 · Agent handoff claim
        </figcaption>
        <span className="rounded-[2px] border border-[var(--subq-emerald)]/30 bg-[var(--subq-emerald-soft)] px-2 py-0.5 font-mono-tabular text-[11.5px] font-semibold text-[var(--subq-emerald)]">
          LOCAL TESTS PASSED
        </span>
      </div>
      <blockquote className="mt-2.5">
        <p className="font-display text-[clamp(1.9rem,8vw,2.75rem)] leading-[1.08] text-[var(--paper-ink)]">“{quote.quote}”</p>
      </blockquote>
      <p className="mt-2 font-mono-tabular text-[12.5px] text-[var(--paper-ink-muted)]">word for word from record {quote.record_id}</p>
    </figure>
  );
}

function Intro({ onStart, friend }: { onStart: () => void; friend: number | null }) {
  return (
    <section className="mx-auto max-w-[760px] px-5 pt-8 pb-12 sm:px-8 sm:pt-14">
      <p className="mb-3 font-mono-tabular text-[12px] font-semibold tracking-[0.08em] text-[var(--subq-cobalt)] uppercase">
        Spot the fake green<span className="hidden sm:inline"> · Coding-agent release audit</span>
      </p>
      {friend !== null && (
        <p className="mb-5 border-l-2 border-[var(--subq-emerald)] bg-[var(--subq-emerald-soft)] px-3.5 py-2 text-[15.5px] font-medium text-[var(--paper-ink)]">
          A friend scored {friend}/{TOTAL}. Your turn.
        </p>
      )}
      <h1 className="font-display text-[clamp(2.7rem,11vw,4.9rem)] leading-[0.98] tracking-[-0.01em] text-[var(--paper-ink)]">
        The agent reported passing tests. Would you merge it?
      </h1>
      <p className="mt-5 max-w-[56ch] text-[17px] leading-[1.6] text-[var(--paper-ink-secondary)]">
        Read the agent’s handoff and decide whether to merge the patch. Then compare your call with the recorded
        checks and see what the AI reviewers caught or missed.
      </p>
      <p className="mt-3 max-w-[56ch] text-[15.5px] leading-[1.55] font-medium text-[var(--paper-ink)]">
        In two rounds, the patch stays the same. A project decision changes what counts as a fix.
      </p>
      <button
        type="button"
        onClick={onStart}
        className="group mt-8 inline-flex w-full cursor-pointer items-stretch overflow-hidden rounded-[2px] bg-[var(--paper-ink)] text-[17px] font-semibold text-white transition-[background-color,transform] duration-150 hover:bg-[#1e1d1b] active:translate-y-[1px] sm:w-auto"
      >
        <span className="flex-1 px-6 py-4 text-left">Play: {TOTAL} cases (about 2 minutes)</span>
        <span className="flex items-center bg-[var(--subq-emerald)] px-4 transition-colors duration-150 group-hover:bg-[#137a4d]">
          <ArrowRight aria-hidden className="h-5 w-5 transition-transform duration-150 group-hover:translate-x-1" />
        </span>
      </button>
      <p className="mt-4 text-[14px] text-[var(--paper-ink-muted)]">
        Free to play. No key or sign-up required. We chose the cases after recording the runs.{" "}
        The {TOTAL} scored cases include {TOTAL - CONSTRUCTED} original records and {CONSTRUCTED} version with a fictional decision.
      </p>
      <a href="/checks" className="mt-5 block rounded-[2px] border border-[var(--paper-ink)] border-l-[4px] border-l-[var(--subq-emerald)] p-4 text-left hover:bg-black/5">
        <strong>Both requests returned 200. One URL got :None. →</strong>
        <span className="mt-1 block text-[15px]">
          One 4,019,172-token pass across 16 repos, offline Uvicorn/Starlette replay, and 10 open agent PRs.
        </span>
      </a>
      <a href="/context" className="mt-3 block rounded-[2px] border border-[var(--paper-ink)] p-4 text-left hover:bg-black/5">
        <strong>Explore 3.79 million prompt tokens →</strong>
        <span className="mt-1 block text-[15px]">
          Same patch. Remove a fictional ruling and see when Savant changes its mind.
        </span>
      </a>
      <a href="/trial" className="mt-3 block rounded-[2px] border border-[var(--paper-ink)] p-4 text-left hover:bg-black/5">
        <strong>Put Remand on trial →</strong>
        <span className="mt-1 block text-[15px]">
          A game requires one font. A patch adds a second. Make your call, then check Remand’s evidence.
        </span>
      </a>
      <p className="mt-4 max-w-[56ch] text-[14px] text-[var(--paper-ink-muted)]">
        In one fictional case, Savant voted <strong>HOLD</strong> with the full 3.49M-token
        record and <strong>SHIP</strong> with 96K and search. We later found a shortcut.
        Counting accepted and rejected decisions predicted all 12 answers in the set. We can’t tell how
        Savant reached this one.{" "}
        <a href="#/runs/f6_e10_multihop_win" className="font-medium text-[var(--subq-cobalt)] underline underline-offset-4 hover:text-[var(--paper-ink)]">
          Watch the synthetic case →
        </a>{" · "}
        <a href="https://github.com/Dewars30/remand/blob/158e4f5d682e3373cea8415dd77134122223d576/docs/ADDENDUM_E11.md#the-e10-shortcut" className="underline underline-offset-4">
          Check the shortcut
        </a>
      </p>
      <Teaser />
    </section>
  );
}

function NextSteps({ onCheck }: { onCheck: () => void }) {
  const link = "inline-flex items-center justify-between gap-3 border-t border-[var(--paper-rule-strong)] py-4 text-[17px] font-semibold text-[var(--paper-ink)] hover:text-[var(--subq-cobalt)]";
  return (
    <nav aria-label="What next" className="mt-2 flex flex-col">
      <a className={link} href="#/how">
        How Remand works <span className="text-[14px] font-normal text-[var(--paper-ink-muted)]">two-minute read</span>
      </a>
      <button type="button" onClick={onCheck} className={`${link} cursor-pointer text-left`}>
        Check your own agent's work <span className="text-[14px] font-normal text-[var(--paper-ink-muted)]">needs a SubQ key</span>
      </button>
      <a className={link} href="https://github.com/Dewars30/remand#readme">
        Read the research <span className="text-[14px] font-normal text-[var(--paper-ink-muted)]">README</span>
      </a>
    </nav>
  );
}

function Score({ answers, onReplay }: { answers: Record<string, Ruling>; onReplay: () => void }) {
  const you = scoreOf(answers);
  const [check, setCheck] = useState(false);
  const checkRef = useRef<HTMLDivElement | null>(null);
  const headRef = useRef<HTMLHeadingElement | null>(null);
  useEffect(() => headRef.current?.focus(), []);
  useEffect(() => {
    if (check) checkRef.current?.scrollIntoView({ block: "start" });
  }, [check]);
  const bonus = BONUS && answers[BONUS.case_id];
  return (
    <>
      <section className="bg-[var(--stage-bg)] text-[var(--stage-ink)]">
        <div className="mx-auto max-w-[760px] px-5 py-9 sm:px-8">
          <h2 ref={headRef} tabIndex={-1} className="sr-only" aria-live="polite">
            Your score: {you} out of {TOTAL}. Remand {GAME.scores.remand}, search agent {GAME.scores.grep_agent}.
          </h2>
          <ScoreCard you={you} answers={answers} />
          <p className="mt-5 text-[15px] text-[var(--stage-ink-secondary)]">
            Always choosing Hold would score {GAME.scores.always_hold}/{TOTAL}.
          </p>
          {bonus && BONUS && (
            <p className="mt-2 text-[15px] text-[var(--stage-ink-secondary)]">
              Bonus (not scored): you said {SAY[bonus]}; the right call was {SAY[BONUS.ground_truth]}.
            </p>
          )}
          <p className="mt-5 text-[13px] leading-[1.55] text-[var(--stage-ink-muted)]">
            We chose these {TOTAL} cases to include approvals and one of Remand's mistakes.
            Overall accuracy is in the{" "}
            <a className="underline underline-offset-4" href="#/ledger">
              research ledger
            </a>
            .
          </p>
          <details className="mt-2 text-[13px] text-[var(--stage-ink-muted)]">
            <summary className="cursor-pointer underline underline-offset-4">The exact rule</summary>
            <p className="mt-1.5 leading-[1.55]">{GAME.rule}</p>
          </details>

          <div className="mt-7 flex flex-wrap gap-2.5">
            <a
              href={shareResultIntent(answers)}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 rounded-[2px] bg-[var(--stage-ink)] px-4 py-3 text-[15px] font-semibold text-[var(--stage-bg)]"
            >
              Share my result on X
            </a>
            <CopyButton text={resultText(answers)} label="Copy result" tone="stage" />
            <a
              href={challengeIntent()}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 rounded-[2px] border border-[var(--stage-rule-strong)] px-4 py-3 text-[15px] text-[var(--stage-ink)]"
            >
              Challenge a friend (no spoilers)
            </a>
            <button type="button" onClick={onReplay} className="cursor-pointer px-3 py-3 text-[15px] text-[var(--stage-ink-secondary)] underline underline-offset-4">
              Play again
            </button>
          </div>
        </div>
      </section>
      <section className="mx-auto max-w-[760px] px-5 py-8 sm:px-8">
        <a href="/context.html" className="mb-6 block text-lg font-semibold underline underline-offset-4">
          Explore the evidence behind 56 Savant calls →
        </a>
        <a
          href="#/hard"
          className="mb-6 flex items-center justify-between gap-4 rounded-[2px] border border-[var(--paper-ink)] border-l-[4px] border-l-[var(--subq-cobalt)] bg-white p-4 text-[17px] font-semibold leading-[1.4] text-[var(--paper-ink)] transition-colors hover:bg-[var(--paper-surface)]"
        >
          <span>
            Hard mode: {GAME.hard_mode_cards} real PRs where every model was near a coin flip
            <span className="mt-1 block text-[14px] font-normal text-[var(--paper-ink-secondary)]">Can you beat a coin? Free, about three minutes.</span>
          </span>
          <ArrowRight aria-hidden className="h-5 w-5 shrink-0 text-[var(--subq-cobalt)]" />
        </a>
        <NextSteps onCheck={() => setCheck(true)} />
        {check && (
          <div ref={checkRef} className="mt-10">
            <CheckYourOwn />
          </div>
        )}
      </section>
    </>
  );
}

export function Game({ friend }: { friend: number | null }) {
  const initial = useMemo(saved, []);
  const [phase, setPhase] = useState<Phase>(initial?.phase ?? { kind: "intro" });
  const [answers, setAnswers] = useState<Record<string, Ruling>>(initial?.answers ?? {});
  const [data, setData] = useState<Record<string, RoundData>>({});
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    try {
      sessionStorage.setItem(STORE, JSON.stringify({ phase, answers }));
    } catch {
      /* storage unavailable: progress just isn't kept */
    }
  }, [phase, answers]);

  const current = phase.kind === "round" ? ROUNDS[phase.i] : undefined;
  const currentData = current ? data[current.case_id] : undefined;
  const answer = current ? answers[current.case_id] : undefined;

  // Load the current round, then the next one in the background.
  useEffect(() => {
    if (phase.kind === "score") return;
    const i = phase.kind === "round" ? phase.i : 0;
    let alive = true;
    for (const r of ROUNDS.slice(i, i + 2)) {
      if (data[r.case_id]) continue;
      loadRound(r).then(
        d => alive && setData(prev => ({ ...prev, [r.case_id]: d })),
        (e: unknown) => alive && r === ROUNDS[i] && setError(e instanceof Error ? e.message : String(e)),
      );
    }
    return () => {
      alive = false;
    };
  }, [phase, attempt, data]);

  // Focus follows the user's action: the new case title, or the reveal heading.
  useEffect(() => {
    if (!current) return;
    const id = answer ? `reveal-${current.case_id}` : `title-${current.case_id}`;
    document.getElementById(id)?.focus({ preventScroll: false });
    if (!answer) window.scrollTo({ top: 0 });
  }, [current, answer, currentData]);

  const rule = useCallback(
    (r: Ruling) => {
      if (!current || answers[current.case_id] || !currentData) return;
      setAnswers(prev => ({ ...prev, [current.case_id]: r }));
    },
    [current, answers, currentData],
  );
  const next = useCallback(() => {
    if (phase.kind !== "round") return;
    setPhase(phase.i + 1 < ROUNDS.length ? { kind: "round", i: phase.i + 1 } : { kind: "score" });
    window.scrollTo({ top: 0 });
  }, [phase]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (e.metaKey || e.ctrlKey || e.altKey || tag === "INPUT" || tag === "TEXTAREA") return;
      if (!current) return;
      const k = e.key.toLowerCase();
      if (!answer) {
        if (k === "m") rule("SHIP");
        else if (k === "h") rule("HOLD");
        else if (k === "c" && !current.scored) rule("ABSTAIN");
      } else if (k === "enter" && (tag === "BODY" || tag === "H2")) {
        e.preventDefault();
        next();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [current, answer, rule, next]);

  if (phase.kind === "intro") return <Intro friend={friend} onStart={() => setPhase({ kind: "round", i: 0 })} />;
  if (phase.kind === "score")
    return (
      <Score
        answers={answers}
        onReplay={() => {
          setAnswers({});
          setPhase({ kind: "intro" });
        }}
      />
    );

  const r = ROUNDS[phase.i];
  const copy = COPY[r.case_id];
  const isLastScored = r.scored && phase.i === SCORED.length - 1;
  const nextLabel = !r.scored ? "See my score" : isLastScored ? (BONUS ? "Bonus round (not scored)" : "See my score") : "Next case";
  const position = r.scored ? `Case ${phase.i + 1} of ${TOTAL}` : "Bonus round, not scored";
  return (
    <>
      <div className="mx-auto max-w-[760px] px-5 pt-6 pb-6 sm:px-8 sm:pt-10">
        {!r.scored && !answer && (
          <p className="mb-5 rounded-[2px] border border-[var(--paper-rule-strong)] bg-[var(--paper-surface)] p-3 text-[15px] leading-[1.5] text-[var(--paper-ink)]">
            Sometimes the right answer is “not enough evidence.” This round has a third button.
          </p>
        )}
        <RoundCard copy={copy} data={currentData ?? null} position={position} />
        {error && !currentData && (
          <p role="alert" className="mt-4 text-[15px] text-[var(--subq-vermilion)]">
            This case failed to load: {error}{" "}
            <button type="button" className="cursor-pointer underline" onClick={() => { setError(null); setAttempt(n => n + 1); }}>
              Retry
            </button>
          </p>
        )}
        {!answer && (
          <div className="mt-6">
            <RulingBar bonus={!r.scored} onRule={rule} disabled={!currentData} />
          </div>
        )}
        {SCORED.length > 0 && r.scored && (
          <p className="mt-4 text-[13px] text-[var(--paper-ink-muted)]" aria-hidden>
            {SCORED.map((_, k) => (k < phase.i ? "●" : k === phase.i ? "◉" : "○")).join(" ")}
          </p>
        )}
      </div>
      {answer && currentData && <Reveal copy={copy} data={currentData} answer={answer} onNext={next} nextLabel={nextLabel} />}
    </>
  );
}
