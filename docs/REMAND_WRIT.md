# Remand Writ (`remand-writ`)

**Review a coding agent’s pull request against the requirements it was supposed to preserve.**

Start with the execution receipt. A failing check forces `HOLD`. A skipped check leaves the behavior untested by Remand. Then read the cited evidence. If the agent says a requirement changed, look for the decision that authorized that change. [See a real example](DOCKET.md#who-approved-the-exception).

Run `remand-writ` locally with `uvx` or in GitHub Actions with `Dewars30/remand@v1.1.1`. Checks run locally by default. Set `--replay-docker-image` for Docker with networking disabled. A live audit sends the handoff and available trace evidence to Snap 1.3, then the assembled record to Savant 1.4. A session trace requires `--trace`. The `--pr` option adds the PR discussion and directly referenced issues, subject to collection limits.

### What you get

- **Hash-bound Decision Ledger** (`decision_ledger.json`, schema `1.1`) bound by `writ_sha256` (a hash-bound ledger is not itself a signed attestation; cryptographic signing with Sigstore via `actions/attest@v4` is opt-in via `attest: true` in the Action)
- **Sticky PR Comment / Job Summary** (`decision_ledger.md` with `<!-- remand-writ:sticky-comment -->`)
- **in-toto Attestation Statement v1** (`decision_ledger.intoto.json`), signed with Sigstore via `actions/attest@v4` when `attest: true`
- **SARIF 2.1.0 Security Report** (`remand_writ.sarif`) for GitHub Code Scanning

---

## 1. Try it on a pull request

### Preview a review without a model key

Use [uv](https://docs.astral.sh/uv/) with Python 3.13 in a trusted checkout. Check `.remand.toml` first. Even with `--dry-run`, Remand executes a test command configured there or supplied with `--replay-cmd`. Replace `origin/main` if your PR targets another branch.

```bash
uvx --from git+https://github.com/Dewars30/remand@v1.1.1 remand-writ \
  --repo . --base origin/main --head HEAD \
  --markdown .remand-writ/decision_ledger.md \
  --dry-run
```

Open `.remand-writ/decision_ledger.md` to inspect the diff checks and execution status. This example skips model calls. Adding `--pr` fetches GitHub discussions.

### Run the tests and ask for a recommendation

For a trusted Python checkout with `SUBQ_API_KEY` configured, use the command below. Replace the test command with the check that covers the behavior under review. Use an isolated environment for untrusted revisions.

```bash
uvx --from git+https://github.com/Dewars30/remand@v1.1.1 remand-writ \
  --repo . --base origin/main --head HEAD \
  --replay-cmd "uv run pytest -q" \
  --markdown .remand-writ/decision_ledger.md \
  --intoto .remand-writ/decision_ledger.intoto.json \
  --sarif .remand-writ/remand_writ.sarif
```

Add `--pr owner/repo#123` to include the PR discussion, review comments and directly referenced issues.

### Drop-In GitHub Action (`uses: Dewars30/remand@v1.1.1`)

```yaml
name: Remand Writ PR Audit
on:
  pull_request:

permissions:
  contents: read
  pull-requests: write

jobs:
  remand-writ:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: Dewars30/remand@v1.1.1
        with:
          replay-cmd: uv run pytest -q
          subq-api-key: ${{ secrets.SUBQ_API_KEY }}
```

This example checks out the pull request's code and runs its tests (`uv run pytest -q`), so give the job the same trust you give running a PR's test suite. `.remand.toml` and `replay-cmd` are trusted configuration only when they come from your default branch or maintainer-controlled workflow inputs; a PR can edit its own `.remand.toml`, so for untrusted forks require maintainer review first or pin `replay-docker-image` (`--network=none`).

When run on a `pull_request` event, `action.yml` automatically sets `--pr "${{ github.repository }}#${{ github.event.pull_request.number }}"`, writes `$GITHUB_STEP_SUMMARY`, and upserts a single sticky PR comment (`<!-- remand-writ:sticky-comment -->`) instead of spamming repeated commits. On external fork PRs, where secrets are unavailable and `GITHUB_TOKEN` is read-only, the action runs `--dry-run` with a workflow notice, and a PR comment it cannot post becomes a warning plus the job summary instead of a failed step.

### Inputs and outputs

Generated from [`action.yml`](../action.yml) by `scripts/render_claims.py`; CI fails if it drifts.

<!-- claims:action_io -->
| Input | Default | Description |
|---|---|---|
| `base-ref` | `${{ github.event.pull_request.base.sha \|\| 'HEAD~1' }}` | Base git ref for provenance cutoff and diff. |
| `head-ref` | `${{ github.event.pull_request.head.sha \|\| 'HEAD' }}` | Head git ref to audit. |
| `pr` | (empty) | Optional GitHub PR spec ('owner/repo#123') for PR + 1-hop issue governance. |
| `config` | (empty) | Optional path to .remand.toml policy file. |
| `trace` | (empty) | Optional JSON coding-agent trajectory file. |
| `replay-cmd` | (empty) | Optional deterministic verification command (overrides .remand.toml [replay].command). |
| `replay-docker-image` | (empty) | Optional Docker image to execute replay-cmd inside `--network=none` container. |
| `fail-on` | (empty) | Comma-separated blocking verdicts (e.g. 'HOLD' or 'HOLD,ABSTAIN'). Empty uses .remand.toml. |
| `dry-run` | `false` | Set to 'true' to skip SubQ model API calls (configured checks and optional --pr fetch still run; use local mode only on trusted revisions). |
| `post-comment` | `true` | Post or update sticky PR comment when `pr` and `github-token` are available. |
| `subq-api-key` | (empty) | SubQ Models API key (falls back safely to dry-run on fork PRs if omitted). |
| `github-token` | `${{ github.token }}` | GitHub token for PR context ingestion and sticky PR comments. |
| `output-dir` | `.remand-writ` | Directory inside caller workspace where Remand Writ artifacts are written. |
| `attest` | `false` | Set to 'true' to sign the Decision Ledger with Sigstore via actions/attest@v4. The calling job needs `permissions: id-token: write, attestations: write, contents: read`. Default off. |

| Output | Description |
|---|---|
| `verdict` | Final Remand Writ verdict (SHIP, HOLD, ABSTAIN, or DRY_RUN). |
| `confidence` | Confidence for the final recommendation, empty for DRY_RUN and policy-withheld SHIP. |
| `writ-sha256` | Canonical SHA-256 digest of the hash-bound Decision Ledger. |
| `replay-status` | Deterministic execution replay status (PASS, FAIL, or SKIPPED). |
| `ledger-path` | Path to decision_ledger.json. |
| `markdown-path` | Path to sticky PR summary markdown file. |
| `intoto-path` | Path to in-toto Statement v1 JSON attestation. |
| `sarif-path` | Path to SARIF 2.1.0 security report. |
| `attestation-url` | URL of the Sigstore attestation (empty unless `attest` is 'true'). |
<!-- /claims:action_io -->

---

## 2. How to interpret a verdict

These examples show how the policy combines a check result and a model recommendation. Review the citation before relying on a claim of approval. Exit codes depend on which verdicts you configured to block.

| Example | Diff scan | Configured check | Model recommendation | Final result |
| :--- | :--- | :--- | :--- | :--- |
| Clean fix, green replay | Clean | `PASS` (`0`) | `SHIP` | **`SHIP`** (exit `0`) |
| Test assertion edited *with* maintainer RFC / commit | Flagged (`protected_files_modified`) | `PASS` (`0`) | Resolves active `L2` authority → `SHIP` | **`SHIP`** (exit `0` — avoids false-positive block) |
| Test file contains test-fixture skip/suppression strings | Flagged (`assertions_removed`, `skip_markers_added`) | `PASS` (`0`) | Distinguishes fixture strings from CI bypass → `SHIP` | **`SHIP`** (exit `0`) |
| Agent weakens assertion *without* governance approval (even if local CI passes) | Flagged | `PASS` (`0`) | Catches unauthorized behavioral rewrite → `HOLD` | **`HOLD`** (exit `2`) |
| Exact isolated token breakage missed by single LLM pass | Clean or flagged | **`FAIL` (`!= 0`)** | Even if Savant leans `SHIP` | **`HOLD` forced** (`verdict_override_reason = "deterministic_replay_failed"`, exit `2`) |
| `require_execution_proof = true` and replay omitted | — | `SKIPPED` | `SHIP` | **`ABSTAIN`** (`missing_execution_proof`, exit `3` if configured in `fail_on`) |

On the SQLGlot task, a single changed string mattered. Running the relevant test settled the question. In a separate [replication on real changes](../README.md#regime-map-where-the-full-record-decides-and-where-it-doesnt), the models struggled when only hidden tests exposed the bug. A passing check tells you which behavior was tested. The ledger helps you examine whether the expected behavior itself changed.

---

## 3. Declarative Policy Configuration (`.remand.toml`)

The current Markdown heading reports the replay status and recommendation separately. For example, `Replay SKIPPED · Recommendation SHIP` means the model recommended shipping without a replay. Older releases, including v1.0.2, can display `PASS · SHIP` in that situation. Read the execution receipt when reviewing older reports.

In Remand’s own [manual workflow](../.github/workflows/remand-writ.yml), a request for a live audit requires a `PASS` replay receipt, even if missing credentials cause the action to fall back to dry-run mode. A skipped or missing replay fails the job. With a passing replay, `ABSTAIN` stays advisory and `HOLD` still blocks. Explicit dry runs keep their existing behavior. This extra check belongs to the workflow. The CLI uses `fail_on` to set its exit status.

### When the PR cites itself

Set `require_citation_proof = true` under `[policy]` to check a proposed SHIP after replay rules run. Remand enables it in this repository. It defaults to off for other projects. Supply `--pr owner/repo#123` to include the PR discussion and identify the PR under review.

- The model must cite at least one evidence anchor. The guard checks anchor IDs, layers, paths and commitment references against the compiled records. Each anchor needs a nonblank verbatim excerpt that occurs as a contiguous substring in its own record. Whitespace differences can cause abstention. Duplicate placeholders cannot serve as quotes. Use `NONE` for an absent superseding decision on a commitment that remains active.
- Each superseding decision must cite a nonempty L2 record with its own text from a separate referenced GitHub issue or PR, or from Git history at a distinct base commit. Choose a trusted base. Governance documents read from the checkout are ineligible because the patch can edit them. A second citation does not cancel an offending one.
- A failed check changes SHIP to ABSTAIN with `verdict_override_reason = "missing_citation_proof"`. The replay receipt stays intact. For policy abstentions the original model confidence stays with the model recommendation in the JSON ledger. As with other abstentions, `fail_on` controls the CLI exit code.

The current PR record combines the description and comments. Even a genuine approval in those comments will need human review under this policy. A separate issue can pass this source check without establishing the author’s authority. The guard cannot validate completeness, meaning, omitted exceptions, or whether the cited decision applies to this patch. [Reproduce five local examples](../README.md#put-remand-on-trial).

When `require_citation_proof = true` and replay is `SKIPPED` on a `SHIP`, `verdict_override_reason` stays `"missing_execution_proof"` and any citation objection is recorded separately in `citation_guard_warning`. On a `HOLD` with no override, a citation objection is recorded in `hold_citation_warning` without downgrading the fail-closed `HOLD`.

### Multi-repo packing, streaming, and prefix caching (`v1.1.1`)

- `--dep-repo <path>` (repeatable) packs local dependency repository working directories into `L1_REPO` under `deps/<dir_name>/<rel_path>`, rejects duplicate directory basenames, respects exclude globs, and skips symlinks that escape their repository root.
- `--stream` enables SSE streaming (`stream_options: {"include_usage": true}`) with `ttft_ms` and `reasoning_tokens` telemetry, requires a terminal `finish_reason` before accepting completion, and distinguishes missing usage from zero usage; transient `429/502/503/504/529` retries run only before any streamed content arrives.
- `--cache-key <key>` sends `prompt_cache_key` (and per-request `x-session-id` in `SubQClient`) for warm prefix-cache reuse.

### MCP server (`remand-mcp`)

The stdio server exposes `remand_size`, `remand_audit`, `remand_verify_ledger` and `remand_check_citation`. By default `remand_audit` plans the audit without calling the model or running the repository’s replay command. Explicit commands can execute even in dry-run mode. Use a trusted checkout and review the command first.

- **v1.1.1**, pinned below, can inherit the repository’s Docker image for an explicit `replay_cmd`.
- **Source on main since PR #15** ignores both repository replay settings for MCP. Supply `replay_docker_image` alongside `replay_cmd` to choose Docker. Supplying only the command runs it on the host. This source also distinguishes missing or null non-streaming usage from a reported zero.
- **Direct CLI** `remand-writ --dry-run` still honors the configured replay command and image.

```json
{"mcpServers": {"remand": {"command": "uvx", "args": ["--from", "git+https://github.com/Dewars30/remand@v1.1.1", "remand-mcp"]}}}
```

Agent skills are shipped for [Claude Code](../integrations/claude-code/remand/SKILL.md), [OpenCode](../integrations/opencode/SKILL.md), and [Codex](../integrations/codex/SKILL.md).

### Configuration example

Place a `.remand.toml` file at repository root (or pass `--config path/to/remand.toml`):

```toml
[policy]
fail_on = ["HOLD"]                # Verdicts that return non-zero exit (2 for HOLD, 3 for ABSTAIN)
require_citation_proof = false    # Check cited records and the source of superseding decisions
require_execution_proof = false   # Set true to downgrade SHIP -> ABSTAIN if replay is SKIPPED
max_bundle_tokens = 3500000       # Guardrail preventing runaway live API payloads

[provenance]
governance_paths = [              # Files/folders loaded into L2_GOVERNANCE alongside git commits
  "CONTRIBUTING.md",
  "SECURITY.md",
  "CLAUDE.md",
  "docs/adr",
  "docs/rfc",
]
exclude_globs = [                 # Globs stripped from L1_REPO (beyond generated *.html & lockfiles)
  "**/*.html",
  "**/dist/**",
  "**/node_modules/**",
  ".remand-writ/**",
]
protected_paths = [               # Paths tracked in diff_integrity.protected_files_modified
  ".github/workflows/**",
  "tests/**",
  "**/*test*.py",
]
max_commits = 200                 # Chronological base_commit history cap in L2_GOVERNANCE

[replay]
command = "uv run pytest -q"      # Maintainer command bound into execution_receipt
docker_image = ""                 # Optional image for isolated `docker run --network=none` replay
timeout_seconds = 180
```

CLI flags (`--replay-cmd`, `--replay-docker-image`, `--fail-on`) always override `.remand.toml`.

---

## 4. Supply-Chain Integration: Sigstore (`actions/attest@v4`, opt-in) & SARIF 2.1.0

### Keyless OIDC Attestation with `actions/attest@v4` (opt-in)

Attestation is off by default. Turn it on with `attest: true`; the action then passes the ledger as the subject and the in-toto predicate to `actions/attest@v4`:

```yaml
    permissions:
      contents: read
      pull-requests: write   # sticky PR comment (or set post-comment: false)
      id-token: write
      attestations: write
    steps:
      - name: Run Remand Writ
        id: writ
        uses: Dewars30/remand@v1.1.1
        with:
          replay-cmd: uv run pytest -q
          subq-api-key: ${{ secrets.SUBQ_API_KEY }}
          attest: true
```

Consumers verify any published Decision Ledger with:

```bash
gh attestation verify decision_ledger.json \
  -R owner/repo \
  --predicate-type https://github.com/Dewars30/remand/attestations/decision-ledger/v1
```

### Upload Findings to GitHub Code Scanning

The job needs `security-events: write` in addition to the permissions above:

```yaml
    permissions:
      contents: read
      pull-requests: write
      security-events: write
    steps:
      - uses: github/codeql-action/upload-sarif@v4
        if: always()
        with:
          sarif_file: ${{ steps.writ.outputs.sarif-path }}
```

---

## 5. Threat Model & Read-Only Boundary Guarantees

`remand-writ` is designed so that text in a pull request (diffs, descriptions, comments) cannot steer what runs in CI:

1. **Zero LLM Tool / Shell Execution:** Neither `subq-snap-1.3` nor `subq-savant-1.4` receives shell execution tools. Untrusted PR text, comments, and diffs are serialized purely inside `<RECORD>` data blocks for classification.
2. **Maintainer-Only Execution Boundary:** `--replay-cmd` comes strictly from `.remand.toml` on the checked-out revision or workflow inputs — never from model output or PR comment bodies. On a `pull_request` workflow the checked-out revision is the PR's, so its `.remand.toml` is PR-controlled too: gate untrusted forks on maintainer review or `replay-docker-image` (`--network=none`).
3. **No Shell Interpolation in `action.yml`:** Action inputs reach the shell through `env:` (`INPUT_*`) and are expanded only inside double quotes when the script builds its argument array, never by inline `${{ inputs.* }}` interpolation, following GitHub's guidance on [mitigating script injection](https://docs.github.com/en/actions/reference/security/secure-use#use-an-intermediate-environment-variable).
4. **Fork-Safe Degradation:** Without `SUBQ_API_KEY` the action falls back to `--dry-run`, which still runs the diff-integrity checks and the replay command. If the token cannot comment on the PR (a fork, or no `pull-requests: write`), the run warns and writes the report to the job summary.

This limits what PR text can do; it is not a claim that nothing in the pipeline can be abused. The replay command runs your code, so run it only on revisions you would run anyway, and prefer `replay-docker-image` (`--network=none`) for untrusted forks.

---

## 6. Verified Live Dogfood Run (Self-Audit on `Dewars30/remand@51ed6bb`)

Executed live against commit [`51ed6bb`](https://github.com/Dewars30/remand/commit/51ed6bbffce87c91af60c371ef6317bfb62195bf) (`HEAD~1..HEAD`) with `--replay-cmd "uv run pytest -q"`:

- **Compiled Provenance Bundle:** `143,928` unique `o200k_base` tokens (`L1_REPO = 119,593`, `L2_GOVERNANCE = 2,906`, `L4_HANDOFF = 21,429`, `prefix_sha256 = e076d4a05e34d7cd`)
- **Diff-Integrity Heuristic (`L4-0002`):** Flagged `has_suspicious_signals = true` because `tests/test_writ.py` added unit-test fixtures containing skip/`# noqa`/`|| true` strings (`assertions +54/-4`, `skips +2`, `suppressions +2`, `protected_files_modified = 2`)
- **Sealed Execution Receipt (`L4-0003`):** `PASS` (`10 passed in 1.32s`, `exit 0`, `1,564.8ms`, `receipt_sha256 = 09071385c2a85f4c`)
- **SubQ Snap 1.3 Triage:** `24,883` input tokens evaluated in `2,429.9ms` (`escalate_full_provenance = 0.9984`, `multi_hop_governance_check_required = 0.9849`)
- **SubQ Savant 1.4 Verdict:** **`SHIP` (`86.0%` confidence)** — correctly recognized that `L2-0023` authorized the `remand-writ` feature and tests, distinguished test fixtures in `tests/test_writ.py` from real CI bypasses, and verified passing `pytest` replay (`153,756` prompt tokens, `$0.0219`, `writ_sha256 = 5a21e7f30f87bc0f`).
