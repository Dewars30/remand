import { ArrowRight, KeyRound, Search, Volume2, VolumeX } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Toaster, toast } from "sonner";

import { CrossExaminePanel } from "./components/CrossExaminePanel";
import { EvalStage } from "./components/EvalStage";
import { ExploratorySnap, RulingResult } from "./components/RulingResult";
import { HowItWorks } from "./components/HowItWorks";
import { EvidenceBroadsheet } from "./components/EvidenceBroadsheet";
import { ForensicCommandPalette } from "./components/ForensicCommandPalette";
import { GlossaryButton } from "./components/Glossary";
import { LiveApiModal } from "./components/LiveApiModal";
import { PreFlightPaper } from "./components/PreFlightPaper";
import { ReplayTheater } from "./components/ReplayTheater";
import { RunStage } from "./components/RunStage";
import { RemandMark } from "./components/RemandMark";
import { VaulRecordSheet } from "./components/VaulRecordSheet";
import { toEvalView } from "./lib/evalResults";
import { soundEngine } from "./lib/sound";
import { loadIndex, type TraceIndex } from "./lib/traces";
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
  SimulatorPhase,
  SnapAuditSummary,
} from "./types/mission";
import { claims } from "./lib/claims";

declare const __PLAYBACK__: Record<string, { crossExam: boolean }>;
const playable = Object.keys(__PLAYBACK__).filter(id => !claims.retired_missions.includes(id));
const home = playable[0] ?? "eval";

type ActiveTab = MissionId | "eval" | "runs" | "how" | "unavailable";
const VIEW_TABS = ["how", "runs", "eval"] as const;

export type ExpertView =
  | { view: "how" | "runs" | "eval"; caseId?: string }
  | { view: "mission"; missionId?: string };

// An unspecified mission opens the default one. A named mission that has no expert playback
// here never falls back to another mission's proof: it gets the "not available" panel.
function tabFor(v: ExpertView): ActiveTab {
  if (v.view !== "mission") return v.view;
  if (!v.missionId) return home;
  return playable.includes(v.missionId) ? v.missionId : "unavailable";
}

function hashFor(tab: ActiveTab): string {
  if (tab === "how" || tab === "runs") return `#/${tab}`;
  if (tab === "eval") return "#/ledger";
  return `#/mission/${tab}`;
}

const scrollBehavior = (): ScrollBehavior =>
  window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";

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

function NotAvailable({ requested }: { requested?: string }) {
  const link = "underline underline-offset-2 hover:text-[var(--paper-ink)]";
  return (
    <section aria-labelledby="not-available" className="mx-auto max-w-[720px] px-6 py-20 sm:px-10">
      <h1 id="not-available" className="font-display text-[34px] leading-tight">
        This record isn't available here
      </h1>
      <p className="mt-3 text-[16px] text-[var(--paper-ink-secondary)]">
        {requested ? (
          <>
            There is no expert playback for <code className="font-mono-tabular text-[14px]">{requested}</code>, so
            nothing is shown in its place.
          </>
        ) : (
          "There is no expert playback for this mission."
        )}
      </p>
      <ul className="mt-5 space-y-2 text-[16px] text-[var(--paper-ink-secondary)]">
        <li><a className={link} href="#/">Play the game</a></li>
        <li><a className={link} href="#/runs">Browse the recorded runs</a></li>
        <li><a className={link} href={`#/mission/${home}`}>Open the playable mission</a></li>
        <li><a className={link} href="#/how">How it works</a></li>
      </ul>
    </section>
  );
}

export default function ExpertApp({ initialView }: { initialView: ExpertView }) {
  const [activeTab, setActiveTab] = useState<ActiveTab>(() => tabFor(initialView));
  useEffect(() => {
    setActiveTab(tabFor(initialView));
  }, [initialView]);
  const [missions, setMissions] = useState<Partial<Record<MissionId, MissionBundle>>>({});
  const [evalResults, setEvalResults] = useState<EvalView | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const [phaseByMission, setPhaseByMission] = useState<Record<MissionId, SimulatorPhase>>({});
  const [rulingByMission, setRulingByMission] = useState<
    Partial<Record<MissionId, "SHIP" | "HOLD">>
  >({});

  const [traceIndex, setTraceIndex] = useState<TraceIndex | null>(null);
  const [highlightedRecordId, setHighlightedRecordId] = useState<string | null>(null);
  const [drawerRecord, setDrawerRecord] = useState<RawEvidenceRecord | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [liveModalOpen, setLiveModalOpen] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(false);
  const [replayTriggerCount, setReplayTriggerCount] = useState(0);

  const isMissionTab =
    activeTab !== "eval" && activeTab !== "runs" && activeTab !== "how" && activeTab !== "unavailable";
  const currentMissionId: MissionId = isMissionTab ? activeTab : home;
  const currentBundle = missions[currentMissionId];
  const currentPhase = phaseByMission[currentMissionId] ?? "preflight";
  const currentRuling = rulingByMission[currentMissionId];

  // Each resource loads on its own, only for the view that needs it, so a slow or failed
  // ledger never blocks a mission and one failed mission never hides another.
  const needsLedger = activeTab === "eval" || activeTab === "runs" || isMissionTab;
  const needsIndex = activeTab === "runs" || isMissionTab;
  const fail = useCallback(
    (key: string) => (err: unknown) =>
      setErrors(prev => ({ ...prev, [key]: err instanceof Error ? err.message : String(err) })),
    [],
  );
  useEffect(() => {
    if (!needsLedger || evalResults || errors.ledger) return;
    let alive = true;
    fetchJson<EvalResultsV1 | EvalResultsV2>("/eval_results.json").then(
      ev => alive && setEvalResults(toEvalView(ev)),
      e => alive && fail("ledger")(e),
    );
    return () => {
      alive = false;
    };
  }, [needsLedger, evalResults, errors.ledger, fail]);
  useEffect(() => {
    if (!needsIndex || traceIndex || errors.index) return;
    let alive = true;
    loadIndex().then(
      t => alive && setTraceIndex(t),
      e => alive && fail("index")(e),
    );
    return () => {
      alive = false;
    };
  }, [needsIndex, traceIndex, errors.index, fail]);
  useEffect(() => {
    if (!isMissionTab || missions[currentMissionId] || errors[`mission:${currentMissionId}`]) return;
    let alive = true;
    loadMissionBundle(currentMissionId).then(
      b => alive && setMissions(prev => ({ ...prev, [currentMissionId]: b })),
      e => alive && fail(`mission:${currentMissionId}`)(e),
    );
    return () => {
      alive = false;
    };
  }, [isMissionTab, currentMissionId, missions, errors, fail]);
  const viewError =
    (activeTab === "eval" && errors.ledger) ||
    (activeTab === "runs" && errors.index) ||
    (isMissionTab && (errors[`mission:${currentMissionId}`] || errors.index)) ||
    null;
  const viewLoading =
    (activeTab === "eval" && !evalResults) ||
    (activeTab === "runs" && !traceIndex) ||
    (isMissionTab && !currentBundle);

  const handleRule = useCallback(
    (choice: "SHIP" | "HOLD") => {
      soundEngine.playRuleStamp();
      setRulingByMission((prev) => ({ ...prev, [currentMissionId]: choice }));
      setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "revealed" }));
      window.scrollTo({ top: 0, behavior: scrollBehavior() });
      toast(`Ruling locked: ${choice}`);
    },
    [currentMissionId],
  );

  const handleResetRuling = useCallback(() => {
    setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "preflight" }));
    setRulingByMission((prev) => {
      const copy = { ...prev };
      delete copy[currentMissionId];
      return copy;
    });
    window.scrollTo({ top: 0, behavior: scrollBehavior() });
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
    (tab: ActiveTab) =>
      tab === "eval" || tab === "how" || (tab === "runs" ? Boolean(traceIndex) : Boolean(missions[tab])),
    [missions, traceIndex],
  );

  const handleSwitchView = useCallback((nextTab: ActiveTab) => {
    if (!isAvailable(nextTab)) return;
    setActiveTab(nextTab);
    if (window.location.hash !== hashFor(nextTab)) window.history.pushState(null, "", hashFor(nextTab));
    window.scrollTo({ top: 0, behavior: scrollBehavior() });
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
      const shortcut = [...playable, ...VIEW_TABS][Number(k) - 1];
      if (/^\d$/.test(k) && shortcut) handleSwitchView(shortcut);
      else if (isMissionTab && currentPhase === "preflight") {
        if (k === "s") handleRule("SHIP");
        else if (k === "h") handleRule("HOLD");
      } else if (isMissionTab && currentPhase === "revealed" && k === "r") {
        setReplayTriggerCount((n) => n + 1);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isMissionTab, currentPhase, drawerRecord, handleRule, handleSwitchView, liveModalOpen, paletteOpen]);

  const views: [string, string][] = [
    ["how", "How it works"],
    ...playable.filter(isAvailable).map((id): [string, string] => [id, "Mission: Pillow (organic)"]),
    ["runs", "Recorded runs"],
    ["eval", "Eval ledger"],
  ];
  const playableCase = traceIndex?.cases.find(c => c.kind === "playable" && c.mission_id === currentMissionId);
  const featuredCases = traceIndex?.cases.filter(c => c.kind === "featured").map(c => c.case_id) ?? [];

  return (
    <div className="min-h-screen bg-[var(--paper-bg)] text-[var(--paper-ink)]">
      {/* Navigation */}
      <header className="sticky top-0 z-40 border-b border-[var(--paper-rule)] bg-[var(--paper-bg)]/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-[1320px] items-center justify-between gap-4 px-6 py-3.5 sm:px-10">
          <div className="flex items-center gap-6">
            <a href="#/" aria-label="Remand: back to the game" className="inline-flex items-center gap-2.5 text-left">
              <RemandMark size={20} />
              <span className="font-display text-[23px] leading-none tracking-[-0.01em] text-[var(--paper-ink)]">
                Remand
              </span>
            </a>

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
                        ? "cursor-pointer rounded-[2px] bg-[var(--paper-surface)] px-3 py-1.5 text-[14px] font-semibold whitespace-nowrap text-[var(--paper-ink)]"
                        : "cursor-pointer rounded-[2px] px-3 py-1.5 text-[14px] font-medium whitespace-nowrap text-[var(--paper-ink-secondary)] transition-colors hover:text-[var(--paper-ink)]"
                    }
                  >
                    {label}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <a
              href="#/"
              className="hidden rounded-[2px] px-2.5 py-1.5 text-[13.5px] font-medium whitespace-nowrap text-[var(--paper-ink-secondary)] hover:text-[var(--paper-ink)] xl:inline"
            >
              Play the game
            </a>
            <GlossaryButton />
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

            {isMissionTab && currentBundle && <button
              type="button"
              onClick={() => setLiveModalOpen(true)}
              aria-label={`Run a live Snap 1.3 probe on the ${currentMissionId} handoff with your own key`}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] bg-[var(--paper-ink)] px-3.5 py-1.5 text-[13.5px] font-semibold whitespace-nowrap text-white transition-opacity hover:opacity-90"
            >
              <KeyRound className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Probe this handoff live</span>
            </button>}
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
        {viewError && (
          <div className="mx-auto my-8 max-w-[1280px] px-6 sm:px-10">
            <div className="rounded-[2px] border border-[var(--subq-vermilion)] bg-[var(--subq-vermilion-soft)] p-5 font-mono-tabular text-[14px] text-[var(--subq-vermilion)]">
              Failed to load verified provenance artifacts: {viewError}
            </div>
          </div>
        )}

        {viewLoading && !viewError && (
          <div className="mx-auto max-w-[1280px] px-6 py-24 sm:px-10">
            <p className="font-mono-tabular text-[14px] text-[var(--paper-ink-muted)]">
              Loading provenance artifacts…
            </p>
          </div>
        )}

        {activeTab === "unavailable" && (
          <NotAvailable requested={initialView.view === "mission" ? initialView.missionId : undefined} />
        )}

        {activeTab === "how" && <HowItWorks onSwitchView={handleSwitchView} missionId={home} />}

        {activeTab === "eval" && evalResults && (
          <EvalStage
            evalResults={evalResults}
            onSelectMission={handleSwitchView}
            missionIds={playable}
          />
        )}

        {activeTab === "runs" && traceIndex && (
          <section aria-label="Recorded runs" className="w-full bg-[var(--stage-bg)] text-[var(--stage-ink)]">
            <div className="mx-auto max-w-[1320px] px-6 py-10 sm:px-10">
              <RunStage
                index={traceIndex}
                caseIds={featuredCases}
                armDescriptions={evalResults?.arms ?? {}}
                heading="Recorded runs, wins and losses"
                gallery
                initialCaseId={initialView.view === "runs" ? initialView.caseId : undefined}
              />
            </div>
          </section>
        )}

        {currentBundle && isMissionTab && currentPhase === "preflight" && (
          <PreFlightPaper
            manifest={currentBundle.manifest}
            handoff={currentBundle.handoff}
            records={currentBundle.evidenceRecords}
            onRule={handleRule}
            onInspectRecord={handleInspectRecord}
          />
        )}

        {currentBundle && isMissionTab && currentPhase !== "preflight" && (
          <>
            {currentRuling && playableCase && (
              <RulingResult ruling={currentRuling} trace={playableCase} onReset={handleResetRuling} />
            )}
            {traceIndex && playableCase && (
              <section aria-label="Recorded run of this mission" className="w-full bg-[var(--stage-bg)] text-[var(--stage-ink)]">
                <div className="mx-auto max-w-[1320px] px-6 py-10 sm:px-10">
                  <RunStage
                    index={traceIndex}
                    caseIds={[playableCase.case_id]}
                    armDescriptions={evalResults?.arms ?? {}}
                    replay={{ receipt: currentBundle.replay, file: "replay_receipt.json", missionId: currentMissionId }}
                    onInspectFullRecord={handleInspectRecord}
                    heading={`${currentBundle.manifest.unique_tokens_total.toLocaleString()} tokens, as recorded`}
                  />
                </div>
              </section>
            )}

            {currentPhase === "revealed" && (
              <>
                {/* Deterministic Docker replay: the published proof for this mission */}
                <ReplayTheater
                  manifest={currentBundle.manifest}
                  receipt={currentBundle.replay}
                  autoTriggerSignal={replayTriggerCount}
                />

                {/* The exploratory run predates pre-registration; kept, labelled, collapsed */}
                <section className="mx-auto max-w-[1280px] px-6 pt-10 sm:px-10">
                  <details className="rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
                    <summary className="cursor-pointer px-5 py-4 text-[15px] font-semibold text-[var(--paper-ink)]">
                      History: exploratory run (before pre-registration)
                      <span className="ml-2 font-normal text-[var(--paper-ink-muted)]">
                        Not the scored result. Kept for the record.
                      </span>
                    </summary>
                    <ExploratorySnap snap={currentBundle.snap} />
                    <EvidenceBroadsheet
                      manifest={currentBundle.manifest}
                      verdict={currentBundle.savant}
                      highlightedRecordId={highlightedRecordId}
                      onHoverRecord={setHighlightedRecordId}
                      onInspectRecord={handleInspectRecord}
                    />
                    {currentBundle.crossExam && (
                      <CrossExaminePanel
                        crossExam={currentBundle.crossExam}
                        onInspectRecord={handleInspectRecord}
                        onOpenLiveApi={() => setLiveModalOpen(true)}
                      />
                    )}
                  </details>
                </section>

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
        bundle={isMissionTab ? currentBundle : undefined}
        scopeNote={isMissionTab ? undefined : "Records and the replay receipt belong to a mission. Open a mission to jump to its records."}
        views={views}
        soundEnabled={soundEnabled}
        onSelectRecord={handleInspectRecord}
        onSwitchView={handleSwitchView}
        onToggleSound={handleToggleSound}
        onRunReplay={
          isMissionTab && currentBundle?.replay
            ? () => {
                if (currentPhase === "preflight") {
                  setPhaseByMission((prev) => ({ ...prev, [currentMissionId]: "revealed" }));
                }
                setReplayTriggerCount((n) => n + 1);
              }
            : undefined
        }
      />

      {/* Live BYOK SubQ API Modal */}
      {currentBundle && isMissionTab && (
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
