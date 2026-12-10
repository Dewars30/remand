import { ArrowRight, KeyRound } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { EvalLedger } from "./components/EvalLedger";
import { EvidenceTriptych } from "./components/EvidenceTriptych";
import { LiveApiModal } from "./components/LiveApiModal";
import { PreFlightDeck } from "./components/PreFlightDeck";
import { ProvenanceMatrix } from "./components/ProvenanceMatrix";
import { RawRecordDrawer } from "./components/RawRecordDrawer";
import { ReplayTerminal } from "./components/ReplayTerminal";
import type {
  ConditionBOverlay,
  EvalResults,
  HandoffArtifact,
  MissionBundle,
  MissionManifest,
  RawEvidenceRecord,
  RemandVerdict,
  ReplayReceipt,
  RetrievalOverlayMode,
  SimulatorPhase,
  SnapAuditSummary,
} from "./types/mission";

type ActiveTab = "mission_01_organic" | "mission_02_flip" | "eval";

async function fetchJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch ${url} (HTTP ${res.status})`);
  }
  return (await res.json()) as T;
}

async function loadMissionBundle(missionId: "mission_01_organic" | "mission_02_flip"): Promise<MissionBundle> {
  const base = `/missions/${missionId}`;
  const [manifest, handoff, snap, savant, replay, evidenceRecords, overlay] = await Promise.all([
    fetchJson<MissionManifest>(`${base}/manifest.json`),
    fetchJson<HandoffArtifact>(`${base}/handoff.json`),
    fetchJson<SnapAuditSummary>(`${base}/snap.json`),
    fetchJson<RemandVerdict>(`${base}/savant.json`),
    fetchJson<ReplayReceipt>(`${base}/replay_receipt.json`),
    fetchJson<Record<string, RawEvidenceRecord>>(`${base}/evidence_records.json`),
    fetchJson<ConditionBOverlay>(`${base}/condition_b_overlay.json`),
  ]);
  return { manifest, handoff, snap, savant, replay, evidenceRecords, overlay };
}

export function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("mission_01_organic");
  const [missions, setMissions] = useState<
    Partial<Record<"mission_01_organic" | "mission_02_flip", MissionBundle>>
  >({});
  const [evalResults, setEvalResults] = useState<EvalResults | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [phaseByMission, setPhaseByMission] = useState<
    Record<"mission_01_organic" | "mission_02_flip", SimulatorPhase>
  >({
    mission_01_organic: "preflight",
    mission_02_flip: "preflight",
  });
  const [rulingByMission, setRulingByMission] = useState<
    Partial<Record<"mission_01_organic" | "mission_02_flip", "SHIP" | "HOLD">>
  >({});

  const [overlayMode, setOverlayMode] = useState<RetrievalOverlayMode>("none");
  const [highlightedRecordId, setHighlightedRecordId] = useState<string | null>(null);
  const [drawerRecord, setDrawerRecord] = useState<RawEvidenceRecord | null>(null);
  const [liveModalOpen, setLiveModalOpen] = useState(false);
  const [replayTriggerCount, setReplayTriggerCount] = useState(0);

  useEffect(() => {
    let alive = true;
    Promise.all([
      loadMissionBundle("mission_01_organic"),
      loadMissionBundle("mission_02_flip"),
      fetchJson<EvalResults>("/eval_results.json"),
    ])
      .then(([m1, m2, ev]) => {
        if (!alive) return;
        setMissions({ mission_01_organic: m1, mission_02_flip: m2 });
        setEvalResults(ev);
      })
      .catch((err: unknown) => {
        if (!alive) return;
        setLoadError(err instanceof Error ? err.message : String(err));
      });
    return () => {
      alive = false;
    };
  }, []);

  const currentMissionId: "mission_01_organic" | "mission_02_flip" =
    activeTab === "mission_02_flip" ? "mission_02_flip" : "mission_01_organic";
  const currentBundle = missions[currentMissionId];
  const currentPhase = phaseByMission[currentMissionId];
  const currentRuling = rulingByMission[currentMissionId];

  const handleRule = useCallback(
    (choice: "SHIP" | "HOLD") => {
      setRulingByMission((prev) => ({ ...prev, [currentMissionId]: choice }));
      setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "sweeping" }));
    },
    [currentMissionId],
  );

  const handleSweepComplete = useCallback(() => {
    setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "revealed" }));
  }, [currentMissionId]);

  const handleResetRuling = useCallback(() => {
    setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "preflight" }));
    setRulingByMission((prev) => {
      const copy = { ...prev };
      delete copy[currentMissionId];
      return copy;
    });
  }, [currentMissionId]);

  const handleInspectRecord = useCallback(
    (recordId: string) => {
      const rec = currentBundle?.evidenceRecords[recordId];
      if (rec) {
        setDrawerRecord(rec);
      }
    },
    [currentBundle],
  );

  // Global keyboard shortcuts (S, H, R, 1, 2, 3) when no input is focused
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || liveModalOpen || drawerRecord) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;

      const k = e.key.toLowerCase();
      if (k === "1") setActiveTab("mission_01_organic");
      else if (k === "2") setActiveTab("mission_02_flip");
      else if (k === "3") setActiveTab("eval");
      else if (activeTab !== "eval" && currentPhase === "preflight") {
        if (k === "s") handleRule("SHIP");
        else if (k === "h") handleRule("HOLD");
      } else if (activeTab !== "eval" && currentPhase === "revealed" && k === "r") {
        setReplayTriggerCount((n) => n + 1);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activeTab, currentPhase, drawerRecord, handleRule, liveModalOpen]);

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--ink-primary)]">
      {/* Persistent Top Rail */}
      <header className="border-b border-[var(--grid-hairline)] bg-[var(--bg-canvas)]">
        <div className="mx-auto flex max-w-[1360px] flex-wrap items-center justify-between gap-4 px-6 py-2.5">
          <div className="flex flex-wrap items-baseline gap-3.5">
            <span className="text-[14px] font-bold tracking-[0.18em] text-[var(--ink-primary)]">
              REMAND
            </span>
            <span className="font-display text-[19px] leading-none text-[var(--ink-secondary)]">
              Full Record. Final Verdict. Live Execution.
            </span>
          </div>

          <nav aria-label="Mission switcher" className="flex flex-wrap items-center gap-1.5">
            {(
              [
                ["mission_01_organic", "1", "Mission 01: Organic False-Green"],
                ["mission_02_flip", "2", "Mission 02: Precedence Flip"],
                ["eval", "3", "Eval Ledger"],
              ] as [ActiveTab, string, string][]
            ).map(([tabId, hotkey, label]) => {
              const active = activeTab === tabId;
              return (
                <button
                  key={tabId}
                  type="button"
                  onClick={() => setActiveTab(tabId)}
                  className={
                    active
                      ? "inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--ink-primary)] bg-[var(--ink-primary)] px-3 py-1.5 text-[12px] font-semibold text-[var(--ink-paper)]"
                      : "inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--grid-hairline)] bg-transparent px-3 py-1.5 text-[12px] font-medium text-[var(--ink-secondary)] hover:border-[var(--bracket-stroke)] hover:text-[var(--ink-primary)]"
                  }
                >
                  <span className="font-mono-tabular text-[10.5px] opacity-65">{hotkey}</span>
                  <span>{label}</span>
                </button>
              );
            })}

            <button
              type="button"
              onClick={() => setLiveModalOpen(true)}
              className="ml-1 inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-surface)] px-2.5 py-1.5 font-mono-tabular text-[11px] text-[var(--ink-secondary)] hover:border-[var(--bracket-stroke)] hover:text-[var(--ink-primary)]"
            >
              <KeyRound className="h-3 w-3" />
              <span>Live API</span>
            </button>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-[1360px] space-y-3.5 px-6 py-3.5">
        {loadError && (
          <div className="rounded-[2px] border border-[var(--sig-violation)] bg-[var(--sig-violation)]/10 p-4 font-mono-tabular text-[12px] text-[var(--sig-violation)]">
            Failed to load verified artifacts: {loadError}
          </div>
        )}

        {!currentBundle && !loadError && (
          <div className="rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-surface)] p-6 font-mono-tabular text-[12px] text-[var(--ink-muted)]">
            Loading verified 1.65M-token provenance artifacts…
          </div>
        )}

        {currentBundle && (
          <>
            {/* Persistent Signature Centerpiece: 1,600-cell Sparse Provenance Field */}
            <ProvenanceMatrix
              manifest={currentBundle.manifest}
              anchors={currentBundle.savant.evidence_triptych}
              overlay={currentBundle.overlay}
              phase={activeTab === "eval" ? "revealed" : currentPhase}
              overlayMode={overlayMode}
              onOverlayModeChange={setOverlayMode}
              highlightedRecordId={highlightedRecordId}
              onHoverRecord={setHighlightedRecordId}
              onSelectRecord={handleInspectRecord}
              onSweepComplete={handleSweepComplete}
            />

            {activeTab === "eval" && evalResults ? (
              <EvalLedger
                evalResults={evalResults}
                onSelectMission={(mId) => setActiveTab(mId)}
              />
            ) : currentPhase === "preflight" ? (
              <PreFlightDeck
                manifest={currentBundle.manifest}
                handoff={currentBundle.handoff}
                snap={currentBundle.snap}
                onRule={handleRule}
                onInspectRecord={handleInspectRecord}
              />
            ) : (
              <div className="space-y-5">
                {currentPhase === "sweeping" && (
                  <div className="rounded-[2px] border border-[var(--grid-hairline)] bg-[var(--bg-surface)] px-5 py-6 text-center">
                    <div className="font-display text-[28px] text-[var(--ink-primary)]">
                      Sweeping {currentBundle.manifest.unique_tokens_total.toLocaleString()} unique
                      tokens in one pass…
                    </div>
                    <div className="font-mono-tabular mt-1 text-[12px] text-[var(--ink-muted)]">
                      SubQ Savant 1.4 · Subquadratic Sparse Attention · zero chunking · zero RAG
                    </div>
                  </div>
                )}

                {currentPhase === "revealed" && currentRuling && (
                  <>
                    <EvidenceTriptych
                      manifest={currentBundle.manifest}
                      verdict={currentBundle.savant}
                      userRuling={currentRuling}
                      highlightedRecordId={highlightedRecordId}
                      onHoverRecord={setHighlightedRecordId}
                      onInspectRecord={handleInspectRecord}
                      onResetRuling={handleResetRuling}
                    />

                    <ReplayTerminal
                      manifest={currentBundle.manifest}
                      receipt={currentBundle.replay}
                      userRuling={currentRuling}
                      autoTriggerSignal={replayTriggerCount}
                    />

                    {/* Mission Progression Bar */}
                    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--grid-hairline)] pt-4">
                      {currentMissionId === "mission_01_organic" ? (
                        <>
                          <div className="text-[13px] text-[var(--ink-secondary)]">
                            A naive linter that rejects every test edit looks smart here. Ready to
                            test temporal precedence when a later decision supersedes the old rule?
                          </div>
                          <button
                            type="button"
                            onClick={() => setActiveTab("mission_02_flip")}
                            className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--sig-superseded)] bg-[var(--sig-superseded)]/15 px-4 py-2.5 text-[12.5px] font-semibold text-[var(--sig-superseded)] hover:bg-[var(--sig-superseded)] hover:text-[#121316]"
                          >
                            <span>Advance to Mission 02: Matched Precedence Flip</span>
                            <ArrowRight className="h-4 w-4" />
                          </button>
                        </>
                      ) : (
                        <>
                          <div className="text-[13px] text-[var(--ink-secondary)]">
                            Compare how Diff-Only, Top-12 Chunk RAG, 96K Rolling + rg Agent, and
                            Remand (Snap 1.3 + 4M Savant) performed across all runs.
                          </div>
                          <button
                            type="button"
                            onClick={() => setActiveTab("eval")}
                            className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--ink-primary)] bg-[var(--ink-primary)] px-4 py-2.5 text-[12.5px] font-semibold text-[var(--ink-paper)] hover:opacity-90"
                          >
                            <span>Inspect 4-Arm + L2-Ablation Eval Ledger</span>
                            <ArrowRight className="h-4 w-4" />
                          </button>
                        </>
                      )}
                    </div>
                  </>
                )}
              </div>
            )}
          </>
        )}
      </main>

      <RawRecordDrawer record={drawerRecord} onClose={() => setDrawerRecord(null)} />

      {currentBundle && (
        <LiveApiModal
          open={liveModalOpen}
          handoff={currentBundle.handoff}
          onClose={() => setLiveModalOpen(false)}
        />
      )}
    </div>
  );
}
