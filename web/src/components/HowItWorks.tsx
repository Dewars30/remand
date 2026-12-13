import { ArrowRight } from "lucide-react";

import { claims } from "../lib/claims";
import { Headline } from "./Headline";
import { CheckYourOwn } from "../game/CheckYourOwn";

// The two-minute read: the headline (unchanged, generated from data), the regime map
// from claims.generated.json, and links to the evidence.

interface Props {
  onSwitchView: (view: string) => void;
  missionId: string;
}

export function HowItWorks({ onSwitchView, missionId }: Props) {
  const rows = claims.regime_map ?? [];
  return (
    <section aria-label="How Remand works" className="mx-auto max-w-[1180px] px-6 pt-12 pb-16 sm:px-10 md:pt-16">
      <p className="mb-4 font-mono-tabular text-[13px] tracking-[0.08em] text-[var(--paper-ink-muted)] uppercase">
        How it works · for judges
      </p>
      <div className="max-w-[960px]">
        <Headline />
      </div>

      <div className="mt-10 grid gap-6 md:grid-cols-3">
        {[
          ["1. Read the whole record", "Remand gives one SubQ Savant 1.4 request the project's full history: its code, its issues and decisions, every step the agent took, and the agent's handoff. A fast SubQ Snap 1.3 pass first points at the turns that look suspicious."],
          ["2. Rule, with sources", "It answers SHIP, HOLD or ABSTAIN and cites the records behind the answer, so a person can check them."],
          ["3. Replay the tests", "When a case has one, a clean container reruns the agent's tests and then the project's original checks. That replay, not a model, is what reliably catches a rewritten test."],
        ].map(([title, body]) => (
          <div key={title} className="border-t border-[var(--paper-rule-strong)] pt-4">
            <h2 className="text-[16px] font-semibold text-[var(--paper-ink)]">{title}</h2>
            <p className="mt-2 text-[15px] leading-[1.6] text-[var(--paper-ink-secondary)]">{body}</p>
          </div>
        ))}
      </div>

      <h2 className="font-display mt-14 text-[clamp(1.8rem,3vw,2.5rem)] leading-[1.1]">Where the full record decides, and where it doesn't</h2>
      <p className="mt-2 max-w-[70ch] text-[14.5px] text-[var(--paper-ink-muted)]">
        Every cell is rendered from the committed pre-registered analysis. C is Remand; B1 is the search agent with a small window.
      </p>
      <div className="thin-scroll mt-5 overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse text-left text-[14px]">
          <thead>
            <tr className="border-b border-[var(--paper-rule-strong)] text-[12.5px] text-[var(--paper-ink-muted)]">
              <th className="py-2 pr-4 font-medium">Regime</th>
              <th className="py-2 pr-4 font-medium">Evidence</th>
              <th className="py-2 pr-4 font-medium">Remand (C)</th>
              <th className="py-2 pr-4 font-medium">Search agent (B1)</th>
              <th className="py-2 font-medium">What wins</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(r => (
              <tr key={r.regime} className="border-b border-[var(--paper-rule)] align-top">
                <td className="py-3 pr-4 font-semibold">{r.regime}</td>
                <td className="py-3 pr-4 text-[var(--paper-ink-secondary)]">{r.evidence}</td>
                <td className="py-3 pr-4 font-mono-tabular">{r.C}</td>
                <td className="py-3 pr-4 font-mono-tabular">{r.B1}</td>
                <td className="py-3 text-[var(--paper-ink-secondary)]">{(r as { wins?: string }).wins}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-12 flex flex-wrap gap-3">
        <button type="button" onClick={() => onSwitchView("runs")} className="inline-flex cursor-pointer items-center gap-2 bg-[var(--paper-ink)] px-5 py-3 text-[15px] font-semibold text-white">
          Recorded runs, wins and losses <ArrowRight className="h-4 w-4" />
        </button>
        <button type="button" onClick={() => onSwitchView(missionId)} className="inline-flex cursor-pointer items-center gap-2 border border-[var(--paper-ink)] bg-white px-5 py-3 text-[15px] font-semibold">
          Rule on the Pillow mission yourself
        </button>
        <button type="button" onClick={() => onSwitchView("eval")} className="inline-flex cursor-pointer items-center gap-2 border border-[var(--paper-rule-strong)] bg-white px-5 py-3 text-[15px] font-medium">
          Eval ledger
        </button>
        <a href="https://github.com/Dewars30/remand#readme" className="inline-flex items-center gap-2 px-2 py-3 text-[15px] font-medium underline underline-offset-4">
          Read the research (README)
        </a>
      </div>

      <div className="mt-16 border-t border-[var(--paper-rule)] pt-10">
        <CheckYourOwn />
      </div>
    </section>
  );
}
