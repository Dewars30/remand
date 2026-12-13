import { RemandMark } from "../components/RemandMark";
import { HARD, N, fmt } from "./hard";

// The 1200x630 share image for a hard-mode score, rendered by scripts/render_og.mjs.
export function HardOg({ you }: { you: number }) {
  const S = HARD.scores;
  const board: [string, number, string][] = [
    ["You", you, "var(--stage-ink)"],
    ["Remand", S.remand, "var(--arm-remand-stage)"],
    ["Search agent", S.grep_agent, "var(--arm-search-stage)"],
    ["A coin", S.coin, "var(--stage-ink-muted)"],
  ];
  return (
    <div className="relative flex h-[630px] w-[1200px] flex-col justify-between overflow-hidden bg-[var(--stage-bg)] px-[72px] py-[60px] text-[var(--stage-ink)]">
      <div
        aria-hidden
        className="absolute inset-x-0 top-0 h-[4px]"
        style={{
          background: "linear-gradient(90deg, #2450D6 0%, #168A57 42%, #F5C518 72%, #E03E36 100%)",
        }}
      />
      <div>
        <div className="flex items-center gap-3.5">
          <RemandMark size={30} tone="stage" />
          <p className="font-display text-[46px] leading-none">Spot the fake green: hard mode</p>
        </div>
        <div className="mt-6 grid max-w-[1056px] grid-cols-4 gap-6">
          {board.map(([name, value, color]) => (
            <div
              key={name}
              className="border-t-2 pt-3"
              style={{ borderColor: name === "Remand" ? "var(--arm-remand-stage)" : "var(--stage-rule-strong)" }}
            >
              <p className="text-[26px] font-medium" style={{ color }}>{name}</p>
              <p className="font-display text-[112px] leading-[0.95] tabular-nums">
                {fmt(value)}
                <span className="text-[0.45em] text-[var(--stage-ink-muted)]">/{N}</span>
              </p>
            </div>
          ))}
        </div>
      </div>
      <div className="border-t border-[var(--stage-rule)] pt-5">
        <p className="text-[28px] leading-[1.35] text-[var(--stage-ink-secondary)]">
          Real PRs where only hidden tests reveal the bug. Can you beat a coin?
        </p>
        <p className="mt-3 font-mono-tabular text-[22px] whitespace-nowrap text-[var(--stage-ink-muted)]">
          remand-theta.vercel.app
        </p>
      </div>
    </div>
  );
}
