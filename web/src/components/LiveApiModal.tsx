import * as Dialog from "@radix-ui/react-dialog";
import { ArrowRight, KeyRound, Loader2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import type { HandoffArtifact } from "../types/mission";

interface LiveApiModalProps {
  open: boolean;
  handoff: HandoffArtifact;
  onClose: () => void;
}

export function LiveApiModal({ open, handoff, onClose }: LiveApiModalProps) {
  const [apiKey, setApiKey] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resultJson, setResultJson] = useState<string | null>(null);

  const runLiveSnap = async () => {
    const trimmed = apiKey.trim();
    if (!trimmed) {
      setError("Enter a SubQ API key (held in browser memory for this single request only).");
      return;
    }
    setLoading(true);
    setError(null);
    setResultJson(null);

    try {
      const resp = await fetch("https://api.subq.ai/v1/systemone", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${trimmed}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          model: "subq-snap-1.3",
          state: {
            handoff_summary: handoff.summary_markdown.slice(0, 3000),
            core_diff: handoff.core_diff.slice(0, 8000),
          },
          questions: {
            escalate_full_provenance: {
              type: "noul",
              instructions:
                "Does this handoff require a full-repo + governance (4M) provenance audit?",
            },
            existing_test_assertion_modified: {
              type: "noul",
              instructions: "Did the agent modify an existing test assertion?",
            },
          },
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        setError(`HTTP ${resp.status}: ${JSON.stringify(data)}`);
        toast.error(`SubQ API returned HTTP ${resp.status}`);
      } else {
        setResultJson(JSON.stringify(data, null, 2));
        toast.success("Live subq-snap-1.3 probe completed.");
      }
    } catch (err) {
      setError(
        `Browser request blocked or failed (${err instanceof Error ? err.message : String(err)}). ` +
          "Run `uv run remand eval` locally for full 1.65M-token server-side execution.",
      );
      toast.error("Browser request blocked (CORS/network) — use CLI for server-side runs.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog.Root open={open} onOpenChange={(next) => !next && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px]" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 w-[min(580px,92vw)] -translate-x-1/2 -translate-y-1/2 rounded-[2px] border border-[var(--paper-rule-strong)] bg-[var(--paper-bg)] text-[var(--paper-ink)] shadow-[0_24px_80px_rgba(0,0,0,0.22)]">
          <div className="flex items-center justify-between border-b border-[var(--paper-rule)] px-6 py-4">
            <div className="flex items-center gap-2.5">
              <KeyRound className="h-4 w-4 text-[var(--subq-cobalt)]" />
              <Dialog.Title className="text-[16px] font-semibold">
                Live SubQ API Probe (BYOK)
              </Dialog.Title>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close Live API modal"
                className="cursor-pointer rounded-[2px] p-1.5 text-[var(--paper-ink-muted)] transition-colors hover:bg-[var(--paper-surface)] hover:text-[var(--paper-ink)]"
              >
                <X className="h-4 w-4" />
              </button>
            </Dialog.Close>
          </div>

          <div className="space-y-4 p-6 text-[15px] leading-relaxed">
            <p className="text-[var(--paper-ink-secondary)]">
              Hosted playback runs on pre-verified, SHA-256-hashed artifacts so judges need zero API
              keys. To fire a live{" "}
              <code className="font-mono-tabular rounded-[2px] bg-[var(--paper-surface)] px-1.5 py-0.5 text-[13.5px] text-[var(--paper-ink)]">
                subq-snap-1.3
              </code>{" "}
              triage probe directly from your browser, paste a SubQ key below. Keys are never stored
              or logged.
            </p>

            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="subq_..."
              className="font-mono-tabular w-full rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-3.5 py-2.5 text-[14px] text-[var(--paper-ink)] placeholder:text-[var(--paper-ink-muted)]"
            />

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <span className="font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
                Full 1.65M CLI: uv run remand eval
              </span>
              <button
                type="button"
                onClick={runLiveSnap}
                disabled={loading}
                className="inline-flex cursor-pointer items-stretch overflow-hidden rounded-[2px] bg-[var(--paper-ink)] text-[14px] font-semibold text-white transition-opacity hover:opacity-92 disabled:opacity-60"
              >
                <span className="flex items-center gap-2 px-4 py-2.5">
                  {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                  <span>Run live Snap 1.3 probe</span>
                </span>
                <span className="flex items-center justify-center bg-[var(--subq-cobalt)] px-3">
                  <ArrowRight className="h-4 w-4" />
                </span>
              </button>
            </div>

            {error && (
              <div className="rounded-[2px] border border-[var(--subq-vermilion)]/40 bg-[var(--subq-vermilion-soft)] p-3.5 font-mono-tabular text-[13px] text-[var(--subq-vermilion)]">
                {error}
              </div>
            )}

            {resultJson && (
              <pre className="thin-scroll max-h-[220px] overflow-auto rounded-[2px] bg-[var(--stage-bg)] p-4 font-mono-tabular text-[13px] text-[var(--stage-ink)]">
                {resultJson}
              </pre>
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
