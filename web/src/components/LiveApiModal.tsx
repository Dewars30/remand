import { KeyRound, Loader2, X } from "lucide-react";
import { useEffect, useState } from "react";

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

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, open]);

  if (!open) return null;

  const runLiveSnap = async () => {
    const trimmed = apiKey.trim();
    if (!trimmed) {
      setError("Enter a SubQ API key (held in browser memory for this request only).");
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
      } else {
        setResultJson(JSON.stringify(data, null, 2));
      }
    } catch (err) {
      setError(
        `Browser request blocked or failed (${err instanceof Error ? err.message : String(err)}). ` +
          "Use the local CLI (`doppler run -- uv run remand smoke` / `remand eval`) for full server-side calls.",
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Live SubQ API Mode"
      onClick={onClose}
    >
      <div
        className="w-full max-w-[560px] rounded-[2px] border border-[var(--bracket-stroke)] bg-[var(--bg-surface)] text-[var(--ink-primary)]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[var(--grid-hairline)] px-5 py-3.5">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-[var(--ink-secondary)]" />
            <h2 className="text-[14px] font-semibold">Live SubQ API (BYOK)</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Live API modal"
            className="cursor-pointer rounded-[2px] border border-[var(--grid-hairline)] p-1 text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-3 p-5 text-[13px]">
          <p className="text-[var(--ink-secondary)]">
            Hosted playback streams pre-verified, cryptographically hashed artifacts so visitors
            require zero API key. To fire a live{" "}
            <span className="font-mono-tabular text-[var(--ink-primary)]">subq-snap-1.3</span>{" "}
            triage call directly from your browser, supply a key below (never stored or logged).
          </p>

          <input
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="SUBQ_API_KEY"
            className="font-mono-tabular w-full rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-canvas)] px-3 py-2 text-[12px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
          />

          <div className="flex items-center justify-between">
            <span className="font-mono-tabular text-[11px] text-[var(--ink-muted)]">
              Full 1.65M-token CLI: uv run remand eval
            </span>
            <button
              type="button"
              onClick={runLiveSnap}
              disabled={loading}
              className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] bg-[var(--ink-primary)] px-4 py-2 text-[12px] font-semibold text-[var(--ink-paper)] disabled:opacity-60"
            >
              {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              <span>Run live Snap 1.3 check</span>
            </button>
          </div>

          {error && (
            <div className="rounded-[2px] border border-[var(--sig-violation)]/50 bg-[var(--sig-violation)]/10 p-3 font-mono-tabular text-[11.5px] text-[var(--sig-violation)]">
              {error}
            </div>
          )}

          {resultJson && (
            <pre className="max-h-[220px] overflow-auto rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-terminal)] p-3 font-mono-tabular text-[11.5px] text-[var(--sig-verified)]">
              {resultJson}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
