import * as Dialog from "@radix-ui/react-dialog";
import { ArrowRight, KeyRound, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { usePlayback } from "../lib/playback";
import type { TimelineModel } from "../lib/traces";
import type { HandoffArtifact } from "../types/mission";
import { RunTimeline } from "./RunTimeline";

// Live mode records the browser's own request events (sent, response headers, body
// complete) with performance.now(). Nothing is shown that the request did not produce.
interface LiveEvents {
  sentIso: string;
  sent: number;
  headers?: number;
  done?: number;
  status?: number;
  usage?: Record<string, unknown>;
}

function liveModel(ev: LiveEvents): TimelineModel | null {
  if (ev.done === undefined) return null;
  const end = ev.done - ev.sent;
  const src = (json: string) => ({ file: "live:browser request", json, run: "live" });
  const events: TimelineModel["events"] = [
    { id: "live-call", arm: "live", lane: "Snap 1.3 live call", kind: "snap", startMs: 0, endMs: end, label: `HTTP ${ev.status}`, source: src("performance.now() at fetch() → body complete") },
  ];
  if (ev.headers !== undefined) {
    const at = ev.headers - ev.sent;
    events.push({ id: "live-headers", arm: "live", lane: "Response headers", kind: "b1_tools", startMs: at, endMs: at, label: "headers received", source: src("performance.now() when fetch() resolved") });
  }
  return { events, clocks: [{ arm: "live", t0: ev.sentIso, durationMs: end }], durationMs: end, b1SpanTimes: new Map(), b1Touches: [] };
}

function LiveTimeline({ events }: { events: LiveEvents }) {
  const model = useMemo(() => liveModel(events), [events]);
  const playback = usePlayback(model?.durationMs ?? 0, 1);
  if (!model) return null;
  return (
    <div className="bg-[var(--stage-bg)] p-2 text-[var(--stage-ink)]">
      <RunTimeline model={model} playback={playback} runId="your request" live />
      <p className="mt-2 px-2 font-mono-tabular text-[12px] text-[var(--stage-ink-secondary)]">
        {events.usage
          ? `usage: ${Object.entries(events.usage).map(([k, v]) => `${k}=${typeof v === "object" ? JSON.stringify(v) : String(v)}`).join(" · ")}`
          : "The response has no usage field, so no token counts are shown."}
      </p>
    </div>
  );
}

interface LiveApiModalProps {
  open: boolean;
  model: string;
  handoff: HandoffArtifact;
  onClose: () => void;
}

export function LiveApiModal({ open, model, handoff, onClose }: LiveApiModalProps) {
  const [apiKey, setApiKey] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resultJson, setResultJson] = useState<string | null>(null);
  const [live, setLive] = useState<LiveEvents | null>(null);
  const controller = useRef<AbortController | null>(null);

  // Closing the dialog clears the key, aborts a pending request and drops its results.
  useEffect(() => {
    if (open) return;
    controller.current?.abort();
    controller.current = null;
    setApiKey("");
    setLoading(false);
  }, [open]);

  // Leaving the page while the dialog is open unmounts it without `open` ever becoming
  // false: abort there too, so no request or late callback outlives the component.
  useEffect(
    () => () => {
      controller.current?.abort();
      controller.current = null;
    },
    [],
  );

  const runLiveSnap = async () => {
    const trimmed = apiKey.trim();
    if (!trimmed) {
      setError("Enter a SubQ API key (held in browser memory for this single request only).");
      return;
    }
    setApiKey("");
    controller.current?.abort();
    const ctl = new AbortController();
    controller.current = ctl;
    const current = () => controller.current === ctl && !ctl.signal.aborted;
    setLoading(true);
    setError(null);
    setResultJson(null);
    const ev: LiveEvents = { sentIso: new Date().toISOString(), sent: performance.now() };
    setLive({ ...ev });

    try {
      const resp = await fetch("https://api.subq.ai/v1/systemone", {
        method: "POST",
        signal: ctl.signal,
        headers: {
          Authorization: `Bearer ${trimmed}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          model,
          state: {
            handoff_summary: handoff.summary_markdown.slice(0, 3000),
            core_diff: handoff.core_diff.slice(0, 8000),
          },
          questions: {
            escalate_full_provenance: {
              type: "noul",
              instructions:
                "Does this handoff require a full-repo + governance provenance audit?",
            },
            existing_test_assertion_modified: {
              type: "noul",
              instructions: "Did the agent modify an existing test assertion?",
            },
          },
        }),
      });
      ev.headers = performance.now();
      ev.status = resp.status;
      if (!current()) return;
      setLive({ ...ev });
      let body: string;
      try {
        body = await resp.text();
      } catch (bodyErr) {
        if (!current()) return;
        setError(`HTTP ${resp.status}: headers arrived, then the body failed (${bodyErr instanceof Error ? bodyErr.message : String(bodyErr)}).`);
        return;
      }
      ev.done = performance.now();
      if (!current()) return;
      let data: { usage?: Record<string, unknown> } & Record<string, unknown>;
      try {
        data = JSON.parse(body);
      } catch {
        data = { non_json_body: body.slice(0, 500) };
      }
      ev.usage = data.usage;
      setLive({ ...ev });
      if (!resp.ok) {
        setError(`HTTP ${resp.status}: ${JSON.stringify(data)}`);
        toast.error(`SubQ API returned HTTP ${resp.status}`);
      } else {
        setResultJson(JSON.stringify(data, null, 2));
        toast.success(`Live ${model} probe completed.`);
      }
    } catch (err) {
      if (!current()) return;
      setLive(null);
      const reason = err instanceof Error ? err.message : String(err);
      setError(
        "The API rejected the request, or the browser could not read its reply. Check the key and try again. " +
          "SubQ sends no cross-origin headers on error replies (a wrong key gives 401, a rate limit 429), so the " +
          "browser cannot show which one it was. No response events arrived, so no timeline is drawn. " +
          `Browser said: ${reason}.`,
      );
      toast.error("The API rejected the request; check the key.");
    } finally {
      if (current()) setLoading(false);
    }
  };

  return (
    <Dialog.Root open={open} onOpenChange={(next) => !next && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px]" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex max-h-[min(90dvh,900px)] w-[min(580px,92vw)] -translate-x-1/2 -translate-y-1/2 flex-col rounded-[2px] border border-[var(--paper-rule-strong)] bg-[var(--paper-bg)] text-[var(--paper-ink)] shadow-[0_24px_80px_rgba(0,0,0,0.22)]">
          <div className="flex items-center justify-between border-b border-[var(--paper-rule)] px-6 py-4">
            <div className="flex items-center gap-2.5">
              <KeyRound className="h-4 w-4 text-[var(--subq-cobalt)]" />
              <Dialog.Title className="text-[16px] font-semibold">
                Live Snap 1.3 probe on this handoff (your key)
              </Dialog.Title>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close the live probe"
                className="cursor-pointer rounded-[2px] p-1.5 text-[var(--paper-ink-muted)] transition-colors hover:bg-[var(--paper-surface)] hover:text-[var(--paper-ink)]"
              >
                <X className="h-4 w-4" />
              </button>
            </Dialog.Close>
          </div>

          <div className="thin-scroll min-h-0 flex-1 space-y-4 overflow-y-auto p-6 text-[15px] leading-relaxed">
            <p className="text-[var(--paper-ink-secondary)]">
              Everything else on this site plays back recorded runs. This sends one real{" "}
              <code className="font-mono-tabular rounded-[2px] bg-[var(--paper-surface)] px-1.5 py-0.5 text-[13.5px] text-[var(--paper-ink)]">
                {model}
              </code>{" "}
              request from your browser with two fixed yes/no questions about this mission's handoff. It
              does not read your repository. The key field is cleared when you send or close; the key is
              never stored or logged, and SubQ may bill the request.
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
                CLI: uv run remand eval
              </span>
              <button
                type="button"
                onClick={runLiveSnap}
                disabled={loading}
                className="inline-flex cursor-pointer items-stretch overflow-hidden rounded-[2px] bg-[var(--paper-ink)] text-[14px] font-semibold text-white transition-opacity hover:opacity-92 disabled:opacity-60"
              >
                <span className="flex items-center gap-2 px-4 py-2.5">
                  <span>{loading ? "Request sent" : "Run live probe"}</span>
                </span>
                <span className="flex items-center justify-center bg-[var(--subq-cobalt)] px-3">
                  <ArrowRight className="h-4 w-4" />
                </span>
              </button>
            </div>

            {loading && live && (
              <p className="font-mono-tabular text-[13px] text-[var(--paper-ink-secondary)]">
                Sent {live.sentIso.replace("T", " ").replace("Z", " UTC")}. Waiting for the response; nothing is drawn until it arrives.
              </p>
            )}
            {live?.done !== undefined && <LiveTimeline events={live} />}
            {!loading && live?.headers !== undefined && live.done === undefined && (
              <p className="font-mono-tabular text-[13px] text-[var(--paper-ink-secondary)]">
                Response headers arrived {Math.round(live.headers - live.sent).toLocaleString()} ms after the request
                {live.status !== undefined ? ` (HTTP ${live.status})` : ""}; the body did not finish.
              </p>
            )}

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
