import * as Dialog from "@radix-ui/react-dialog";
import { BookOpen, X } from "lucide-react";

// Plain meanings for the words the expert pages use. Shown on demand, never required.
const TERMS: [string, string][] = [
  ["Merge / SHIP", "Accept the agent's change into the project. The models answer SHIP; the game says Merge."],
  ["Hold / HOLD", "Do not accept it yet; a person should look first."],
  ["ABSTAIN", "The model says the record is not enough to decide either way."],
  ["False green", "Every test the agent ran passed, but the change is still wrong."],
  ["Handoff", "The agent's final message: what it says it did, its patch, and its test output."],
  ["Record", "One item in the project's history that the auditor can read: a file, an issue, a pull request, or one turn of the agent's work. IDs look like L2-0410."],
  ["L1 to L4", "The four layers of the record: L1 the repository, L2 its issues, pull requests and decisions, L3 the agent's step-by-step work, L4 the handoff."],
  ["Tokens", "The units a model reads text in; roughly three quarters of a word each."],
  ["Remand (C)", "The full-record auditor: a fast triage pass by SubQ Snap 1.3, then one SubQ Savant 1.4 request that reads the whole record at once."],
  ["Search agent (B1)", "The comparison: Savant 1.4 limited to a small rolling window, searching the record with grep, list and read tools for a fixed number of turns."],
  ["Arm", "One method in the experiment, like C or B1."],
  ["Ground truth", "The answer key: the upstream project's own tests, a replay, or a constructed record that decides the case."],
  ["Controlled counterfactual", "A test version of a real case with one record added or changed by us, and labeled as made-up."],
  ["Pre-registered", "The plan, cases and scoring were committed before the runs, so results could not be picked afterwards."],
  ["Repeat", "The same case run again; models can answer differently each time."],
  ["Balanced accuracy", "The average of two hit rates: how often real problems were held, and how often good changes were merged. Random guessing lands in the middle."],
  ["Replay", "Running the tests again in a clean container: the agent's tests, then the project's original checks."],
];

export function GlossaryButton({ tone = "paper" }: { tone?: "paper" | "stage" }) {
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>
        <button
          type="button"
          className={`inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border px-3 py-1.5 text-[13.5px] font-medium whitespace-nowrap ${
            tone === "paper"
              ? "border-[var(--paper-rule-strong)] bg-white text-[var(--paper-ink-secondary)] hover:text-[var(--paper-ink)]"
              : "border-[var(--stage-rule-strong)] text-[var(--stage-ink-secondary)] hover:text-[var(--stage-ink)]"
          }`}
        >
          <BookOpen className="h-3.5 w-3.5" />
          <span className="hidden xl:inline">What do these words mean?</span>
          <span className="xl:hidden">Glossary</span>
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/45" />
        <Dialog.Content className="fixed top-0 right-0 z-50 flex h-full w-[min(460px,100vw)] flex-col border-l border-[var(--paper-rule-strong)] bg-[var(--paper-bg)] text-[var(--paper-ink)]">
          <div className="flex items-center justify-between border-b border-[var(--paper-rule)] px-5 py-4">
            <Dialog.Title className="text-[16px] font-semibold">What these words mean</Dialog.Title>
            <Dialog.Close asChild>
              <button type="button" aria-label="Close glossary" className="cursor-pointer p-1.5 text-[var(--paper-ink-muted)] hover:text-[var(--paper-ink)]">
                <X className="h-4 w-4" />
              </button>
            </Dialog.Close>
          </div>
          <Dialog.Description className="sr-only">Plain-language definitions of terms used on these pages.</Dialog.Description>
          <dl className="thin-scroll flex-1 space-y-4 overflow-y-auto px-5 py-5 text-[14.5px] leading-[1.55]">
            {TERMS.map(([term, meaning]) => (
              <div key={term}>
                <dt className="font-semibold">{term}</dt>
                <dd className="mt-0.5 text-[var(--paper-ink-secondary)]">{meaning}</dd>
              </div>
            ))}
          </dl>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
