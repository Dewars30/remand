import { Check, Copy, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Drawer } from "vaul";

import type { RawEvidenceRecord } from "../types/mission";
import { CodeBlock } from "./CodeBlock";

interface VaulRecordSheetProps {
  record: RawEvidenceRecord | null;
  onClose: () => void;
}

export function VaulRecordSheet({ record, onClose }: VaulRecordSheetProps) {
  const [copied, setCopied] = useState(false);

  const handleCopyHash = async () => {
    if (!record) return;
    try {
      await navigator.clipboard.writeText(record.sha256);
      setCopied(true);
      toast.success(`Copied SHA-256 for ${record.record_id}`);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      toast.error("Clipboard unavailable in this browser context.");
    }
  };

  const detectLang = (path: string): "diff" | "python" | "markdown" => {
    if (path.endsWith(".diff")) return "diff";
    if (path.endsWith(".py")) return "python";
    return "markdown";
  };

  return (
    <Drawer.Root
      open={Boolean(record)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      direction="right"
    >
      <Drawer.Portal>
        <Drawer.Overlay className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px]" />
        <Drawer.Content
          aria-label="Verbatim Evidence Record Sheet"
          className="fixed top-0 right-0 bottom-0 z-50 flex w-full max-w-[740px] flex-col border-l border-[var(--paper-rule-strong)] bg-[var(--paper-bg)] text-[var(--paper-ink)] outline-none"
        >
          {record && (
            <>
              <div className="flex items-start justify-between gap-4 border-b border-[var(--paper-rule)] px-6 py-5">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2.5 text-[13.5px]">
                    <span className="font-mono-tabular font-semibold text-[var(--subq-cobalt)]">
                      {record.record_id}
                    </span>
                    <span className="text-[var(--paper-rule-strong)]">·</span>
                    <span className="font-mono-tabular text-[var(--paper-ink-muted)]">
                      {record.layer}
                    </span>
                    <span className="text-[var(--paper-rule-strong)]">·</span>
                    <span className="font-mono-tabular text-[var(--paper-ink-muted)]">
                      {record.timestamp_or_turn}
                    </span>
                  </div>
                  <Drawer.Title className="mt-1.5 truncate font-mono-tabular text-[16px] font-semibold text-[var(--paper-ink)]">
                    {record.source_path}
                  </Drawer.Title>
                  <Drawer.Description className="mt-1 font-mono-tabular text-[13px] text-[var(--paper-ink-muted)]">
                    Tokens {record.start_token.toLocaleString()} →{" "}
                    {record.end_token.toLocaleString()} ({record.unique_tokens.toLocaleString()}{" "}
                    unique)
                  </Drawer.Description>
                </div>

                <button
                  type="button"
                  onClick={onClose}
                  aria-label="Close verbatim record drawer"
                  className="cursor-pointer rounded-[2px] p-2 text-[var(--paper-ink-muted)] transition-colors hover:bg-[var(--paper-surface)] hover:text-[var(--paper-ink)]"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              <div className="thin-scroll flex-1 overflow-auto bg-white px-6 py-5">
                <CodeBlock
                  code={record.text}
                  lang={detectLang(record.source_path)}
                  mode="light"
                  className={
                    detectLang(record.source_path) === "markdown"
                      ? "[&_pre]:whitespace-pre-wrap [&_pre]:break-words"
                      : ""
                  }
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--paper-rule)] bg-[var(--paper-surface)] px-6 py-3.5">
                <span className="font-mono-tabular text-[12.5px] text-[var(--paper-ink-muted)]">
                  sha256: {record.sha256.slice(0, 24)}…
                </span>
                <button
                  type="button"
                  onClick={handleCopyHash}
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[var(--paper-rule-strong)] bg-white px-3 py-1.5 text-[13px] font-medium text-[var(--paper-ink)] transition-colors hover:bg-[var(--paper-surface-hover)]"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-[var(--subq-emerald)]" />
                      <span>Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      <span>Copy SHA-256</span>
                    </>
                  )}
                </button>
              </div>
            </>
          )}
        </Drawer.Content>
      </Drawer.Portal>
    </Drawer.Root>
  );
}
