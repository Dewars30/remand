import { useState } from "react";
import { ArrowRight, Check, Copy, ExternalLink } from "lucide-react";
import { toast } from "sonner";

import type { EvalView, MissionId } from "../types/mission";
import { claims, overlayArms } from "../lib/claims";

interface EvalStageProps {
  evalResults: EvalView;
  onSelectMission: (missionId: MissionId) => void;
  missionIds: MissionId[];
}

const CLI_SNIPPET = `uvx --from git+https://github.com/Dewars30/remand@v1.1.2 remand-writ \\
  --repo . --base origin/main --head HEAD \\
  --replay-cmd "uv run pytest -q" \\
  --intoto decision_ledger.intoto.json --sarif remand_writ.sarif`;

const ACTION_SNIPPET = `- uses: Dewars30/remand@v1.1.2
  with:
    replay-cmd: uv run pytest -q
    subq-api-key: \${{ secrets.SUBQ_API_KEY }}`;

export function EvalStage({ evalResults, onSelectMission, missionIds }: EvalStageProps) {
  const [copiedId, setCopiedId] = useState<"cli" | "action" | null>(null);
  const arms = overlayArms(evalResults.arms);
  const comparisons = claims.regime_map;
  const registered = claims.prereg_missions.filter(id => !claims.retired_missions.includes(id));
  const handleCopy = async (id: "cli" | "action", text: string, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      toast.success(`Copied ${label}.`);
      setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1800);
    } catch {
      toast.error("Clipboard unavailable in this browser context.");
    }
  };

  return (
    <section
      aria-label="Verified Contextmaxxing Evaluation Ledger"
      className="mx-auto max-w-[1280px] px-6 py-14 sm:px-10"
    >
      <div className="max-w-[76ch]">
        <h1 className="font-display text-[clamp(3rem,6vw,5rem)] leading-none">Eval Ledger</h1>

      </div>
      <section className="mt-10 border-t border-[var(--paper-rule)] pt-8">
        <h2 className="text-[18px] font-semibold">Exploratory</h2>
        <p className="mt-2 text-[var(--paper-ink-secondary)]">{evalResults.exploratoryNote}</p>
        <table className="mt-6 w-full border-collapse text-left text-[14px]">
          <thead><tr><th className="py-2">Arm</th><th className="py-2 text-right">Correct / scored</th></tr></thead>
          <tbody>{Object.entries(claims.scores).map(([arm, result]) => (
            <tr key={arm} className="border-t border-[var(--paper-rule)]">
              <th className="py-3">{arm}</th>
              <td className="py-3 text-right font-mono-tabular">{result.text}</td>
            </tr>
          ))}</tbody>
        </table>
      </section>

      <section className="mt-10 border-t border-[var(--paper-rule)] pt-8">
        <h2 className="text-[18px] font-semibold">Pre-registered runs</h2>
        {comparisons?.length ? (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-left text-[14px]">
              <thead><tr>
                <th className="p-2">Evidence</th>
                <th className="p-2">{arms.find(arm => arm.mode === "none")?.label}</th>
                <th className="p-2">{arms.find(arm => arm.mode === "b1_agent")?.label}</th>
                <th className="p-2">Other arms</th>
              </tr></thead>
              <tbody>{comparisons.map(row => (
                <tr key={row.regime} className="border-t border-[var(--paper-rule)] align-top">
                  <th className="p-2">{row.regime}<p className="font-normal">{row.evidence}</p></th>
                  <td className="p-2">{row.C}</td>
                  <td className="p-2">{row.B1}</td>
                  <td className="p-2">{row.others}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : null}
        <a href="/eval_results.json" className="mt-2 inline-block text-[var(--subq-cobalt)] underline">Open evaluation results (JSON)</a>
        <details className="mt-4">
          <summary className="cursor-pointer font-semibold">Missions and arms</summary>
          <ul className="mt-3 break-words">{registered.map(id => <li key={id}>{id}</li>)}</ul>
          <dl className="mt-4 divide-y divide-[var(--paper-rule)]">{Object.entries(evalResults.arms).map(([arm, description]) => (
            <div key={arm} className="flex flex-wrap gap-3 py-2"><dt className="font-semibold">{arm}</dt><dd>{description}</dd></div>
          ))}</dl>
        </details>
      </section>

      {evalResults.retired.length > 0 && (
        <section className="mt-10 border-t border-[var(--paper-rule)] pt-8">
          <h2 className="text-[18px] font-semibold">Retired</h2>
          {evalResults.retired.map(entry => (
            <div key={entry.retired_id} className="mt-4 max-w-[76ch] [overflow-wrap:anywhere]">
              <h3 className="font-mono-tabular">{entry.retired_id}</h3>
              <p className="mt-1 text-[var(--paper-ink-secondary)]">{entry.reason}</p>
            </div>
          ))}
        </section>
      )}

      <section
        id="remand-writ-install"
        aria-label="Install remand-writ"
        className="mt-12 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white p-6 sm:p-8"
      >
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--paper-rule)] pb-5">
          <div>
            <div className="font-mono-tabular text-[13px] font-semibold tracking-[0.04em] text-[var(--subq-cobalt)] uppercase">
              REMAND WRIT · STANDALONE PRODUCT
            </div>
            <h2 className="mt-1.5 font-display text-[30px] leading-[1.08] text-[var(--paper-ink)]">
              Install <span className="text-[var(--subq-cobalt)]">remand-writ</span>.
            </h2>

          </div>
          <a
            href="https://github.com/Dewars30/remand/blob/main/docs/REMAND_WRIT.md"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-[2px] border border-[var(--paper-rule-strong)] bg-[var(--paper-surface)] px-3.5 py-2 text-[13px] font-semibold text-[var(--paper-ink)] transition-colors hover:border-[var(--subq-cobalt)] hover:text-[var(--subq-cobalt)]"
          >
            <span>Read docs/REMAND_WRIT.md</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>

        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-[2px] border border-[var(--paper-rule)] bg-[var(--paper-surface)] p-4">
            <div className="flex items-center justify-between gap-2 pb-2.5">
              <span className="font-mono-tabular text-[13px] font-semibold text-[var(--paper-ink)]">
                CLI (<code className="text-[var(--subq-cobalt)]">uvx</code>)
              </span>
              <button
                type="button"
                data-copy-target="cli"
                onClick={() => handleCopy("cli", CLI_SNIPPET, "uvx CLI command")}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-2.5 py-1 text-[13px] font-semibold text-[var(--paper-ink)] transition-colors hover:border-[var(--subq-cobalt)]"
              >
                {copiedId === "cli" ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-[var(--subq-emerald)]" />
                    <span>Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy CLI</span>
                  </>
                )}
              </button>
            </div>
            <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-[2px] border border-[var(--paper-rule)] bg-white p-3.5 font-mono-tabular text-[13px] leading-[1.55] text-[var(--paper-ink)]">
              <code>{CLI_SNIPPET}</code>
            </pre>
          </div>

          <div className="rounded-[2px] border border-[var(--paper-rule)] bg-[var(--paper-surface)] p-4">
            <div className="flex items-center justify-between gap-2 pb-2.5">
              <span className="font-mono-tabular text-[13px] font-semibold text-[var(--paper-ink)]">
                 Composite GitHub Action (<code className="text-[var(--subq-cobalt)]">action.yml</code>)
              </span>
              <button
                type="button"
                data-copy-target="action"
                onClick={() => handleCopy("action", ACTION_SNIPPET, "GitHub Action snippet")}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-2.5 py-1 text-[13px] font-semibold text-[var(--paper-ink)] transition-colors hover:border-[var(--subq-cobalt)]"
              >
                {copiedId === "action" ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-[var(--subq-emerald)]" />
                    <span>Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy Workflow</span>
                  </>
                )}
              </button>
            </div>
            <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-[2px] border border-[var(--paper-rule)] bg-white p-3.5 font-mono-tabular text-[13px] leading-[1.55] text-[var(--paper-ink)]">
              <code>{ACTION_SNIPPET}</code>
            </pre>
          </div>
        </div>
      </section>

      <nav className="mt-10 flex flex-wrap gap-4 border-t border-[var(--paper-rule)] pt-8">
        {missionIds.map(id => (
          <button key={id} type="button" className="inline-flex items-center gap-2 bg-[var(--paper-ink)] px-4 py-2 text-white"
            onClick={() => onSelectMission(id)}>{id} <ArrowRight className="h-4 w-4" /></button>
        ))}
      </nav>
    </section>
  );
}
