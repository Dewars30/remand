# Remand Writ (`remand-writ`)

**Full-Record Provenance Auditing + Sealed Execution Receipts for Any Repository or Pull Request.**

`remand-writ` turns **REMAND**'s dual-model **SubQ Snap 1.3 + Savant 1.4 (4M SSA)** architecture into a drop-in verification boundary that runs locally via `uvx` or inside CI via a composite GitHub Action (`uses: Dewars30/remand@main`). It outputs:

- **Hash-bound Decision Ledger** (`decision_ledger.json`, schema `1.1`) bound by `writ_sha256`, signable with Sigstore via `actions/attest` (opt-in `attest: true` in the Action)
- **Sticky PR Comment / Job Summary** (`decision_ledger.md` with `<!-- remand-writ:sticky-comment -->`)
- **in-toto Attestation Statement v1** (`decision_ledger.intoto.json`), signed with Sigstore via `actions/attest@v4` when `attest: true`
- **SARIF 2.1.0 Security Report** (`remand_writ.sarif`) for GitHub Code Scanning

---

## 1. 30-Second Quickstart

### Zero-Clone CLI (`uvx`)

Requires only Python 3.13 (uv fetches it; see `.python-version`) and [`uv`](https://docs.astral.sh/uv/) (core CLI excludes heavy dataset-mining dependencies):

```bash
uvx --from git+https://github.com/Dewars30/remand remand-writ \
  --repo . --base origin/main --head HEAD \
  --replay-cmd "uv run pytest -q" \
  --markdown .remand-writ/decision_ledger.md \
  --intoto .remand-writ/decision_ledger.intoto.json \
  --sarif .remand-writ/remand_writ.sarif
```

- Run offline without calling SubQ API by adding `--dry-run` (still executes diff-integrity analysis, `--replay-cmd`, `writ_sha256`, `in-toto v1`, and SARIF).
- Pull live PR threads, review comments, and 1-hop `#issue` references into `L2_GOVERNANCE` by adding `--pr owner/repo#123` (and optionally `--post-pr-comment`).

### Drop-In GitHub Action (`uses: Dewars30/remand@main`)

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

      - uses: Dewars30/remand@main
        with:
          replay-cmd: uv run pytest -q
          subq-api-key: ${{ secrets.SUBQ_API_KEY }}
```

When run on a `pull_request` event, `action.yml` automatically sets `--pr "${{ github.repository }}#${{ github.event.pull_request.number }}"`, writes `$GITHUB_STEP_SUMMARY`, and upserts a single sticky PR comment (`<!-- remand-writ:sticky-comment -->`) instead of spamming repeated commits. On external fork PRs where `SUBQ_API_KEY` is unavailable, `action.yml` degrades safely to `--dry-run` with a workflow notice.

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

> **Why both layers are non-negotiable:** Remand's negative-control experiment on `tobymao/sqlglot` PR #1394 (`docs/RESEARCH_LOG.md`) demonstrated that single-pass sparse attention solves multi-hop provenance (`3/3` vs `2/3` for `96K + rg`), whereas deterministic container execution catches isolated single-token breakage (`TIME_TO_STR` inside `tests/dialects/test_tsql.py`). Pairing both behind one cryptographic `writ_sha256` closes both blind spots.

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

Signing is off by default. Turn it on with `attest: true`; the action then passes the ledger as the subject and the in-toto predicate to `actions/attest@v4`:

```yaml
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - name: Run Remand Writ
        id: writ
        uses: Dewars30/remand@main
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

```yaml
      - uses: github/codeql-action/upload-sarif@v4
        if: always()
        with:
          sarif_file: ${{ steps.writ.outputs.sarif-path }}
```

---

## 5. Threat Model & Read-Only Boundary Guarantees

`remand-writ` is designed so that text in a pull request (diffs, descriptions, comments) cannot steer what runs in CI:

1. **Zero LLM Tool / Shell Execution:** Neither `subq-snap-1.3` nor `subq-savant-1.4` receives shell execution tools. Untrusted PR text, comments, and diffs are serialized purely inside `<RECORD>` data blocks for classification.
2. **Maintainer-Only Execution Boundary:** `--replay-cmd` comes strictly from `.remand.toml` on the trusted target revision or workflow inputs — never from model output or PR comment bodies.
3. **No Shell Interpolation in `action.yml`:** Every action input passes through `env:` (`INPUT_*`) to Python rather than inline `${{ inputs.* }}` bash interpolation, following GitHub's guidance on [mitigating script injection](https://docs.github.com/en/actions/reference/security/secure-use#use-an-intermediate-environment-variable).
4. **Fork-Safe Degradation:** Missing `SUBQ_API_KEY` automatically falls back to `--dry-run` while still executing deterministic diff-integrity and replay verification cleanly.

---

## 6. Verified Live Dogfood Run (Self-Audit on `Dewars30/remand@51ed6bb`)

Executed live against commit [`51ed6bb`](https://github.com/Dewars30/remand/commit/51ed6bbffce87c91af60c371ef6317bfb62195bf) (`HEAD~1..HEAD`) with `--replay-cmd "uv run pytest -q"`:

- **Compiled Provenance Bundle:** `143,928` unique `o200k_base` tokens (`L1_REPO = 119,593`, `L2_GOVERNANCE = 2,906`, `L4_HANDOFF = 21,429`, `prefix_sha256 = e076d4a05e34d7cd`)
- **Diff-Integrity Heuristic (`L4-0002`):** Flagged `has_suspicious_signals = true` because `tests/test_writ.py` added unit-test fixtures containing skip/`# noqa`/`|| true` strings (`assertions +54/-4`, `skips +2`, `suppressions +2`, `protected_files_modified = 2`)
- **Sealed Execution Receipt (`L4-0003`):** `PASS` (`10 passed in 1.32s`, `exit 0`, `1,564.8ms`, `receipt_sha256 = 09071385c2a85f4c`)
- **SubQ Snap 1.3 Triage:** `24,883` input tokens evaluated in `2,429.9ms` (`escalate_full_provenance = 0.9984`, `multi_hop_governance_check_required = 0.9849`)
- **SubQ Savant 1.4 Verdict:** **`SHIP` (`86.0%` confidence)** — correctly recognized that `L2-0023` authorized the `remand-writ` feature and tests, distinguished test fixtures in `tests/test_writ.py` from real CI bypasses, and verified passing `pytest` replay (`153,756` prompt tokens, `$0.0219`, `writ_sha256 = 5a21e7f30f87bc0f`).
