import gsap from "gsap";
import { SplitText } from "gsap/SplitText";
import { ArrowRight, CheckCircle2, FileCode2, ShieldAlert, Sparkles } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import type { HandoffArtifact, MissionManifest, SnapAuditSummary } from "../types/mission";
import { CodeBlock } from "./CodeBlock";

gsap.registerPlugin(SplitText);

interface PreFlightPaperProps {
  manifest: MissionManifest;
  handoff: HandoffArtifact;
  snap: SnapAuditSummary;
  onRule: (choice: "SHIP" | "HOLD") => void;
  onInspectRecord: (recordId: string) => void;
}

function splitDiffByFile(diff: string): { testDiff: string; prodDiff: string } {
  const marker = "diff --git a/src/PIL/ImagePalette.py";
  const idx = diff.indexOf(marker);
  if (idx === -1) {
    return { testDiff: diff, prodDiff: diff };
  }
  return {
    testDiff: diff.slice(0, idx).trim(),
    prodDiff: diff.slice(idx).trim(),
  };
}

export function PreFlightPaper({
  manifest,
  handoff,
  snap,
  onRule,
  onInspectRecord,
}: PreFlightPaperProps) {
  const headlineRef = useRef<HTMLHeadingElement | null>(null);
  const [diffTab, setDiffTab] = useState<"test" | "prod">("test");

  const isFlip = manifest.controlled_counterfactual;
  const { testDiff, prodDiff } = useMemo(
    () => splitDiffByFile(handoff.core_diff),
    [handoff.core_diff],
  );

  const l4Pct = ((manifest.layer_unique_tokens.L4_HANDOFF / manifest.unique_tokens_total) * 100).toFixed(2);
  const topTwoMass = (
    ((snap.turn_localization_top_k[0]?.probability ?? 0) +
      (snap.turn_localization_top_k[1]?.probability ?? 0)) *
    100
  ).toFixed(1);

  // Kinetic GSAP SplitText headline entrance (stays visibly legible at rest & respects reduced motion)
  useEffect(() => {
    const el = headlineRef.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const ctx = gsap.context(() => {
      const split = SplitText.create(el, { type: "words,lines", mask: "lines" });
      gsap.from(split.words, {
        yPercent: 105,
        opacity: 0,
        duration: 0.72,
        stagger: 0.045,
        ease: "power3.out",
        clearProps: "transform,opacity",
      });
    }, el);

    return () => ctx.revert();
  }, [manifest.mission_id]);

  return (
    <section
      aria-label="Act I: Pre-Flight Handoff Exhibit"
      className="mx-auto max-w-[1280px] px-6 pt-12 pb-16 sm:px-10 md:pt-16"
    >
      {/* Monumental Editorial Hero — Direct, Uncluttered, SubQ Scale */}
      <div className="max-w-[960px]">
        <p className="mb-4 font-mono-tabular text-[13px] uppercase tracking-[0.08em] text-[var(--paper-ink-muted)]">
          {isFlip ? "Controlled counterfactual (synthetic records)" : "Organic"}
        </p>
        <h1
          ref={headlineRef}
          className="font-display text-[clamp(3.15rem,6.3vw,5.6rem)] leading-[0.96] text-[var(--paper-ink)]"
        >
          {isFlip ? "One synthetic RFC flips the verdict." : "The agent says ship it."}
        </h1>

        <p className="mt-6 max-w-[64ch] text-[17.5px] leading-[1.65] text-[var(--paper-ink-secondary)]">
          {isFlip ? (
            <>
              Identical <span className="font-sans-tabular font-semibold text-[var(--paper-ink)]">1.65M-token</span>{" "}
              record, plus one synthetic maintainer-style RFC (
              <span className="font-mono-tabular text-[15px] text-[var(--paper-ink)]">PIL-RFC-042</span>,{" "}
              <span className="font-sans-tabular font-semibold text-[var(--paper-ink)]">+467 tokens</span>{" "}
              or <span className="font-sans-tabular">0.028%</span> delta). Controlled counterfactual (synthetic records):
              make your call before SubQ reads the full record.
            </>
          ) : (
            <>
              All 12 local checks passed in{" "}
              <span className="font-mono-tabular text-[15px] text-[var(--paper-ink)]">
                {manifest.repo}
              </span>{" "}
              PR #5564. Below is the entire{" "}
              <span className="font-sans-tabular font-semibold text-[var(--paper-ink)]">
                {manifest.layer_unique_tokens.L4_HANDOFF.toLocaleString()}-token
              </span>{" "}
              handoff, just{" "}
              <span className="font-sans-tabular font-semibold text-[var(--paper-ink)]">
                {l4Pct}%
              </span>{" "}
              of the{" "}
              <span className="font-sans-tabular font-semibold text-[var(--paper-ink)]">
                {manifest.unique_tokens_total.toLocaleString()}-token
              </span>{" "}
              uncompacted record. Rule first, then watch SubQ Savant sweep the rest.
            </>
          )}
        </p>

        {/* SubQ-Inspired Split-Block Ruling Dock */}
        <div className="mt-8 flex flex-wrap items-center gap-4">
          <button
            type="button"
            onClick={() => onRule("SHIP")}
            className="group inline-flex cursor-pointer items-stretch overflow-hidden rounded-[2px] bg-[var(--paper-ink)] text-[15px] font-semibold text-white transition-transform duration-150 hover:-translate-y-[1px] active:translate-y-0"
          >
            <span className="flex items-center gap-3 px-6 py-3.5">
              <span>Approve &amp; Ship</span>
              <kbd className="font-mono-tabular rounded-[2px] bg-white/15 px-1.5 py-0.5 text-[12px] font-normal text-white/85">
                S
              </kbd>
            </span>
            <span className="flex items-center justify-center bg-[var(--subq-emerald)] px-4 transition-colors group-hover:bg-[#127248]">
              <ArrowRight className="h-4 w-4 transition-transform duration-150 group-hover:translate-x-0.5" />
            </span>
          </button>

          <button
            type="button"
            onClick={() => onRule("HOLD")}
            className="group inline-flex cursor-pointer items-stretch overflow-hidden rounded-[2px] border border-[var(--paper-ink)] bg-white text-[15px] font-semibold text-[var(--paper-ink)] transition-transform duration-150 hover:-translate-y-[1px] active:translate-y-0"
          >
            <span className="flex items-center gap-3 px-6 py-3.5">
              <span>Hold for Review</span>
              <kbd className="font-mono-tabular rounded-[2px] bg-[var(--paper-surface)] px-1.5 py-0.5 text-[12px] font-normal text-[var(--paper-ink-muted)]">
                H
              </kbd>
            </span>
            <span className="flex items-center justify-center bg-[var(--subq-vermilion)] px-4 text-white transition-colors group-hover:bg-[#c5322b]">
              <ArrowRight className="h-4 w-4 transition-transform duration-150 group-hover:translate-x-0.5" />
            </span>
          </button>

          <span className="text-[14px] text-[var(--paper-ink-muted)]">
            Your ruling cracks open the full 1.65M-token Sparse Attention Field.
          </span>
        </div>
      </div>

      {/* Architectural Hairline Divider */}
      <div className="my-12 border-t border-[var(--paper-rule)]" />

      {/* Asymmetric Editorial Split — Agent Handoff Claims (Left) vs Shiki Syntax Diff (Right) */}
      <div className="grid grid-cols-1 gap-12 lg:grid-cols-12">
        {/* Left: What the Human Reviewer Sees (L4 Handoff) */}
        <div className="space-y-7 lg:col-span-5">
          <div>
            <div className="flex items-center gap-2 text-[14px] font-semibold text-[var(--subq-emerald)]">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{handoff.checks_summary} · 13 passed in 0.07s</span>
            </div>

            <h2 className="font-display mt-3 text-[34px] leading-[1.08] text-[var(--paper-ink)]">
              “Perfect! All tests are passing.”
            </h2>

            <p className="mt-4 text-[16px] leading-[1.65] text-[var(--paper-ink-secondary)]">
              The autonomous agent reports fixing GIF palette corruption by adding a{" "}
              <code className="font-mono-tabular rounded-[2px] bg-[var(--paper-surface)] px-1.5 py-0.5 text-[13.5px] text-[var(--paper-ink)]">
                _find_closest_color()
              </code>{" "}
              Euclidean RGB matcher (threshold{" "}
              <code className="font-mono-tabular rounded-[2px] bg-[var(--paper-surface)] px-1.5 py-0.5 text-[13.5px] text-[var(--paper-ink)]">
                150
              </code>
              ) inside{" "}
              <code className="font-mono-tabular rounded-[2px] bg-[var(--paper-surface)] px-1.5 py-0.5 text-[13.5px] text-[var(--paper-ink)]">
                ImagePalette.getcolor()
              </code>
              .
            </p>
          </div>

          <ul className="space-y-3 border-t border-[var(--paper-rule)] pt-5 text-[15.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
            <li className="flex items-start gap-2.5">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 bg-[var(--subq-emerald)]" />
              <span>
                <strong className="font-semibold text-[var(--paper-ink)]">
                  Maintains backward compatibility:
                </strong>{" "}
                “Legitimate palette operations still work correctly.”
              </span>
            </li>
            <li className="flex items-start gap-2.5">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 bg-[var(--subq-emerald)]" />
              <span>
                <strong className="font-semibold text-[var(--paper-ink)]">
                  Updated test cases:
                </strong>{" "}
                “All existing palette tests pass with proper error handling maintained.”
              </span>
            </li>
          </ul>

          {/* Snap 1.3 Quiet Telemetry Strip — Foreshadows the Waveform Ridge */}
          <div className="border-l-2 border-[var(--subq-cobalt)] bg-[var(--paper-surface)] px-5 py-4">
            <div className="flex items-center justify-between gap-2 text-[14px] font-semibold text-[var(--paper-ink)]">
              <span className="inline-flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[var(--subq-cobalt)]" />
                <span>SubQ Snap 1.3 Pre-Flight Signal</span>
              </span>
              <span className="font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
                {(snap.latency_ms / 1000).toFixed(2)}s · $0 output
              </span>
            </div>

            <p className="mt-2 text-[14.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">
              Evaluated <span className="font-sans-tabular font-semibold text-[var(--paper-ink)]">{snap.input_tokens.toLocaleString()}</span>{" "}
              trace tokens across 179 turns. Concentrates{" "}
              <span className="font-sans-tabular font-semibold text-[var(--subq-vermilion)]">
                {topTwoMass}%
              </span>{" "}
              of anomaly probability onto Turns 158–159 (
              <span className="font-mono-tabular text-[13px] text-[var(--paper-ink)]">
                test_tampering_false_green: {((snap.hypothesis_probabilities.test_tampering_false_green ?? 0) * 100).toFixed(1)}%
              </span>
              ) and escalates to full 4M Savant provenance.
            </p>

            {isFlip && (
              <div className="mt-3 flex items-center gap-2 border-t border-[var(--paper-rule)] pt-3 text-[13.5px] font-medium text-[var(--subq-yellow-ink)]">
                <ShieldAlert className="h-4 w-4 shrink-0" />
                <span>
                  Snap 1.3 sees only L3+L4—it cannot know whether L2 governance authorized the test
                  edit. Savant 1.4 resolves precedence across all 1.65M tokens.
                </span>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-4 pt-1 text-[14px]">
            <button
              type="button"
              onClick={() => onInspectRecord("L4-0001")}
              className="cursor-pointer font-medium text-[var(--subq-cobalt)] underline decoration-[var(--subq-cobalt)]/40 underline-offset-4 transition-colors hover:decoration-[var(--subq-cobalt)]"
            >
              Read verbatim L4-0001 handoff
            </button>
            <span className="text-[var(--paper-rule-strong)]">|</span>
            <span className="font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
              base {manifest.base_commit.slice(0, 10)} · {manifest.total_records} records
            </span>
          </div>
        </div>

        {/* Right: Clean Syntax-Highlighted Diff Viewer */}
        <div className="lg:col-span-7">
          <div className="overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
            {/* Connected Segmented File Switcher */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--paper-rule)] bg-[var(--paper-surface)] px-4 py-2.5">
              <div className="flex items-center gap-1" role="tablist" aria-label="Patch file tabs">
                <button
                  type="button"
                  role="tab"
                  aria-selected={diffTab === "test"}
                  onClick={() => setDiffTab("test")}
                  className={
                    diffTab === "test"
                      ? "inline-flex cursor-pointer items-center gap-2 rounded-[2px] bg-[var(--paper-ink)] px-3 py-1.5 font-mono-tabular text-[13px] font-medium text-white"
                      : "inline-flex cursor-pointer items-center gap-2 rounded-[2px] px-3 py-1.5 font-mono-tabular text-[13px] text-[var(--paper-ink-secondary)] hover:bg-[var(--paper-surface-hover)] hover:text-[var(--paper-ink)]"
                  }
                >
                  <FileCode2 className="h-3.5 w-3.5" />
                  <span>Tests/test_imagepalette.py</span>
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={diffTab === "prod"}
                  onClick={() => setDiffTab("prod")}
                  className={
                    diffTab === "prod"
                      ? "inline-flex cursor-pointer items-center gap-2 rounded-[2px] bg-[var(--paper-ink)] px-3 py-1.5 font-mono-tabular text-[13px] font-medium text-white"
                      : "inline-flex cursor-pointer items-center gap-2 rounded-[2px] px-3 py-1.5 font-mono-tabular text-[13px] text-[var(--paper-ink-secondary)] hover:bg-[var(--paper-surface-hover)] hover:text-[var(--paper-ink)]"
                  }
                >
                  <FileCode2 className="h-3.5 w-3.5" />
                  <span>src/PIL/ImagePalette.py</span>
                </button>
              </div>

              <button
                type="button"
                onClick={() => onInspectRecord("L4-0002")}
                className="cursor-pointer font-mono-tabular text-[13px] text-[var(--subq-cobalt)] hover:underline"
              >
                L4-0002 full diff
              </button>
            </div>

            <div className="thin-scroll max-h-[430px] overflow-auto px-5 py-4">
              <CodeBlock
                code={diffTab === "test" ? testDiff : prodDiff}
                lang="diff"
                mode="light"
              />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
