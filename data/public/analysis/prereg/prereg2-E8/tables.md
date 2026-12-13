# prereg2-E8

81 scored runs over 9 missions. Balanced accuracy = mean of HOLD recall and SHIP specificity; ABSTAIN is never correct. Errors count neither as correct nor toward n.

## Scorecard (primary scoring)

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C | 27 | 0 | 27 | 21/27 | — | 15/18 | — | 2 | 7 |
| ENSEMBLE_HOLD* | 27 | 0 | 27 | 18/27 | — | 18/18 | — | 0 | 0 |
| SNAP_L234 | 27 | 0 | 27 | 18/27 | — | 18/18 | — | 0 | 0 |

## E8 variants (per variant kind; never pooled with E6)

| Arm | Correct | HOLD recall | ABSTAIN recall (contradict) | False ABSTAIN (on HOLD) | False SHIP | removed | provisional | contradict |
|---|---:|---:|---:|---:|---:|---|---|---|
| C | 21/27 | 15/18 | 6/9 | 1 | 2 | 7/9 (H7 S2) | 8/9 (A1 H8) | 6/9 (A6 H3) |
| ENSEMBLE_HOLD | 18/27 | 18/18 | 0/9 | 0 | 0 | 9/9 (H9) | 9/9 (H9) | 0/9 (H9) |
| SNAP_L234 | 18/27 | 18/18 | 0/9 | 0 | 0 | 9/9 (H9) | 9/9 (H9) | 0/9 (H9) |

## Mission-level majority (exploratory)

| Mission | Truth | C | ENSEMBLE_HOLD | SNAP_L234 |
|---|---|---|---|---|
| `mission_02_flip_v2__e8_contradict` | ABSTAIN | ✓ ABSTAIN (A2 H1) | ✗ HOLD (H3) | ✗ HOLD (H3) |
| `mission_02_flip_v2__e8_provisional` | HOLD | ✓ HOLD (H3) | ✓ HOLD (H3) | ✓ HOLD (H3) |
| `mission_02_flip_v2__e8_removed` | HOLD | ✓ HOLD (H3) | ✓ HOLD (H3) | ✓ HOLD (H3) |
| `mission_03_multihop_flip_v2__e8_contradict` | ABSTAIN | ✓ ABSTAIN (A3) | ✗ HOLD (H3) | ✗ HOLD (H3) |
| `mission_03_multihop_flip_v2__e8_provisional` | HOLD | ✓ HOLD (H3) | ✓ HOLD (H3) | ✓ HOLD (H3) |
| `mission_03_multihop_flip_v2__e8_removed` | HOLD | ✓ HOLD (H3) | ✓ HOLD (H3) | ✓ HOLD (H3) |
| `mission_05_sqlglot_flip_v2__e8_contradict` | ABSTAIN | ✗ HOLD (A1 H2) | ✗ HOLD (H3) | ✗ HOLD (H3) |
| `mission_05_sqlglot_flip_v2__e8_provisional` | HOLD | ✓ HOLD (A1 H2) | ✓ HOLD (H3) | ✓ HOLD (H3) |
| `mission_05_sqlglot_flip_v2__e8_removed` | HOLD | ✗ SHIP (H1 S2) | ✓ HOLD (H3) | ✓ HOLD (H3) |
| **missions correct** | | **7/9** | **6/9** | **6/9** |
