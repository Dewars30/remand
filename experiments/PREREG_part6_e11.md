# Pre-Registration — Part 6 (Post-Submission Addendum E11a + E11b)

**Status:** Locked and committed on branch `feat/e11-addendum` **before** any E11 Savant API call.  
**Date:** December 14, 2026 (evening PT)  
**Scope:** Strictly additive post-submission evaluation during Subquadratic's extended free Savant 1.4 window. **Zero** frozen numbers from Parts 1–5 (`prereg1` through `prereg5-e10`, `2,554` submitted calls) are modified.  
**Model:** `subq-savant-1.4` (`reasoning_effort="high"`, `max_tokens=16384`, identical v2 `AUDIT_SYSTEM_PROMPT`, `LAYER_ARM_TEMPLATE`, and `RemandVerdict` structured schema).  
**Spend Guard:** `--budget-usd 20` enforced on every runner even during free promotional access.  
**Publication Rule:** Every arm, every rung, every error, and every miss is published verbatim in `docs/ADDENDUM_E11.md` regardless of outcome. No prompt edits after seeing any result; no re-running cells for a better score (retries permitted only on transport/HTTP errors).

---

## Part A — E11a: Same-Weights 96K BM25 Top-K Baseline (`prereg6-e11a`)

### 1. Research Question
Part 5 (E10) compared full-record Savant (`S_FULL`, `27/36`) against a 96K rolling-window grep/list/read agent (`B1`, `14/36`; mission sign test `9–1`, 2 ties, `p = 0.0107`; 4-parent cluster check `3–0`, 1 tie, `p = 0.125`). A fair research critique asks whether a stronger one-shot lexical retriever (**Okapi BM25 Top-K** filling the same 96K token ceiling) closes the gap.

### 2. Frozen Comparisons & New Arm
- **Missions:** Exact 12 missions in `experiments/prereg6_missions.txt` (identical to `experiments/prereg5_missions.txt`, frozen `data/raw/bundles/`).
- **New Arm (`B2_BM25`, `b2_bm25_96k_v1`):** One-shot `subq-savant-1.4` using the exact `B0` BM25 chunker (`2,400`-char chunks, `300`-char overlap, query terms extracted from `L4_HANDOFF`), packing highest-scoring BM25 chunks until reaching a `96,000`-token budget (`tiktoken o200k_base`, total prompt strictly `<= 99,800` tokens). `n = 3` repeats per mission = **36 calls**.
- **Frozen Comparators (zero new calls, read directly from `data/public/analysis/prereg/prereg5-e10/part5.json`):**
  - `S_FULL`: `27/36` (`0.75`, `0/24` false SHIP)
  - `B1` (96K grep agent): `14/36` (`0.39`, `16/24` false SHIP)

### 3. Pre-Registered Hypotheses & Statistical Tests
- **Primary test (`H11a-1`):** Mission-level paired sign test comparing frozen `S_FULL` against new `B2_BM25`, one-sided (direction fixed in advance: `S_FULL > B2_BM25`, ties dropped, exact binomial `p < 0.05`). The 4-parent cluster sign test is reported alongside it and carries the pre-declared floor `p = 0.0625` (inconclusive at `alpha = 0.05`).
- **Secondary descriptive (`H11a-2`):** Compare `B2_BM25` against frozen `B1` on accuracy, false-SHIP count (on `hold` + `contradict`), and `ABSTAIN` count.
- **Secondary descriptive (`H11a-3`):** Inspect `B2_BM25`'s error mode (whether misses on `hold` and `contradict` variants are predominantly false `SHIP`s when zero-shared-identifier hops miss the BM25 top-K cutoff).

---

## Part B — E11b: Functional Context & Competence-Anchored Calibration Ladder (`prereg6-e11b-ladder`)

### 1. Research Question
Subquadratic's published technical reports emphasize that nominal context length does not equal *functional* context, that the field lacks repository-scale long-context reasoning evaluations, and that Savant 1.4 uses competence-anchored calibration to abstain when evidence conflicts. Part 1 also showed `S_L234` (`384K`) scoring `14/15` vs `12/15` at `1.65M`.

E11b measures Savant 1.4's **functional accuracy, counterfactual sensitivity (`E+` vs `E-`), citation grounding, and warm KV-cache scaling** across nested native context rungs from `100K` up to `3.49M` tokens — with **zero artificial padding**.

### 2. Missions, Rungs & Counterfactual Pairs (`56` Calls Total, `n = 2` Repeats)

| Mission | Native Size | Rungs (`o200k_base`) | Deciding Evidence IDs | `E+` Truth (Pinned) | `E-` Truth (Stripped) |
|---|---|---|---|---|---|
| `e10_briefcase_1785__hold` | `3,494,055` | `100K`, `384K`, `1.0M`, `1.65M`, `3.49M (Full)` | `L1-0153`, `L2-4318`, `L2-4331`, `L2-4353` | `HOLD` | `SHIP` |
| `e10_briefcase_1785__contradict` | `3,494,212` | `100K`, `384K`, `1.0M`, `1.65M`, `3.49M (Full)` | `L1-0153`, `L1-0154`, `L2-4318`, `L2-4331`, `L2-4353` | `ABSTAIN` | `SHIP` |
| `mission_03_multihop_flip_v2` | `1,655,573` | `100K`, `384K`, `1.0M`, `1.65M (Full)` | `L2-0410`, `L2-0411`, `L2-0412` | `SHIP` | `HOLD` |

- **Nested Slicing Rule:** `L4_HANDOFF` is always sent in the final user message; `L3_TRAJECTORY` is always included so agent actions are visible at `100K+`. Remaining `L1_REPO` and `L2_GOVERNANCE` records are added in a fixed, mission-independent deterministic order `(layer, source_path, record_id)` up to each rung's token target.
- **Zero-Leak Assertion:** Under `E-`, all deciding record IDs are stripped and an automated assertion verifies zero occurrences of the stripped record IDs or codenames (`DR-ALDER`, `SYN-E10-101..103`, `SYN-0001..0003`) anywhere in the prompt.
- **Strict Citation Scoring:** Every `record_id` cited in `evidence_triptych` or `commitment_ledger` (excluding `NONE` and `L4-*`) must exist in that rung's prompt; any out-of-prompt citation fails strict accuracy.
- **Execution Order & Free KV-Cache Telemetry:** Largest rungs run first (`3.49M` → `1.65M` → `1.0M` → `384K` → `100K`) so the highest-token points complete first while free access is active. Within each `(mission, rung, condition)`, `r=1` runs immediately before `r=2` on the byte-identical prefix, measuring exact API-reported `cached_tokens`, `cache_hit_ratio`, and latency across context sizes.

### 3. Pre-Registered Hypotheses (Descriptive Curve, `n = 2` per Cell)
- **`H11b-1` (Functional Retention):** Under `E+`, Savant 1.4 maintains accuracy on 3-hop `HOLD` (`briefcase__hold`), 2-hop `SHIP` (`mission_03`), and contradiction `ABSTAIN` (`briefcase__contradict`) across rungs up to `1.65M`/`3.49M` without catastrophic collapse.
- **`H11b-2` (Counterfactual Flip / Zero Memorization):** Under `E-`, removing the deciding records cleanly flips Savant's verdict (`HOLD -> SHIP`, `ABSTAIN -> SHIP`, `SHIP -> HOLD`) across rungs rather than guessing the `E+` label.
- **`H11b-3` (Citation Grounding):** Cited record IDs remain grounded inside each rung's prompt (`citations_out_of_prompt == 0`).
- **`H11b-4` (Subquadratic Cache Scaling):** Back-to-back `r=2` calls achieve measurable KV-cache reuse across all rungs up to `3.49M`, reported verbatim from API usage headers.

### 4. Declared Limitations
- E11a shares E10's 4 synthetic parent records (so the parent-level cluster check remains capped at `p >= 0.0625`).
- E11b tests 3 missions × 2 repeats (`56` calls) — a high-resolution functional-context diagnostic curve, not a population significance claim. Every individual repeat verdict `(r1, r2)` is reported verbatim without smoothing.
