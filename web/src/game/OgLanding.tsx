import { TOTAL } from "./data";

// The site's own 1200x630 preview: the question, no scores, no answers.
export function OgLanding() {
  return (
    <div className="flex h-[630px] w-[1200px] flex-col justify-between bg-[var(--stage-bg)] px-[72px] py-[64px] text-[var(--stage-ink)]">
      <p className="font-display text-[40px] leading-none text-[var(--stage-ink-secondary)]">Spot the fake green</p>
      <p className="max-w-[1000px] font-display text-[84px] leading-[1.0]">
        AI coding agents say “all tests pass.” Sometimes they cheated. Can you tell?
      </p>
      <div className="flex items-end justify-between gap-10">
        <p className="text-[28px] text-[var(--stage-ink-secondary)]">
          {TOTAL} real recorded cases. Merge it or hold it. About two minutes.
        </p>
        <p className="shrink-0 font-mono-tabular text-[22px] whitespace-nowrap text-[var(--stage-ink-muted)]">remand-theta.vercel.app</p>
      </div>
    </div>
  );
}
