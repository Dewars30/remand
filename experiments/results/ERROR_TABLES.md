# Official error tables: prereg2 (E6, E8, E4b) and prereg3 (E9)

Generated from the committed `data/public/eval_results.json` with:

```
uv run python scripts/error_table.py --markdown \
  --run-id prereg2-E6 --run-id prereg2-E8 --run-id prereg2-E4b --run-id prereg3-E9 \
  --as-preregistered prereg2-E6/e6_briefcase_2085/SNAP_L234 \
  --as-preregistered prereg2-E6/e6_briefcase_2085/C_L234
```

Scoring follows PREREG part 2 line 148: a cell is scored on its final ok attempt; errors and aborted
attempts count neither as correct nor toward n. Accuracy uses "n scored" as its denominator.
"Errors (cells, by tag)" counts cells with no ok attempt, by the tag of their final attempt.
"Attempts" counts every attempt, including infrastructure retries. Derived arms (ENSEMBLE_HOLD) make
no calls and are not listed.

Notes:
- E6 dns_failure attempts (35 cells, apiron_98 and briefcase_1785) were retried under
  PREREG_part2_amendment1.md; every retry succeeded.
- E6 apiron_8 C_L234 r1 is final as output_cap_truncation: Savant returned HTTP 200 with
  completion_tokens 32,768 (the cap), so the JSON is cut off. It is an outcome, not retried.
- E6 briefcase_2085 SNAP_L234/C_L234 r1-r3: attempt 1 was rejected before processing (window
  rejection). Each was re-sent once, cut by the part-3 rule, under PREREG_part2_amendment1.md
  (post-hoc, outcome-blind). The first table counts those re-sends; the last table is the
  as-pre-registered view without them (SNAP_L234 n 33, C_L234 n 32). ENSEMBLE_HOLD for
  briefcase_2085 derives from SNAP_L234, so as pre-registered its 3 cells have no input.
- E9 SNAP_L234: 18 window rejections = 16 over-window first attempts re-sent under
  PREREG_part3_amendment1.md (attempt 2, all ok) + sqlglot_428 r1/r2, sent uncut and re-sent once
  as the pre-declared window fallback (flagged `window_fallback`).

**prereg2-E4b**

| Arm | Cells | n scored | Errors (cells, by tag) | Attempts | Failed attempts, by tag |
|---|---:|---:|---|---:|---|
| C_NEEDLE | 6 | 6 | 0 | 6 | 0 |

**prereg2-E6**

| Arm | Cells | n scored | Errors (cells, by tag) | Attempts | Failed attempts, by tag |
|---|---:|---:|---|---:|---|
| A | 36 | 36 | 0 | 40 | dns_failure 4 |
| B0 | 36 | 36 | 0 | 40 | dns_failure 4 |
| B1 | 36 | 36 | 0 | 40 | dns_failure 4 |
| C | 36 | 36 | 0 | 40 | dns_failure 4 |
| C_L234 | 36 | 35 | 1 (output_cap_truncation 1) | 42 | dns_failure 3, output_cap_truncation 1, window_rejection 3 |
| C_NEEDLE | 36 | 36 | 0 | 40 | dns_failure 4 |
| SNAP_L234 | 36 | 36 | 0 | 43 | dns_failure 4, window_rejection 3 |
| S_FULL | 36 | 36 | 0 | 40 | dns_failure 4 |
| S_L234 | 36 | 36 | 0 | 40 | dns_failure 4 |

**prereg2-E8**

| Arm | Cells | n scored | Errors (cells, by tag) | Attempts | Failed attempts, by tag |
|---|---:|---:|---|---:|---|
| C | 27 | 27 | 0 | 27 | 0 |
| SNAP_L234 | 27 | 27 | 0 | 27 | 0 |

**prereg3-E9**

| Arm | Cells | n scored | Errors (cells, by tag) | Attempts | Failed attempts, by tag |
|---|---:|---:|---|---:|---|
| B1 | 26 | 26 | 0 | 26 | 0 |
| C | 26 | 26 | 0 | 26 | 0 |
| SNAP_L234 | 26 | 26 | 0 | 44 | window_rejection 18 |
| S_FULL | 26 | 26 | 0 | 26 | 0 |
| S_L234 | 26 | 26 | 0 | 26 | 0 |

As pre-registered (first attempt only for: prereg2-E6/e6_briefcase_2085/C_L234, prereg2-E6/e6_briefcase_2085/SNAP_L234)

**prereg2-E6**

| Arm | Cells | n scored | Errors (cells, by tag) | Attempts | Failed attempts, by tag |
|---|---:|---:|---|---:|---|
| A | 36 | 36 | 0 | 40 | dns_failure 4 |
| B0 | 36 | 36 | 0 | 40 | dns_failure 4 |
| B1 | 36 | 36 | 0 | 40 | dns_failure 4 |
| C | 36 | 36 | 0 | 40 | dns_failure 4 |
| C_L234 | 36 | 32 | 4 (output_cap_truncation 1, window_rejection 3) | 39 | dns_failure 3, output_cap_truncation 1, window_rejection 3 |
| C_NEEDLE | 36 | 36 | 0 | 40 | dns_failure 4 |
| SNAP_L234 | 36 | 33 | 3 (window_rejection 3) | 40 | dns_failure 4, window_rejection 3 |
| S_FULL | 36 | 36 | 0 | 40 | dns_failure 4 |
| S_L234 | 36 | 36 | 0 | 40 | dns_failure 4 |

