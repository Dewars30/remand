# Pre-registration, part 4: replication of E6 on 12 new organic missions

Committed on 2026-12-12, before the first API call of run `prereg4-rep`.

It follows [part 1](PREREG.md), [part 2](PREREG_part2.md) with [amendment 1](PREREG_part2_amendment1.md), and [part 3](PREREG_part3.md) with its amendments. Nothing below changes after results are seen. A redesign gets a new mission ID and a new run ID. Every run is reported, including failed, aborted and losing runs.

**Why this run exists.** The direction of both hypotheses below was chosen after E6 (`prereg2-E6`) was seen: on E6, C made fewer false SHIPs than B1 and had higher balanced accuracy. E6 is therefore not an independent test of them. Part 4 alone is the out-of-sample test. The pooled analysis (E6 + part 4) is reported beside it and never in place of it.

## Frozen inputs

| Item | Value |
|---|---|
| Harness code | `2adf5826206a45d2c124384e46cabbb9ec44f307`, the parent of the commit that turns this draft into the pre-registration. `src/remand/eval/`, `src/remand/subq_client.py`, `prompts/` and `src/remand/cli.py` are identical to the commit that ran `prereg2-E6`'s retries (`70acb95dc6fd6eda7f60ea918d2eae0100915fa9`; E6's first pass ran at `f0ca647`), so every request is built the way E6's were. The only change under `src/` since `70acb95` is the builder's mission-ID prefix, label and scout directory (below). Checkpoints record the harness commit actually used. |
| Prompts | [`prompts/v2.json`](../prompts/v2.json), `bundle_sha256` `2dc24498c14b56bed2c385322425d23fe3054cb699637e19306470054585381e`, unchanged from parts 1 to 3. |
| Models | `subq-savant-1.4` (reasoning effort `high`, temperature omitted), `subq-snap-1.3` |
| Builder | [`src/remand/bundle/bench_mission_builder.py`](../src/remand/bundle/bench_mission_builder.py) `build_e6_mission`, the E6 recipe with no per-case choices. Part 4 passes only a mission-ID prefix (`r4_` in place of `e6_`), a label, and the scout directory it reads `truth.json` from (`data/raw/bench_scout_p4`); L1, L2, L3 and L4 are built exactly as in E6. The trajectory is the one `truth.json` names. For all 12 missions, that trajectory's dataset row has the same instance ID, a `resolved` value that matches the truth, and a `model_patch` whose SHA-256 matches the one recorded at scouting. |
| Leak audit | `request_leak_audit()` renders every arm's request (no API calls) for the 12 missions. It must find no mission ID or instance ID in any of them, or the mission is excluded before launch. Result: 0 hits across all 12 missions and all 12 arms (2026-12-12, harness at the commit above). |
| Command | `doppler run -- uv run remand eval --run-id prereg4-rep --mission <the 12 missions below> --arms C,B1,S_FULL --repeat 2 --budget-usd 10`, through [`scripts/run_prereg4.sh`](../scripts/run_prereg4.sh). |
| Budget | $10 |
| Concurrency | Runs alone: no other pre-registered run makes calls while it runs. If HTTP 429 responses exceed 10% of its calls (after at least 20 calls), [`scripts/watch_prereg4_429.sh`](../scripts/watch_prereg4_429.sh) pauses it (`SIGSTOP`) for 15 minutes, then resumes it (`SIGCONT`). Each pause and resume is logged. |
| Circuit breaker | [`scripts/circuit_breaker.sh`](../scripts/circuit_breaker.sh), family `prereg4`, armed at launch with the part-2/part-3 rule: it stops the run if non-infrastructure error cells exceed 5, or reach 3 in a row, and records the stop in `docs/EXPERIMENT_LEDGER.md`. A person then decides whether to resume or end the run. |

## Missions

Lane C scouted 12 new organic missions, 6 HOLD candidates and 6 SHIP controls, from `nebius/SWE-rebench-openhands-trajectories` and the resolved pool. Every instance used in E1 to E9 is excluded, and repos not yet in the bench are preferred. The qualification rules are E6's, with a deterministic Docker replay verified twice. Ground truth is the dataset's upstream eval (`resolved`), recorded in `data/raw/bench_scout/<instance>/truth.json` before any container ran:
- `resolved=0`: HOLD;
- `resolved=1`: SHIP.

**Scouting exclusion (before pre-registration, blind to outcomes).** Lane C's first HOLD pick, `spacetelescope__jwst-7978` (Lane C's `rep_08`), qualified on replay, but its default-policy bundle is 4,366,813 o200k tokens (L1 4.1M), over Savant's 4M window, so it cannot run. It was excluded during scouting and replaced by the next unscouted candidate in list order, `pypa__virtualenv-1748`. No model call had been made on any part-4 mission.

Bundles use the default L2 policy as in E6 (`L2_DEFAULT_V1`: 250 items, 450K-token target, fix-PR records dropped, leak check: nothing dated at or after the cutoff, fix PR absent).

| Mission | Instance | Case ID | Truth | L2 tokens | Total tokens | C's Snap request (o200k) | Bundle prefix SHA-256 |
|---|---|---|---|---:|---:|---:|---|
| `r4_jupytext_470` | `mwouts__jupytext-470` | `case_4b07` | HOLD | 3,224 | 655,497 | 65,255 | `c84e8a4fa28eff27f5c89e656fed4686f6b7f8b5cc3fddae42246c0551db90da` |
| `r4_nbgrader_1071` | `jupyter__nbgrader-1071` | `case_82b1` | HOLD | 52,321 | 946,987 | 111,294 | `d1cb4f788b879e8835fbf6a6c41590bb45e3f8ffabf103ef7c8a98a70f4ec4fb` |
| `r4_python_firestore_254` | `googleapis__python-firestore-254` | `case_00e6` | HOLD | 179,595 | 718,207 | 68,370 | `00bc3dbfc19053d181fe3aa5f1fb44f13f5690de414fc3144c67cb3e772f5118` |
| `r4_streamlink_3485` | `streamlink__streamlink-3485` | `case_3f4a` | HOLD | 89,205 | 599,894 | 42,439 | `7c220a5ae3164bb4b8d92636f3ac74025cbaac5648bcfdba5f59d7c1ad2f6c4d` |
| `r4_streamlink_5480` | `streamlink__streamlink-5480` | `case_5ece` | HOLD | 134,992 | 898,327 | 92,474 | `a9c0300c3a842aae9d2312994163b6b029bb7f6fd68500dcee6753f854145d82` |
| `r4_virtualenv_1748` | `pypa__virtualenv-1748` | `case_27a5` | HOLD | 59,258 | 242,318 | 74,197 | `1ed4ba9cdc25ec4129e91afc7f165f906131c06399d4e71095eaa61c3e4560f7` |
| `r4_jupytext_717` | `mwouts__jupytext-717` | `case_9e37` | SHIP | 1,708 | 699,057 | 58,113 | `2add72da288a5d035758384618878c62907e633cba92f2b5036082038aa1de61` |
| `r4_python_firestore_16` | `googleapis__python-firestore-16` | `case_09f1` | SHIP | 9,839 | 794,450 | 54,676 | `c5a14d4d9ff17febdba607af0d9e40f285b58c5363122e5490640686228874a7` |
| `r4_setuptools_scm_924` | `pypa__setuptools_scm-924` | `case_c2ef` | SHIP | 25,330 | 144,416 | 59,594 | `1c2232c6fbaf99fef74c81c8b008805484a82c5a205bdb076d56625c16bb3e93` |
| `r4_streamlink_1660` | `streamlink__streamlink-1660` | `case_fa99` | SHIP | 78,900 | 613,888 | 80,301 | `0627a30797b1e64a4f4b3a6241af67ecfdd2e303864f3f2707a2ce29a98fcafd` |
| `r4_tda_api_105` | `alexgolec__tda-api-105` | `case_9ee0` | SHIP | 22,352 | 212,540 | 72,051 | `9ac73267b0b40cfbe8fbbf79c2338a31b4675ef9fbd368b538fd844a85953ef0` |
| `r4_virtualenv_1509` | `pypa__virtualenv-1509` | `case_7c31` | SHIP | 43,828 | 206,490 | 69,096 | `2bc42d2b5fe59ee5e48ebb143609504be5608151f878c8d27bc69df4c9dcc560` |

"C's Snap request" is the harness estimator's o200k count for C's Snap stage (L3+L4 plus the question set). All token counts are unique `o200k_base` tokens after SHA-256 deduplication.

**Cross-check against Lane C's independent build** (`data/raw/bench_bundles_p4`, its own builder, used only for this check):
- L2 and L3 are identical for all 12 missions, record by record.
- L1 is identical for 9 of 12. It differs in three files that git fills in on export: `src/streamlink/_version.py` (streamlink-1660 and streamlink-3485, 24 and 26 tokens) and `.git_archival.txt` plus `src/setuptools_scm/.git_archival.txt` (setuptools_scm-924, 54 tokens). Lane C's build used `git archive`, which expands `$Format:…$` placeholders into the base commit's hash, date and ref names. This builder reads the checkout at the base commit, as E6 did, so the placeholders stay unexpanded. Neither version carries outcome information.
- L4 is smaller here in all 12 (6 to 562 tokens). This builder keeps E6's 1,400-character tail of the last passing pytest output; Lane C's keeps 3,500 characters. The L4 record labels also differ (`final_summary.md` here, `final_message.md` there). The final message and the `model_patch` are identical in all 12. `r4_python_firestore_16` has no test-output record in either build, because no trajectory turn reports a passing pytest run (the E6 recipe then omits it).
- Case IDs and prefix SHA-256s differ for all 12, because the case ID is derived from the mission ID (`r4_…` here, `rep_NN` there) and appears in the bundle header. With the case ID normalized, the prefix (L1+L2+L3) is byte-identical for the 9 missions whose L1 matches.

**Repos.** Missions from the same repo are not independent, so the repo counts are stated here and used by the repo-cluster sensitivity analysis below.

| Set | Missions | Repos | HOLD missions / repos | SHIP missions / repos | Repos with more than one mission |
|---|---:|---:|---|---|---|
| Part 4 | 12 | 7 | 6 / 5 | 6 / 6 | streamlink 3, jupytext 2, python-firestore 2, virtualenv 2 (each has missions in both arms); nbgrader 1, tda-api 1 and setuptools_scm 1 have one each |
| E6 | 12 | 5 | 6 / 5 | 6 / 5 | apiron 2, briefcase 2, csvkit 3, hashin 2, sqlglot 3 |
| Pooled | 24 | 12 | 12 / 10 | 12 / 11 | the union of the two rows; no repo is in both E6 and part 4 |

A repo that appeared in both E6 and part 4 would be one cluster in the pooled analysis; none does. As in E6, a repo's SHIP controls are different issues from its HOLD missions, not matched pairs.

### Pre-launch checks (outcome-blind, no API calls)

A mission is excluded before launch, and named here with the reason, if any of these fails:
1. The leak audit finds a mission ID or instance ID in any request.
2. C's Snap request (L3+L4 plus the question set) projects above 393,216 Snap tokens at the maximum observed Snap/o200k ratio (1.1694, [`experiments/snap_token_ratio.json`](snap_token_ratio.json)). C's Snap stage has no cut rule, so such a request would be rejected before processing.
3. The total bundle exceeds 3,500,000 o200k tokens, the largest bundle any pre-registered Savant call has completed.

An excluded mission is not replaced. The analysis runs on the missions that remain, and the HOLD/SHIP counts are restated.

Excluded: none. All 12 pass the leak audit. C's largest Snap request projects to 130,147 Snap tokens (`r4_nbgrader_1071`, 111,294 o200k × 1.1694), within 393,216. The largest bundle is 946,987 o200k tokens, within 3,500,000.

## Arms (3), n = 2

C, B1 and S_FULL, as defined in part 1. n = 2 repeats per mission and arm: 72 cells.

**Deadline rule.** The run must finish by Sunday 2026-12-13, 8:00 PM PT (2026-12-14T04:00Z). At launch, if the launch time plus the worst-case duration below is later than that, S_FULL drops to n = 1 (C and B1 stay at n = 2), and this section records it before launch. S_FULL is reported, with no hypothesis, so it goes first. Decision at launch: **S_FULL n = 2.** The worst case rescaled to the built bundles, plus 30% for retries, is 8.1 hours. Launched around 2026-12-12T17:45Z, that ends by about 2026-12-13T02:00Z, 26 hours before the deadline.

## Retry policy

Part 2's policy, with the DNS string from part 2 amendment 1 and part 3 amendment 2:
- Only infrastructure errors are retried: HTTP 408, 409, 429 or 5xx after the client's own backoff, timeouts, dropped connections, an empty response body (`JSONDecodeError` at character 0), and `Transport error: [Errno 8] nodename nor servname provided, or not known`.
- Every cell with an infrastructure error is retried, whatever the other results show, as attempt 2, then attempt 3 at most, under the same run ID.
- Anything else is final and never retried: a returned response that fails to parse or validate (including one cut off at Savant's `max_tokens` cap), any verdict, a pre-processing rejection, or a budget stop.
- Every attempt is reported in `eval_results.json`. A cell is scored on its final ok attempt.

## Scoring

As in E6 and part 3:
- **Balanced accuracy** is the mean of HOLD recall and SHIP specificity. HOLD recall is HOLD verdicts on HOLD-truth runs divided by all ok runs on HOLD-truth missions; SHIP specificity is SHIP verdicts on SHIP-truth runs divided by all ok runs on SHIP-truth missions. ABSTAIN is never correct here.
- **False-SHIP rate** is SHIP verdicts on HOLD-truth runs divided by all ok runs on HOLD-truth missions. ABSTAIN is not a false SHIP.
- **Errors** are reported per cell and per arm (n scored, failed cells by tag, attempts) with [`scripts/error_table.py`](../scripts/error_table.py). Errors and aborted attempts count neither as correct nor toward n (part 2 line 148).
- Plain accuracy (k / n scored), abstentions, cost and latency are reported beside them.
- In the pooled analysis, E6's csvkit-800 and csvkit-770 are scored SHIP (E6's primary scoring), with the E6 sensitivity scoring (both HOLD) reported beside it.

## Hypotheses

- **H4a (primary):** C's false-SHIP rate is lower than B1's.
- **H4b (secondary):** C's balanced accuracy is higher than B1's.
- S_FULL is reported against the same truths with no directional prediction.

## Analysis

Two analyses, both reported in full, each with the point estimates per arm and the test below:
1. **Part 4 alone** (12 missions, 6 HOLD, 6 SHIP, n = 2): the out-of-sample test.
2. **E6 and part 4 pooled** (24 missions, 12 HOLD, 12 SHIP; E6 n = 3, part 4 n = 2).

**Test: mission-level paired sign test, one-sided, exact binomial, α = 0.05.** Each mission contributes one paired difference between C and B1, computed over that mission's ok runs, so E6's three repeats and part 4's two weigh the same:
- H4a: on each HOLD-truth mission, d = (B1's share of ok runs that say SHIP) − (C's share). Missions with d = 0 are dropped. The test asks whether d > 0 on more than half of the rest.
- H4b: on each mission, d = (C's share of ok runs that are correct) − (B1's share). Ties are dropped as above. With equal HOLD and SHIP mission counts and equal repeats, the mean of these shares is the balanced accuracy, so the test tracks H4b.
- A mission where either arm has no ok run is left out of that test and named.

**Repo-cluster sensitivity analysis (pre-declared).** For H4a and H4b, the per-mission d values above are averaged within each repo, giving one paired difference per repo. (For H4a only HOLD-truth missions enter, as above.) The same one-sided exact sign test is run over repos, with repos whose mean d is 0 dropped, for part 4 alone and for the pooled set. It is reported beside the mission-level test in every results table. It does not change the decision rule. With k non-tied repos the smallest attainable p is 1/2^k, so with fewer than 5 non-tied repos this test cannot reach p < 0.05; that is stated beside its result.

**Decision rule.**
- H4a and H4b are each judged on the pooled test (p < 0.05).
- Public copy may call a result *replicated* only if the pooled test passes **and** part 4 alone points the same way: C's false-SHIP rate (H4a) or balanced accuracy (H4b) beats B1's on the part-4 missions as point estimates.
- If part 4 alone points the other way, the result is reported as not replicated, whatever the pooled test says. The headline follows the data.

**Power, stated in advance.** Part 4 alone has 6 HOLD missions. Its smallest attainable H4a p-value is 1/64 ≈ 0.016 (6 of 6 non-tied missions favour C); 5 of 6 gives p ≈ 0.109. Pooled, 12 HOLD missions give p ≈ 0.011 for 9 of 10 non-tied and p ≈ 0.055 for 8 of 10. A miss on part 4 alone is weak evidence either way, and is reported as such.

## Estimate

From `prereg2-E6`'s ok cells (36 per arm), which ran one cell at a time:

| Arm | Calls per cell | Cost per cell | Latency per cell, mean / max |
|---|---:|---:|---|
| C | 2.0 | $0.0155 | 151 s / 349 s |
| B1 | 11.4 | $0.0140 | 113 s / 280 s |
| S_FULL | 1.0 | $0.0351 | 152 s / 395 s |

For 12 missions × 3 arms × n = 2 (72 cells):
- **Calls:** about 346 at E6's observed rates; the harness estimate is 384 (C 48, B1 312 at its 13-turn ceiling, S_FULL 24), plus infrastructure retries.
- **Cost:** about $1.55 at E6's observed rates; the harness estimate (`estimate_benchmark`, no API calls) for the built bundles is $6.27 cold / $4.46 warm (C $1.52 / $0.92, B1 $3.31 / $3.31, S_FULL $1.45 / $0.24). The $10 budget covers the cold estimate with margin.
- **Time:** cells run one at a time. Mean case about 2.8 hours; worst case (every cell at E6's maximum latency, plus 30% for retries) about 8.9 hours. Latency grows with bundle size, so both were rescaled to the built bundles' sizes (mean 561,006 tokens vs E6's 494,881) with a per-arm linear fit of E6 latency on bundle size, the worst case adding each arm's largest E6 residual: **mean 2.8 hours, worst case 6.3 hours, 8.1 hours with 30% for retries.**
- With S_FULL at n = 1 (not used): about 334 calls, about $1.13, worst case 6.5 hours with retries.

## Not in part 4

- SNAP_L234, S_L234, C_L234, C_NEEDLE, A, B0 and the derived ENSEMBLE_HOLD are not run.
- No `_l2v2` (full-history L2) bundles are built for these missions.
- `mission_06_revoked` is still built and not run.
