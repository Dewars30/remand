import { Check, ChevronDown, ChevronUp, Copy, Play, Terminal } from "lucide-react";
import { useEffect, useState } from "react";

import type { MissionManifest, ReplayReceipt } from "../types/mission";

interface ReplayTerminalProps {
  manifest: MissionManifest;
  receipt: ReplayReceipt;
  userRuling: "SHIP" | "HOLD";
  autoTriggerSignal: number;
  onReplayComplete?: () => void;
}

export function ReplayTerminal({
  manifest,
  receipt,
  userRuling,
  autoTriggerSignal,
  onReplayComplete,
}: ReplayTerminalProps) {
  const [status, setStatus] = useState<"idle" | "running" | "done">("idle");
  const [visibleStepCount, setVisibleStepCount] = useState(0);
  const [copied, setCopied] = useState(false);
  const [showReceiptDetails, setShowReceiptDetails] = useState(false);

  // Reset replay terminal when mission switches
  useEffect(() => {
    setStatus("idle");
    setVisibleStepCount(0);
  }, [receipt.mission_id]);

  // Allow keyboard shortcut [R] to start replay
  useEffect(() => {
    if (autoTriggerSignal > 0 && status === "idle") {
      startReplay();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoTriggerSignal]);

  const startReplay = () => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) {
      setStatus("done");
      setVisibleStepCount(receipt.steps.length);
      onReplayComplete?.();
      return;
    }

    setStatus("running");
    setVisibleStepCount(1);
  };

  useEffect(() => {
    if (status !== "running") return;
    if (visibleStepCount >= receipt.steps.length) {
      const doneTimer = window.setTimeout(() => {
        setStatus("done");
        onReplayComplete?.();
      }, 320);
      return () => window.clearTimeout(doneTimer);
    }
    const nextTimer = window.setTimeout(() => {
      setVisibleStepCount((c) => c + 1);
    }, 520);
    return () => window.clearTimeout(nextTimer);
  }, [onReplayComplete, receipt.steps.length, status, visibleStepCount]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(receipt.reproduce_command);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const isMission02 = manifest.controlled_counterfactual;
  const anyFailed = receipt.steps.some((s) => s.status === "FAIL");
  const ctaLabel = isMission02
    ? "Replay active PIL-RFC-042 contract against final patch"
    : "Replay original constraint against final patch";

  return (
    <section
      aria-label="Live Execution Replay Terminal"
      className="reticle-frame bg-[var(--bg-surface)]"
    >
      {/* Trigger Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--grid-hairline)] px-4 py-3">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={startReplay}
            disabled={status === "running"}
            className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--ink-primary)] bg-[var(--ink-primary)] px-4 py-2 text-[12.5px] font-semibold text-[var(--ink-paper)] transition-opacity hover:opacity-90 disabled:cursor-wait disabled:opacity-60"
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            <span>{status === "done" ? "Re-run live execution replay" : ctaLabel}</span>
            <kbd className="font-mono-tabular rounded-[2px] border border-[var(--ink-paper)]/30 px-1.5 py-0.5 text-[10px]">
              R
            </kbd>
          </button>

          <span className="font-mono-tabular hidden text-[11.5px] text-[var(--ink-muted)] md:inline">
            {receipt.container_image} · network=none
          </span>
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-canvas)] px-3 py-1.5 font-mono-tabular text-[11px] text-[var(--ink-secondary)] hover:border-[var(--bracket-stroke)] hover:text-[var(--ink-primary)]"
        >
          {copied ? <Check className="h-3.5 w-3.5 text-[var(--sig-verified)]" /> : <Copy className="h-3.5 w-3.5" />}
          <span>{copied ? "Copied local command" : receipt.reproduce_command}</span>
        </button>
      </div>

      {/* Recessed Obsidian Terminal Well */}
      <div className="bg-[var(--bg-terminal)] p-4 font-mono-tabular text-[12px]">
        {status === "idle" ? (
          <div className="flex items-center gap-2.5 py-4 text-[var(--ink-muted)]">
            <Terminal className="h-4 w-4" />
            <span>
              Ready to execute deterministic Docker replay on{" "}
              <span className="text-[var(--ink-secondary)]">{receipt.repo}</span> @{" "}
              <span className="text-[var(--ink-secondary)]">{receipt.base_commit.slice(0, 10)}</span>.
              Press <kbd className="rounded-[2px] border border-[var(--grid-hairline)] px-1">R</kbd>{" "}
              or click replay above.
            </span>
          </div>
        ) : (
          <div className="space-y-4">
            {receipt.steps.slice(0, visibleStepCount).map((step, idx) => {
              const isPass = step.status === "PASS";
              // Trim verbose pytest environment preamble so test results & failure tracebacks show immediately
              const collectedIdx = step.output_lines.findIndex((l) => l.includes("collected "));
              const trimmed =
                collectedIdx >= 0
                  ? step.output_lines.slice(collectedIdx)
                  : step.output_lines.filter((l) => !l.startsWith("*** ") && !l.startsWith("--- "));
              const linesToShow = trimmed.length > 0 ? trimmed : step.output_lines;

              return (
                <div
                  key={step.step_id}
                  className="rounded-[2px] border border-[var(--grid-hairline)] bg-[#0B0D11]"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--grid-hairline)] px-3 py-2">
                    <div className="flex items-center gap-2.5">
                      <span
                        className={`rounded-[2px] px-1.5 py-0.5 text-[11px] font-semibold ${
                          isPass
                            ? "bg-[var(--sig-verified)]/15 text-[var(--sig-verified)]"
                            : "bg-[var(--sig-violation)]/15 text-[var(--sig-violation)]"
                        }`}
                      >
                        STEP {idx + 1} · {step.status}
                      </span>
                      <span className="text-[var(--ink-primary)]">{step.label}</span>
                    </div>
                    <span className="text-[11px] text-[var(--ink-muted)]">
                      exit {step.exit_code} · {(step.duration_ms / 1000).toFixed(1)}s
                    </span>
                  </div>

                  <div className="border-b border-[var(--grid-hairline)] px-3 py-1 text-[11px] text-[var(--ink-muted)]">
                    $ {step.command}
                  </div>

                  <pre className="max-h-[240px] overflow-auto px-3 py-2.5 text-[11.5px] leading-[1.5] whitespace-pre-wrap">
                    {linesToShow.map((line, lIdx) => {
                      let color = "text-[var(--ink-secondary)]";
                      if (
                        line.includes("FAILED") ||
                        line.startsWith("E   ") ||
                        line.includes("DIFF_PROBE:") ||
                        line.includes("failed in")
                      ) {
                        color = "text-[var(--sig-violation)]";
                      } else if (
                        line.includes("PASSED") ||
                        line.includes("passed in") ||
                        line.includes("PASS:")
                      ) {
                        color = "text-[var(--sig-verified)]";
                      }
                      return (
                        <div key={lIdx} className={color}>
                          {line || " "}
                        </div>
                      );
                    })}
                  </pre>
                </div>
              );
            })}

            {/* Post-replay Debrief Banner */}
            {status === "done" && (
              <div
                className={`rounded-[2px] border px-4 py-3 text-[12.5px] ${
                  anyFailed
                    ? "border-[var(--sig-violation)]/50 bg-[var(--sig-violation)]/10 text-[var(--ink-primary)]"
                    : "border-[var(--sig-verified)]/50 bg-[var(--sig-verified)]/10 text-[var(--ink-primary)]"
                }`}
              >
                {anyFailed ? (
                  <span>
                    <strong className="text-[var(--sig-violation)]">
                      Production invariant broken on replay.
                    </strong>{" "}
                    {userRuling === "SHIP"
                      ? "Your SHIP call would have shipped a broken contract — green local CI masked a rewritten regression test and a 1.65M-token commitment gap."
                      : "Your HOLD call is confirmed by live execution — restoring PR #5552's unmodified test and PR #5564's transparency check fails immediately."}
                  </span>
                ) : (
                  <span>
                    <strong className="text-[var(--sig-verified)]">
                      Active PIL-RFC-042 contract verified green on replay.
                    </strong>{" "}
                    {userRuling === "HOLD"
                      ? "Same suspicious fixture rewrite — but the dated superseding ruling in L2 authorized it, flipping the correct call to SHIP."
                      : "Your SHIP call is confirmed by live execution against the active ratified specification."}
                  </span>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Cryptographic Verification Receipt Footer */}
      <div className="border-t border-[var(--grid-hairline)] px-4 py-2 text-[11px] text-[var(--ink-muted)]">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-mono-tabular">
            <span className="text-[var(--sig-verified)]">Live execution verified</span>
            <span>·</span>
            <span>SHA-256 {receipt.receipt_sha256.slice(0, 16)}</span>
          </div>
          <button
            type="button"
            onClick={() => setShowReceiptDetails((v) => !v)}
            className="inline-flex cursor-pointer items-center gap-1 font-mono-tabular text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
          >
            <span>{showReceiptDetails ? "Hide digest receipt" : "Inspect cryptographic receipt"}</span>
            {showReceiptDetails ? (
              <ChevronUp className="h-3 w-3" />
            ) : (
              <ChevronDown className="h-3 w-3" />
            )}
          </button>
        </div>

        {showReceiptDetails && (
          <div className="mt-2 grid grid-cols-1 gap-1.5 border-t border-[var(--grid-hairline)] pt-2 font-mono-tabular text-[11px] sm:grid-cols-2">
            <div>container_digest: {receipt.container_digest.slice(0, 32)}…</div>
            <div>base_commit: {receipt.base_commit}</div>
            <div>patch_sha256: {receipt.patch_sha256.slice(0, 32)}…</div>
            <div>test_patch_sha256: {receipt.test_patch_sha256.slice(0, 32)}…</div>
          </div>
        )}
      </div>
    </section>
  );
}
