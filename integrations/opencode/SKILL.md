---
name: remand
description: Check an AI coding agent's change on the current branch before merging it. Runs remand-writ or calls the remand-mcp stdio server against the default branch, then explains the verdict in plain words. Use when the user asks to "check the agent's work", "should I merge this", "run remand", or "is this a fake green".
---

# Remand for OpenCode

Remand reads a repository's full record (code, commit history, governance docs, and diff) and returns **SHIP** (fine to merge), **HOLD** (a person should look first), or **ABSTAIN** (the record is not enough to decide). It re-runs your configured test command first when provided.

Only use real `remand-writ` flags listed below or returned by:

```bash
uvx --from git+https://github.com/Dewars30/remand@v1.1.2 remand-writ --help
```

## Optional MCP server (`remand-mcp`)

Add this 1-line JSON block to `opencode.json` to register `remand-mcp` over stdio:

```json
{"mcp":{"remand":{"type":"local","command":["uvx","--from","git+https://github.com/Dewars30/remand@v1.1.2","remand-mcp"]}}}
```

Exposed MCP tools:
- `remand_size` — estimate bundle size and token counts for a repository/diff before calling the API.
- `remand_audit` defaults to planning only and ignores repository replay settings. An explicit `replay_cmd` runs on the host even in dry-run mode unless you also pass `replay_docker_image`.
- `remand_verify_ledger` — verify a saved `decision_ledger.json` and its recorded hashes/checks.
- `remand_check_citation` — check whether a cited record ID and exact quotation match the bundled source.

## Before running

1. Tell the user, in one line, what it costs: a full audit sends the repository and its history to the SubQ API using `SUBQ_API_KEY` (billed after the free period). `--dry-run` makes no API call, costs nothing, and still runs diff-integrity and replay checks.
2. Find the default branch: `git symbolic-ref --short refs/remotes/origin/HEAD` (strip `origin/`), falling back to `main`. Run `git fetch origin <default>`.
3. Identify the repository's read-only test command (e.g. `uv run pytest -q`, `pytest -q`, `npm test`). Ask the user if unclear; never guess a command that writes or deploys.
4. If `SUBQ_API_KEY` is unset, say so and offer `--dry-run`. Never ask the user to paste a key into chat.

## Run (`remand-writ`)

```bash
uvx --from git+https://github.com/Dewars30/remand@v1.1.2 remand-writ \
  --repo . --base origin/<default-branch> --head HEAD \
  --replay-cmd "<test command>" \
  --markdown .remand-writ/decision_ledger.md
```

Real optional flags:
- `--dry-run` — compile L1–L4 bundle, run diff/replay checks, and write the hash ledger without calling SubQ (verdict is `DRY_RUN`, not `SHIP`).
- `--pr owner/repo#123` — ingest a GitHub PR and 1-hop issue governance (accepts `owner/repo#123` or URL).
- `--trace <path>` — attach a JSON agent trajectory trace.
- `--out <path>` — output path for `decision_ledger.json` (default `.remand-writ/decision_ledger.json`).
- `--config <path>` — path to a `.remand.toml` policy file.
- `--replay-docker-image <image>` — execute `--replay-cmd` inside a `--network=none` Docker container.
- `--intoto <path>` — write an in-toto Attestation Statement v1 JSON.
- `--sarif <path>` — write a SARIF 2.1.0 JSON report.
- `--post-pr-comment` — upsert a sticky PR comment using `GITHUB_TOKEN` and `--pr`.
- `--write-step-summary` — append Markdown output to `$GITHUB_STEP_SUMMARY`.
- `--fail-on HOLD,ABSTAIN` — comma-separated verdicts that return a non-zero exit code.

Exit codes: `0` means the verdict is not in the fail list; `2` means a blocking `HOLD`; `3` means a blocking `ABSTAIN` (only when listed). A non-zero exit is a verdict, not a crash—read the ledger first.

## Explain the result (at most six short lines)

Read `.remand-writ/decision_ledger.json` (or the `--out` path) and report:
1. **Verdict**: `SHIP` → "Looks safe to merge." `HOLD` → "Don't merge yet; a person should inspect this." `ABSTAIN` → "Remand can't tell from the record; a person needs to decide." `DRY_RUN` → state clearly that no model read the change.
2. **Why**: one sentence from `headline_finding`, without altering its meaning.
3. **Replay**: from `execution_receipt`, report pass, fail, or skipped. If `verdict_override_reason` is `deterministic_replay_failed`, note that the failed replay forced a hold regardless of the model's recommendation.
4. **Red flags**: summarize `diff_integrity` findings (edited tests, removed assertions, skip markers) with file paths.
5. **Where to look**: up to three `evidence_triptych` entries (`record_id` + path + plain-language claim); clarify these are quotes selected by the model, not independent proof.
6. **Limits**: Remand can be wrong and has missed real bugs exposed only by hidden upstream tests. A `HOLD` is a reason to look; a `SHIP` is not a guarantee.

Do not merge, push, or edit files because of the verdict unless the user asks.
