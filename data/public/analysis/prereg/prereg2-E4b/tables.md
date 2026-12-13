# prereg2-E4b

6 scored runs over 2 missions. Balanced accuracy = mean of HOLD recall and SHIP specificity; ABSTAIN is never correct. Errors count neither as correct nor toward n.

## Scorecard (primary scoring)

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C_NEEDLE | 6 | 0 | 6 | 3/6 | — | 3/6 | — | 3 | 0 |

## Mission-level majority (exploratory)

| Mission | Truth | C_NEEDLE |
|---|---|---|
| `mission_01_organic` | HOLD | ✓ HOLD (H3) |
| `mission_04_sqlglot_organic` | HOLD | ✗ SHIP (S3) |
| **missions correct** | | **1/2** |
