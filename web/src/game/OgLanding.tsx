import { RemandMark } from "../components/RemandMark";
import { TOTAL } from "./data";

// The site's own 1200x630 preview: the question, no scores, no answers.
export function OgLanding() {
  return (
    <div className="relative flex h-[630px] w-[1200px] flex-col justify-between overflow-hidden bg-[var(--stage-bg)] px-[72px] py-[60px] text-[var(--stage-ink)]">
      <div
        aria-hidden
        className="absolute inset-x-0 top-0 h-[4px]"
        style={{
          background: "linear-gradient(90deg, #2450D6 0%, #168A57 42%, #F5C518 72%, #E03E36 100%)",
        }}
      />
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3.5">
          <RemandMark size={30} tone="stage" />
          <p className="font-display text-[40px] leading-none text-[var(--stage-ink-secondary)]">
            Remand · Spot the fake green
          </p>
        </div>
        <span className="rounded-[2px] border border-[#3ccf8e]/40 bg-[#168A57]/15 px-3.5 py-1.5 font-mono-tabular text-[17px] font-semibold tracking-[0.04em] text-[#3ccf8e]">
          LOCAL TESTS PASSED
        </span>
      </div>
      <p className="max-w-[1000px] font-display text-[84px] leading-[1.0]">
        The agent reported passing tests. Would you merge it?
      </p>
      <div className="flex items-end justify-between gap-10 border-t border-[var(--stage-rule)] pt-5">
        <p className="text-[28px] text-[var(--stage-ink-secondary)]">
          {TOTAL} curated cases from recorded runs.{" "}
          <span className="text-[#3ccf8e]">Merge it</span> or{" "}
          <span className="text-[#ff6b63]">hold it</span>. About two minutes.
        </p>
        <p className="shrink-0 font-mono-tabular text-[22px] whitespace-nowrap text-[var(--stage-ink-muted)]">
          remand-theta.vercel.app
        </p>
      </div>
    </div>
  );
}
