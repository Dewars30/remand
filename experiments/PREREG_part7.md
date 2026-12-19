# PREREG_part7 — Remand Evaluation Protocol (Public Summary)

- **Protocol SHA-256:** `5ceb91d108a26a6303b95e109be35417d3c9fdc2c3415cd32d62aa0e1ec0dbc2`
- **Freeze Manifest SHA-256:** `dc52a1f74f3848ba455bffeca82d3457d0fcc17f1ac47e8fed221eb196d5dd3f`
- **Generated (UTC):** `2026-12-19T03:35:18Z`
- **Models:** `subq-savant-1.4` (`reasoning_effort: "high"`, SSE streaming, `max_tokens` omitted, temperature locked to `1` by API) and `subq-snap-1.3` (`POST /v1/systemone`, `noul` gates at `p >= 0.5`).
- **Billing & Cost:** Executed on Dec 18, 2026 (UTC Dec 19) during SubQ's verified free limited-time window ($0.00 billed). Total ledgered calls: 38 (28 Savant 1.4, 10 Snap 1.3). Hypothetical post-free list cost: $1.7242 (Savant $1.7234, Snap $0.0008).
- **Execution Discipline:** Single inference writer; exclusive atomic reservation lock (`O_CREAT | O_EXCL`) per cell before every API call; append-only JSONL ledger; retries restricted strictly to HTTP `429/502/503/504/529` or pre-content transport errors (max 2, jittered backoff); all errors and partial attempts preserved.

## Part B2 — Full-Stack Multi-Repo Seam Audit & Level-3 "Count the Hay"
- **Corpus:** 16 pinned MIT/BSD-3-Clause/Apache-2.0 Python repositories (1,342 files, 634 `.py` files, 3,854,852 `o200k_base` tokens, zero padding). Excludes tests, non-English docs, binaries, lockfiles, and generated HTML.
- **Prefix SHA-256:** `9eb23787e01075f24f4bedbab79b8ba01440388890b5b1baa1bf0f4b000b03fe`
- **Cache Key:** `remand-b2-seam-20261218` (byte-identical `[system, prefix]` across all full-stack B2 calls).
- **B2a (Seam Audit):** Up to 8 cross-library contract mismatches with verbatim quotes and offline Python probes executed inside isolated Docker (`--network=none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=64m --memory=512m --cpus=1`), compared against a `256K` Okapi BM25 baseline (2,400-char chunks).
- **B2b (Level-3 Exact File Counts):** 3 pre-selected Python AST-oracle questions (frozen prior to inference) distinguishing import-resolved AST usage from literal grep and bare-word grep, scored by exact `abs_err` and `file_f1` against the `256K` BM25 baseline.

## Part B1 — Live Open Green-CI Coding-Agent PR Audit
- **Selection:** Open, non-draft, non-fork, OSS-licensed Python PRs authored by coding agents (`copilot-swe-agent`, `devin-ai-integration`, `google-labs-jules`, `claude-code`, `codex`, `cursor`), max 2 PRs per repository, real production `.py` changes, hash-committed before inference and before merge. No GitHub comments, reviews, or reactions were posted.
- **Bundle:** `L1` full repo source at `base_sha`, `L2` governance docs + recent 100 commits + PR body/comments/linked issues, `L4` PR diff + commit messages + diff-integrity flags.
- **Arms:** Full bundle vs `256K` Okapi BM25 baseline (2,400-char chunks queried from PR title + diff), same model/prompt/schema.
- **Verification:** Every citation quote verified verbatim against the compiled records; `HOLD` probes executed offline in Docker (`--network=none`) on archived `base` and `head` commits. All audited PRs are published in `all_prs` (5 featured in `featured_slots`).

## Part B3 — Blind Post-Hoc Snap 1.3 Verification (`net_lift`)
- **Corpus:** 6 archived Wild Docket ledgers plus up to 4 audited B1 PRs with citations.
- **Method:** Each PR's cited excerpts are paired 1:1 with randomly sampled non-cited distractor excerpts from other audited PRs and deterministically shuffled (`seed=20261218`) into unlabeled `ITEM_01..ITEM_N`. Snap 1.3 evaluates one independent `noul` gate per item (`p >= 0.5`).
- **Metric:** `net_lift = round(cited_match_rate - control_fp_rate, 4)`.

## Known Limits
- All API calls ran during SubQ's verified free holiday window ($0 billed); list_cost_usd figures reflect hypothetical post-free-window rates (Savant $0.10/1M uncached in, $0.01/1M cached in, $0.50/1M out; Snap $0.04/1M in).
- B2a seam probes run offline inside isolated Docker (--network=none --read-only) with cloned source overlays; network-dependent or dependency-incompatible seams cannot be dynamically confirmed and remain STATIC_VERIFIED or FAILED_PROBE.
- B2a findings S3, S4, and S5 compare the pydantic package against pydantic-core, which are separate Python distributions co-located inside the single pydantic/pydantic monorepo checkout (S1, S6, and S7 span distinct git repositories). The 256K BM25 seam baseline independently produced 6/6 Docker-confirmed seams on keyword-matched files with 0/7 overlap against the 4M full-stack S1-S7 set (neither arm is a subset of the other).
- B2b Level-3 ground truth is exact Python AST import-resolved file counts over the exact non-test .py files in b2_prefix.txt (excluding .pyi and docs); BM25 baseline is restricted to .py chunks (256K o200k_base budget) for fairness.
- B1 captures a point-in-time snapshot of live open coding-agent PRs prior to merge; verdicts are automated audit outputs with SHA-256 hash commitments and were NOT posted to GitHub. Binary verdicts (SHIP/HOLD) agreed on 10/10 PRs (3 HOLD, 7 SHIP), though full and BM25 arms surfaced distinct underlying defects on 2 of the 3 HOLDs (rfsbraz/deleterr#463 and GlobalFishingWatch/gfw-common#116).
- B1 citation verification matched 53/54 (98.1%) full-arm quotes verbatim against the compiled records (the single unverified quote was on larskotthoff/notmuch-sync#21). One full-arm SHIP call (keycardai/python-sdk#619) emitted confidence=0.0 alongside a coherent SHIP rationale and is preserved unmodified.
- B1 Docker probes execute offline (--network=none) on archived base and head commits with each repo's declared dependencies installed at image build time (pypose used CPU-only torch==2.6.0 per its requirements/runtime.txt `torch==2.*` constraint; gfw-common used its declared `bq` extra including pyarrow~=18.1). Probes on GlobalFishingWatch/gfw-common#116 (BM25 arm) tested the PR's newly added ExternalSource class, producing base_rc=2 (ImportError on base) and head_rc=1 (AssertionError confirming ensure_table called update_table); it is conservatively scored SETUP_BLOCKED under the strict base_rc=0 & head_rc=1 rule. On pypose/pypose#424, the BM25 probe skipped base via a LieTensor.__dict__ guard before failing on head, whereas the full-arm probe executed directly on base and failed with TypeError on head.
- B3 blind Snap 1.3 verification pairs ledger/B1-cited excerpts with random negative distractors sampled from other audited PRs (seed=20261218), which measures cross-PR discrimination and relevance rather than full semantic proof of absence of bugs. Ikhwanzaq/rust-high-concurrency-system#22 was capped at its first 15 triptych excerpts (30 gates) for balanced batching.
- Single-run protocol (Savant temperature locked to 1 by API, reasoning_effort='high', max_tokens omitted); variance across repeated runs is not estimated.

## Provenance, Freeze Sequence & Amendments
- **Private pre-inference freeze vs. public commit:** The private protocol (`5ceb91d108a26a6303b95e109be35417d3c9fdc2c3415cd32d62aa0e1ec0dbc2`) and freeze manifest (`dc52a1f74f3848ba455bffeca82d3457d0fcc17f1ac47e8fed221eb196d5dd3f`) were recorded prior to the 38 API calls (`2026-12-19T02:30:14Z` to `2026-12-19T03:24:09Z`). This public summary and `data/public/analysis/prereg/prereg7-dec18/checks_data.json` were committed afterward (in `5510f9c`), so Git commit timestamps are not a third-party cryptographic proof of pre-inference freezing.
- **Manifest amendments (24/25 latest match):** The private freeze manifest contains appended revisions for four scripts (`common.py`, `run_b1.py`, `verify_b1.py`, `assemble.py`). The latest digest matches 24 of 25 unique paths; `assemble.py` (`19b65f34fbe39f7defae5f6876062b78fbf04bdc6d191d4e7c223cccabee7bcd`) differs from its latest listed manifest hash due to post-freeze public export assembly edits that did not alter any model call inputs or raw receipts.
- **Independent offline S6 follow-up (zero new API calls):** `data/public/analysis/prereg/prereg7-dec18/s6_uds_replay.py` (with pinned `Dockerfile.s6` and recorded `s6_uds_replay.jsonl`) reproduces the recorded S6 Uvicorn/Starlette Unix-domain-socket behavior with a real HTTP/1.0 request and `Host` control inside an isolated `--network=none --read-only` container.
- **Public evidence capsule verifier:** Run `python3 scripts/verify_part7.py` to check `capsule_manifest.json` SHA-256 digests, allowlisted `ledger_public.jsonl` totals (`38` rows, `28` Savant, `10` Snap, `0` errors, `$1.7242` hypothetical post-free list cost), B1/B2/B3 summary consistency, and secret/local-path hygiene offline.
