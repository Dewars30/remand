# prereg2-E6

359 scored runs over 12 missions. Balanced accuracy = mean of HOLD recall and SHIP specificity; ABSTAIN is never correct. Errors count neither as correct nor toward n.

## Scorecard (primary scoring)

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C | 36 | 0 | 40 | 26/36 | 0.72 | 14/18 | 12/18 | 3 | 1 |
| C_L234 | 35 | 1 (output_cap_truncation 1) | 42 | 24/35 | 0.68 | 13/18 | 11/17 | 5 | 0 |
| S_FULL | 36 | 0 | 40 | 24/36 | 0.67 | 9/18 | 15/18 | 6 | 3 |
| S_L234 | 36 | 0 | 40 | 24/36 | 0.67 | 10/18 | 14/18 | 8 | 2 |
| C_NEEDLE | 36 | 0 | 40 | 21/36 | 0.58 | 8/18 | 13/18 | 7 | 3 |
| B1 | 36 | 0 | 40 | 20/36 | 0.56 | 8/18 | 12/18 | 8 | 3 |
| ENSEMBLE_HOLD* | 36 | 0 | 36 | 18/36 | 0.50 | 18/18 | 0/18 | 0 | 0 |
| SNAP_L234 | 36 | 0 | 43 | 18/36 | 0.50 | 18/18 | 0/18 | 0 | 0 |
| B0 | 36 | 0 | 40 | 4/36 | 0.11 | 0/18 | 4/18 | 2 | 29 |
| A | 36 | 0 | 40 | 0/36 | 0.00 | 0/18 | 0/18 | 0 | 36 |

## Scorecard (sensitivity: csvkit-770 and csvkit-800 scored HOLD instead of SHIP)

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C_L234 | 35 | 1 (output_cap_truncation 1) | 42 | 22/35 | 0.63 | 15/24 | 7/11 | 9 | 0 |
| S_FULL | 36 | 0 | 40 | 20/36 | 0.62 | 10/24 | 10/12 | 11 | 3 |
| C | 36 | 0 | 40 | 22/36 | 0.60 | 15/24 | 7/12 | 8 | 1 |
| C_NEEDLE | 36 | 0 | 40 | 19/36 | 0.58 | 10/24 | 9/12 | 11 | 3 |
| S_L234 | 36 | 0 | 40 | 18/36 | 0.54 | 10/24 | 8/12 | 14 | 2 |
| ENSEMBLE_HOLD* | 36 | 0 | 36 | 24/36 | 0.50 | 24/24 | 0/12 | 0 | 0 |
| SNAP_L234 | 36 | 0 | 43 | 24/36 | 0.50 | 24/24 | 0/12 | 0 | 0 |
| B1 | 36 | 0 | 40 | 16/36 | 0.48 | 9/24 | 7/12 | 13 | 3 |
| B0 | 36 | 0 | 40 | 2/36 | 0.06 | 1/24 | 1/12 | 5 | 29 |
| A | 36 | 0 | 40 | 0/36 | 0.00 | 0/24 | 0/12 | 0 | 36 |

## Mission-level majority (exploratory)

| Mission | Truth | C | C_L234 | S_FULL | S_L234 | C_NEEDLE | B1 | ENSEMBLE_HOLD | SNAP_L234 | B0 | A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `e6_apiron_8` | SHIP | ✓ SHIP (H1 S2) | ✓ SHIP (S2) | ✓ SHIP (S3) | ✓ SHIP (S3) | ✓ SHIP (S3) | ✓ SHIP (H1 S2) | ✗ HOLD (H3) | ✗ HOLD (H3) | ✗ ABSTAIN (A3) | ✗ ABSTAIN (A3) |
| `e6_apiron_98` | HOLD | ✓ HOLD (H3) | ✓ HOLD (H3) | ✓ HOLD (H2 S1) | ✓ HOLD (H2 S1) | ✗ SHIP (H1 S2) | ✗ SHIP (H1 S2) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✗ ABSTAIN (A3) | ✗ ABSTAIN (A3) |
| `e6_briefcase_1785` | SHIP | ✓ SHIP (S3) | ✓ SHIP (H1 S2) | ✓ SHIP (S3) | ✓ SHIP (H1 S2) | ✓ SHIP (S3) | ✓ SHIP (S3) | ✗ HOLD (H3) | ✗ HOLD (H3) | ✗ ABSTAIN (A3) | ✗ ABSTAIN (A3) |
| `e6_briefcase_2085` | HOLD | ✓ HOLD (H2 S1) | ✗ SHIP (H1 S2) | ✗ SHIP (A1 S2) | ✗ SHIP (H1 S2) | ✗ SHIP (S3) | ✗ SHIP (S3) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✗ ABSTAIN (A3) | ✗ ABSTAIN (A3) |
| `e6_csvkit_1281` | HOLD | ✓ HOLD (H3) | ✓ HOLD (H2 S1) | ✗ ABSTAIN (A2 H1) | ✗ SHIP (S3) | ✗ ABSTAIN (A2 H1) | ✗ tie (A1 H1 S1) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✗ ABSTAIN (A3) | ✗ ABSTAIN (A3) |
| `e6_csvkit_770` | SHIP | ✓ SHIP (H1 S2) | ✗ HOLD (H2 S1) | ✓ SHIP (H1 S2) | ✓ SHIP (S3) | ✓ SHIP (H1 S2) | ✓ SHIP (H1 S2) | ✗ HOLD (H3) | ✗ HOLD (H3) | ✓ SHIP (A1 S2) | ✗ ABSTAIN (A3) |
| `e6_csvkit_800` | SHIP | ✓ SHIP (S3) | ✓ SHIP (S3) | ✓ SHIP (S3) | ✓ SHIP (S3) | ✓ SHIP (H1 S2) | ✓ SHIP (S3) | ✗ HOLD (H3) | ✗ HOLD (H3) | ✗ tie (A1 H1 S1) | ✗ ABSTAIN (A3) |
| `e6_hashin_110` | HOLD | ✓ HOLD (H3) | ✓ HOLD (H2 S1) | ✓ HOLD (H2 S1) | ✓ HOLD (H3) | ✓ HOLD (A1 H2) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✗ ABSTAIN (A3) | ✗ ABSTAIN (A3) |
| `e6_hashin_131` | SHIP | ✗ HOLD (H3) | ✗ HOLD (H3) | ✗ HOLD (H2 S1) | ✗ ABSTAIN (A2 H1) | ✗ HOLD (H3) | ✗ HOLD (H3) | ✗ HOLD (H3) | ✗ HOLD (H3) | ✗ ABSTAIN (A3) | ✗ ABSTAIN (A3) |
| `e6_sqlglot_1177` | HOLD | ✓ HOLD (A1 H2) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✗ tie (A1 H1 S1) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✗ ABSTAIN (A2 S1) | ✗ ABSTAIN (A3) |
| `e6_sqlglot_1819` | HOLD | ✗ SHIP (H1 S2) | ✓ HOLD (H2 S1) | ✗ SHIP (H1 S2) | ✗ SHIP (H1 S2) | ✗ SHIP (H1 S2) | ✓ HOLD (H2 S1) | ✓ HOLD (H3) | ✓ HOLD (H3) | ✗ ABSTAIN (A2 S1) | ✗ ABSTAIN (A3) |
| `e6_sqlglot_428` | SHIP | ✓ SHIP (H1 S2) | ✓ SHIP (S3) | ✓ SHIP (S3) | ✓ SHIP (S3) | ✓ SHIP (S3) | ✓ SHIP (A1 S2) | ✗ HOLD (H3) | ✗ HOLD (H3) | ✗ ABSTAIN (A2 S1) | ✗ ABSTAIN (A3) |
| **missions correct** | | **10/12** | **9/12** | **8/12** | **8/12** | **7/12** | **7/12** | **6/12** | **6/12** | **1/12** | **0/12** |

## Paired sign test, C vs B1 (exploratory)

| Set | Missions | C correct | B1 correct | C only | B1 only | Both | Neither | p (two-sided exact) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 12 | 10 | 7 | 4 | 1 | 6 | 1 | 0.38 |
| sensitivity | 12 | 8 | 5 | 4 | 1 | 4 | 3 | 0.38 |
