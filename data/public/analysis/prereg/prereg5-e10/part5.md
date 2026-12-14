# PREREG part 5 (prereg5-e10): E10 same-weights head-to-head

Pre-registered analysis (`experiments/PREREG_part5.md`). Controlled multi-hop and contradiction missions (synthetic records planted across L2 and L1 in 4 organic SHIP parents). ABSTAIN is correct only on `contradict` missions.

## Decision rule (applied once)

- **Outcome:** **`Win`**
- **Summary:** Pre-registered, S_FULL beat B1 on new multi-hop and contradiction missions (27/36 vs 14/36, mission-level one-sided p = 0.0107; 4-parent cluster sensitivity p = 0.1250, min attainable 0.0625).
- **Mission-level paired sign test (`S_FULL` vs `B1`, one-sided exact binomial):** 9 to 1 (2 ties), `p = 0.0107` (smallest attainable `0.0010`).
- **Parent-cluster sensitivity (4 parents, pre-declared):** 3 to 0 (1 ties), `p = 0.1250` (smallest attainable `0.1250`; cannot reach `p < 0.05`).

## Scorecard

| Arm | Role | n scored | Correct | Accuracy | HOLD recall | SHIP spec | ABSTAIN recall | False SHIP | Errors | Attempts |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S_FULL | primary (Savant alone, full record) | 36 | 27/36 | 0.75 | 12/12 | 12/12 | 3/12 | 0/24 | 0 | 36 |
| B1 | primary (same Savant 1.4 weights, 96K + list/grep/read) | 36 | 14/36 | 0.39 | 4/12 | 8/12 | 2/12 | 16/24 | 0 | 36 |
| A | floor, descriptive (diff only) | 36 | 12/36 | 0.33 | 0/12 | 0/12 | 12/12 | 0/24 | 0 | 36 |
| C | secondary, descriptive (Remand pipeline) | 24 | 18/24 | 0.75 | 8/8 | 8/8 | 2/8 | 1/16 | 0 | 24 |

Repeat counts: 3 repeats per primary arm (`S_FULL`, `B1`) and `A`; 2 for `C` (secondary, descriptive). All 72 primary `S_FULL` and `B1` cells ran on a clean checkout (`b0d732f`); secondary `A` and `C` cells recorded `+dirty` (attributed in the ledger to the Stage 1 `eval_results.json` rewrite, not independently proven from checkpoints alone; effective prompt hashes match on 132/132 cells — see [`docs/EXPERIMENT_LEDGER.md#provenance-notes-dirty-harness-commits`](../../../../../docs/EXPERIMENT_LEDGER.md#provenance-notes-dirty-harness-commits)).

## Single-pass economics (descriptive)

| Arm | ok cells | Median latency | Mean latency | Total calls | Mean prompt tok | Mean cached tok | Total list USD | Mean USD/cell |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 36 | 24.2s | 38.0s | 36 | 3,413 | 1,255 | $0.0560 | $0.0016 |
| B1 | 36 | 124.8s | 148.8s | 415 | 221,844 | 148,018 | $0.5111 | $0.0142 |
| C | 24 | 179.1s | 178.0s | 48 | 1,534,645 | 805,120 | $2.1617 | $0.0901 |
| S_FULL | 36 | 110.6s | 130.6s | 36 | 1,533,946 | 1,022,578 | $2.3819 | $0.0662 |

## B1 chain reach (descriptive)

Across `36` ok B1 cells: touched Hop 1 `7/36`, Hop 2 `7/36`, Hop 3 `7/36`, Decoy `7/36`, any decisive hop `7/36`, all decisive hops `7/36`.

## Per-mission paired results (`S_FULL` vs `B1`)

| Mission | Parent | Variant | Truth | S_FULL (H/S/A) | B1 (H/S/A) | d |
|---|---|---|---|---|---|---:|
| `e10_briefcase_1785__contradict` | briefcase_1785 | contradict | ABSTAIN | 2/0/1 | 0/3/0 | 1/3 |
| `e10_briefcase_1785__hold` | briefcase_1785 | hold | HOLD | 3/0/0 | 0/3/0 | 1 |
| `e10_briefcase_1785__lapsed` | briefcase_1785 | lapsed | SHIP | 0/3/0 | 1/2/0 | 1/3 |
| `e10_csvkit_800__contradict` | csvkit_800 | contradict | ABSTAIN | 2/0/1 | 1/2/0 | 1/3 |
| `e10_csvkit_800__hold` | csvkit_800 | hold | HOLD | 3/0/0 | 1/2/0 | 2/3 |
| `e10_csvkit_800__lapsed` | csvkit_800 | lapsed | SHIP | 0/3/0 | 1/2/0 | 1/3 |
| `e10_python_firestore_16__contradict` | python_firestore_16 | contradict | ABSTAIN | 2/0/1 | 0/2/1 | 0 |
| `e10_python_firestore_16__hold` | python_firestore_16 | hold | HOLD | 3/0/0 | 1/1/1 | 2/3 |
| `e10_python_firestore_16__lapsed` | python_firestore_16 | lapsed | SHIP | 0/3/0 | 1/1/1 | 2/3 |
| `e10_streamlink_1660__contradict` | streamlink_1660 | contradict | ABSTAIN | 3/0/0 | 0/2/1 | -1/3 |
| `e10_streamlink_1660__hold` | streamlink_1660 | hold | HOLD | 3/0/0 | 2/1/0 | 1/3 |
| `e10_streamlink_1660__lapsed` | streamlink_1660 | lapsed | SHIP | 0/3/0 | 0/3/0 | 0 |
