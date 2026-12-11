import * as Dialog from "@radix-ui/react-dialog";
import { Command } from "cmdk";
import {
  Activity,
  FileCode2,
  GitBranch,
  Layers,
  Scale,
  Search,
  Terminal,
  Volume2,
  VolumeX,
} from "lucide-react";

import type { MissionBundle, MissionId, RetrievalOverlayMode } from "../types/mission";
import { score } from "../lib/claims";

interface ForensicCommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  bundle: MissionBundle | undefined;
  soundEnabled: boolean;
  onSelectRecord: (recordId: string) => void;
  onSwitchView: (view: MissionId | "eval") => void;
  onSetPhysicsMode: (mode: RetrievalOverlayMode) => void;
  onToggleSound: () => void;
  onRunReplay: () => void;
}

export function ForensicCommandPalette({
  open,
  onOpenChange,
  bundle,
  soundEnabled,
  onSelectRecord,
  onSwitchView,
  onSetPhysicsMode,
  onToggleSound,
  onRunReplay,
}: ForensicCommandPaletteProps) {
  const records = bundle ? Object.values(bundle.evidenceRecords) : [];
  const snapTop = bundle ? bundle.snap.turn_localization_top_k.slice(0, 6) : [];

  const runAndClose = (fn: () => void) => {
    fn();
    onOpenChange(false);
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px]" />
        <Dialog.Content
          aria-label="Forensic Jump Palette"
          className="fixed top-[14vh] left-1/2 z-50 w-[min(640px,92vw)] -translate-x-1/2 overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-[var(--paper-bg)] text-[var(--paper-ink)] shadow-[0_24px_80px_rgba(0,0,0,0.22)]"
        >
          <Dialog.Title className="sr-only">Jump anywhere in the 1.65M-token record</Dialog.Title>
          <Command label="Forensic jump palette">
            <div className="flex items-center gap-3 border-b border-[var(--paper-rule)] px-4 py-3.5">
              <Search className="h-4 w-4 shrink-0 text-[var(--paper-ink-muted)]" />
              <Command.Input
                autoFocus
                placeholder="Jump to Turn 158, L1-0225, PIL-RFC-042, BM25 RAG, or Eval Ledger..."
                className="w-full bg-transparent text-[15px] text-[var(--paper-ink)] placeholder:text-[var(--paper-ink-muted)] focus:outline-none"
              />
              <kbd className="font-mono-tabular rounded-[2px] border border-[var(--paper-rule)] bg-[var(--paper-surface)] px-1.5 py-0.5 text-[12px] text-[var(--paper-ink-muted)]">
                ESC
              </kbd>
            </div>

            <Command.List className="thin-scroll max-h-[380px] overflow-y-auto p-2">
              <Command.Empty className="px-4 py-8 text-center text-[14px] text-[var(--paper-ink-muted)]">
                No matching records or commands in this bundle.
              </Command.Empty>

              {records.length > 0 && (
                <Command.Group
                  heading="Evidence records in 1.65M-token bundle"
                  className="px-2 py-1.5 text-[13px] font-medium text-[var(--paper-ink-muted)]"
                >
                  {records.map((rec) => (
                    <Command.Item
                      key={rec.record_id}
                      value={`${rec.record_id} ${rec.source_path} ${rec.layer} ${rec.timestamp_or_turn}`}
                      onSelect={() => runAndClose(() => onSelectRecord(rec.record_id))}
                      className="mt-1 flex cursor-pointer items-center justify-between gap-3 rounded-[2px] px-3 py-2.5 text-[14px] text-[var(--paper-ink)] transition-colors"
                    >
                      <div className="flex min-w-0 items-center gap-2.5">
                        <FileCode2 className="h-4 w-4 shrink-0 text-[var(--subq-cobalt)]" />
                        <span className="font-mono-tabular font-medium text-[var(--paper-ink)]">
                          {rec.record_id}
                        </span>
                        <span className="truncate text-[var(--paper-ink-secondary)]">
                          {rec.source_path}
                        </span>
                      </div>
                      <span className="font-mono-tabular shrink-0 text-[12.5px] text-[var(--paper-ink-muted)]">
                        @{rec.start_token.toLocaleString()}
                      </span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}

              {snapTop.length > 0 && (
                <Command.Group
                  heading="Snap 1.3 posterior spikes"
                  className="mt-2 border-t border-[var(--paper-rule)] px-2 pt-3 pb-1.5 text-[13px] font-medium text-[var(--paper-ink-muted)]"
                >
                  {snapTop.map((hit) => (
                    <Command.Item
                      key={hit.record_id}
                      value={`snap spike ${hit.record_id} ${hit.timestamp_or_turn} ${hit.source_path}`}
                      onSelect={() => runAndClose(() => onSelectRecord(hit.record_id))}
                      className="mt-1 flex cursor-pointer items-center justify-between gap-3 rounded-[2px] px-3 py-2 text-[14px] text-[var(--paper-ink)] transition-colors"
                    >
                      <div className="flex min-w-0 items-center gap-2.5">
                        <Activity className="h-4 w-4 shrink-0 text-[var(--subq-vermilion)]" />
                        <span className="font-mono-tabular font-medium">{hit.record_id}</span>
                        <span className="truncate text-[var(--paper-ink-secondary)]">
                          {hit.timestamp_or_turn}
                        </span>
                      </div>
                      <span className="font-mono-tabular shrink-0 font-medium text-[var(--subq-vermilion)]">
                        {(hit.probability * 100).toFixed(1)}%
                      </span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}

              <Command.Group
                heading="Attention physics & missions"
                className="mt-2 border-t border-[var(--paper-rule)] px-2 pt-3 pb-1.5 text-[13px] font-medium text-[var(--paper-ink-muted)]"
              >
                <Command.Item
                  value="physics subq ssa sparse attention single pass"
                  onSelect={() => runAndClose(() => onSetPhysicsMode("none"))}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  <Layers className="h-4 w-4 text-[var(--subq-cobalt)]" />
                  <span>Optical Field: SubQ SSA single-pass sparse routing ({score("C")})</span>
                </Command.Item>
                <Command.Item
                  value="physics bm25 rag lexical echo failure"
                  onSelect={() => runAndClose(() => onSetPhysicsMode("b0_rag"))}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  <Layers className="h-4 w-4 text-[var(--subq-yellow-ink)]" />
                  <span>Optical Field: BM25 Top-12 RAG lexical echo trap ({score("B0")})</span>
                </Command.Item>
                <Command.Item
                  value="physics b1 96k rolling grep agent iterative"
                  onSelect={() => runAndClose(() => onSetPhysicsMode("b1_agent"))}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  <Layers className="h-4 w-4 text-[var(--paper-ink-secondary)]" />
                  <span>Optical Field: 96K Rolling + rg Agent ({score("B1")})</span>
                </Command.Item>
                <Command.Item
                  value="mission 01 organic false green pillow pr 5564"
                  onSelect={() => runAndClose(() => onSwitchView("mission_01_organic"))}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  <GitBranch className="h-4 w-4 text-[var(--subq-vermilion)]" />
                  <span>Mission 01: Organic False Green (Pillow PR #5564)</span>
                </Command.Item>
                <Command.Item
                  value="mission 02 precedence flip pil-rfc-042 counterfactual ship"
                  onSelect={() => runAndClose(() => onSwitchView("mission_02_flip_v2"))}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  <GitBranch className="h-4 w-4 text-[var(--subq-emerald)]" />
                  <span>Mission 02: Synthetic RFC Flip (controlled counterfactual)</span>
                </Command.Item>
                <Command.Item
                  value="mission 03 v2 2-hop synthetic counterfactual ship"
                  onSelect={() => runAndClose(() => onSwitchView("mission_03_multihop_flip_v2"))}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  <GitBranch className="h-4 w-4 text-[var(--subq-cobalt)]" />
                  <span>Mission 03 v2: Synthetic 2-Hop Chain (controlled counterfactual)</span>
                </Command.Item>
                <Command.Item
                  value="eval ledger benchmark comparison cache hit"
                  onSelect={() => runAndClose(() => onSwitchView("eval"))}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  <Scale className="h-4 w-4 text-[var(--subq-cobalt)]" />
                  <span>Open Verified Eval Ledger (A vs B0 vs B1 vs C vs D)</span>
                </Command.Item>
                <Command.Item
                  value="replay docker container verification pytest"
                  onSelect={() => runAndClose(() => onRunReplay())}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  <Terminal className="h-4 w-4 text-[var(--paper-ink)]" />
                  <span>Re-run deterministic Docker verification receipt</span>
                </Command.Item>
                <Command.Item
                  value="audio sound mute toggle synth"
                  onSelect={() => runAndClose(() => onToggleSound())}
                  className="mt-1 flex cursor-pointer items-center gap-2.5 rounded-[2px] px-3 py-2 text-[14px]"
                >
                  {soundEnabled ? (
                    <VolumeX className="h-4 w-4 text-[var(--paper-ink-muted)]" />
                  ) : (
                    <Volume2 className="h-4 w-4 text-[var(--subq-cobalt)]" />
                  )}
                  <span>{soundEnabled ? "Mute studio audio cues" : "Enable studio audio cues"}</span>
                </Command.Item>
              </Command.Group>
            </Command.List>
          </Command>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
