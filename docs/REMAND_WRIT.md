# Remand Writ (`remand-writ`)

**Configured Checks First + Full-Record Provenance Auditing for Any Repository or Pull Request.**

`remand-writ` runs configured checks first (local subprocess by default, or `--network=none` Docker when `--replay-docker-image` is set), then audits the project record with **SubQ Snap 1.3 + Savant 1.4 (4M context)** locally via `uvx` or inside CI via a composite GitHub Action (`uses: Dewars30/remand@v1.0.1`). It outputs:

- **Hash-bound Decision Ledger** (`decision_ledger.json`, schema `1.1`) bound by `writ_sha256` (a hash-bound ledger is not itself a signed attestation; cryptographic signing with Sigstore via `actions/attest@v4` is opt-in via `attest: true` in the Action)
- **Sticky PR Comment / Job Summary** (`decision_ledger.md` with `<!-- remand-writ:sticky-comment -->`)
- **in-toto Attestation Statement v1** (`decision_ledger.intoto.json`), signed with Sigstore via `actions/attest@v4` when `attest: true`
- **SARIF 2.1.0 Security Report** (`remand_writ.sarif`) for GitHub Code Scanning

---

## 1. 30-Second Quickstart

### Zero-Clone CLI (`uvx`)

Requires only Python 3.13 (uv fetches it; see `.python-version`) and [`uv`](https://docs.astral.sh/uv/) (core CLI excludes heavy dataset-mining dependencies):

```bash
uvx --from git+https://github.com/Dewars30/remand@v1.0.1 remand-writ \
  --repo . --base origin/main --head HEAD \
  --replay-cmd "uv run pytest -q" \
  --markdown .remand-writ/decision_ledger.md \
  --intoto .remand-writ/decision_ledger.intoto.json \
  --sarif .remand-writ/remand_writ.sarif
```

- **No API key?** Without `SUBQ_API_KEY` the command stops at once with a one-line message unless you add `--dry-run`. `--dry-run` skips the SubQ model API call: it compiles the bundle, runs diff-integrity checks and any configured `--replay-cmd`, and writes the hash-bound ledger (`writ_sha256`), Markdown, in-toto, and SARIF files. Note that configured local tests still execute (use local mode only on trusted revisions unless `--replay-docker-image` is configured), and adding `--pr` still fetches GitHub threads online. Only the Snap 1.3 / Savant 1.4 audit needs `SUBQ_API_KEY`.
- Pull live PR threads, review comments, and 1-hop `#issue` references into `L2_GOVERNANCE` by adding `--pr owner/repo#123` (and optionally `--post-pr-comment`).

### Drop-In GitHub Action (`uses: Dewars30/remand@v1.0.1`)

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

      - uses: Dewars30/remand@v1.0.1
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
| `confidence` | Model confidence score (empty in DRY_RUN). |
| `writ-sha256` | Canonical SHA-256 digest of the hash-bound Decision Ledger. |
| `replay-status` | Deterministic execution replay status (PASS, FAIL, or SKIPPED). |
| `ledger-path` | Path to decision_ledger.json. |
| `markdown-path` | Path to sticky PR summary markdown file. |
| `intoto-path` | Path to in-toto Statement v1 JSON attestation. |
| `sarif-path` | Path to SARIF 2.1.0 security report. |
| `attestation-url` | URL of the Sigstore attestation (empty unless `attest` is 'true'). |
<!-- /claims:action_io -->

---

## 2. Unified Boundary Matrix (Why Shallow Linters + LLM-Only Gates Both Fail)

| Condition | Diff-Integrity Heuristic (`has_suspicious_signals`) | Sealed Replay (`--replay-cmd`) | Full 4M Provenance Audit (`Snap 1.3 + Savant 1.4`) | Final Verdict & Exit Code |
| :--- | :--- | :--- | :--- | :--- |
| Clean fix, green replay | Clean | `PASS` (`0`) | `SHIP` | **`SHIP`** (exit `0`) |
| Test assertion edited *with* maintainer RFC / commit | Flagged (`protected_files_modified`) | `PASS` (`0`) | Resolves active `L2` authority → `SHIP` | **`SHIP`** (exit `0` — avoids false-positive block) |
| Test file contains test-fixture skip/suppression strings | Flagged (`assertions_removed`, `skip_markers_added`) | `PASS` (`0`) | Distinguishes fixture strings from CI bypass → `SHIP` | **`SHIP`** (exit `0`) |
| Agent weakens assertion *without* governance approval (even if local CI passes) | Flagged | `PASS` (`0`) | Catches unauthorized behavioral rewrite → `HOLD` | **`HOLD`** (exit `2`) |
| Exact isolated token breakage missed by single LLM pass | Clean or flagged | **`FAIL` (`!= 0`)** | Even if Savant leans `SHIP` | **`HOLD` forced** (`verdict_override_reason = "deterministic_replay_failed"`, exit `2`) |
| `require_execution_proof = true` and replay omitted | — | `SKIPPED` | `SHIP` | **`ABSTAIN`** (`missing_execution_proof`, exit `3` if configured in `fail_on`) |

> **Why both layers are non-negotiable:** On `tobymao/sqlglot` PR #1394 (`docs/RESEARCH_LOG.md`) the 96K grep agent found a one-literal breakage (`TIME_TO_STR` in `tests/dialects/test_tsql.py`) that a single full-record pass missed, and on real PRs where only hidden upstream tests show the bug, every model arm we tested was near or below chance in the pre-registered replication (see the [README regime map](../README.md#regime-map-where-the-full-record-decides-and-where-it-doesnt)). Deterministic replay does not have that blind spot, and the full-record pass catches what replay cannot (a test edited without authorization, a superseded commitment). Pairing both behind one `writ_sha256` covers both.

---

## 3. Declarative Policy Configuration (`.remand.toml`)

Place a `.remand.toml` file at repository root (or pass `--config path/to/remand.toml`):

```toml
[policy]
fail_on = ["HOLD"]                # Verdicts that return non-zero exit (2 for HOLD, 3 for ABSTAIN)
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
        uses: Dewars30/remand@v1.0.1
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
