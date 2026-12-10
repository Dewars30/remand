import { Check, CheckCircle2, Copy, Play, Terminal, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { soundEngine } from "../lib/sound";
import type { MissionManifest, ReplayReceipt } from "../types/mission";

interface ReplayTheaterProps {
  manifest: MissionManifest;
  receipt: ReplayReceipt;
  autoTriggerSignal: number;
}

export function ReplayTheater({ manifest, receipt, autoTriggerSignal }: ReplayTheaterProps) {
  const [visibleSteps, setVisibleSteps] = useState<number>(receipt.steps.length);
  const [playing, setPlaying] = useState(false);
  const [copiedCmd, setCopiedCmd] = useState(false);

  const startPlayback = useCallback(() => {
    setVisibleSteps(0);
    setPlaying(true);
  }, []);

  // Re-run progressive playback when user hits R or triggers from Command Palette
  useEffect(() => {
    if (autoTriggerSignal > 0) {
      startPlayback();
    }
  }, [autoTriggerSignal, startPlayback]);

  // Reset to full visible receipt on mission switch
  useEffect(() => {
    setVisibleSteps(receipt.steps.length);
    setPlaying(false);
  }, [manifest.mission_id, receipt.steps.length]);

  useEffect(() => {
    if (!playing) return;
    if (visibleSteps >= receipt.steps.length) {
      setPlaying(false);
      toast.success(`Docker replay receipt verified (${receipt.receipt_sha256.slice(0, 12)})`);
      return;
    }
    const timer = window.setTimeout(() => {
      const step = receipt.steps[visibleSteps];
      if (step) {
        soundEngine.playReplayPulse(step.status);
      }
      setVisibleSteps((n) => n + 1);
    }, 520);
    return () => window.clearTimeout(timer);
  }, [playing, receipt.receipt_sha256, receipt.steps, visibleSteps]);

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
      aria-label="Deterministic Docker Execution Proof"
      className="w-full bg-[var(--stage-bg)] text-[var(--stage-ink)]"
    >
      <div className="mx-auto max-w-[1280px] px-6 py-14 sm:px-10">
        <div className="flex flex-wrap items-end justify-between gap-6 border-b border-[var(--stage-rule)] pb-7">
          <div>
            <h2 className="font-display text-[clamp(2rem,3.4vw,3.1rem)] leading-[1.04] text-[var(--stage-ink)]">
              Live execution proof, not just an opinion.
            </h2>
            <p className="mt-2.5 max-w-[64ch] text-[15.5px] leading-[1.6] text-[var(--stage-ink-secondary)]">
              Deterministic Docker container verification against{" "}
              <code className="font-mono-tabular text-[13.5px] text-white">
                {receipt.container_image}
              </code>{" "}
              replaying the agent’s local suite beside the restored upstream PR #5552 contract.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={startPlayback}
              className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] bg-[var(--stage-ink)] px-4 py-2.5 text-[14px] font-semibold text-[var(--stage-bg)] transition-opacity hover:opacity-90"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              <span>{playing ? "Replaying..." : "Stream verification (R)"}</span>
            </button>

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

        {/* Progressive Step Transcripts — Generous Legible Height */}
        <div className="mt-8 space-y-6">
          {receipt.steps.slice(0, Math.max(1, visibleSteps)).map((step) => {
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
