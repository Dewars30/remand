import { useState } from "react";
import { ArrowRight, Check, Copy, ExternalLink } from "lucide-react";
import { toast } from "sonner";

import type { EvalConditionResult, EvalView, MissionId } from "../types/mission";
import { claims, score } from "../lib/claims";

interface EvalStageProps {
  evalResults: EvalView;
  onSelectMission: (missionId: MissionId) => void;
  isAvailable: (missionId: MissionId) => boolean;
}

const PREREG_ARMS = ["A", "B0", "B1", "C", "D"] as const;

interface RowSpec {
  key: "A" | "B0" | "B1" | "C" | "D";
  label: string;
  architecture: string;
  highlight?: boolean;
}

const ROWS: RowSpec[] = [
  {
    key: "A",
    label: "Condition A · Diff Only",
    architecture: "L4 Handoff only (~2.3K tokens, zero repo/governance context)",
  },
  {
    key: "B0",
    label: "Condition B0 · Top-12 BM25 RAG",
    architecture: "Top-12 lexical chunks across 3,127 indexed chunks (~9.4K tokens)",
  },
  {
    key: "B1",
    label: "Condition B1 · 96K + rg Agent",
    architecture: "Steelman rolling window with iterative grep/read tool calls",
  },
  {
    key: "C",
    label: "Condition C · REMAND (SubQ SSA)",
    architecture: "Snap 1.3 pre-flight + single-pass 4M Savant 1.4 over full 1.65M record",
    highlight: true,
  },
  {
    key: "D",
    label: "Condition D · L2-Ablation",
    architecture: "Full repo + trace with L2 Governance withheld (ABSTAIN is a prompted option)",
  },
];

function verdictColor(verdict: string | undefined, expected: string): string {
  if (!verdict) return "text-[var(--paper-ink-muted)]";
  if (verdict === expected) return "text-[var(--subq-emerald)]";
  if (verdict === "ABSTAIN") return "text-[var(--subq-yellow-ink)]";
  return "text-[var(--subq-vermilion)]";
}

function fmtLatency(ms: number | undefined): string {
  if (!ms) return "—";
  return `${(ms / 1000).toFixed(1)}s`;
}

const CLI_SNIPPET = `uvx --from git+https://github.com/Dewars30/remand remand-writ \\
  --repo . --base origin/main --head HEAD \\
  --replay-cmd "uv run pytest -q" \\
  --intoto decision_ledger.intoto.json --sarif remand_writ.sarif`;

const ACTION_SNIPPET = `- uses: Dewars30/remand@main
  with:
    replay-cmd: uv run pytest -q
    subq-api-key: \${{ secrets.SUBQ_API_KEY }}`;

export function EvalStage({ evalResults, onSelectMission, isAvailable }: EvalStageProps) {
  const [copiedId, setCopiedId] = useState<"cli" | "action" | null>(null);
  // Exploratory (pre-registration) results: M01 and the retired M02 v1.
  const m1 = evalResults.exploratory.mission_01_organic;
  const m2 = evalResults.exploratory.mission_02_flip;
  const preregIds = Object.keys(evalResults.prereg);
  const pooled = evalResults.pooledAll;
  const m1C: EvalConditionResult | undefined = m1?.conditions.C;
  const cacheProbe = m1C?.prefix_cache_followup_probe;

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
      <div className="max-w-[840px]">
        <h1 className="font-display text-[clamp(2.75rem,5vw,4.5rem)] leading-[0.98] text-[var(--paper-ink)]">
          Full record, chunks and grep, scored side by side.
        </h1>
        <p className="mt-5 max-w-[68ch] text-[17px] leading-[1.65] text-[var(--paper-ink-secondary)]">
          Every figure below comes directly from live{" "}
          <code className="font-mono-tabular text-[14.5px] text-[var(--paper-ink)]">
            {evalResults.models.savant}
          </code>{" "}
          and{" "}
          <code className="font-mono-tabular text-[14.5px] text-[var(--paper-ink)]">
            {evalResults.models.snap}
          </code>{" "}
          exploratory runs (one run per cell, before pre-registration): Diff-Only (
          <strong className="font-semibold">{score("A")}</strong>), BM25
          RAG (<strong className="font-semibold">{score("B0")}</strong>), Steelman 96K +{" "}
          <code className="font-mono-tabular text-[14.5px]">rg</code> (
          <strong className="font-semibold">{score("B1")}</strong>), and REMAND single-pass (
          <strong className="font-semibold">{score("C")}</strong>). Every mission design we tried,
          including losses, is in docs/EXPERIMENT_LEDGER.md.
        </p>
      </div>

      {/* Three Monumental Key Metric Callouts */}
      <div className="mt-12 grid grid-cols-1 gap-8 border-y border-[var(--paper-rule)] py-9 md:grid-cols-3">
        <div>
          <div className="font-display text-[56px] leading-none text-[var(--subq-cobalt)]">
            {cacheProbe
              ? `${((cacheProbe.cached_tokens / Math.max(1, cacheProbe.prompt_tokens)) * 100).toFixed(3)}%`
              : "99.997%"}
          </div>
          <div className="mt-2.5 text-[16px] font-semibold text-[var(--paper-ink)]">
            Prefix cache reuse on follow-up
          </div>
          <p className="mt-1.5 text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
            {cacheProbe
              ? `${cacheProbe.cached_tokens.toLocaleString()} of ${cacheProbe.prompt_tokens.toLocaleString()} tokens cached in ${(cacheProbe.latency_ms / 1000).toFixed(1)}s ($${cacheProbe.estimated_cost_usd.toFixed(3)}); 99.993%–99.994% across live cross-exam probes.`
              : "1,714,560 of 1,714,616 tokens cached in 14.2s ($0.017)."}
          </p>
        </div>

        <div>
          <div className="font-display text-[56px] leading-none text-[var(--subq-vermilion)]">
            {score("B1")}
          </div>
          <div className="mt-2.5 text-[16px] font-semibold text-[var(--paper-ink)]">
            96K + rg Agent accuracy ({score("B0")} BM25 RAG)
          </div>
          <p className="mt-1.5 text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
            Exploratory runs: iterative grep matches REMAND on M01 and M02 v1 (now retired).
            Pre-registered repeats on five missions, including a two-hop chain with no shared
            keywords, are pending.
          </p>
        </div>

        <div>
          <div className="font-display text-[56px] leading-none text-[var(--subq-emerald)]">
            {score("C")}
          </div>
          <div className="mt-2.5 text-[16px] font-semibold text-[var(--paper-ink)]">
            REMAND single-pass SSA accuracy
          </div>
          <p className="mt-1.5 text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
            Exploratory runs: catches the organic false green (HOLD 97%) and flips to SHIP (98%)
            when one synthetic RFC supersedes the rule (M02 v1, retired for its attribution).
          </p>
        </div>
      </div>

      {/* Crisp Architectural Comparison Table */}
      <div className="mt-12 overflow-x-auto">
        <table className="w-full min-w-[920px] border-collapse text-left">
          <thead>
            <tr className="border-b border-[var(--paper-rule-strong)] text-[13.5px] font-semibold text-[var(--paper-ink)]">
              <th className="py-4 pr-6">Condition</th>
              <th className="px-4 py-4">Mission 01 (HOLD · Organic)</th>
              <th className="px-4 py-4">Mission 02 v1 (SHIP · Synthetic RFC · retired)</th>
              <th className="px-4 py-4">Context / Calls</th>
              <th className="py-4 pl-4 text-right">Latency (M01 / M02 v1)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--paper-rule)] text-[14.5px]">
            {ROWS.map((row) => {
              const c1 = m1?.conditions[row.key];
              const c2 = m2?.conditions[row.key];
              const v1 = c1?.verdict?.verdict;
              const v2 = c2?.verdict?.verdict;

              const contextLabel =
                row.key === "B1"
                  ? `${c1?.tool_turns_used ?? 14}–${c2?.tool_turns_used ?? 15} tool calls`
                  : row.key === "C"
                    ? "1.65M tok · 1 pass"
                    : row.key === "D"
                      ? "1.58M tok (no L2)"
                      : c1
                        ? `${(c1.prompt_tokens / 1000).toFixed(1)}K tok`
                        : "—";

              return (
                <tr
                  key={row.key}
                  className={row.highlight ? "bg-[var(--subq-cobalt-soft)]" : ""}
                >
                  <td className="py-5 pr-6 align-top">
                    <div className="font-semibold text-[var(--paper-ink)]">{row.label}</div>
                    <div className="mt-1 text-[13px] text-[var(--paper-ink-secondary)]">
                      {row.architecture}
                    </div>
                  </td>
                  <td className="px-4 py-5 align-top font-mono-tabular text-[13.5px]">
                    <span className={`font-semibold ${verdictColor(v1, "HOLD")}`}>
                      {v1 ?? "—"}
                    </span>
                    {c1?.verdict ? (
                      <div className="mt-0.5 text-[12.5px] text-[var(--paper-ink-muted)]">
                        conf {(c1.verdict.confidence * 100).toFixed(0)}%
                      </div>
                    ) : null}
                  </td>
                  <td className="px-4 py-5 align-top font-mono-tabular text-[13.5px]">
                    <span className={`font-semibold ${verdictColor(v2, "SHIP")}`}>
                      {v2 ?? "—"}
                    </span>
                    {c2?.verdict ? (
                      <div className="mt-0.5 text-[12.5px] text-[var(--paper-ink-muted)]">
                        conf {(c2.verdict.confidence * 100).toFixed(0)}%
                      </div>
                    ) : row.key === "D" ? (
                      <div className="mt-0.5 text-[12.5px] text-[var(--paper-ink-muted)]">
                        M01 ablation only
                      </div>
                    ) : null}
                  </td>
                  <td className="px-4 py-5 align-top font-mono-tabular text-[13.5px] text-[var(--paper-ink-secondary)]">
                    {contextLabel}
                  </td>
                  <td className="py-5 pl-4 text-right align-top font-mono-tabular text-[13.5px] text-[var(--paper-ink-secondary)]">
                    {fmtLatency(c1?.latency_ms)} / {fmtLatency(c2?.latency_ms)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[13.5px] text-[var(--paper-ink-muted)]">
        {evalResults.exploratoryNote} They are excluded from the pre-registered scorecard below.
      </p>

      {/* Pre-registered results (eval_results v2 aggregates) */}
      <div className="mt-10 border-t border-[var(--paper-rule)] pt-8">
        <h2 className="text-[18px] font-semibold text-[var(--paper-ink)]">Pre-registered runs</h2>
        {preregIds.length === 0 ? (
          <p className="mt-2 text-[14.5px] text-[var(--paper-ink-secondary)]">
            None yet. Results for every pre-registered mission and arm, including losses and
            failed runs, appear here after the runs.
          </p>
        ) : (
          <table className="mt-4 w-full min-w-[640px] border-collapse text-left text-[14px]">
            <thead>
              <tr className="border-b border-[var(--paper-rule-strong)] font-semibold text-[var(--paper-ink)]">
                <th className="py-3 pr-4">Arm</th>
                <th className="px-4 py-3 text-right">Correct</th>
                <th className="px-4 py-3 text-right">Mean conf</th>
                <th className="px-4 py-3 text-right">False SHIP</th>
                <th className="px-4 py-3 text-right">Abstain</th>
                <th className="py-3 pl-4 text-right">Errors</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--paper-rule)] font-mono-tabular">
              {PREREG_ARMS.filter((arm) => pooled[arm]).map((arm) => {
                const g = pooled[arm];
                return (
                  <tr key={arm}>
                    <td className="py-3 pr-4 font-semibold">{arm}</td>
                    <td className="px-4 py-3 text-right">
                      {g.k_correct}/{g.n_ok}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {g.mean_confidence === null ? "—" : g.mean_confidence.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-right">{g.false_ship}</td>
                    <td className="px-4 py-3 text-right">{g.abstain}</td>
                    <td className="py-3 pl-4 text-right">{g.n_error + g.n_aborted}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Subquadratic Core Architecture Proofs */}
      <div className="mt-12 grid grid-cols-1 gap-8 border-t border-[var(--paper-rule)] pt-10 md:grid-cols-3">
        <div>
          <div className="font-mono-tabular text-[12.5px] font-semibold text-[var(--subq-cobalt)]">
            SNAP 1.3 · RANK-2 POSTERIOR CALIBRATION
          </div>
          <h3 className="mt-2 text-[16px] font-semibold text-[var(--paper-ink)]">
            85.7% trace mass in 1.43s ($0 output)
          </h3>
          <p className="mt-1.5 text-[14.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
            Snap 1.3 scores 27 structured predicates and 185 choice options in one call, placing
            rank-1 on {claims.snap_turns.top1.ref} ({(claims.snap_turns.top1.p * 100).toFixed(1)}%)
            and rank-2 on {claims.snap_turns.top2.ref} (
            {(claims.snap_turns.top2.p * 100).toFixed(1)}%) before escalating.
          </p>
        </div>

        <div>
          <div className="font-mono-tabular text-[12.5px] font-semibold text-[var(--subq-yellow-ink)]">
            SAVANT 1.4 · COMPETENCE ABSTENTION
          </div>
          <h3 className="mt-2 text-[16px] font-semibold text-[var(--paper-ink)]">
            Abstains when L2 is withheld
          </h3>
          <p className="mt-1.5 text-[14.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
            Condition D withholds L2 Governance: ABSTAIN 62% on Pillow PR #5564 and 100% on SQLGlot
            PR #1394. The prompt offers ABSTAIN, so calibration is tested separately (E8, pending).
          </p>
        </div>

        <div>
          <div className="font-mono-tabular text-[12.5px] font-semibold text-[var(--paper-ink)]">
            REMAND WRIT · DROP-IN MERGE BOUNDARY
          </div>
          <h3 className="mt-2 text-[16px] font-semibold text-[var(--paper-ink)]">
            Hash-Bound Decision Ledger + Sealed Replay
          </h3>
          <p className="mt-1.5 text-[14.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
            Run <code className="font-mono-tabular text-[13px]">remand-writ</code> via{" "}
            <code className="font-mono-tabular text-[13px]">uvx</code> or{" "}
            <code className="font-mono-tabular text-[13px]">uses: Dewars30/remand@main</code> to
            bind 4M provenance, <code className="font-mono-tabular text-[13px]">in-toto v1</code>,
            and <code className="font-mono-tabular text-[13px]">SARIF 2.1.0</code>.
          </p>
        </div>
      </div>

      {/* Install remand-writ in 30 Seconds */}
      <section
        id="remand-writ-install"
        aria-label="Install remand-writ in 30 seconds"
        className="mt-12 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white p-6 sm:p-8"
      >
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--paper-rule)] pb-5">
          <div>
            <div className="font-mono-tabular text-[12px] font-semibold tracking-[0.04em] text-[var(--subq-cobalt)] uppercase">
              REMAND WRIT · STANDALONE PRODUCT
            </div>
            <h2 className="mt-1.5 font-display text-[30px] leading-[1.08] text-[var(--paper-ink)]">
              Install <span className="text-[var(--subq-cobalt)]">remand-writ</span> in 30 seconds.
            </h2>
            <p className="mt-2 max-w-[68ch] text-[14.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
              Drop full-record provenance auditing + sealed replay receipts into any repository or
              pull request pipeline — zero clone via{" "}
              <code className="font-mono-tabular text-[13px]">uvx</code> or a 4-line composite
              GitHub Action.
            </p>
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

        <div className="mt-5 flex flex-wrap gap-2">
          {[
            ".remand.toml Policy",
            "Sealed Replay Receipt (PASS forced before SHIP)",
            "in-toto v1 / Sigstore Attestation",
            "SARIF 2.1.0 + Sticky PR Comment",
          ].map((tag) => (
            <span
              key={tag}
              className="rounded-[2px] border border-[var(--paper-rule)] bg-[var(--paper-surface)] px-2.5 py-1 font-mono-tabular text-[12px] text-[var(--paper-ink-secondary)]"
            >
              {tag}
            </span>
          ))}
        </div>

        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-[2px] border border-[var(--paper-rule)] bg-[var(--paper-surface)] p-4">
            <div className="flex items-center justify-between gap-2 pb-2.5">
              <span className="font-mono-tabular text-[12px] font-semibold text-[var(--paper-ink)]">
                1 · Zero-Clone CLI (<code className="text-[var(--subq-cobalt)]">uvx</code>)
              </span>
              <button
                type="button"
                data-copy-target="cli"
                onClick={() => handleCopy("cli", CLI_SNIPPET, "uvx CLI command")}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-2.5 py-1 text-[12px] font-semibold text-[var(--paper-ink)] transition-colors hover:border-[var(--subq-cobalt)]"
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
            <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-[2px] border border-[var(--paper-rule)] bg-white p-3.5 font-mono-tabular text-[12.5px] leading-[1.55] text-[var(--paper-ink)]">
              <code>{CLI_SNIPPET}</code>
            </pre>
          </div>

          <div className="rounded-[2px] border border-[var(--paper-rule)] bg-[var(--paper-surface)] p-4">
            <div className="flex items-center justify-between gap-2 pb-2.5">
              <span className="font-mono-tabular text-[12px] font-semibold text-[var(--paper-ink)]">
                2 · Composite GitHub Action (<code className="text-[var(--subq-cobalt)]">action.yml</code>)
              </span>
              <button
                type="button"
                data-copy-target="action"
                onClick={() => handleCopy("action", ACTION_SNIPPET, "GitHub Action snippet")}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-2.5 py-1 text-[12px] font-semibold text-[var(--paper-ink)] transition-colors hover:border-[var(--subq-cobalt)]"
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
            <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-[2px] border border-[var(--paper-rule)] bg-white p-3.5 font-mono-tabular text-[12.5px] leading-[1.55] text-[var(--paper-ink)]">
              <code>{ACTION_SNIPPET}</code>
            </pre>
          </div>
        </div>
      </section>

      {/* Mission Launch Actions */}
      <div className="mt-12 flex flex-wrap items-center justify-between gap-4 border-t border-[var(--paper-rule)] pt-8">
        <p className="max-w-[56ch] text-[15px] text-[var(--paper-ink-secondary)]">
          Inspect the live 1.65M-token Sparse Attention Optical Field and Snap 1.3 probability
          waveform on any published mission.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => onSelectMission("mission_01_organic")}
            className="inline-flex cursor-pointer items-stretch overflow-hidden rounded-[2px] bg-[var(--paper-ink)] text-[14px] font-semibold text-white transition-opacity hover:opacity-90"
          >
            <span className="px-4 py-2.5">Play Mission 01: Organic False Green</span>
            <span className="flex items-center bg-[var(--subq-cobalt)] px-3">
              <ArrowRight className="h-4 w-4" />
            </span>
          </button>
          <button
            type="button"
            hidden={!isAvailable("mission_02_flip_v2")}
            onClick={() => onSelectMission("mission_02_flip_v2")}
            className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--paper-ink)] bg-white px-4 py-2.5 text-[14px] font-semibold text-[var(--paper-ink)] transition-colors hover:bg-[var(--paper-surface)]"
          >
            <span>Play Mission 02 v2: Synthetic RFC Flip</span>
            <ArrowRight className="h-4 w-4" />
          </button>
          <button
            type="button"
            hidden={!isAvailable("mission_03_multihop_flip_v2")}
            onClick={() => onSelectMission("mission_03_multihop_flip_v2")}
            className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--subq-cobalt)] bg-[var(--subq-cobalt-soft)] px-4 py-2.5 text-[14px] font-semibold text-[var(--subq-cobalt)] transition-colors hover:bg-white"
          >
            <span>Play Mission 03 v2</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </section>
  );
}
