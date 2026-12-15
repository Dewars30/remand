import { ArrowRight } from "lucide-react";

import { Headline } from "./Headline";
import { CheckYourOwn } from "../game/CheckYourOwn";
import { RegimeMap } from "./RegimeMap";

interface Props {
  onSwitchView: (view: string) => void;
  missionId: string;
}

export function HowItWorks({ onSwitchView, missionId }: Props) {
  return (
    <section aria-label="How Remand works" className="mx-auto max-w-[1180px] px-6 pt-12 pb-16 sm:px-10 md:pt-16">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2 font-mono-tabular text-[13px] tracking-[0.08em] text-[var(--paper-ink-muted)] uppercase">
        <span>How it works · for judges</span>
        <a
          href="https://x.com/TonyDiefenbach/status/2132565127333585088"
          target="_blank"
          rel="noopener noreferrer"
          className="font-medium tracking-normal normal-case text-[var(--subq-cobalt)] underline underline-offset-4 hover:text-[var(--paper-ink)]"
        >
          Entry post on X ↗
        </a>
      </div>
      <div className="max-w-[960px]">
        <Headline />
      </div>

      <div className="mt-10 grid gap-5 md:grid-cols-3">
        {[
          ["01", "Run the checks", "Remand runs the checks you configure. A failing check forces HOLD. SKIPPED means no check ran, even if the model recommends shipping."],
          ["02", "Read the evidence", "Snap 1.3 highlights possible problems. Savant 1.4 reads the assembled code, project decisions, available session history and handoff together in one request."],
          ["03", "Review the recommendation", "SHIP means the reviewer can consider merging. HOLD flags a problem. ABSTAIN means the evidence is unclear. Open the sources to check who approved any exception."],
        ].map(([num, title, body]) => (
          <div key={title} className="rounded-[2px] border border-[var(--paper-rule-strong)] bg-white p-5">
            <p className="font-mono-tabular text-[12px] font-semibold tracking-[0.06em] text-[var(--subq-cobalt)]">
              STEP {num}
            </p>
            <h2 className="mt-1.5 text-[16.5px] font-semibold text-[var(--paper-ink)]">{title}</h2>
            <p className="mt-2 text-[14.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">{body}</p>
          </div>
        ))}
      </div>

      <section aria-labelledby="scored-on-four" className="mt-12">
        <h2 id="scored-on-four" className="font-display text-[clamp(1.65rem,2.6vw,2.2rem)] leading-[1.1] text-[var(--paper-ink)]">
          What the experiments tell us
        </h2>
        <ol className="mt-4 overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
          {[
            {
              title: "When history helped",
              body: "Across 12 synthetic cases, Savant alone got 27 of 36 decisions right with the full record. The same model with a 96K window and search got 14. The cases came from four projects, too few for a conclusive result at the project level.",
              linkLabel: "Watch one case",
              href: "#/runs/f6_e10_multihop_win",
              external: false,
            },
            {
              title: "What the score leaves open",
              body: "After submission we found that counting accepted and rejected decisions in the planted files predicts every answer in this set. We cannot tell whether the model used that shortcut or followed the chain of evidence.",
              linkLabel: "Check the shortcut",
              href: "https://github.com/Dewars30/remand/blob/main/docs/ADDENDUM_E11.md#the-e10-shortcut",
              external: true,
            },
            {
              title: "When tests mattered",
              body: "On a fresh set of real patches where hidden tests exposed the bug, every model scored near or below chance. That is why the command-line tool runs configured checks first.",
              linkLabel: "Inspect the results",
              href: "#/ledger",
              external: false,
            },
            {
              title: "Who approved the change?",
              body: "In a real pull request, the agent described adding a second font. Remand took that description as approval to override a one-font rule. The citation shows what changed. A reviewer still needs to confirm permission.",
              linkLabel: "Read the evidence",
              href: "https://github.com/Dewars30/remand/blob/main/docs/DOCKET.md#who-approved-the-exception",
              external: true,
            },
          ].map((item, idx) => (
            <li
              key={item.title}
              className={`grid gap-x-6 gap-y-2 px-5 py-4 md:grid-cols-[minmax(0,12rem)_minmax(0,1fr)_auto] md:items-baseline ${
                idx > 0 ? "border-t border-[var(--paper-rule)]" : ""
              }`}
            >
              <h3 className="text-[15px] font-semibold text-[var(--paper-ink)]">{item.title}</h3>
              <p className="text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">{item.body}</p>
              {item.external ? (
                <a
                  href={item.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-mono-tabular text-[13px] font-medium whitespace-nowrap text-[var(--subq-cobalt)] underline underline-offset-4 hover:text-[var(--paper-ink)]"
                >
                  {item.linkLabel} ↗
                </a>
              ) : (
                <a
                  href={item.href}
                  className="font-mono-tabular text-[13px] font-medium whitespace-nowrap text-[var(--subq-cobalt)] underline underline-offset-4 hover:text-[var(--paper-ink)]"
                >
                  {item.linkLabel} →
                </a>
              )}
            </li>
          ))}
        </ol>
      </section>

      <h2 className="font-display mt-14 text-[clamp(1.8rem,3vw,2.5rem)] leading-[1.1]">Where the full record decides, and where it doesn't</h2>
      <p className="mt-2 max-w-[70ch] text-[14.5px] text-[var(--paper-ink-muted)]">
        Each dot shows a recorded result. Remand uses Snap followed by Savant. The search agent gives Savant a
        smaller window and tools to find records. Savant alone reads the full bundle without Snap.
      </p>
      <div className="mt-5">
        <RegimeMap />
      </div>

      <section aria-label="Post-submission addendum E11" className="mt-14 border-t border-[var(--paper-rule-strong)] pt-10">
        <p className="font-mono-tabular text-[12px] font-semibold tracking-[0.08em] text-[var(--subq-cobalt)] uppercase">
          Follow-up experiments · December 15, 2026
        </p>
        <h2 className="font-display mt-2 text-[clamp(1.65rem,2.8vw,2.3rem)] leading-[1.12]">
          What happens as the record grows?
        </h2>
        <p className="mt-2 max-w-[74ch] text-[14.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
          We gave Savant three cases at different sizes, with and without the deciding evidence. It got 46 of 56
          verdicts right. Requiring valid citation fields as well brought that to 38 of 56. The largest request
          reached 3.79 million prompt tokens. Even there, the model gave different answers on two readings of
          the same conflicting decisions.
        </p>
        <div className="mt-5 overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
          <img
            src="/assets/remand-e11-ladder.svg"
            alt="Verdicts by record size and evidence condition, alongside the comparison with two search methods"
            className="block h-auto w-full"
          />
        </div>
        <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 font-mono-tabular text-[13px]">
          <a
            href="https://github.com/Dewars30/remand/blob/main/docs/ADDENDUM_E11.md"
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-[var(--subq-cobalt)] underline underline-offset-4 hover:text-[var(--paper-ink)]"
          >
            Methods and results ↗
          </a>
          <a
            href="https://github.com/Dewars30/remand/blob/main/docs/DOCKET.md"
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-[var(--subq-cobalt)] underline underline-offset-4 hover:text-[var(--paper-ink)]"
          >
            Wild Docket (60 PRs + 6 ledgers) ↗
          </a>
          <a
            href="https://github.com/Dewars30/remand/blob/main/experiments/PREREG_part6_e11.md"
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-[var(--subq-cobalt)] underline underline-offset-4 hover:text-[var(--paper-ink)]"
          >
            Original study plan ↗
          </a>
        </div>
      </section>

      <div className="mt-14 border-t border-[var(--paper-ink)] pt-10">
        <CheckYourOwn lead="dev" heading="Run it on your PR" />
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

    </section>
  );
}
