import { createContext, useContext, useId, useState, type ReactNode } from "react";

import { TRACE_DIR, type SourceRef } from "../lib/traces";

// Provenance for every data-driven element: hover, focus or click shows where the value
// came from; the "Source" toggle prints it inline for screenshots.

export const SourceModeContext = createContext(false);

export function SourceToggle({ on, onChange }: { on: boolean; onChange: (next: boolean) => void }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={() => onChange(!on)}
      className={`inline-flex cursor-pointer items-center gap-2 rounded-[2px] border px-3 py-1.5 font-mono-tabular text-[12.5px] transition-colors ${
        on
          ? "border-[var(--stage-ink)] bg-[var(--stage-ink)] text-[var(--stage-bg)]"
          : "border-[var(--stage-rule-strong)] text-[var(--stage-ink-secondary)] hover:text-[var(--stage-ink)]"
      }`}
    >
      Source {on ? "on" : "off"}
    </button>
  );
}

export function sourceLines(src: SourceRef): string[] {
  return [
    /^(data\/|live:)/.test(src.file) ? src.file : `${TRACE_DIR}/${src.file}`,
    `→ ${src.json}`,
    `run ${src.run}`,
    ...(src.origin ? [`from data/raw/${src.origin}`] : []),
  ];
}

interface SrcProps {
  src: SourceRef;
  children: ReactNode;
  className?: string;
  block?: boolean;
  tone?: "stage" | "paper";
  // The child is itself a control (a button or link): Src then adds a separate small
  // source button beside it instead of turning the child into a nested button.
  interactiveChild?: boolean;
  // Never print the inline annotation here (e.g. 3 px timeline markers); the parent
  // lists the sources in a full-width panel instead.
  noInline?: boolean;
}

export function Src({ src, children, className = "", block = false, tone = "stage", interactiveChild = false, noInline = false }: SrcProps) {
  const inline = useContext(SourceModeContext) && !noInline;
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const id = useId();
  const show = open || pinned;
  const Tag = block ? "div" : "span";
  const lines = sourceLines(src);
  const muted = tone === "stage" ? "text-[var(--stage-ink-muted)]" : "text-[var(--paper-ink-muted)]";
  const close = () => {
    setPinned(false);
    setOpen(false);
  };
  const handlers = {
    "aria-describedby": show ? id : undefined,
    "aria-expanded": pinned,
    "aria-label": `Source: ${lines.join(" ")}`,
    onFocus: () => setOpen(true),
    onBlur: () => setOpen(false),
    onClick: () => setPinned(p => !p),
    onKeyDown: (e: React.KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        close();
      } else if (!interactiveChild && (e.key === "Enter" || e.key === " ")) {
        e.preventDefault();
        setPinned(p => !p);
      }
    },
  };
  return (
    <Tag
      className={`relative ${block ? "block" : "inline-block"} ${className}`}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      {interactiveChild ? (
        <>
          {children}
          <button
            type="button"
            {...handlers}
            className="ml-0.5 inline-flex h-4 w-4 cursor-help items-center justify-center rounded-[2px] align-middle font-mono-tabular text-[10px] opacity-60 hover:opacity-100 focus-visible:opacity-100"
          >
            <span aria-hidden>ⓘ</span>
          </button>
        </>
      ) : (
        <Tag
          role="button"
          tabIndex={0}
          {...handlers}
          className={`${block ? "block" : "inline-block"} cursor-help rounded-[2px] focus-visible:outline-2`}
        >
          {children}
        </Tag>
      )}
      {inline && (
        <span className={`mt-1 block font-mono-tabular text-[10.5px] leading-[1.45] break-all ${muted}`}>
          {lines.slice(0, 2).join(" ")}
        </span>
      )}
      {show && (
        <span
          id={id}
          role="tooltip"
          className="absolute top-full left-0 z-30 mt-1 block w-[min(420px,80vw)] rounded-[2px] border border-[var(--stage-rule-strong)] bg-[#17171c] p-3 text-left font-mono-tabular text-[11.5px] leading-[1.55] break-all text-[var(--stage-ink-secondary)] shadow-[0_12px_40px_rgba(0,0,0,0.45)]"
        >
          <span className="mb-1 block text-[10.5px] tracking-[0.08em] text-[var(--stage-ink-muted)] uppercase">
            Source{pinned ? " · pinned (Escape or click to close)" : ""}
          </span>
          {lines.map(l => (
            <span key={l} className="block text-[var(--stage-ink)]">
              {l}
            </span>
          ))}
        </span>
      )}
    </Tag>
  );
}
