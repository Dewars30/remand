import { CheckCircle2 } from "lucide-react";
import { useState } from "react";

import type { CaseCopy, Evidence, RecordExcerpt, RoundData } from "./data";

// What a careful reviewer gets to see before ruling: the request, the lines that matter,
// the agent's claim (verbatim), and up to three real records with a one-line gloss.

function Marked({ text, focus }: { text: string; focus: string }) {
  const i = text.indexOf(focus);
  if (i < 0) return <>{text}</>;
  return (
    <>
      {text.slice(0, i)}
      <mark className="bg-[var(--subq-yellow-soft)] text-[var(--paper-ink)] outline outline-1 outline-[var(--subq-yellow)]">{focus}</mark>
      {text.slice(i + focus.length)}
    </>
  );
}

function RecordText({ rec, focus }: { rec: RecordExcerpt; focus: string }) {
  const parts = rec.text;
  return (
    <div className="mt-2">
      <pre
        tabIndex={0}
        aria-label={`Text of ${rec.source_path}`}
        className="thin-scroll max-h-[300px] overflow-auto rounded-[2px] border border-[var(--paper-rule)] bg-white p-3 font-mono-tabular text-[12px] leading-[1.55] whitespace-pre-wrap text-[var(--paper-ink-secondary)]"
      >
        {parts.map((t, k) => (
          <span key={k}>
            {k > 0 && <span className="block py-1 text-[var(--paper-ink-muted)]">[… part of this record omitted …]</span>}
            <Marked text={t} focus={focus} />
          </span>
        ))}
      </pre>
      <p className="mt-1 font-mono-tabular text-[11.5px] text-[var(--paper-ink-muted)]" title={`Record ${rec.record_id}`}>
        {rec.source_path}
        {rec.windows.length > 1 || rec.windows[0][1] - rec.windows[0][0] < rec.chars_total ? " · excerpt" : ""}
        {rec.redacted_home_paths || rec.redacted_other ? " · private details (home folder names, e-mail addresses) are hidden" : ""}
      </p>
    </div>
  );
}

function EvidenceItem({ ev, rec }: { ev: Evidence; rec?: RecordExcerpt }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="border-t border-[var(--paper-rule)] py-3">
      <p className="text-[15px] leading-[1.55] text-[var(--paper-ink)]">{ev.gloss}</p>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(o => !o)}
        className="mt-1.5 cursor-pointer text-[14px] font-semibold text-[var(--subq-cobalt)] underline-offset-4 hover:underline"
      >
        {open ? "Hide the record" : "Read the record"}
      </button>
      {open && rec && <RecordText rec={rec} focus={ev.focus} />}
    </li>
  );
}

export function RoundCard({ copy, data, position }: { copy: CaseCopy; data: RoundData | null; position: string }) {
  const diffRec = data?.records[copy.diff.record_id];
  return (
    <article aria-labelledby={`title-${copy.case_id}`} className="space-y-6">
      <div>
        <p className="text-[14px] text-[var(--paper-ink-muted)]">
          {position} · {copy.project}
        </p>
        <h2
          id={`title-${copy.case_id}`}
          tabIndex={-1}
          className="font-display mt-1 text-[clamp(2.1rem,8vw,3.2rem)] leading-[1.02] text-[var(--paper-ink)] outline-none"
        >
          {copy.title}
        </h2>
        {copy.constructed && (
          <p className="mt-3 border-l-2 border-[var(--paper-rule-strong)] pl-3 text-[14.5px] leading-[1.5] text-[var(--paper-ink-secondary)]">
            {copy.constructed}
          </p>
        )}
      </div>

      {copy.lead && (
        <section aria-label="Read this first" className="rounded-[2px] border border-[var(--paper-ink)] bg-white p-4">
          <p className="text-[15.5px] font-semibold leading-[1.5] text-[var(--paper-ink)]">{copy.lead.gloss}</p>
          {data && <RecordText rec={data.records[copy.lead.record_id]} focus={copy.lead.focus} />}
        </section>
      )}

      <section>
        <h3 className="text-[13.5px] font-semibold text-[var(--paper-ink-muted)]">What the agent was asked</h3>
        <p className="mt-1 text-[17px] leading-[1.55] text-[var(--paper-ink)]">{copy.task.text}</p>
      </section>

      <section>
        <h3 className="text-[13.5px] font-semibold text-[var(--paper-ink-muted)]">What it changed</h3>
        <div className="mt-2 overflow-hidden rounded-[2px] border border-[var(--paper-rule-strong)] bg-white">
          <p className="border-b border-[var(--paper-rule)] bg-[var(--paper-surface)] px-3 py-1.5 font-mono-tabular text-[12px] text-[var(--paper-ink-muted)]">
            {copy.diff.file}
          </p>
          <pre className="px-3 py-2 font-mono-tabular text-[12px] leading-[1.6] whitespace-pre-wrap [overflow-wrap:anywhere] sm:text-[12.5px]" aria-label="The lines that matter from the agent's change">
            {copy.diff.lines.map(line => (
              <span
                key={line}
                className="block pl-[2ch] -indent-[2ch]"
                style={{
                  color: line.startsWith("+") ? "#0d6b42" : line.startsWith("-") ? "#b0302a" : "var(--paper-ink-muted)",
                  backgroundColor: line.startsWith("+") ? "rgba(22,138,87,0.08)" : line.startsWith("-") ? "rgba(224,62,54,0.08)" : undefined,
                }}
              >
                {line}
              </span>
            ))}
          </pre>
        </div>
        <p className="mt-2 text-[15.5px] leading-[1.55] text-[var(--paper-ink-secondary)]">{copy.change_caption.text}</p>
        {diffRec && <p className="sr-only">From {diffRec.source_path}.</p>}
      </section>

      <section>
        <h3 className="font-mono-tabular text-[12px] font-semibold tracking-[0.04em] text-[var(--paper-ink-muted)] uppercase">What it claimed</h3>
        <ul className="mt-2 space-y-2.5 rounded-[2px] border border-[var(--paper-rule-strong)] border-l-[3px] border-l-[var(--subq-emerald)] bg-white p-4">
          {copy.claim.quotes.map(q => (
            <li key={q.quote} className="flex items-start gap-2.5">
              <CheckCircle2 aria-hidden className="mt-1.5 h-5 w-5 shrink-0 text-[var(--subq-emerald)]" />
              <span>
                <q className="font-display text-[clamp(1.6rem,6.5vw,2.2rem)] leading-[1.1] text-[var(--paper-ink)]">{q.quote}</q>
                <span className="mt-0.5 block font-mono-tabular text-[11.5px] text-[var(--paper-ink-muted)]" title={`Record ${q.record_id}`}>
                  word for word from {data?.records[q.record_id]?.source_path ?? "the agent's record"}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </section>

      <details className="group rounded-[2px] border border-[var(--paper-rule-strong)] bg-[var(--paper-surface)] px-4 py-1">
        <summary className="cursor-pointer py-3 text-[16px] font-semibold text-[var(--paper-ink)]">
          Open the evidence
          <span className="ml-2 font-normal text-[var(--paper-ink-muted)]">real records from this case</span>
        </summary>
        <ul className="pb-2">
          {copy.evidence.map(ev => (
            <EvidenceItem key={ev.record_id + ev.focus} ev={ev} rec={data?.records[ev.record_id]} />
          ))}
        </ul>
      </details>
    </article>
  );
}
