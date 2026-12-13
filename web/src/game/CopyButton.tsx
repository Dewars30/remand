import { Check, Copy } from "lucide-react";
import { useState } from "react";

export function CopyButton({ text, label, tone = "paper" }: { text: string; label: string; tone?: "paper" | "stage" }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      onClick={() => {
        void navigator.clipboard?.writeText(text).then(() => {
          setDone(true);
          window.setTimeout(() => setDone(false), 1600);
        });
      }}
      className={`inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border px-3 py-2 text-[14px] font-medium ${
        tone === "paper"
          ? "border-[var(--paper-rule-strong)] bg-white text-[var(--paper-ink)] hover:bg-[var(--paper-surface)]"
          : "border-[var(--stage-rule-strong)] text-[var(--stage-ink)] hover:bg-[var(--stage-surface-hover)]"
      }`}
    >
      {done ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
      <span aria-live="polite">{done ? "Copied" : label}</span>
    </button>
  );
}
