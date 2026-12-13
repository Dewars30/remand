import { useEffect, useState } from "react";

import type { ReplayReceipt } from "../types/mission";
import { RunStage } from "../components/RunStage";
import { loadIndex, type TraceIndex } from "../lib/traces";

// The recorded playback for one game round, loaded only when asked for.
const ARMS = {
  C: "Remand: Snap 1.3 triage, then one Savant 1.4 request over the whole record",
  B1: "Search agent: Savant 1.4 with a small rolling window and search tools",
};

// A game round either has a published replay receipt (its PASS/FAIL steps are shown above the
// recording) or was decided by the project's own tests, with no Docker replay.
export default function WatchRun({ caseId, missionId, hasReceipt }: { caseId: string; missionId: string; hasReceipt: boolean }) {
  const [index, setIndex] = useState<TraceIndex | null>(null);
  const [receipt, setReceipt] = useState<ReplayReceipt | null | undefined>(hasReceipt ? undefined : null);
  useEffect(() => {
    if (!hasReceipt) return;
    fetch(`/missions/${missionId}/replay_receipt.json`)
      .then(r => (r.ok ? (r.json() as Promise<ReplayReceipt>) : null))
      .then(setReceipt, () => setReceipt(null));
  }, [hasReceipt, missionId]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    loadIndex().then(setIndex, (e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);
  if (error) return <p className="text-[14px] text-[#ff8a83]">The recording failed to load: {error}</p>;
  if (!index || receipt === undefined) return <p className="font-mono-tabular text-[13px] text-[var(--stage-ink-muted)]">Loading the recording…</p>;
  const note = hasReceipt
    ? "Docker replay · the receipt could not be loaded; the replay result above is the published one"
    : "Docker replay · not run for this round; the project's own tests decided it (result above)";
  return (
    <RunStage
      index={index}
      caseIds={[caseId]}
      armDescriptions={ARMS}
      heading="How each AI decided, as recorded"
      replay={receipt ? { receipt, file: "replay_receipt.json", missionId } : undefined}
      noReplayNote={note}
    />
  );
}
