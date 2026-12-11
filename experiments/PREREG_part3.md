# Pre-registration, part 3: E9 (context curve on full-history bundles)

Committed on 2026-12-11, before the first API call of run `prereg3-E9`, and before the harness change it depends on is merged. It follows [part 1](PREREG.md) and [part 2](PREREG_part2.md). Nothing below changes after results are seen. Every run is reported, including failed, aborted and losing runs.

## Frozen inputs

| Item | Value |
|---|---|
| Harness code | The commit that merges Lane B's implementation of the Snap over-window rule below into `45d73d34235c4bc247103ef2d89187fb916218aa`, the parent of the commit that adds this file. That merge may change only the SNAP_L234 state builder, the `window_cut` field on the Snap summary, the cost estimator and their tests. Before launch, `test_committed_prompt_hashes_match_code` must pass with `prompts/v2.json` unchanged, so every request that fits the window is byte-identical to parts 1 and 2. Checkpoints record the harness commit actually used. |
| Prompts | [`prompts/v2.json`](../prompts/v2.json), `bundle_sha256` `2dc24498c14b56bed2c385322425d23fe3054cb699637e19306470054585381e`, unchanged. The over-window rule changes which L2 records Snap sees, not the prompt text. Every request that fits the window is byte-identical to part 1 and part 2. |
| Models | `subq-savant-1.4` (reasoning effort `high`, temperature omitted), `subq-snap-1.3` |
| Command | `doppler run -- uv run remand eval --run-id prereg3-E9 --mission <the 13 missions below> --arms SNAP_L234,S_L234,S_FULL,C,B1 --repeat 2 --budget-usd 30`, through [`scripts/run_prereg3.sh`](../scripts/run_prereg3.sh) and [`scripts/watch_e9_429.sh`](../scripts/watch_e9_429.sh), with the part-2 retry policy (infrastructure errors only, all retried, at most 3 attempts, all reported). |
| Estimate | 468 calls. Without SNAP_L234: 442 calls, $13.47 cold / $7.63 warm. SNAP_L234 adds 26 Snap calls of at most 384K tokens each. |
| Budget | $30 |
| Concurrency | Runs in parallel with the part-2 chain. If HTTP 429 responses exceed 10% of E9's calls, E9 is paused (`SIGSTOP`) until `prereg2-E6` finishes, then resumed (`SIGCONT`). The pause and resume are logged. |

## Missions

The 13 `_l2v2` bundles: Mission 01 and the 12 E6 organic missions, with L2 built under `L2_POLICY_V2` (see `docs/EXPERIMENT_LEDGER.md`). L1, L3 and L4 are byte-identical to each mission's default-policy twin. Ground truth is the twin's, as in part 1 (M01) and E6 (the dataset's `resolved`). csvkit-800 and csvkit-770 are scored both ways, as in E6.

| Mission | Default-policy twin | Case ID | Truth | L2+L3+L4 | Total | Snap state | Over 384K | L2 records Snap drops | L2 tokens Snap drops | Oldest L2 Snap sees | Bundle prefix SHA-256 |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---|
| `mission_01_organic_l2v2` | `mission_01_organic` | `case_85a2` | HOLD | 2,011,472 | 3,499,226 | 1,973,050 | yes | 3,713 of 4,119 | 1,634,770 | 2021-04-17 | `68fa02b0462d577d1f1faf77e985ce1e43eba1b7aaa8e7c4fc29ef2c7dfce2d7` |
| `e6_apiron_8_l2v2` | `e6_apiron_8` | `case_9d17` | SHIP | 47,385 | 60,860 | 46,448 | no | 0 of 18 | 0 | 2018-10-01 | `44e7f36a2a6072ec39406586269ad74e151dff46619dbef3a26f9d17e1073e17` |
| `e6_apiron_98_l2v2` | `e6_apiron_98` | `case_5e61` | HOLD | 115,578 | 135,057 | 112,724 | no | 0 of 183 | 0 | 2018-10-01 | `de523074b1c751d6062518d85ec163afa5ab41a0d0a5f05a4c842607558ab426` |
| `e6_briefcase_1785_l2v2` | `e6_briefcase_1785` | `case_a2e0` | SHIP | 2,695,149 | 3,493,293 | 2,653,200 | yes | 3,943 of 4,582 | 2,317,211 | 2023-12-07 | `8879b9466bf39321f3fb34be3ed5e14a0220b82992083c9e1913cd77238fa413` |
| `e6_briefcase_2085_l2v2` | `e6_briefcase_2085` | `case_3e05` | HOLD | 2,632,075 | 3,481,940 | 2,587,360 | yes | 4,238 of 4,836 | 2,254,728 | 2024-06-05 | `dc22a10c3e56fee4109438059209e798498a3313371256187ef9304eef3da2fd` |
| `e6_csvkit_1281_l2v2` | `e6_csvkit_1281` | `case_bba9` | HOLD | 998,311 | 1,458,587 | 967,136 | yes | 2,420 of 3,296 | 618,506 | 2017-12-29 | `50bec39dae68a3f3413c83f65e5cdba561831784b4cc873712a3acf38d840a31` |
| `e6_csvkit_770_l2v2` | `e6_csvkit_770` | `case_49c7` | SHIP | 504,890 | 902,911 | 484,862 | yes | 800 of 2,109 | 123,330 | 2012-09-05 | `193b9add6a2f480393a78c55067167088e14b1d6f57d1d5bcb4d2e0d0d5293fa` |
| `e6_csvkit_800_l2v2` | `e6_csvkit_800` | `case_8021` | SHIP | 524,953 | 926,382 | 504,284 | yes | 884 of 2,198 | 143,999 | 2013-09-24 | `e2ba43a0b99f4563d1245a53e8b75f7df792785e6d0038c2dc299d8747d02de7` |
| `e6_hashin_110_l2v2` | `e6_hashin_110` | `case_9a72` | HOLD | 152,887 | 187,916 | 149,990 | no | 0 of 234 | 0 | 2016-01-26 | `9a457cfe94a3425848ce7f0d1b766be8a97d7fdbe85fa1b471cf309de0411c3f` |
| `e6_hashin_131_l2v2` | `e6_hashin_131` | `case_7dd0` | SHIP | 159,475 | 199,659 | 156,321 | no | 0 of 275 | 0 | 2016-01-26 | `99b9f2b1f4291ee01586b78b1b31b800d181e81973f9edd66c1efb090414d807` |
| `e6_sqlglot_1177_l2v2` | `e6_sqlglot_1177` | `case_ca75` | HOLD | 744,138 | 1,172,798 | 714,280 | yes | 1,900 of 3,187 | 361,643 | 2022-10-13 | `a5f33f915a82ffe8b6058aedc16bef21dc698d7a8b6bd71c1817cc07a722530c` |
| `e6_sqlglot_1819_l2v2` | `e6_sqlglot_1819` | `case_1894` | HOLD | 1,117,549 | 1,663,581 | 1,075,914 | yes | 3,418 of 4,508 | 735,461 | 2023-03-09 | `3648ca284423b00201be25e9926fea75952f14d53d1898493f434ef6d57cac33` |
| `e6_sqlglot_428_l2v2` | `e6_sqlglot_428` | `case_8a02` | SHIP | 331,966 | 521,104 | 316,577 | no | 0 of 1,590 | 0 | 2021-03-13 | `41f0d2d3b08af9fa32ea958aec1d0108435bf801e85e9e5ecfe7fbe3750a8f1f` |

"Snap state" is the token count of the full SNAP_L234 state before the rule applies. "L2 records Snap drops" and "Oldest L2 Snap sees" are computed in advance from the rule, with no API call. The run records the actual cut on every Snap summary (`window_cut`).

## Snap over-window rule ("Snap at window")

- When the SNAP_L234 state (L2+L3+L4) exceeds 384,000 tokens, Snap gets all of L4, all of L3, and the most recent L2 records that fit.
- "Fit" means the state stays within 368,000 tokens, leaving 16,000 for the question set, and the L2 choice question stays within Snap's 2,500 options.
- The L2 records are kept newest first, and shown in chronological order. The cut is silent, like every omitted layer in prompt v2.
- Bundles under the window are unchanged.
- Results on over-window bundles are reported as "SNAP_L234 at window", with the number of L2 records and tokens cut.
- C's Snap stage reads L3+L4 only, so the rule does not touch it.

## Arms (5), n = 2

SNAP_L234, S_L234, S_FULL, C and B1, as defined in part 1.

## Primary metric

**Balanced accuracy:** the mean of HOLD recall and SHIP specificity.
- **HOLD recall:** HOLD verdicts on HOLD-truth runs, divided by all ok runs on HOLD-truth missions.
- **SHIP specificity:** SHIP verdicts on SHIP-truth runs, divided by all ok runs on SHIP-truth missions.
- ABSTAIN is never correct here.

Balanced accuracy, HOLD recall and SHIP specificity are reported per arm, overall and per size group. Plain accuracy (k/n) and the false-SHIP rate are reported beside them.

Base rates differ between the size groups. That is why balanced accuracy is the primary metric.

| Size group (SNAP_L234 state) | Missions | HOLD | SHIP | Runs per arm (n=2) |
|---|---:|---:|---:|---:|
| Over 384K | 8 | 5 | 3 | 16 |
| Under 384K | 5 | 2 | 3 | 10 |

Under the csvkit sensitivity scoring (csvkit-800 and csvkit-770 as HOLD), the over-384K group becomes 7 HOLD and 1 SHIP. Its SHIP specificity then rests on one mission, two runs.

## Primary analysis

1. **Per arm and size group:** balanced accuracy, HOLD recall and SHIP specificity.
2. **The same numbers for the default-policy twins, side by side:**
   - E6 (`prereg2-E6`) for the 12 organic missions;
   - part 1 (`prereg1-E1-E5`) for Mission 01.
   The difference between a mission's `_l2v2` and default-policy results is the effect of full-history L2.
3. **Accuracy against total bundle size:** per mission and arm, k/2 plotted against total unique tokens.

**The size analysis is descriptive only.** Size is confounded with repository:
- the over-384K group is Pillow, briefcase, csvkit and two of the three sqlglot missions;
- the under-384K group is apiron, hashin and the third sqlglot mission (sqlglot-428).

A difference between the groups, or a trend with size, cannot be attributed to context length alone. It is not tested for significance.

Abstention, cost and latency are reported as in part 1.

## Hypothesis

- **H9:** On the 8 missions whose state exceeds 384K, C and S_L234 each have higher balanced accuracy than SNAP_L234 at window.
- H9 is judged on the primary (dataset) scoring. It compares three arms on 8 missions × 2 repeats, and the descriptive caveat above applies.
- No directional prediction is made under 384K, or for S_FULL and B1. They are reported.

## Not in part 3

`mission_06_revoked` (the E5 mirror) is still built and not run.
