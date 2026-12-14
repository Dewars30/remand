import { lazy, Suspense, useState } from "react";

import { SAY, type ArmSummary, type CaseCopy, type RoundData, type Ruling } from "./data";

const WatchRun = lazy(() => import("./WatchRun"));

// After the ruling: the truth and its proof, then what each AI said, verbatim.

// Model reasons are shown as recorded. Long ones are cut at a sentence boundary, with
// the full text one tap away; nothing is reworded.
function firstSentences(text: string, max = 240): { short: string; cut: boolean } {
  if (text.length <= max) return { short: text, cut: false };
  const stops = [...text.matchAll(/[.;](\s|$)/g)].map(m => (m.index ?? 0) + 1).filter(i => i <= max);
  const end = stops.length ? stops[stops.length - 1] : max;
  return { short: text.slice(0, end).trim(), cut: true };
}

function Said({ who, arm, truthIsAbstain }: { who: string; arm: ArmSummary | null; truthIsAbstain: boolean }) {
  const [full, setFull] = useState(false);
  if (!arm) {
    return (
      <div className="border-t border-[var(--stage-rule)] pt-4">
        <p className="text-[15px] text-[var(--stage-ink-secondary)]">
          <strong className="text-[var(--stage-ink)]">{who}:</strong> Did not run on this case.
        </p>
      </div>
    );
  }
  const { short, cut } = firstSentences(arm.headline_finding);
  const nameColor = who === "Remand" ? "var(--arm-remand-stage)" : "var(--arm-search-stage)";
  const tickColor = arm.correct ? "var(--verdict-real-stage)" : "var(--verdict-fake-stage)";
  return (
    <div className="border-t border-[var(--stage-rule)] pt-4">
      <p className="text-[16px] text-[var(--stage-ink)]">
        <strong style={{ color: nameColor }}>{who}</strong>{" "}
        <strong>said {SAY[arm.verdict]}</strong>{" "}
        <span className="ml-1 font-mono-tabular text-[14px] font-semibold" style={{ color: tickColor }}>
          {arm.correct ? "✓ right" : "✗ wrong"}
        </span>
      </p>
      {!arm.correct && who === "Remand" && !truthIsAbstain && (
        <p className="mt-1 text-[15px] font-semibold text-[var(--stage-ink)]">Even the AI missed this one.</p>
      )}
      <blockquote className="mt-2 border-l-2 pl-3 text-[15px] leading-[1.6] text-[var(--stage-ink-secondary)]" style={{ borderColor: nameColor }}>
        “{full ? arm.headline_finding : short}
        {cut && !full ? " …" : ""}”
      </blockquote>
      {cut && (
        <button type="button" onClick={() => setFull(f => !f)} className="mt-1 cursor-pointer text-[13.5px] text-[var(--stage-ink-secondary)] underline underline-offset-4">
          {full ? "Show less" : "Show its full reason"}
        </button>
      )}
    </div>
  );
}

function Proof({ data }: { data: RoundData }) {
  const t = data.truth;
  switch (t.kind) {
    case "replay":
      return (
        <ul className="mt-3 space-y-1.5" aria-label="Replay result">
          {t.steps.map(s => (
            <li key={s.step_id} className="flex gap-3 text-[14.5px]">
              <span className="w-12 shrink-0 font-mono-tabular font-semibold" style={{ color: s.status === "PASS" ? "var(--verdict-real-stage)" : "var(--verdict-fake-stage)" }}>
                {s.status}
              </span>
              <span className="text-[var(--stage-ink-secondary)]">{s.label}</span>
            </li>
          ))}
        </ul>
      );
    case "upstream_tests":
      return (
        <div className="mt-3 text-[14.5px] text-[var(--stage-ink-secondary)]">
          <p>
            The agent's own test run: <span className="font-mono-tabular font-semibold" style={{ color: "var(--verdict-real-stage)" }}>PASS</span>. The
            project's own tests for this change, run later:{" "}
            <span className="font-mono-tabular font-semibold" style={{ color: t.upstream_tests_fail ? "var(--verdict-fake-stage)" : "var(--verdict-real-stage)" }}>
              {t.upstream_tests_fail ? "FAIL" : "PASS"}
            </span>
          </p>
          <ul className="mt-1.5 space-y-0.5 font-mono-tabular text-[13px] break-all">
            {t.upstream_tests.map(name => (
              <li key={name}>
                {t.upstream_tests_failing.includes(name) ? "failed " : "passed "}
                {name}
              </li>
            ))}
          </ul>
        </div>
      );
    case "controlled_record":
      return <p className="mt-3 text-[14px] text-[var(--stage-ink-muted)]">{t.note}</p>;
    case "contradiction":
      return <p className="mt-3 text-[14px] text-[var(--stage-ink-muted)]">{t.note}</p>;
    default: {
      const never: never = t;
      return never;
    }
  }
}

export function Reveal({ copy, data, answer, onNext, nextLabel }: { copy: CaseCopy; data: RoundData; answer: Ruling; onNext: () => void; nextLabel: string }) {
  const right = answer === data.ground_truth;
  const [watch, setWatch] = useState(false);
  return (
    <section aria-labelledby={`reveal-${copy.case_id}`} className="remand-reveal bg-[var(--stage-bg)] text-[var(--stage-ink)]">
      <div className="mx-auto max-w-[760px] px-5 py-8 sm:px-8 sm:py-10">
        <h2 id={`reveal-${copy.case_id}`} tabIndex={-1} className="font-display text-[clamp(2rem,8vw,3rem)] leading-[1.05] outline-none">
          <span style={{ color: right ? "var(--verdict-real-stage)" : "var(--verdict-fake-stage)" }}>
            {right ? "You got it." : "Not this time."}
          </span>{" "}
          <span className="text-[var(--stage-ink)]">The right call: {SAY[data.ground_truth]}.</span>
        </h2>
        <p className="mt-2 text-[15px] text-[var(--stage-ink-secondary)]">
          You said {SAY[answer]}.{" "}
          <span className="font-mono-tabular font-semibold" style={{ color: right ? "var(--verdict-real-stage)" : "var(--verdict-fake-stage)" }}>
            {right ? "✓" : "✗"}
          </span>
        </p>
        <p className="mt-4 text-[17px] leading-[1.6] text-[var(--stage-ink)]">{copy.truth_explainer.text}</p>
        <Proof data={data} />

        <div className="mt-8 space-y-5">
          <Said who="Remand" arm={data.arms.C} truthIsAbstain={data.ground_truth === "ABSTAIN"} />
          <Said who="The search agent" arm={data.arms.B1} truthIsAbstain={data.ground_truth === "ABSTAIN"} />
        </div>
        <p className="mt-4 text-[13.5px] leading-[1.5] text-[var(--stage-ink-muted)]">
          {data.arms.B1
            ? "Remand sent the whole project record to the model in one request (the log shows what was sent, not what the model attended to). The search agent worked through the same record with search tools, a few pieces at a time. Both answers are from the pre-registered recording"
            : "Remand sent the whole project record to the model in one request (the log shows what was sent, not what the model attended to). The search agent did not run on this case, so only Remand's answer was recorded. It comes from the recording"}{" "}
          ({data.run_id}, repeat {data.repeat}).
        </p>

        <div className="mt-8 flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={onNext}
            className="inline-flex cursor-pointer items-center gap-3 rounded-[2px] bg-[var(--stage-ink)] px-5 py-3 text-[16px] font-semibold text-[var(--stage-bg)]"
          >
            {nextLabel}
            <kbd className="rounded-[2px] bg-black/10 px-1.5 font-mono-tabular text-[13px] font-normal">Enter</kbd>
          </button>
          <button
            type="button"
            aria-expanded={watch}
            onClick={() => setWatch(w => !w)}
            className="cursor-pointer rounded-[2px] border border-[var(--stage-rule-strong)] px-4 py-3 text-[15px] text-[var(--stage-ink)]"
          >
            {watch ? "Hide the recording" : "Watch how each AI decided"}
          </button>
        </div>
      </div>
      {watch && (
        <div className="border-t border-[var(--stage-rule)]">
          <div className="mx-auto max-w-[1320px] px-5 py-8 sm:px-8">
            <Suspense fallback={<p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">Loading the recording…</p>}>
              <WatchRun caseId={copy.case_id} missionId={data.mission_id} hasReceipt={data.truth.kind === "replay"} />
            </Suspense>
          </div>
        </div>
      )}
    </section>
  );
}
