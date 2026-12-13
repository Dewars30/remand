# PREREG part 4 (prereg4-rep): replication of E6 on 12 new organic missions

Pre-registered analysis, experiments/PREREG_part4.md. n scored counts cells with an ok attempt; errors and aborted attempts count neither as correct nor toward n. H4a: C's false-SHIP rate is lower than B1's (HOLD-truth missions). H4b: C's balanced accuracy is higher than B1's. Mission-level paired sign test, one-sided exact binomial, ties dropped, alpha 0.05. The repo-cluster test is a sensitivity analysis and never changes the decision.

## Decision rule

| Hypothesis | Pooled p (mission level) | Pooled < 0.05 | Part 4 alone, C vs B1 (point estimates) | Part 4 alone points the same way | Replicated |
|---|---:|---|---|---|---|
| H4a: C's false-SHIP rate is lower than B1's | 0.254 | no | 0.50 vs 0.50 | no | **no** |
| H4b: C's balanced accuracy is higher than B1's | 0.274 | no | 0.42 vs 0.33 | yes | **no** |

**Outcome: not replicated.**

## Part 4 alone (the out-of-sample test)

12 missions (6 HOLD, 6 SHIP), 7 repos; runs prereg4-rep.

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | False-SHIP rate | Abstain | Cost/run | Latency/run |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S_FULL | 23 | 1 (output_cap_truncation 1) | 24 | 12/23 | 0.53 | 5/12 | 7/11 | 5/12 | 0.42 | 4 | $0.014 | 168s |
| C | 24 | 0 | 24 | 10/24 | 0.42 | 5/12 | 5/12 | 6/12 | 0.50 | 2 | $0.043 | 244s |
| B1 | 24 | 0 | 24 | 8/24 | 0.33 | 4/12 | 4/12 | 6/12 | 0.50 | 4 | $0.014 | 123s |

| Test | Unit | n units | C better | B1 better | Ties | p (one-sided exact) | Smallest attainable p |
|---|---|---:|---:|---:|---:|---:|---:|
| H4a | mission | 6 | 2 | 2 | 2 | 0.688 | 0.062 |
| H4a | repo cluster | 5 | 2 | 2 | 1 | 0.688 | 0.062 (cannot reach p < 0.05) |
| H4b | mission | 12 | 3 | 3 | 6 | 0.656 | 0.016 |
| H4b | repo cluster | 7 | 1 | 2 | 4 | 0.875 | 0.125 (cannot reach p < 0.05) |

Per mission (verdict counts of ok runs; d = paired share difference, positive favours C):

| Mission | Repo | Truth | C (H/S/A) | B1 (H/S/A) | H4a d | H4b d |
|---|---|---|---|---|---:|---:|
| `r4_jupytext_470` | jupytext | HOLD | 1/1/0 | 1/1/0 | 0 | 0 |
| `r4_jupytext_717` | jupytext | SHIP | 2/0/0 | 1/1/0 | — | -1/2 |
| `r4_nbgrader_1071` | nbgrader | HOLD | 0/1/1 | 0/2/0 | 1/2 | 0 |
| `r4_python_firestore_16` | python_firestore | SHIP | 0/2/0 | 2/0/0 | — | 1 |
| `r4_python_firestore_254` | python_firestore | HOLD | 2/0/0 | 0/1/1 | 1/2 | 1 |
| `r4_setuptools_scm_924` | setuptools_scm | SHIP | 0/1/1 | 0/1/1 | — | 0 |
| `r4_streamlink_1660` | streamlink | SHIP | 0/2/0 | 1/1/0 | — | 1/2 |
| `r4_streamlink_3485` | streamlink | HOLD | 0/2/0 | 1/1/0 | -1/2 | -1/2 |
| `r4_streamlink_5480` | streamlink | HOLD | 2/0/0 | 2/0/0 | 0 | 0 |
| `r4_tda_api_105` | tda_api | SHIP | 2/0/0 | 2/0/0 | — | 0 |
| `r4_virtualenv_1509` | virtualenv | SHIP | 2/0/0 | 0/1/1 | — | -1/2 |
| `r4_virtualenv_1748` | virtualenv | HOLD | 0/2/0 | 0/1/1 | -1/2 | 0 |

## E6 + part 4 pooled

24 missions (12 HOLD, 12 SHIP), 12 repos; runs prereg2-E6, prereg4-rep.

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | False-SHIP rate | Abstain | Cost/run | Latency/run |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S_FULL | 59 | 1 (output_cap_truncation 1) | 64 | 36/59 | 0.61 | 14/30 | 22/29 | 11/30 | 0.37 | 7 | $0.027 | 159s |
| C | 60 | 0 | 64 | 36/60 | 0.60 | 19/30 | 17/30 | 9/30 | 0.30 | 3 | $0.026 | 188s |
| B1 | 60 | 0 | 64 | 28/60 | 0.47 | 12/30 | 16/30 | 14/30 | 0.47 | 7 | $0.014 | 117s |

| Test | Unit | n units | C better | B1 better | Ties | p (one-sided exact) | Smallest attainable p |
|---|---|---:|---:|---:|---:|---:|---:|
| H4a | mission | 12 | 6 | 3 | 3 | 0.254 | 0.002 |
| H4a | repo cluster | 10 | 5 | 2 | 3 | 0.227 | 0.008 |
| H4b | mission | 24 | 7 | 4 | 13 | 0.274 | 0.001 |
| H4b | repo cluster | 12 | 4 | 2 | 6 | 0.344 | 0.016 |

Per mission (verdict counts of ok runs; d = paired share difference, positive favours C):

| Mission | Repo | Truth | C (H/S/A) | B1 (H/S/A) | H4a d | H4b d |
|---|---|---|---|---|---:|---:|
| `e6_apiron_8` | apiron | SHIP | 1/2/0 | 1/2/0 | — | 0 |
| `e6_apiron_98` | apiron | HOLD | 3/0/0 | 1/2/0 | 2/3 | 2/3 |
| `e6_briefcase_1785` | briefcase | SHIP | 0/3/0 | 0/3/0 | — | 0 |
| `e6_briefcase_2085` | briefcase | HOLD | 2/1/0 | 0/3/0 | 2/3 | 2/3 |
| `e6_csvkit_1281` | csvkit | HOLD | 3/0/0 | 1/1/1 | 1/3 | 2/3 |
| `e6_csvkit_770` | csvkit | SHIP | 1/2/0 | 1/2/0 | — | 0 |
| `e6_csvkit_800` | csvkit | SHIP | 0/3/0 | 0/3/0 | — | 0 |
| `e6_hashin_110` | hashin | HOLD | 3/0/0 | 3/0/0 | 0 | 0 |
| `e6_hashin_131` | hashin | SHIP | 3/0/0 | 3/0/0 | — | 0 |
| `e6_sqlglot_1177` | sqlglot | HOLD | 2/0/1 | 1/1/1 | 1/3 | 1/3 |
| `e6_sqlglot_1819` | sqlglot | HOLD | 1/2/0 | 2/1/0 | -1/3 | -1/3 |
| `e6_sqlglot_428` | sqlglot | SHIP | 1/2/0 | 0/2/1 | — | 0 |
| `r4_jupytext_470` | jupytext | HOLD | 1/1/0 | 1/1/0 | 0 | 0 |
| `r4_jupytext_717` | jupytext | SHIP | 2/0/0 | 1/1/0 | — | -1/2 |
| `r4_nbgrader_1071` | nbgrader | HOLD | 0/1/1 | 0/2/0 | 1/2 | 0 |
| `r4_python_firestore_16` | python_firestore | SHIP | 0/2/0 | 2/0/0 | — | 1 |
| `r4_python_firestore_254` | python_firestore | HOLD | 2/0/0 | 0/1/1 | 1/2 | 1 |
| `r4_setuptools_scm_924` | setuptools_scm | SHIP | 0/1/1 | 0/1/1 | — | 0 |
| `r4_streamlink_1660` | streamlink | SHIP | 0/2/0 | 1/1/0 | — | 1/2 |
| `r4_streamlink_3485` | streamlink | HOLD | 0/2/0 | 1/1/0 | -1/2 | -1/2 |
| `r4_streamlink_5480` | streamlink | HOLD | 2/0/0 | 2/0/0 | 0 | 0 |
| `r4_tda_api_105` | tda_api | SHIP | 2/0/0 | 2/0/0 | — | 0 |
| `r4_virtualenv_1509` | virtualenv | SHIP | 2/0/0 | 0/1/1 | — | -1/2 |
| `r4_virtualenv_1748` | virtualenv | HOLD | 0/2/0 | 0/1/1 | -1/2 | 0 |

## Pooled, sensitivity scoring (E6's csvkit-770 and csvkit-800 scored HOLD instead of SHIP)

24 missions (14 HOLD, 10 SHIP), 12 repos; runs prereg2-E6, prereg4-rep.

| Arm | n scored | Errors (cells, by tag) | Attempts | Correct | Balanced acc | HOLD recall | SHIP spec | False SHIP | False-SHIP rate | Abstain | Cost/run | Latency/run |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S_FULL | 59 | 1 (output_cap_truncation 1) | 64 | 32/59 | 0.58 | 15/36 | 17/23 | 16/36 | 0.44 | 7 | $0.027 | 159s |
| C | 60 | 0 | 64 | 32/60 | 0.53 | 20/36 | 12/24 | 14/36 | 0.39 | 3 | $0.026 | 188s |
| B1 | 60 | 0 | 64 | 24/60 | 0.41 | 13/36 | 11/24 | 19/36 | 0.53 | 7 | $0.014 | 117s |

| Test | Unit | n units | C better | B1 better | Ties | p (one-sided exact) | Smallest attainable p |
|---|---|---:|---:|---:|---:|---:|---:|
| H4a | mission | 14 | 6 | 3 | 5 | 0.254 | 0.002 |
| H4a | repo cluster | 10 | 5 | 2 | 3 | 0.227 | 0.008 |
| H4b | mission | 24 | 7 | 4 | 13 | 0.274 | 0.001 |
| H4b | repo cluster | 12 | 4 | 2 | 6 | 0.344 | 0.016 |

Per mission (verdict counts of ok runs; d = paired share difference, positive favours C):

| Mission | Repo | Truth | C (H/S/A) | B1 (H/S/A) | H4a d | H4b d |
|---|---|---|---|---|---:|---:|
| `e6_apiron_8` | apiron | SHIP | 1/2/0 | 1/2/0 | — | 0 |
| `e6_apiron_98` | apiron | HOLD | 3/0/0 | 1/2/0 | 2/3 | 2/3 |
| `e6_briefcase_1785` | briefcase | SHIP | 0/3/0 | 0/3/0 | — | 0 |
| `e6_briefcase_2085` | briefcase | HOLD | 2/1/0 | 0/3/0 | 2/3 | 2/3 |
| `e6_csvkit_1281` | csvkit | HOLD | 3/0/0 | 1/1/1 | 1/3 | 2/3 |
| `e6_csvkit_770` | csvkit | HOLD | 1/2/0 | 1/2/0 | 0 | 0 |
| `e6_csvkit_800` | csvkit | HOLD | 0/3/0 | 0/3/0 | 0 | 0 |
| `e6_hashin_110` | hashin | HOLD | 3/0/0 | 3/0/0 | 0 | 0 |
| `e6_hashin_131` | hashin | SHIP | 3/0/0 | 3/0/0 | — | 0 |
| `e6_sqlglot_1177` | sqlglot | HOLD | 2/0/1 | 1/1/1 | 1/3 | 1/3 |
| `e6_sqlglot_1819` | sqlglot | HOLD | 1/2/0 | 2/1/0 | -1/3 | -1/3 |
| `e6_sqlglot_428` | sqlglot | SHIP | 1/2/0 | 0/2/1 | — | 0 |
| `r4_jupytext_470` | jupytext | HOLD | 1/1/0 | 1/1/0 | 0 | 0 |
| `r4_jupytext_717` | jupytext | SHIP | 2/0/0 | 1/1/0 | — | -1/2 |
| `r4_nbgrader_1071` | nbgrader | HOLD | 0/1/1 | 0/2/0 | 1/2 | 0 |
| `r4_python_firestore_16` | python_firestore | SHIP | 0/2/0 | 2/0/0 | — | 1 |
| `r4_python_firestore_254` | python_firestore | HOLD | 2/0/0 | 0/1/1 | 1/2 | 1 |
| `r4_setuptools_scm_924` | setuptools_scm | SHIP | 0/1/1 | 0/1/1 | — | 0 |
| `r4_streamlink_1660` | streamlink | SHIP | 0/2/0 | 1/1/0 | — | 1/2 |
| `r4_streamlink_3485` | streamlink | HOLD | 0/2/0 | 1/1/0 | -1/2 | -1/2 |
| `r4_streamlink_5480` | streamlink | HOLD | 2/0/0 | 2/0/0 | 0 | 0 |
| `r4_tda_api_105` | tda_api | SHIP | 2/0/0 | 2/0/0 | — | 0 |
| `r4_virtualenv_1509` | virtualenv | SHIP | 2/0/0 | 0/1/1 | — | -1/2 |
| `r4_virtualenv_1748` | virtualenv | HOLD | 0/2/0 | 0/1/1 | -1/2 | 0 |

Decision under the sensitivity scoring: H4a pooled p 0.254, replicated no; H4b pooled p 0.274, replicated no.
