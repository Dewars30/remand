import { CopyButton } from "./CopyButton";

// Step 7: check your own agent's work. Every flag here exists in `remand-writ --help`
// (see docs/REMAND_WRIT.md); the skill lives at integrations/claude-code/remand/SKILL.md.

const SKILL_URL =
  "https://raw.githubusercontent.com/Dewars30/remand/main/integrations/claude-code/remand/SKILL.md";
export const INSTALL_SKILL = `mkdir -p ~/.claude/skills/remand && \\
  curl -fsSL ${SKILL_URL} \\
  -o ~/.claude/skills/remand/SKILL.md`;
export const DRY_RUN = `uvx --from git+https://github.com/Dewars30/remand@v1.1.2 remand-writ \\
  --repo . --base origin/main --head HEAD \\
  --dry-run`;
export const CLI = `uvx --from git+https://github.com/Dewars30/remand@v1.1.2 remand-writ \\
  --repo . --base origin/main --head HEAD \\
  --replay-cmd "uv run pytest -q" \\
  --markdown .remand-writ/decision_ledger.md`;
export const ACTION = `- uses: actions/checkout@v4
  with:
    fetch-depth: 0
- uses: Dewars30/remand@v1.1.2
  with:
    replay-cmd: uv run pytest -q
    subq-api-key: \${{ secrets.SUBQ_API_KEY }}`;

function Snippet({ code, label }: { code: string; label: string }) {
  return (
    <div className="mt-3">
      <pre className="thin-scroll overflow-x-auto whitespace-pre-wrap break-all rounded-[2px] bg-[var(--stage-bg)] p-3.5 font-mono-tabular text-[12.5px] leading-[1.6] text-[var(--stage-ink)]">
        {code}
      </pre>
      <div className="mt-2">
        <CopyButton text={code} label={label} />
      </div>
    </div>
  );
}

function Claude() {
  return (
    <>
      <h3 className="mt-8 text-[17px] font-semibold text-[var(--paper-ink)]">If you use Claude Code</h3>
      <p className="mt-1 text-[15.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
        Paste this once in a terminal. Then, in any project, ask Claude Code to “check this branch with remand.” It
        runs the check against your main branch and explains the answer in plain words, including when Remand says it
        can't tell.
      </p>
      <Snippet code={INSTALL_SKILL} label="Copy install command" />
    </>
  );
}

function Developer() {
  return (
    <>
      <h3 className="mt-8 text-[17px] font-semibold text-[var(--paper-ink)]">If you write code</h3>
      <p className="mt-1 text-[15.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
        Try it free, no API key. It builds the record, runs diff-integrity checks and writes a hash-bound
        ledger. The verdict prints <code className="font-mono-tabular text-[14px]">DRY_RUN</code> (not{" "}
        <code className="font-mono-tabular text-[14px]">SHIP</code>) and replay shows{" "}
        <code className="font-mono-tabular text-[14px]">SKIPPED</code> until you configure a check command. The first
        run downloads its own Python (3.13+).
      </p>
      <Snippet code={DRY_RUN} label="Copy no-key command" />
      <p className="mt-5 text-[15.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
        With <code className="font-mono-tabular text-[14px]">SUBQ_API_KEY</code> set and your own check command
        configured (add <code className="font-mono-tabular text-[14px]">--sarif</code> or{" "}
        <code className="font-mono-tabular text-[14px]">--intoto</code> for more outputs):
      </p>
      <Snippet code={CLI} label="Copy command" />
      <p className="mt-5 text-[15.5px] leading-[1.6] text-[var(--paper-ink-secondary)]">
        Or add it to a pull-request workflow as a GitHub Action:
      </p>
      <Snippet code={ACTION} label="Copy workflow steps" />
    </>
  );
}

// "dev" leads with the one-line command and the Action (the How it works band, for readers who
// write code); the default leads with the Claude Code skill (the score screen, for everyone).
export function CheckYourOwn({ lead = "claude", heading = "Check your own agent's work" }: { lead?: "claude" | "dev"; heading?: string }) {
  return (
    <section aria-labelledby="check-own" className="max-w-[760px]">
      <h2 id="check-own" className="font-display text-[clamp(2rem,6vw,2.6rem)] leading-[1.05] text-[var(--paper-ink)]">
        {heading}
      </h2>
      <p className="mt-3 text-[16px] leading-[1.65] text-[var(--paper-ink-secondary)]">
        The game plays back recorded runs, so it is free. Checking your own code is a live run: it runs your configured
        checks first (local subprocess unless Docker is configured; use local mode only on trusted revisions), then
        sends the record to SubQ Snap 1.3 and Savant 1.4 using your SubQ API key. Adding{" "}
        <code className="font-mono-tabular text-[14px]">--dry-run</code> skips the model API call while still running
        configured checks and diff-integrity flags.
      </p>
      {lead === "dev" ? (
        <>
          <Developer />
          <Claude />
        </>
      ) : (
        <>
          <Claude />
          <Developer />
        </>
      )}
      <p className="mt-4 text-[14.5px] text-[var(--paper-ink-muted)]">
        Full flags and outputs:{" "}
        <a className="underline underline-offset-4" href="https://github.com/Dewars30/remand/blob/main/docs/REMAND_WRIT.md">
          docs/REMAND_WRIT.md
        </a>
        .
      </p>
    </section>
  );
}
