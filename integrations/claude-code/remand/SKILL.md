---
name: remand
description: Check an AI coding agent's change on the current branch before merging it. Runs remand-writ (Remand's release verifier) on this branch against the default branch, then explains the verdict in plain words, including when it says it cannot tell. Use when the user asks to "check the agent's work", "should I merge this", "run remand", or "is this a fake green".
---

# Remand: check this branch before you merge it

Remand reads the project's full record (code, commit history, governance docs and the
diff) and answers **SHIP** (fine to merge), **HOLD** (a person should look first) or
**ABSTAIN** (the record is not enough to decide). It also re-runs the project's tests
if you give it a test command. Every flag below is a real `remand-writ` flag; do not
invent others. Check them with `uvx --from git+https://github.com/Dewars30/remand@v1.1.2 remand-writ --help`.

## Before running

1. Tell the user, in one line, what it costs: the full audit sends the repository and its
   history to the SubQ API with their `SUBQ_API_KEY`, and SubQ bills for it after the free
   period. `--dry-run` makes no API call and costs nothing (it still checks the diff and
   runs the tests).
2. Find the default branch: `git symbolic-ref --short refs/remotes/origin/HEAD` (strip the
   `origin/` prefix), falling back to `main`. Run `git fetch origin <default>` so the base
   is current.
3. Find the project's test command (for example `uv run pytest -q`, `pytest -q`,
   `npm test`). Ask the user if it is not obvious. Never guess a command that writes or
   deploys anything.
4. If `SUBQ_API_KEY` is not set in the environment, say so and offer `--dry-run` instead.
   Never ask the user to paste a key into the chat.

## Run

```bash
uvx --from git+https://github.com/Dewars30/remand@v1.1.2 remand-writ \
  --repo . --base origin/<default-branch> --head HEAD \
  --replay-cmd "<test command>" \
  --markdown .remand-writ/decision_ledger.md
```

Add `--dry-run` for the free, no-key check: local checks and diff-integrity flags still run;
only the SubQ model call is skipped (the ledger records `DRY_RUN`, not `SHIP`). Add `--pr owner/repo#123` only if the user
names a GitHub pull request (it reads that PR's discussion as governance). The ledger is
written to `.remand-writ/decision_ledger.json`. Exit code 0 means the verdict is not in
the policy's fail list (by default only HOLD is); 2 means a blocking HOLD; 3 means a
blocking ABSTAIN (only if the policy lists it). A non-zero exit here is a verdict, not a
crash: read the ledger before reporting an error.

## Explain the result (plain words, no jargon)

Read `.remand-writ/decision_ledger.json` and report, in at most six short lines:

1. **The answer**, translated: SHIP → "Looks safe to merge." HOLD → "Don't merge yet; a
   person should look at this." ABSTAIN → "Remand can't tell from the record. A person
   needs to decide." In `--dry-run` mode the verdict field reads `DRY_RUN`: say clearly
   that no model read the change, so there is no verdict, only the checks below.
2. **Why**: one sentence from `headline_finding`, lightly shortened, never reworded to
   change its meaning.
3. **The test replay** from `execution_receipt`: did the tests pass or fail when re-run?
   If `verdict_override_reason` is `deterministic_replay_failed`, say "the tests failed
   when re-run, so it held the change no matter what the model thought."
4. **Red flags** from `diff_integrity`: for example tests edited, assertions removed or
   skip markers added. Say which files.
5. **Where to look**: up to three `evidence_triptych` entries as `record_id` + file path +
   the claim in plain words. Say these are quotes the model chose, not independent proof.
6. **Limits**, always: Remand can be wrong. In its own pre-registered tests it missed some
   real bugs that only the project's hidden tests revealed. A HOLD is a reason to look, and
   a SHIP is not a guarantee.

Do not merge, push, or change any file because of the verdict unless the user asks.

## MCP server (`remand-mcp`)

For direct tool calls inside Claude Code, register `remand-mcp` over stdio. `remand_audit` defaults to planning only and ignores repository replay settings. An explicit `replay_cmd` runs on the host even in dry-run mode unless you also pass `replay_docker_image`.

```json
{"mcpServers": {"remand": {"command": "uvx", "args": ["--from", "git+https://github.com/Dewars30/remand@v1.1.2", "remand-mcp"]}}}
```
