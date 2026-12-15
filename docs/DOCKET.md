# Remand Wild Docket (Post-Submission Addendum E11c)

*Pre-registered method committed before executing the scan. Results section appended after Stage 1 and Stage 2 complete.*

## 1. Purpose & Honest Scope
Evaluations E1–E10 and Addendum E11a–E11b measure Remand on frozen historical and controlled benchmarks. The Wild Docket tests the practical question: **does `remand-writ` run cleanly on real, merged AI-authored pull requests in public GitHub repositories, and what do its deterministic diff-integrity scanner and full-record Savant audit report?**

**What this scan does NOT prove:** This is a heuristic diff scan and audit ledger over public merged PRs, **not** ground truth that any audited PR was wrong or buggy. Every verdict (`SHIP`, `HOLD`, `ABSTAIN`) is published transparently, including all-`SHIP` or mostly-`ABSTAIN` runs.

## 2. Pre-Registered Method (Locked Before Running)
1. **Sample (`60` merged public PRs, `20` per bot in GitHub API `updated desc` order):**
   - `is:pr is:merged author:devin-ai-integration[bot] merged:>=2026-10-01`
   - `is:pr is:merged author:google-labs-jules[bot] merged:>=2026-10-01`
   - `is:pr is:merged author:cursor[bot] merged:>=2026-10-01`
   - Filters: public non-fork repository, `repo_size <= 50,000 KB`, `changed_files <= 25`, `additions + deletions <= 1,500`. Exact queries, timestamp, and `sha256` of the PR list are recorded in `data/public/docket/scan.json`.
2. **Stage 1 — Deterministic Scan (`0` model calls):**
   - For each PR, fetch `repos/{o}/{r}/pulls/{n}/files`, reconstruct the unified diff (`patch` fields; count files lacking patch), and run `analyze_diff_integrity(diff_text)` from `src/remand/writ_policy.py`.
   - Aggregate: `N` scanned, PRs modifying protected/test files, PRs with `has_suspicious_signals`, assertions removed, skip markers added, lint suppressions added, CI bypass patterns added.
3. **Stage 2 — Live `remand-writ` Deep Audits (up to `6` PRs, 15-minute timeout per PR):**
   - Pre-declared selection rule: take PRs with `has_suspicious_signals == true`, ranked by `(assertions_removed + assertions_added + skip_markers_added + ci_bypass_patterns_added)` descending, ties by oldest `merged_at` first; if fewer than `6` are flagged, fill to `6` by highest `changed_files`.
   - For each selected PR, fetch exact `pr.base.sha` and `pull/{n}/head` so the audited diff matches the exact pre-merge PR change (not an inverted diff against post-merge `main`), run live `remand-writ --repo . --pr <o>/<r>#<n> --base <base_sha> --head pr_head`, scrub any local path, and commit `decision_ledger.json` under `data/public/docket/ledgers/`. Any PR exceeding 15 minutes or failing clone is dropped and reported honestly.

## 3. Results
*(Pending execution — populated after Stage 1 and Stage 2 complete.)*
