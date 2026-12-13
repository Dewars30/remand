import { Check, CheckCircle2, Copy, Terminal, XCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import type { MissionManifest, ReplayReceipt } from "../types/mission";

interface ReplayTheaterProps {
  manifest: MissionManifest;
  receipt: ReplayReceipt;
  autoTriggerSignal: number;
}

// The step's short name for the one-line summary; unknown steps fall back to their own label.
function shortName(stepId: string, label: string): string {
  if (stepId.includes("agent_local")) return "Agent's own tests";
  if (stepId.includes("restored")) return "Upstream tests";
  if (stepId.includes("differential")) return "Differential probe";
  if (stepId.includes("active")) return "Active contract probe";
  return label;
}

export function ReplayTheater({ manifest, receipt, autoTriggerSignal }: ReplayTheaterProps) {
  const [copiedCmd, setCopiedCmd] = useState(false);
  const sectionRef = useRef<HTMLElement | null>(null);

  // The receipt records each step's duration but no timestamps, so there is no real
  // cadence to play back: every step is shown at once with its recorded status.
  // R (or the palette) brings the receipt into view.
  useEffect(() => {
    if (autoTriggerSignal > 0) {
      sectionRef.current?.scrollIntoView({ block: "start" });
      sectionRef.current?.focus({ preventScroll: true });
    }
  }, [autoTriggerSignal]);

  const handleCopyCommand = async () => {
    try {
      await navigator.clipboard.writeText(receipt.reproduce_command);
      setCopiedCmd(true);
      toast.success("Copied deterministic Docker replay command.");
      window.setTimeout(() => setCopiedCmd(false), 1800);
    } catch {
      toast.error("Clipboard unavailable.");
    }
  };

  return (
    <section
      ref={sectionRef}
      tabIndex={-1}
      data-mission={manifest.mission_id}
      aria-label="Deterministic Docker Execution Proof"
      className="w-full bg-[var(--stage-bg)] text-[var(--stage-ink)]"
    >
      <div className="mx-auto max-w-[1280px] px-6 py-14 sm:px-10">
        <div className="flex flex-wrap items-end justify-between gap-6 border-b border-[var(--stage-rule)] pb-7">
          <div>
            <h2 className="font-display text-[clamp(2rem,3.4vw,3.1rem)] leading-[1.04] text-[var(--stage-ink)]">
              Docker replay receipt
            </h2>
            <p className="mt-2.5 max-w-[64ch] text-[15.5px] leading-[1.6] text-[var(--stage-ink-secondary)]">
              Deterministic Docker container verification against{" "}
              <code className="font-mono-tabular text-[13.5px] text-white">
                {receipt.container_image}
              </code>{" "}
              showing the recorded commands and their output.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
              Each step's log is one click away · receipt has durations, no timestamps
            </p>

            <button
              type="button"
              onClick={handleCopyCommand}
              className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--stage-rule-strong)] bg-[var(--stage-surface)] px-4 py-2.5 text-[14px] font-medium text-[var(--stage-ink)] transition-colors hover:bg-[var(--stage-surface-hover)]"
            >
              {copiedCmd ? (
                <>
                  <Check className="h-4 w-4 text-[var(--subq-emerald)]" />
                  <span>Copied CLI</span>
                </>
              ) : (
                <>
                  <Copy className="h-4 w-4" />
                  <span>Copy reproduce command</span>
                </>
              )}
            </button>
          </div>
        </div>

        <p
          aria-label="Replay summary"
          className="mt-6 font-mono-tabular text-[clamp(1rem,2.4vw,1.35rem)] leading-[1.5] text-[var(--stage-ink)]"
        >
          {receipt.steps.map((step, i) => (
            <span key={step.step_id}>
              {i > 0 && <span className="text-[var(--stage-ink-muted)]"> · </span>}
              {shortName(step.step_id, step.label)}:{" "}
              <strong style={{ color: step.status === "PASS" ? "var(--verdict-real-stage)" : "var(--verdict-fake-stage)" }}>{step.status}</strong>
            </span>
          ))}
        </p>

        <div className="mt-6 space-y-4">
          {receipt.steps.map((step) => {
            const passed = step.status === "PASS";
            return (
              <div
                key={step.step_id}
                className="overflow-hidden rounded-[2px] border border-[var(--stage-rule)] bg-[var(--stage-surface)]"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--stage-rule)] px-5 py-3.5">
                  <div className="flex items-center gap-3">
                    {passed ? (
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--subq-emerald)]" />
                    ) : (
                      <XCircle className="h-4 w-4 shrink-0 text-[var(--subq-vermilion)]" />
                    )}
                    <span className="text-[15px] font-semibold text-[var(--stage-ink)]">
                      {step.label}
                    </span>
                  </div>

                  <div className="flex items-center gap-4 font-mono-tabular text-[13px]">
                    <span className="text-[var(--stage-ink-muted)]">
                      exit {step.exit_code} · {step.duration_ms}ms
                    </span>
                    <span
                      className={
                        passed
                          ? "font-semibold text-[var(--subq-emerald)]"
                          : "font-semibold text-[var(--subq-vermilion)]"
                      }
                    >
                      {step.status}
                    </span>
                  </div>
                </div>

                <details className="group">
                  <summary className="cursor-pointer px-5 py-3 font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)] underline-offset-4 hover:underline">
                    <span className="group-open:hidden">Show log</span>
                    <span className="hidden group-open:inline">Hide log</span>
                  </summary>
                  <div className="border-b border-[var(--stage-rule)] bg-black/35 px-5 py-2.5 font-mono-tabular text-[13px] text-[var(--stage-ink-secondary)]">
                    <Terminal className="mr-2 inline-block h-3.5 w-3.5 text-[var(--stage-ink-muted)]" />
                    {step.command}
                  </div>

                  <pre className="thin-scroll m-0 max-h-[260px] overflow-auto px-5 py-4 font-mono-tabular text-[13.5px] leading-[1.6] text-[var(--stage-ink-secondary)]">
                    {step.output_lines.map((line, i) => {
                      const isErr =
                        line.includes("FAILED") ||
                        line.includes("DID NOT RAISE") ||
                        line.includes("AssertionError") ||
                        line.startsWith("E ");
                      const isPass = line.includes("PASSED") || line.includes("passed in");
                      return (
                        <div
                          key={i}
                          className={
                            isErr
                              ? "text-[#ff7b74]"
                              : isPass
                                ? "text-[#4ade80]"
                                : "text-[var(--stage-ink-secondary)]"
                          }
                        >
                          {line}
                        </div>
                      );
                    })}
                  </pre>
                </details>
              </div>
            );
          })}
        </div>

        {/* Cryptographic Receipt Footer */}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--stage-rule)] pt-4 font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">
          <span>receipt sha256:{receipt.receipt_sha256.slice(0, 16)}</span>
          <span>patch sha256:{receipt.patch_sha256.slice(0, 16)}</span>
          <span>base {receipt.base_commit.slice(0, 12)}</span>
        </div>
      </div>
    </section>
  );
}
