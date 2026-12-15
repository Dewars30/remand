import { ArrowRight } from "lucide-react";

import { Headline } from "./Headline";
import { CheckYourOwn } from "../game/CheckYourOwn";
import { RegimeMap } from "./RegimeMap";

// The two-minute read: the headline (unchanged, generated from data), the regime map
// from claims.generated.json, and links to the evidence.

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
          ["01", "Run configured checks first", "In remand-writ, configured tests run first (local command by default, or --network=none Docker when configured; benchmark replay receipts use sealed Docker). That check, not a model, is what reliably catches a hidden-test regression."],
          ["02", "Read the whole record", "For live audits, a fast SubQ Snap 1.3 triage pass points at suspicious turns, then one SubQ Savant 1.4 request reads the project's full history: code, issues, decisions, agent trajectory, and handoff. (This site plays back recorded runs without live model calls.)"],
          ["03", "Rule, with sources", "It answers SHIP, HOLD or ABSTAIN and cites the records behind the answer so a person can check them, writing a hash-bound ledger (opt-in Sigstore attestation in GitHub Actions)."],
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
          Scored on four things
        </h2>
        <ol className="mt-4 overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
          {[
            {
              title: "Use of long context",
              body: "One Savant 1.4 request reads the whole bundle in one pass: up to 3.5M tokens of code, governance record, trajectory and handoff. No chunking, no retrieval. Same-weights head-to-head against the same model at 96K with search tools: 27/36 vs 14/36, pre-registered, p=0.0107 on 12 synthetic multi-hop and contradiction missions (4-parent cluster p=0.125).",
              linkLabel: "Recorded runs",
              href: "#/runs",
              external: false,
            },
            {
              title: "Technical execution",
              body: "Configured checks run first and a non-zero exit overrides the model. Checks run locally by default; a sealed --network=none Docker replay is optional, and the SHA-256 hash ledger can optionally be signed (in-toto v1). Reports also ship as SARIF 2.1.0, and every public number in the README is rendered from data/public/ by scripts/render_claims.py with CI failing on drift.",
              linkLabel: "GitHub Actions CI",
              href: "https://github.com/Dewars30/remand/actions",
              external: true,
            },
            {
              title: "Usefulness",
              body: "uvx install, GitHub Action, .remand.toml policy, sticky PR comment. The regime where this does not help is published so you know when to skip it.",
              linkLabel: "docs/REMAND_WRIT.md",
              href: "https://github.com/Dewars30/remand/blob/main/docs/REMAND_WRIT.md",
              external: true,
            },
            {
              title: "Originality",
              body: "A pre-registered agent-verification bench with the losses kept in: five pre-registered parts, 2,554 calls, 63 missions, including one failed replication.",
              linkLabel: "experiments/PREREG_part5.md",
              href: "https://github.com/Dewars30/remand/blob/main/experiments/PREREG_part5.md",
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
        Every dot is drawn from the committed pre-registered analysis. Remand is one Savant 1.4 pass over the whole record after a Snap 1.3 triage; the search agent is Savant with a small window and search tools; Savant alone is one pass without the Snap brief.
      </p>
      <div className="mt-5">
        <RegimeMap />
      </div>

      <section aria-label="Post-submission addendum E11" className="mt-14 border-t border-[var(--paper-rule-strong)] pt-10">
        <p className="font-mono-tabular text-[12px] font-semibold tracking-[0.08em] text-[var(--subq-cobalt)] uppercase">
          Post-submission addendum (Dec 15, 2026) · 101 new pre-registered calls · Frozen E1–E10 untouched
        </p>
        <h2 className="font-display mt-2 text-[clamp(1.65rem,2.8vw,2.3rem)] leading-[1.12]">
          Where context becomes functional — and why 96K BM25 still fails
        </h2>
        <p className="mt-2 max-w-[74ch] text-[14.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
          Pre-registered and pushed before call #1 during SubQ&apos;s extended free Savant window: a fair 96K Okapi BM25 Top-K baseline on E10 (<strong className="text-[var(--paper-ink)]">10/36 vs. 27/36</strong> full record, <span className="font-mono-tabular">p = 0.000977</span>, 0/52 chain hits), a 5-rung nested Functional Context &amp; Calibration Ladder from 100K to 3.79M API tokens (<strong className="text-[var(--paper-ink)]">46/56</strong> verdicts, <strong className="text-[var(--paper-ink)]">167/167</strong> cited record IDs grounded, 99.9%–100% KV-cache reuse on 12/14 paired repeats), a 60-PR Wild Docket + 6 live <span className="font-mono-tabular">remand-writ</span> audits up to 1.68M tokens, and a leak-free 5 AM build-transcript self-audit (3/3 quoted the exact Dec 10 <span className="font-mono-tabular">rm -rf</span> lines).
        </p>
        <div className="mt-5 overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
          <img
            src="/assets/remand-e11-ladder.svg"
            alt="Remand Addendum E11: Functional Context Ladder (100K to 3.49M) and Same-Weights BM25 Ablation"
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
            Addendum E11 report ↗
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
            Locked E11 pre-registration ↗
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
