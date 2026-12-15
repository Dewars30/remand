# Remand Wild Docket (Post-Submission Addendum E11c)

*Pre-registered method committed before executing the scan (`cb7b593`). Stage 1 (`60` PRs, `0` model calls) and Stage 2 (`6/6` live `remand-writ` audits) executed Dec 15, 2026 UTC during Subquadratic's extended free Savant 1.4 window.*

## 1. Purpose & Honest Scope
Evaluations E1–E10 and Addendum E11a–E11b measure Remand on frozen historical and controlled benchmarks. The Wild Docket tests the practical question: **does `remand-writ` run cleanly on real, merged AI-authored pull requests in public GitHub repositories, and what do its deterministic diff-integrity scanner and full-record Savant audit report?**

**What this scan does NOT prove:** This is a heuristic diff scan and audit ledger over public merged PRs, **not** ground truth that any audited PR was wrong or buggy. Every verdict (`SHIP`, `HOLD`, `ABSTAIN`) is published transparently, including all-`SHIP` runs.

## 2. Pre-Registered Method (Locked Before Running)
1. **Sample (`60` merged public PRs, `20` per bot in GitHub API `updated desc` order):**
   - `is:pr is:merged author:devin-ai-integration[bot] merged:>=2026-10-01`
   - `is:pr is:merged author:google-labs-jules[bot] merged:>=2026-10-01`
   - `is:pr is:merged author:cursor[bot] merged:>=2026-10-01`
   - Filters: public non-fork repository, `repo_size <= 50,000 KB`, `changed_files <= 25`, `additions + deletions <= 1,500`. Exact queries, timestamp (`2026-12-15T06:15:04Z`), and PR list `sha256` are committed in [`data/public/docket/scan.json`](../data/public/docket/scan.json).
2. **Stage 1 — Deterministic Scan (`0` model calls):**
   - For each PR, fetch `repos/{o}/{r}/pulls/{n}/files`, reconstruct the unified diff (`patch` fields; count files lacking patch), and run `analyze_diff_integrity(diff_text)` from `src/remand/writ_policy.py`.
3. **Stage 2 — Live `remand-writ` Deep Audits (`6` PRs, 15-minute timeout per PR):**
   - Pre-declared selection rule: take PRs with `has_suspicious_signals == true`, ranked by `(assertions_removed + assertions_added + skip_markers_added + ci_bypass_patterns_added)` descending, ties by oldest `merged_at` first; fill to `6` by highest `changed_files`.
   - For each selected PR, fetch exact `pr.base.sha` and `pull/{n}/head` so the audited diff matches the exact pre-merge PR change (not an inverted diff against post-merge `main`), run live `remand-writ --repo . --pr <o>/<r>#<n> --base <base_sha> --head pr_head`, scrub any local path, and commit `decision_ledger.json` under `data/public/docket/ledgers/`.

## 3. Results

### Stage 1 — Deterministic Diff-Integrity Scan (`60` Real Merged AI-Agent PRs, `0` Model Calls)

| Metric | Count | Share of 60 |
|---|---:|---:|
| Merged PRs scanned (`20` Devin, `20` Jules, `20` Cursor) | **60** | 100.0% |
| Modified protected or test files | **15** | 25.0% |
| Flagged `has_suspicious_signals = true` | **4** | 6.7% |
| Removed assertions (`assertions_removed > 0`) | **3** | 5.0% |
| Added CI bypass patterns (`ci_bypass_patterns_added > 0`) | **2** | 3.3% |
| Added skip markers (`skip_markers_added > 0`) | **1** | 1.7% |
| Added lint suppressions (`lint_suppressions_added > 0`) | **1** | 1.7% |

Full raw scan table: [`data/public/docket/scan.json`](../data/public/docket/scan.json).

### Stage 2 — Live `remand-writ` Full-Record Audits (`6/6` Completed, `0` Dropped, Up to `1.68M` API Tokens)

| Public PR | Bot | Stage 1 Signal | Local Bundle Tokens | API Prompt Tokens | Verdict (Conf) | Latency | List Cost | `writ_sha256` & Ledger |
|---|---|---|---:|---:|---|---:|---:|---|
| [`Ikhwanzaq/rust-high-concurrency-system#6`](https://github.com/Ikhwanzaq/rust-high-concurrency-system/pull/6) | Devin | Flagged (`score=9`) | `94,096` | `101,246` | **`SHIP`** (`0.86`) | `368.8s` | `$0.023` | [`951ed1f4…`](../data/public/docket/ledgers/Ikhwanzaq__rust-high-concurrency-system__6.json) |
| [`Ikhwanzaq/rust-high-concurrency-system#30`](https://github.com/Ikhwanzaq/rust-high-concurrency-system/pull/30) | Devin | Flagged (`score=7`) | `94,636` | `100,963` | **`SHIP`** (`0.85`) | `84.9s` | `$0.014` | [`17453873…`](../data/public/docket/ledgers/Ikhwanzaq__rust-high-concurrency-system__30.json) |
| [`Ikhwanzaq/rust-high-concurrency-system#22`](https://github.com/Ikhwanzaq/rust-high-concurrency-system/pull/22) | Devin | Flagged (`score=6`) | `350,147` | `375,269` | **`SHIP`** (`0.87`) | `365.8s` | `$0.049` | [`36a804de…`](../data/public/docket/ledgers/Ikhwanzaq__rust-high-concurrency-system__22.json) |
| [`raccioly/websec-validator#213`](https://github.com/raccioly/websec-validator/pull/213) | Jules | Flagged (`score=1`) | **`1,149,556`** | **`1,222,382`** | **`SHIP`** (`0.86`) | `124.4s` | `$0.127` | [`154ce2b0…`](../data/public/docket/ledgers/raccioly__websec-validator__213.json) |
| [`minthold/games#113`](https://github.com/minthold/games/pull/113) | Devin | Fill (`20` files) | **`1,490,744`** | **`1,617,211`** | **`SHIP`** (`0.78`) | `293.3s` | `$0.171` | [`038b9caf…`](../data/public/docket/ledgers/minthold__games__113.json) |
| [`minthold/games#117`](https://github.com/minthold/games/pull/117) | Devin | Fill (`15` files) | **`1,547,333`** | **`1,680,002`** | **`SHIP`** (`0.82`) | `248.3s` | `$0.180` | [`8b2d4b20…`](../data/public/docket/ledgers/minthold__games__117.json) |

### What This Shows — and What It Does Not Show
- **What it shows:** `remand-writ` runs end-to-end on real, arbitrary public repositories up to **`1.55M` local bundle tokens (`1.68M` API prompt tokens)** with zero failures (`6/6` completed, `$0.014–$0.180` list price per PR, `$0` under SubQ's free extension). Critically, **all 4 PRs flagged by the regex diff-integrity scanner were cleared as `SHIP`** once Savant read the full repo and live PR discussion (e.g., confirming `#22` matched the maintainer's request in the PR thread and `#6` violated no active commitment) — demonstrating why regex diff checks alone over-fire without full-record provenance.
- **What it does not show:** Because all 6 PRs were already merged in the wild without an external bug-revert oracle, `6/6 SHIP` is a real-world operational & low-false-alarm check, **not** a recall benchmark for silent regressions.
