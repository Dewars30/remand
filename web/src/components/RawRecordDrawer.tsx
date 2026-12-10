import { X } from "lucide-react";
import { useEffect } from "react";

import type { RawEvidenceRecord } from "../types/mission";

interface RawRecordDrawerProps {
  record: RawEvidenceRecord | null;
  onClose: () => void;
}

export function RawRecordDrawer({ record, onClose }: RawRecordDrawerProps) {
  useEffect(() => {
    if (!record) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, record]);

  if (!record) return null;

  const lines = record.text.split("\n");

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/65"
      role="dialog"
      aria-modal="true"
      aria-label={`Raw record ${record.record_id}`}
      onClick={onClose}
    >
      <div
        className="flex h-full w-full max-w-[600px] flex-col border-l border-[var(--bracket-stroke)] bg-[var(--bg-canvas)] text-[var(--ink-primary)]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 border-b border-[var(--grid-hairline)] bg-[var(--bg-surface)] px-5 py-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2 font-mono-tabular text-[12px]">
              <span className="font-semibold text-[var(--ink-primary)]">{record.record_id}</span>
              <span className="text-[var(--ink-muted)]">{record.layer}</span>
              <span className="text-[var(--ink-muted)]">{record.timestamp_or_turn}</span>
            </div>
            <div className="font-mono-tabular mt-1 truncate text-[12px] text-[var(--ink-secondary)]">
              {record.source_path}
            </div>
            <div className="font-mono-tabular mt-1 text-[11px] text-[var(--ink-muted)]">
              Tokens {record.start_token.toLocaleString()}–{record.end_token.toLocaleString()} (
              {record.unique_tokens.toLocaleString()} tok) · sha256 {record.sha256.slice(0, 14)}
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close raw record drawer"
            className="cursor-pointer rounded-[2px] border border-[var(--grid-hairline)] p-1.5 text-[var(--ink-secondary)] hover:border-[var(--bracket-stroke)] hover:text-[var(--ink-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-auto bg-[var(--bg-terminal)] p-4 font-mono-tabular text-[12px] leading-[1.55]">
          {lines.map((line, i) => (
            <div key={i} className="grid grid-cols-[44px_1fr] gap-3">
              <span className="select-none text-right text-[var(--ink-muted)]">{i + 1}</span>
              <span className="whitespace-pre-wrap break-words text-[var(--ink-primary)]">
                {line || " "}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
