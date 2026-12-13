import { RemandMark } from "../components/RemandMark";
import { GAME, SAY, SCORED, TOTAL, type Ruling } from "./data";
import { titleOf } from "./share";

// One score card, three uses: the end-of-game card, the 1200x630 share image (variant
// "og", rendered by Playwright at build time), and nothing else. Every score is
// computed from the recorded rounds in game.json.

interface Props {
  you?: number;
  answers?: Record<string, Ruling>;
  variant?: "page" | "og";
}

function Tick({ ok, label }: { ok: boolean | null; label: string }) {
  if (ok === null) return <span className="text-[var(--stage-ink-muted)]" aria-label={`${label}: not answered`}>–</span>;
  return (
    <span
      aria-label={`${label}: ${ok ? "right" : "wrong"}`}
      className="font-mono-tabular font-semibold"
      style={{ color: ok ? "var(--verdict-real-stage)" : "var(--verdict-fake-stage)" }}
    >
      {ok ? "✓" : "✗"}
    </span>
  );
}

export function ScoreCard({ you, answers, variant = "page" }: Props) {
  const og = variant === "og";
  const big = og ? "text-[112px]" : "text-[clamp(3.2rem,15vw,5.5rem)]";
  const scores: [string, number | undefined, string, string][] = [
    ["You", you, "you", "var(--stage-ink)"],
    ["Remand", GAME.scores.remand, "remand", "var(--arm-remand-stage)"],
    ["Search agent", GAME.scores.grep_agent, "agent", "var(--arm-search-stage)"],
  ];
  return (
    <div
      className={
        og
          ? "relative flex h-[630px] w-[1200px] flex-col justify-between overflow-hidden bg-[var(--stage-bg)] px-[72px] py-[60px] text-[var(--stage-ink)]"
          : "text-[var(--stage-ink)]"
      }
    >
      {og && (
        <div
          aria-hidden
          className="absolute inset-x-0 top-0 h-[4px]"
          style={{
            background: "linear-gradient(90deg, #2450D6 0%, #168A57 42%, #F5C518 72%, #E03E36 100%)",
          }}
        />
      )}
      <div>
        <div className="flex items-center gap-3.5">
          <RemandMark size={og ? 30 : 22} tone="stage" />
          <p className={og ? "font-display text-[46px] leading-none" : "font-display text-[28px] leading-none"}>
            Spot the fake green
          </p>
        </div>
        <div
          className={`mt-6 grid grid-cols-3 gap-5 ${og ? "max-w-[980px]" : ""}`}
          role="group"
          aria-label={`Scores out of ${TOTAL}: ${scores.map(([n, v]) => `${n} ${v ?? "not played"}`).join(", ")}`}
        >
          {scores.map(([name, value, key, accent]) => (
            <div
              key={key}
              className="border-t-2 pt-3"
              style={{ borderColor: key === "remand" ? "var(--arm-remand-stage)" : "var(--stage-rule-strong)" }}
            >
              <p className={og ? "text-[26px] font-medium" : "text-[14px] font-medium"} style={{ color: accent }}>
                {name}
              </p>
              <p className={`font-display leading-[0.95] tabular-nums ${big}`}>
                {value ?? "?"}
                <span className="text-[0.45em] text-[var(--stage-ink-muted)]">/{TOTAL}</span>
              </p>
            </div>
          ))}
        </div>
      </div>
      {og ? (
        <div>
          <p className="text-[28px] leading-[1.35] text-[var(--stage-ink-secondary)]">
            The agent reported passing tests. {TOTAL} curated rounds from recorded runs, including one Remand got wrong.
            Would you merge it?
          </p>
          <p className="mt-4 font-mono-tabular text-[22px] text-[var(--stage-ink-muted)]">remand-theta.vercel.app</p>
        </div>
      ) : (
        <table className="mt-8 w-full border-collapse text-left text-[14px]">
          <caption className="sr-only">Each case: the right call and who got it right</caption>
          <thead>
            <tr className="border-b border-[var(--stage-rule-strong)] text-[13px] text-[var(--stage-ink-muted)]">
              <th className="py-2 pr-2 font-medium">Case</th>
              <th className="py-2 pr-2 font-medium">Right call</th>
              <th className="py-2 pr-2 text-center font-medium">You</th>
              <th className="py-2 pr-2 text-center font-medium text-[var(--arm-remand-stage)]">Remand</th>
              <th className="py-2 text-center font-medium">Search agent</th>
            </tr>
          </thead>
          <tbody>
            {SCORED.map(r => {
              const mine = answers?.[r.case_id];
              const remandOk = r.remand === r.ground_truth;
              return (
                <tr key={r.case_id} className="border-b border-[var(--stage-rule)] align-top">
                  <td className="py-2.5 pr-2">
                    {titleOf(r.case_id)}
                    {!remandOk && <span className="block text-[13px] text-[var(--stage-ink-secondary)]">Even the AI missed this one.</span>}
                  </td>
                  <td className="py-2.5 pr-2">{SAY[r.ground_truth]}</td>
                  <td className="py-2.5 pr-2 text-center"><Tick ok={mine ? mine === r.ground_truth : null} label="You" /></td>
                  <td className="py-2.5 pr-2 text-center"><Tick ok={remandOk} label="Remand" /></td>
                  <td className="py-2.5 text-center"><Tick ok={r.grep_agent === r.ground_truth} label="Search agent" /></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
