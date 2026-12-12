import { ArrowRight, KeyRound, Search, Volume2, VolumeX } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Toaster, toast } from "sonner";

import { CrossExaminePanel } from "./components/CrossExaminePanel";
import { EvalStage } from "./components/EvalStage";
import { EvidenceBroadsheet } from "./components/EvidenceBroadsheet";
import { ForensicCommandPalette } from "./components/ForensicCommandPalette";
import { LiveApiModal } from "./components/LiveApiModal";
import { PreFlightPaper } from "./components/PreFlightPaper";
import { ReplayTheater } from "./components/ReplayTheater";
import { SparseOpticalField } from "./components/SparseOpticalField";
import { RemandMark } from "./components/RemandMark";
import { VaulRecordSheet } from "./components/VaulRecordSheet";
import { toEvalView } from "./lib/evalResults";
import { soundEngine } from "./lib/sound";
import type {
  ConditionBOverlay,
  CrossExamArtifact,
  EvalResultsV1,
  EvalResultsV2,
  EvalView,
  HandoffArtifact,
  MissionBundle,
  MissionId,
  MissionManifest,
  RawEvidenceRecord,
  RemandVerdict,
  ReplayReceipt,
  RetrievalOverlayMode,
  SimulatorPhase,
  SnapAuditSummary,
} from "./types/mission";
import { claims, overlayArms } from "./lib/claims";

declare const __PLAYBACK__: Record<string, { crossExam: boolean }>;
const playable = Object.keys(__PLAYBACK__).filter(id => !claims.retired_missions.includes(id));
const home = playable[0] ?? "eval";

type ActiveTab = MissionId | "eval";

async function fetchJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch ${url} (HTTP ${res.status})`);
  }
  return (await res.json()) as T;
}

async function fetchOptionalJson<T>(url: string): Promise<T | undefined> {
  try {
    const res = await fetch(url);
    if (!res.ok) return undefined;
    return (await res.json()) as T;
  } catch {
    return undefined;
  }
}

async function loadMissionBundle(missionId: MissionId): Promise<MissionBundle> {
  const base = `/missions/${missionId}`;
  const [manifest, handoff, snap, savant, replay, evidenceRecords, overlay, crossExam] =
    await Promise.all([
      fetchJson<MissionManifest>(`${base}/manifest.json`),
      fetchJson<HandoffArtifact>(`${base}/handoff.json`),
      fetchJson<SnapAuditSummary>(`${base}/snap.json`),
      fetchJson<RemandVerdict>(`${base}/savant.json`),
      fetchJson<ReplayReceipt>(`${base}/replay_receipt.json`),
      fetchJson<Record<string, RawEvidenceRecord>>(`${base}/evidence_records.json`),
      fetchJson<ConditionBOverlay>(`${base}/condition_b_overlay.json`),
      __PLAYBACK__[missionId].crossExam
        ? fetchOptionalJson<CrossExamArtifact>(`${base}/cross_exam.json`)
        : Promise.resolve(undefined),
    ]);
  return { manifest, handoff, snap, savant, replay, evidenceRecords, overlay, crossExam };
}

export function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>(home);
  const [missions, setMissions] = useState<Partial<Record<MissionId, MissionBundle>>>({});
  const [evalResults, setEvalResults] = useState<EvalView | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [phaseByMission, setPhaseByMission] = useState<Record<MissionId, SimulatorPhase>>({});
  const [rulingByMission, setRulingByMission] = useState<
    Partial<Record<MissionId, "SHIP" | "HOLD">>
  >({});

  const [physicsMode, setPhysicsMode] = useState<RetrievalOverlayMode>("none");
  const [highlightedRecordId, setHighlightedRecordId] = useState<string | null>(null);
  const [drawerRecord, setDrawerRecord] = useState<RawEvidenceRecord | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [liveModalOpen, setLiveModalOpen] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(false);
  const [replayTriggerCount, setReplayTriggerCount] = useState(0);

  useEffect(() => {
    let alive = true;
    Promise.all([
      Promise.all(playable.map(loadMissionBundle)),
      fetchJson<EvalResultsV1 | EvalResultsV2>("/eval_results.json"),
    ])
      .then(([bundles, ev]) => {
        if (!alive) return;
        setMissions(Object.fromEntries(bundles.map(bundle => [bundle.manifest.mission_id, bundle])));
        setEvalResults(toEvalView(ev));
      })
      .catch((err: unknown) => {
        if (!alive) return;
        setLoadError(err instanceof Error ? err.message : String(err));
      });
    return () => {
      alive = false;
    };
  }, []);

  const currentMissionId: MissionId =
    activeTab === "eval" ? home : activeTab;
  const currentBundle = missions[currentMissionId];
  const currentPhase = phaseByMission[currentMissionId] ?? "preflight";
  const currentRuling = rulingByMission[currentMissionId];

  const handleRule = useCallback(
    (choice: "SHIP" | "HOLD") => {
      soundEngine.playRuleStamp();
      setRulingByMission((prev) => ({ ...prev, [currentMissionId]: choice }));
      setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "sweeping" }));
      setPhysicsMode("none");
      window.scrollTo({ top: 0, behavior: "smooth" });
      toast(`Ruling locked: ${choice}`);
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
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [currentMissionId]);

  const handleInspectRecord = useCallback(
    (recordId: string) => {
      const rec = currentBundle?.evidenceRecords[recordId];
      if (rec) {
        setDrawerRecord(rec);
        setHighlightedRecordId(recordId);
      } else {
        toast(`Record ${recordId} is outside the excerpted public bundle.`);
      }
    },
    [currentBundle],
  );

  const handleToggleSound = useCallback(() => {
    setSoundEnabled((prev) => {
      const next = !prev;
      soundEngine.setEnabled(next);
      toast(next ? "Studio metrology audio enabled" : "Studio metrology audio muted");
      return next;
    });
  }, []);

  const isAvailable = useCallback(
    (tab: ActiveTab) => tab === "eval" || Boolean(missions[tab]),
    [missions],
  );

  const handleSwitchView = useCallback((nextTab: ActiveTab) => {
    if (!isAvailable(nextTab)) return;
    setActiveTab(nextTab);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [isAvailable]);

  // Palette, view selection, ruling and replay shortcuts.
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
        return;
      }

      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || liveModalOpen || drawerRecord || paletteOpen) {
        return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey) return;

      const k = e.key.toLowerCase();
      const shortcut = [...playable, "eval"][Number(k) - 1];
      if (/^\d$/.test(k) && shortcut) handleSwitchView(shortcut);
      else if (activeTab !== "eval" && currentPhase === "preflight") {
        if (k === "s") handleRule("SHIP");
        else if (k === "h") handleRule("HOLD");
      } else if (activeTab !== "eval" && currentPhase === "revealed" && k === "r") {
        setReplayTriggerCount((n) => n + 1);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activeTab, currentPhase, drawerRecord, handleRule, handleSwitchView, liveModalOpen, paletteOpen]);

  const views: [string, string][] = [
    ...playable.filter(isAvailable).map((id): [string, string] => [id, id.replaceAll("_", " ")]),
    ["eval", "Eval Ledger"],
  ];
  const arms = overlayArms(evalResults?.arms ?? {});

  return (
    <div className="min-h-screen bg-[var(--paper-bg)] text-[var(--paper-ink)]">
      {/* Navigation */}
      <header className="sticky top-0 z-40 border-b border-[var(--paper-rule)] bg-[var(--paper-bg)]/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-[1320px] items-center justify-between gap-4 px-6 py-3.5 sm:px-10">
          <div className="flex items-center gap-6">
            <button
              type="button"
              onClick={() => handleSwitchView(home)}
              className="inline-flex cursor-pointer items-center gap-2.5 text-left"
            >
              <RemandMark size={20} />
              <span className="font-display text-[23px] leading-none tracking-[-0.01em] text-[var(--paper-ink)]">
                Remand
              </span>
            </button>

            <nav aria-label="Primary views" className="hidden items-center gap-1 md:flex">
              {views.map(([tabId, label]) => {
                const active = activeTab === tabId;
                return (
                  <button
                    key={tabId}
                    type="button"
                    onClick={() => handleSwitchView(tabId)}
                    className={
                      active
                        ? "cursor-pointer rounded-[2px] bg-[var(--paper-surface)] px-3 py-1.5 text-[14px] font-semibold text-[var(--paper-ink)]"
                        : "cursor-pointer rounded-[2px] px-3 py-1.5 text-[14px] font-medium text-[var(--paper-ink-secondary)] transition-colors hover:text-[var(--paper-ink)]"
                    }
                  >
                    {label}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label="Open forensic jump command palette"
              className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-3 py-1.5 text-[13.5px] font-medium text-[var(--paper-ink-secondary)] transition-colors hover:border-[var(--paper-ink)] hover:text-[var(--paper-ink)]"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Jump</span>
              <kbd className="font-mono-tabular text-[12px] text-[var(--paper-ink-muted)]">⌘K</kbd>
            </button>

            <button
              type="button"
              onClick={handleToggleSound}
              aria-label={soundEnabled ? "Mute studio audio" : "Enable studio audio"}
              title={soundEnabled ? "Studio audio on" : "Studio audio muted"}
              className={`inline-flex cursor-pointer items-center justify-center rounded-[2px] border px-2.5 py-1.5 text-[13.5px] transition-colors ${
                soundEnabled
                  ? "border-[var(--subq-cobalt)] bg-[var(--subq-cobalt-soft)] text-[var(--subq-cobalt)]"
                  : "border-[var(--paper-rule-strong)] bg-white text-[var(--paper-ink-secondary)] hover:text-[var(--paper-ink)]"
              }`}
            >
              {soundEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
            </button>

            <button
              type="button"
              onClick={() => setLiveModalOpen(true)}
              aria-label="Open live API probe"
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] bg-[var(--paper-ink)] px-3.5 py-1.5 text-[13.5px] font-semibold text-white transition-opacity hover:opacity-90"
            >
              <KeyRound className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Live API</span>
            </button>
          </div>
        </div>

        {/* Clean Mobile View Switcher */}
        <div className="flex items-center gap-1 overflow-x-auto border-t border-[var(--paper-rule)] px-6 py-2 md:hidden">
          {views.map(([tabId, label]) => {
            const active = activeTab === tabId;
            return (
              <button
                key={tabId}
                type="button"
                onClick={() => handleSwitchView(tabId)}
                className={
                  active
                    ? "shrink-0 cursor-pointer rounded-[2px] bg-[var(--paper-ink)] px-3 py-1 text-[13px] font-semibold text-white"
                    : "shrink-0 cursor-pointer rounded-[2px] px-3 py-1 text-[13px] font-medium text-[var(--paper-ink-secondary)]"
                }
              >
                {label}
              </button>
            );
          })}
        </div>
      </header>

      <main>
        {loadError && (
          <div className="mx-auto my-8 max-w-[1280px] px-6 sm:px-10">
            <div className="rounded-[2px] border border-[var(--subq-vermilion)] bg-[var(--subq-vermilion-soft)] p-5 font-mono-tabular text-[14px] text-[var(--subq-vermilion)]">
              Failed to load verified provenance artifacts: {loadError}
            </div>
          </div>
        )}

        {!evalResults && !loadError && (
          <div className="mx-auto max-w-[1280px] px-6 py-24 sm:px-10">
            <p className="font-mono-tabular text-[14px] text-[var(--paper-ink-muted)]">
              Loading provenance artifacts…
            </p>
          </div>
        )}

        {activeTab === "eval" && evalResults && (
          <EvalStage
            evalResults={evalResults}
            onSelectMission={handleSwitchView}
            missionIds={playable}
          />
        )}

        {currentBundle && activeTab !== "eval" && currentPhase === "preflight" && (
          <PreFlightPaper
            manifest={currentBundle.manifest}
            handoff={currentBundle.handoff}
            snap={currentBundle.snap}
            records={currentBundle.evidenceRecords}
            onRule={handleRule}
            onInspectRecord={handleInspectRecord}
          />
        )}

        {currentBundle && activeTab !== "eval" && currentPhase !== "preflight" && (
          <>
            {/* Evidence field and posterior */}
            <SparseOpticalField
              manifest={currentBundle.manifest}
              anchors={currentBundle.savant.evidence_triptych}
              snap={currentBundle.snap}
              overlay={currentBundle.overlay}
              arms={arms}
              phase={currentPhase}
              physicsMode={physicsMode}
              onPhysicsModeChange={setPhysicsMode}
              highlightedRecordId={highlightedRecordId}
              onHoverRecord={setHighlightedRecordId}
              onSelectRecord={handleInspectRecord}
              onSweepComplete={handleSweepComplete}
              verdict={currentBundle.savant.verdict}
            />

            {currentPhase === "revealed" && (
              <>
                {/* Act III-A: Editorial Broadsheet Verdict & Evidence */}
                <EvidenceBroadsheet
                  manifest={currentBundle.manifest}
                  verdict={currentBundle.savant}
                  userRuling={currentRuling}
                  highlightedRecordId={highlightedRecordId}
                  onHoverRecord={setHighlightedRecordId}
                  onInspectRecord={handleInspectRecord}
                  onResetRuling={handleResetRuling}
                />

                {/* Act III-B: Warm Prefix-Cache Forensic Cross-Examination */}
                {currentBundle.crossExam && (
                  <CrossExaminePanel
                    crossExam={currentBundle.crossExam}
                    onInspectRecord={handleInspectRecord}
                    onOpenLiveApi={() => setLiveModalOpen(true)}
                  />
                )}

                {/* Act III-C: Full-Bleed Deterministic Docker Replay Theater */}
                <ReplayTheater
                  manifest={currentBundle.manifest}
                  receipt={currentBundle.replay}
                  autoTriggerSignal={replayTriggerCount}
                />

                {/* Mission Progression Footer on Gallery Paper */}
                <section className="mx-auto flex max-w-[1280px] flex-wrap items-center justify-between gap-6 px-6 py-12 sm:px-10">
                  <button type="button" onClick={() => handleSwitchView("eval")} className="inline-flex items-center gap-3 bg-[var(--paper-ink)] px-5 py-3 text-white">
                    Eval Ledger <ArrowRight className="h-4 w-4" />
                  </button>
                </section>
              </>
            )}
          </>
        )}
      </main>

      {/* Subtle Editorial Footer */}
      <footer className="border-t border-[var(--paper-rule)] bg-[var(--paper-bg)]">
        <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-4 px-6 py-6 text-[13.5px] text-[var(--paper-ink-muted)] sm:px-10">
          <div className="flex items-center gap-2.5">
            <RemandMark size={15} />
            <span>Remand</span>
          </div>

        </div>
      </footer>

      {/* Verbatim Record Inspection Sheet (Vaul) */}
      <VaulRecordSheet record={drawerRecord} onClose={() => setDrawerRecord(null)} />

      {/* Forensic ⌘K Command Palette (cmdk) */}
      <ForensicCommandPalette
        open={paletteOpen}
        onOpenChange={setPaletteOpen}
        bundle={currentBundle}
        views={views}
        arms={arms}
        soundEnabled={soundEnabled}
        onSelectRecord={(recId) => {
          if (activeTab === "eval") setActiveTab(home);
          handleInspectRecord(recId);
        }}
        onSwitchView={handleSwitchView}
        onSetPhysicsMode={(mode) => {
          if (activeTab === "eval") setActiveTab(home);
          if (currentPhase === "preflight") {
            setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "revealed" }));
          }
          setPhysicsMode(mode);
          if (mode === "b0_rag") soundEngine.playRagEcho();
          else soundEngine.playAnchorLock(currentBundle?.savant.verdict === "SHIP");
        }}
        onToggleSound={handleToggleSound}
        onRunReplay={() => {
          if (activeTab === "eval") setActiveTab(home);
          if (currentPhase === "preflight") {
            setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "revealed" }));
          }
          setReplayTriggerCount((n) => n + 1);
        }}
      />

      {/* Live BYOK SubQ API Modal */}
      {currentBundle && (
        <LiveApiModal
          open={liveModalOpen}
          model={currentBundle.snap.model}
          handoff={currentBundle.handoff}
          onClose={() => setLiveModalOpen(false)}
        />
      )}

      {/* Minimal Stacking Verification Toasts (Sonner) */}
      <Toaster
        position="bottom-right"
        toastOptions={{
          style: {
            borderRadius: "2px",
            border: "1px solid rgba(15, 14, 13, 0.18)",
            background: "#FAFAFA",
            color: "#0F0E0D",
            fontFamily: "Manrope, sans-serif",
            fontSize: "14px",
          },
        }}
      />
    </div>
  );
}
