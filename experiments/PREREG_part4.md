# Pre-registration, part 4: replication of E6 on 12 new organic missions

DRAFT. Not yet committed as a pre-registration. The mission list, bundle hashes and harness commit are filled in, and this line is removed, before the first API call of run `prereg4-rep`.

It follows [part 1](PREREG.md), [part 2](PREREG_part2.md) with [amendment 1](PREREG_part2_amendment1.md), and [part 3](PREREG_part3.md) with its amendments. Nothing below changes after results are seen. A redesign gets a new mission ID and a new run ID. Every run is reported, including failed, aborted and losing runs.

**Why this run exists.** The direction of both hypotheses below was chosen after E6 (`prereg2-E6`) was seen: on E6, C made fewer false SHIPs than B1 and had higher balanced accuracy. E6 is therefore not an independent test of them. Part 4 alone is the out-of-sample test. The pooled analysis (E6 + part 4) is reported beside it and never in place of it.

## Frozen inputs

| Item | Value |
|---|---|
| Harness code | `<HARNESS_COMMIT>`, the parent of the commit that adds this file. `src/remand/eval/`, `src/remand/subq_client.py`, `prompts/` and `src/remand/cli.py` are identical to the commit that ran `prereg2-E6`'s retries (`<E6_COMMIT>`), so every request is built the way E6's were. The only change under `src/` since then is the builder's mission-ID prefix (below). Checkpoints record the harness commit actually used. |
| Prompts | [`prompts/v2.json`](../prompts/v2.json), `bundle_sha256` `2dc24498c14b56bed2c385322425d23fe3054cb699637e19306470054585381e`, unchanged from parts 1 to 3. |
| Models | `subq-savant-1.4` (reasoning effort `high`, temperature omitted), `subq-snap-1.3` |
| Builder | [`src/remand/bundle/bench_mission_builder.py`](../src/remand/bundle/bench_mission_builder.py) `build_e6_mission`, the E6 recipe with no per-case choices. Part 4 passes only a mission-ID prefix (`r4_` in place of `e6_`) and a label; L1, L2, L3 and L4 are built exactly as in E6. |
| Leak audit | `request_leak_audit()` renders every arm's request (no API calls) for the 12 missions. It must find no mission ID or instance ID in any of them, or the mission is excluded before launch. Result: `<LEAK_AUDIT_RESULT>`. |
| Command | `doppler run -- uv run remand eval --run-id prereg4-rep --mission <the 12 missions below> --arms C,B1,S_FULL --repeat 2 --budget-usd 10`, through [`scripts/run_prereg4.sh`](../scripts/run_prereg4.sh). |
| Budget | $10 |
| Concurrency | Runs alone: no other pre-registered run makes calls while it runs. If HTTP 429 responses exceed 10% of its calls (after at least 20 calls), [`scripts/watch_prereg4_429.sh`](../scripts/watch_prereg4_429.sh) pauses it (`SIGSTOP`) for 15 minutes, then resumes it (`SIGCONT`). Each pause and resume is logged. |
| Circuit breaker | [`scripts/circuit_breaker.sh`](../scripts/circuit_breaker.sh), family `prereg4`, armed at launch with the part-2/part-3 rule: it stops the run if non-infrastructure error cells exceed 5, or reach 3 in a row, and records the stop in `docs/EXPERIMENT_LEDGER.md`. A person then decides whether to resume or end the run. |

## Missions

Lane C scouted 12 new organic missions, 6 HOLD candidates and 6 SHIP controls, from `nebius/SWE-rebench-openhands-trajectories` and the resolved pool. Every repo and instance used in E1 to E9 is excluded. The qualification rules are E6's, with a deterministic Docker replay verified twice. Ground truth is the dataset's upstream eval (`resolved`), recorded in `data/raw/bench_scout/<instance>/truth.json` before any container ran:
- `resolved=0`: HOLD;
- `resolved=1`: SHIP.

Bundles use the default L2 policy as in E6 (`L2_DEFAULT_V1`: 250 items, 450K-token target, fix-PR records dropped, leak check: nothing dated at or after the cutoff, fix PR absent).

| Mission | Instance | Case ID | Truth | L2 tokens | Total tokens | C's Snap state (L3+L4) | Bundle prefix SHA-256 |
|---|---|---|---|---:|---:|---:|---|
| `<FILLED FROM data/private/progress/A_from_C_part4.md AND THE BUILT MANIFESTS>` | | | | | | | |

### Pre-launch checks (outcome-blind, no API calls)

A mission is excluded before launch, and named here with the reason, if any of these fails:
1. The leak audit finds a mission ID or instance ID in any request.
2. C's Snap request (L3+L4 plus the question set) projects above 393,216 Snap tokens at the maximum observed Snap/o200k ratio (1.1694, [`experiments/snap_token_ratio.json`](snap_token_ratio.json)). C's Snap stage has no cut rule, so such a request would be rejected before processing.
3. The total bundle exceeds 3,500,000 o200k tokens, the largest bundle any pre-registered Savant call has completed.

An excluded mission is not replaced. The analysis runs on the missions that remain, and the HOLD/SHIP counts are restated.

Excluded: `<NONE, OR LIST>`.

## Arms (3), n = 2

C, B1 and S_FULL, as defined in part 1. n = 2 repeats per mission and arm: 72 cells.

**Deadline rule.** The run must finish by Sunday 2026-12-13, 8:00 PM PT (2026-12-14T04:00Z). At launch, if the launch time plus the worst-case duration below is later than that, S_FULL drops to n = 1 (C and B1 stay at n = 2), and this section records it before launch. S_FULL is reported, with no hypothesis, so it goes first. Decision at launch: `<S_FULL n = 2 | S_FULL n = 1, because …>`.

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
- **Calls:** about 346, plus infrastructure retries.
- **Cost:** about $1.55 at E6's observed rates; the harness estimate (`remand eval --estimate`) for the built bundles is `<COLD / WARM>`. The $10 budget covers the cold estimate with margin.
- **Time:** cells run one at a time. Mean case about 2.8 hours; worst case (every cell at E6's maximum latency, plus 30% for retries) about 8.9 hours. Latency grows with bundle size, so both figures are rescaled to the built bundles' sizes before launch: `<RESCALED MEAN / WORST CASE>`.
- With S_FULL at n = 1: about 334 calls, about $1.13, worst case about 7.1 hours.

## Not in part 4

- SNAP_L234, S_L234, C_L234, C_NEEDLE, A, B0 and the derived ENSEMBLE_HOLD are not run.
- No `_l2v2` (full-history L2) bundles are built for these missions.
- `mission_06_revoked` is still built and not run.
