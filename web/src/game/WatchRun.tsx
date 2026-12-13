import { useEffect, useState } from "react";

import { RunStage } from "../components/RunStage";
import { loadIndex, type TraceIndex } from "../lib/traces";

// The recorded playback for one game round, loaded only when asked for.
const ARMS = {
  C: "Remand: Snap 1.3 triage, then one Savant 1.4 request over the whole record",
  B1: "Search agent: Savant 1.4 with a small rolling window and search tools",
};

export default function WatchRun({ caseId }: { caseId: string }) {
  const [index, setIndex] = useState<TraceIndex | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    loadIndex().then(setIndex, (e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);
  if (error) return <p className="text-[14px] text-[#ff8a83]">The recording failed to load: {error}</p>;
  if (!index) return <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">Loading the recording…</p>;
  return <RunStage index={index} caseIds={[caseId]} armDescriptions={ARMS} heading="How each AI decided, as recorded" />;
}
