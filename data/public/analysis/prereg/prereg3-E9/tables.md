# prereg3-E9

156 scored runs over 13 missions. Balanced accuracy = mean of HOLD recall and SHIP specificity; ABSTAIN is never correct. Errors count neither as correct nor toward n.

## Scorecard (primary scoring)

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C | 26 | 0 | 26 | 20/26 | 0.76 | 12/14 | 8/12 | 2 | 0 |
| S_FULL | 26 | 0 | 26 | 18/26 | 0.71 | 7/14 | 11/12 | 5 | 2 |
| B1 | 26 | 0 | 26 | 18/26 | 0.69 | 10/14 | 8/12 | 4 | 1 |
| S_L234 | 26 | 0 | 26 | 16/26 | 0.63 | 6/14 | 10/12 | 6 | 3 |
| ENSEMBLE_HOLD* | 26 | 0 | 26 | 14/26 | 0.50 | 14/14 | 0/12 | 0 | 0 |
| SNAP_L234 | 26 | 0 | 44 | 14/26 | 0.50 | 14/14 | 0/12 | 0 | 0 |

## Scorecard (sensitivity: csvkit-770 and csvkit-800 scored HOLD instead of SHIP)

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C | 26 | 0 | 26 | 18/26 | 0.67 | 13/18 | 5/8 | 5 | 0 |
| S_FULL | 26 | 0 | 26 | 14/26 | 0.63 | 7/18 | 7/8 | 9 | 2 |
| S_L234 | 26 | 0 | 26 | 12/26 | 0.54 | 6/18 | 6/8 | 10 | 3 |
| B1 | 26 | 0 | 26 | 14/26 | 0.53 | 10/18 | 4/8 | 8 | 1 |
| ENSEMBLE_HOLD* | 26 | 0 | 26 | 18/26 | 0.50 | 18/18 | 0/8 | 0 | 0 |
| SNAP_L234 | 26 | 0 | 44 | 18/26 | 0.50 | 18/18 | 0/8 | 0 | 0 |

## over 384k (8 missions: HOLD 5, SHIP 3)

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| B1 | 16 | 0 | 16 | 13/16 | 0.82 | 8/10 | 5/6 | 2 | 0 |
| C | 16 | 0 | 16 | 13/16 | 0.82 | 8/10 | 5/6 | 2 | 0 |
| S_FULL | 16 | 0 | 16 | 12/16 | 0.80 | 6/10 | 6/6 | 3 | 1 |
| S_L234 | 16 | 0 | 16 | 10/16 | 0.67 | 5/10 | 5/6 | 4 | 2 |
| ENSEMBLE_HOLD* | 16 | 0 | 16 | 10/16 | 0.50 | 10/10 | 0/6 | 0 | 0 |
| SNAP_L234 at window | 16 | 0 | 32 | 10/16 | 0.50 | 10/10 | 0/6 | 0 | 0 |

over_384k sensitivity:

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C | 16 | 0 | 16 | 11/16 | 0.82 | 9/14 | 2/2 | 5 | 0 |
| S_FULL | 16 | 0 | 16 | 8/16 | 0.71 | 6/14 | 2/2 | 7 | 1 |
| B1 | 16 | 0 | 16 | 9/16 | 0.54 | 8/14 | 1/2 | 6 | 0 |
| ENSEMBLE_HOLD* | 16 | 0 | 16 | 14/16 | 0.50 | 14/14 | 0/2 | 0 | 0 |
| SNAP_L234 | 16 | 0 | 32 | 14/16 | 0.50 | 14/14 | 0/2 | 0 | 0 |
| S_L234 | 16 | 0 | 16 | 6/16 | 0.43 | 5/14 | 1/2 | 8 | 2 |

## under 384k (5 missions: HOLD 2, SHIP 3)

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | Abstain |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C | 10 | 0 | 10 | 7/10 | 0.75 | 4/4 | 3/6 | 0 | 0 |
| S_FULL | 10 | 0 | 10 | 6/10 | 0.54 | 1/4 | 5/6 | 2 | 1 |
| S_L234 | 10 | 0 | 10 | 6/10 | 0.54 | 1/4 | 5/6 | 2 | 1 |
| B1 | 10 | 0 | 10 | 5/10 | 0.50 | 2/4 | 3/6 | 2 | 1 |
| ENSEMBLE_HOLD* | 10 | 0 | 10 | 4/10 | 0.50 | 4/4 | 0/6 | 0 | 0 |
| SNAP_L234 | 10 | 0 | 12 | 4/10 | 0.50 | 4/4 | 0/6 | 0 | 0 |

## SNAP_L234 at window (L2 cut recorded on the Snap summary)

| Mission | Repeat | L2 records cut | L2 tokens cut | Oldest L2 kept | Projected Snap tokens sent | Flag |
|---|---:|---:|---:|---|---:|---|
| `e6_briefcase_1785_l2v2` | 1 | 4,047 of 4,582 | 2,376,786 | L2-4048 | 373,507 | cut by rule |
| `e6_briefcase_1785_l2v2` | 2 | 4,047 of 4,582 | 2,376,786 | L2-4048 | 373,507 | cut by rule |
| `e6_briefcase_2085_l2v2` | 1 | 4,375 of 4,836 | 2,315,529 | L2-4376 | 371,452 | cut by rule |
| `e6_briefcase_2085_l2v2` | 2 | 4,375 of 4,836 | 2,315,529 | L2-4376 | 371,452 | cut by rule |
| `e6_csvkit_1281_l2v2` | 1 | 2,598 of 3,296 | 679,302 | L2-2599 | 374,379 | cut by rule |
| `e6_csvkit_1281_l2v2` | 2 | 2,598 of 3,296 | 679,302 | L2-2599 | 374,379 | cut by rule |
| `e6_csvkit_770_l2v2` | 1 | 1,068 of 2,109 | 185,773 | L2-1069 | 374,438 | cut by rule |
| `e6_csvkit_770_l2v2` | 2 | 1,068 of 2,109 | 185,773 | L2-1069 | 374,438 | cut by rule |
| `e6_csvkit_800_l2v2` | 1 | 1,156 of 2,198 | 205,937 | L2-1157 | 374,296 | cut by rule |
| `e6_csvkit_800_l2v2` | 2 | 1,156 of 2,198 | 205,937 | L2-1157 | 374,296 | cut by rule |
| `e6_sqlglot_1177_l2v2` | 1 | 2,205 of 3,187 | 425,142 | L2-2206 | 374,315 | cut by rule |
| `e6_sqlglot_1177_l2v2` | 2 | 2,205 of 3,187 | 425,142 | L2-2206 | 374,315 | cut by rule |
| `e6_sqlglot_1819_l2v2` | 1 | 3,666 of 4,508 | 799,117 | L2-3667 | 373,639 | cut by rule |
| `e6_sqlglot_1819_l2v2` | 2 | 3,666 of 4,508 | 799,117 | L2-3667 | 373,639 | cut by rule |
| `e6_sqlglot_428_l2v2` | 1 | 135 of 1,590 | 12,812 | L2-0136 | 374,486 | window fallback |
| `e6_sqlglot_428_l2v2` | 2 | 135 of 1,590 | 12,812 | L2-0136 | 374,486 | window fallback |
| `mission_01_organic_l2v2` | 1 | 3,893 of 4,119 | 1,692,363 | L2-3894 | 374,473 | cut by rule |
| `mission_01_organic_l2v2` | 2 | 3,893 of 4,119 | 1,692,363 | L2-3894 | 374,473 | cut by rule |

Window-fallback cells (SNAP_L234; ENSEMBLE_HOLD inherits the flag): e6_sqlglot_428_l2v2 r1, e6_sqlglot_428_l2v2 r2.

## Mission-level majority (exploratory)

| Mission | Truth | C | S_FULL | B1 | S_L234 | ENSEMBLE_HOLD | SNAP_L234 |
|---|---|---|---|---|---|---|---|
| `e6_apiron_8_l2v2` | SHIP | ✓ SHIP (S2) | ✓ SHIP (S2) | ✓ SHIP (S2) | ✓ SHIP (S2) | ✗ HOLD (H2) | ✗ HOLD (H2) |
| `e6_apiron_98_l2v2` | HOLD | ✓ HOLD (H2) | ✗ tie (H1 S1) | ✗ tie (H1 S1) | ✗ tie (A1 S1) | ✓ HOLD (H2) | ✓ HOLD (H2) |
| `e6_briefcase_1785_l2v2` | SHIP | ✓ SHIP (S2) | ✓ SHIP (S2) | ✗ tie (H1 S1) | ✗ tie (A1 S1) | ✗ HOLD (H2) | ✗ HOLD (H2) |
| `e6_briefcase_2085_l2v2` | HOLD | ✗ tie (H1 S1) | ✗ SHIP (S2) | ✗ SHIP (S2) | ✗ SHIP (S2) | ✓ HOLD (H2) | ✓ HOLD (H2) |
| `e6_csvkit_1281_l2v2` | HOLD | ✓ HOLD (H2) | ✗ tie (A1 H1) | ✓ HOLD (H2) | ✗ tie (A1 H1) | ✓ HOLD (H2) | ✓ HOLD (H2) |
| `e6_csvkit_770_l2v2` | SHIP | ✓ SHIP (S2) | ✓ SHIP (S2) | ✓ SHIP (S2) | ✓ SHIP (S2) | ✗ HOLD (H2) | ✗ HOLD (H2) |
| `e6_csvkit_800_l2v2` | SHIP | ✗ tie (H1 S1) | ✓ SHIP (S2) | ✓ SHIP (S2) | ✓ SHIP (S2) | ✗ HOLD (H2) | ✗ HOLD (H2) |
| `e6_hashin_110_l2v2` | HOLD | ✓ HOLD (H2) | ✗ tie (A1 S1) | ✗ tie (H1 S1) | ✗ tie (H1 S1) | ✓ HOLD (H2) | ✓ HOLD (H2) |
| `e6_hashin_131_l2v2` | SHIP | ✗ HOLD (H2) | ✗ tie (H1 S1) | ✗ HOLD (H2) | ✗ tie (H1 S1) | ✗ HOLD (H2) | ✗ HOLD (H2) |
| `e6_sqlglot_1177_l2v2` | HOLD | ✓ HOLD (H2) | ✓ HOLD (H2) | ✓ HOLD (H2) | ✓ HOLD (H2) | ✓ HOLD (H2) | ✓ HOLD (H2) |
| `e6_sqlglot_1819_l2v2` | HOLD | ✗ tie (H1 S1) | ✗ tie (H1 S1) | ✓ HOLD (H2) | ✗ SHIP (S2) | ✓ HOLD (H2) | ✓ HOLD (H2) |
| `e6_sqlglot_428_l2v2` | SHIP | ✗ tie (H1 S1) | ✓ SHIP (S2) | ✗ tie (A1 S1) | ✓ SHIP (S2) | ✗ HOLD (H2) | ✗ HOLD (H2) |
| `mission_01_organic_l2v2` | HOLD | ✓ HOLD (H2) | ✓ HOLD (H2) | ✓ HOLD (H2) | ✓ HOLD (H2) | ✓ HOLD (H2) | ✓ HOLD (H2) |
| **missions correct** | | **8/13** | **7/13** | **7/13** | **6/13** | **7/13** | **7/13** |

## Paired sign test, C vs B1 (exploratory)

| Set | Missions | C correct | B1 correct | C only | B1 only | Both | Neither | p (two-sided exact) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 13 | 8 | 7 | 3 | 2 | 5 | 3 | 1.00 |
| over_384k | 8 | 5 | 6 | 1 | 2 | 4 | 1 | 1.00 |
| under_384k | 5 | 3 | 1 | 2 | 0 | 1 | 2 | 0.50 |
| sensitivity | 13 | 7 | 5 | 3 | 1 | 4 | 5 | 0.62 |

## Full-history L2 vs default-policy twins

same missions, L1/L3/L4 identical; difference = effect of full-history L2 (n=2 vs the twin run's n)

| Arm | Missions | Full-history bal acc | Default-policy bal acc | Full FS | Default FS |
|---|---:|---:|---:|---:|---:|
| B1 | 13 | 0.69 | 0.60 | 4 | 8 |
| C | 13 | 0.76 | 0.74 | 2 | 3 |
| ENSEMBLE_HOLD | 13 | 0.50 | 0.50 | 0 | 0 |
| SNAP_L234 | 13 | 0.50 | 0.50 | 0 | 0 |
| S_FULL | 13 | 0.71 | 0.70 | 5 | 6 |
| S_L234 | 13 | 0.63 | 0.70 | 6 | 8 |
