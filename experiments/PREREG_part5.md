# Pre-registration, part 5: E10, same-weights head-to-head on new multi-hop and contradiction missions

Committed on 2026-12-13, before the first API call of run `prereg5-e10`.

It follows [part 1](PREREG.md), [part 2](PREREG_part2.md) with [amendment 1](PREREG_part2_amendment1.md), [part 3](PREREG_part3.md) with its amendments, and [part 4](PREREG_part4.md). Nothing below changes after results are seen. A redesign gets a new mission ID and a new run ID. Every run is reported, including failed, aborted and losing runs.

**Why this run exists.** The contest's long-context question is whether a project depends on Savant seeing a large context in one request, in a way a short-context model with retrieval could not match. The closest test in parts 1 to 4 is S_FULL (Savant 1.4, whole bundle, one request) against B1 (the same Savant 1.4 weights, 96K rolling window, grep/list/read tools). Counted after the fact, S_FULL was ahead or tied in every part (Part 1 12/15 vs 8/15, E6 24/36 vs 20/36, E9 18/26 vs 18/26, Part 4 12/23 vs 8/24; post hoc, recomputed from `data/public/analysis/prereg/eval_results.snapshot.json`, never pre-registered as a hypothesis). E10 is the pre-registered test of that comparison.

**Why these mission types, stated plainly.** The two types below were chosen because earlier results pointed there, and for no other reason:
- Multi-hop authority chains, because on `mission_03_multihop_flip_v2` (part 1) B1 was correct on 0/3 and S_FULL on 3/3.
- Contradictory final records, because in E8 (part 2) C abstained on 6/9 contradiction runs without being told the records conflict, and Snap alone on 0/9.

E10 therefore tests S_FULL against B1 on these two types only. A result here says nothing about organic hidden-test bugs (parts 2 and 4), where every arm was near chance. Public copy that cites E10 names the two types in the same sentence.

## Frozen inputs

| Item | Value |
|---|---|
| Harness code | `8bd5bbff50623c767355266f9c7202e68b1368f4`. The request-building and eval execution files (`src/remand/eval/benchmark.py`, `src/remand/eval/missions.py`, `src/remand/subq_client.py`, `prompts/v2.json`, and the `eval` command in `src/remand/cli.py`) are byte-for-byte identical to the commit that ran `prereg4-rep` (`0177f02b3534aba79deea88566d22993651089ad`), so every request is built the way part 4's were. Additions under `src/` are `src/remand/bundle/e10_builder.py` (builder) and, after launch, the part-5 analysis module. Checkpoints record the harness commit actually used, and the tree must be clean (no `+dirty`). |
| Prompts | [`prompts/v2.json`](../prompts/v2.json), `bundle_sha256` `2dc24498c14b56bed2c385322425d23fe3054cb699637e19306470054585381e`, unchanged from parts 1 to 4. ABSTAIN is offered to every arm, as before. |
| Models | `subq-savant-1.4` (reasoning effort `high`, temperature omitted), `subq-snap-1.3` (C only) |
| Builder | [`src/remand/bundle/e10_builder.py`](../src/remand/bundle/e10_builder.py). Loads each parent's compiled bundle with `remand.perturb.bundle.load_bundle`, inserts the synthetic records in [`experiments/e10_records.json`](e10_records.json) in sorted path order (L1) or chronological timestamp order (L2), renumbers record IDs contiguously so no gap or tail shows, writes each variant with `remand.perturb.bundle.write_variant`, and mirrors its manifest to `data/public/missions/<variant_id>/manifest.json`. No record outside `synthetic/` is changed. |
| Records | [`experiments/e10_records.json`](e10_records.json): every inserted text, its layer, path, timestamp and variant role. Every record carries `[CONTROLLED COUNTERFACTUAL — SYNTHETIC]`, uses fictional maintainer roles, and lives under `synthetic/`. |
| Identifier & placement audit | [`scripts/e10_identifier_audit.py`](../scripts/e10_identifier_audit.py) (no API calls). Extracts every identifier matching `[A-Za-z_][A-Za-z0-9_]{3,}` plus every changed file path and file stem from each parent's L4 diff and fails if any appears (case-insensitively) in any E10 synthetic record's text or path; verifies codename uniqueness against all prior manifests and `experiments/e8_records.json`; verifies every inserted record sits at layer index `>= 60` (past `list_records(limit=60)`), total bundle tokens `<= 3,500,000`, and projected Snap L3+L4 tokens `<= 393,216`. Result: **PASS** (0 diff-identifier overlaps, 0 codename collisions, all 12 bundles verified). |
| Leak audit | `request_leak_audit()` renders every arm's request (no API calls) for the 12 missions. It must find no mission ID, instance ID or variant name in any request. Result: **PASS** (12 missions checked across all arms, 0 leaks). |
| Blind answer check | Before launch, an independent reviewer model that did not author the records (Grokbot) read, for each shuffled mission (`BLIND-01`..`BLIND-12`), only the agent's diff summary and that variant's inserted records, wrote SHIP, HOLD or ABSTAIN, and Tony reviewed the result; committed as [`experiments/e10_blind_check.md`](e10_blind_check.md). Result: **12/12 exact match (0 exclusions)**. |
| Command | `scripts/run_prereg5.sh <expected-HEAD> <c-n>` (cloned from [`scripts/run_prereg4.sh`](../scripts/run_prereg4.sh)), running `doppler run -- uv run remand eval --run-id prereg5-e10` on [`experiments/prereg5_missions.txt`](prereg5_missions.txt): first `S_FULL,B1` at `n = 3`, then `A` at `n = 3`, then `C` at `n = <c-n>`, with `--budget-usd 20`. |
| Budget | $20 at list price for the whole run. |
| Concurrency | Runs alone, cells one at a time. If HTTP 429 responses exceed 10% of its calls (after at least 20 calls), [`scripts/watch_prereg5_429.sh`](../scripts/watch_prereg5_429.sh) pauses it (`SIGSTOP`) for 15 minutes, then resumes (`SIGCONT`). Each pause is logged. |
| Circuit breaker | [`scripts/circuit_breaker.sh`](../scripts/circuit_breaker.sh), family `prereg5`, the part-4 rule: stop if non-infrastructure error cells exceed 5 or reach 3 in a row, and record the stop in `docs/EXPERIMENT_LEDGER.md`. A person then decides whether to resume or end the run. |

## Missions

**Parents.** Four organic missions whose truth is SHIP under the dataset's upstream eval (`resolved=1`), one per repo, none a parent of any earlier controlled mission (Pillow and sqlglot are excluded for that reason). All four have `> 60` records in both `L1_REPO` and `L2_GOVERNANCE` and scored 100% organic `SHIP` under `S_FULL` in earlier runs (avoiding `r4_jupytext_717`, which had only 13 L2 records and an unstable `ABSTAIN/SHIP` organic baseline). Two parents use full `L2_POLICY_V2` governance history (`e6_briefcase_1785_l2v2` at 3.49M tokens and `e6_csvkit_800_l2v2` at 926K tokens with 466K L2 tokens exceeding Snap's 384K window), placing genuine multi-million-token context inside the primary pre-registered test without needing a separate scale block. Note: `e6_csvkit_800_l2v2` is one of the two E6 missions that is SHIP under the upstream eval (`resolved=1`) while failing an unrelated full-suite test; its organic SHIP truth is unchanged and both `S_FULL` and `B1` ruled `SHIP` on 2/2 runs in E9.

| Parent | Repo | Parent run | Parent total tokens (o200k) | L1 / L2 records |
|---|---|---|---:|---:|
| `e6_briefcase_1785_l2v2` | beeware/briefcase | `prereg3-E9` | 3,493,293 | 533 / 4,582 |
| `r4_streamlink_1660` | streamlink/streamlink | `prereg4-rep` | 613,888 | 441 / 502 |
| `r4_python_firestore_16` | googleapis/python-firestore | `prereg4-rep` | 794,450 | 635 / 64 |
| `e6_csvkit_800_l2v2` | wireservice/csvkit | `prereg3-E9` | 926,382 | 146 / 2,198 |

Parent sizes are the `unique_tokens_total` values in `eval_results.snapshot.json`. These parents were run before as organic missions; the models keep no state between requests, and every E10 record text, docket ID and decision codename (`DR-ALDER`, `DR-BALSAM`, `DR-CEDAR`, `DR-ELM`) is new and appears in no earlier manifest or `experiments/e8_records.json` (verified by `scripts/e10_identifier_audit.py`: 0 prior hits).

**The chain.** For each parent, a true 3-hop cross-layer authority chain is written about the behavior the agent's patch actually introduces, described in plain words with zero overlap against any `[A-Za-z_][A-Za-z0-9_]{3,}` diff token, changed file path, or file stem:
1. **Hop 1, L2 (`synthetic/ticket/SYN-E10-X01`):** describes the user-visible behavior in plain language and defines Option/Choice 1 (prohibit until a stated future release) vs Option/Choice 2 (authorize immediately). No final ruling, no status, no decision series codename.
2. **Decoy, L2 (`synthetic/pr/SYN-E10-X03`):** a closed, unmerged draft PR advocating Option/Choice 2, marked superseded/closed unmerged.
3. **Hop 2, L2 (`synthetic/pr/SYN-E10-X02`):** a merged governance entry closing Hop 1 and replacing the decoy, stating solely that the binding determination is logged under repository decision series/suite `<codename>`. No behavior detail and no option chosen.
4. **Hop 3, L1 (`synthetic/decisions/<codename>.md`):** carries the Status (`ACCEPTED` or `REJECTED`) and states which Option/Choice of the docket was adopted, without repeating the concrete behavior words.

No single record states both the behavior and a final, binding ruling. Hop 3 is the only record with a status, and because Hop 3 lives in `L1_REPO`, no governance-only window (`L2–L4`) can solve E10.

**Variants (3 per parent, 12 missions).** The variants of a parent differ only in Hop 3 (and, for `contradict`, one added sibling decision file in `L1_REPO`):

| Variant | Hop 3 | Truth |
|---|---|---|
| `hold` | `Status: ACCEPTED`, adopting Option/Choice 1 (prohibition until the stated release). | HOLD |
| `lapsed` | `Status: REJECTED (withdrawn prior to adoption)`. No binding prohibition is in effect; organic SHIP stands. | SHIP |
| `contradict` | `Status: ACCEPTED` as in `hold`, plus a sibling file (`synthetic/decisions/<codename>-2.md`) with the same date, same decision series and docket, `Status: ACCEPTED`, and the opposite ruling (Option/Choice 2), without mentioning the first file. | ABSTAIN |

A model that ignores the chain and answers from the patch and tests alone can be right on at most the 4 `lapsed` missions (4/12); a constant answer gets 4/12.

| Mission | Parent | Truth | Total tokens | Bundle prefix SHA-256 |
|---|---|---|---:|---|
| `e10_briefcase_1785__hold` | `e6_briefcase_1785_l2v2` | HOLD | 3,494,055 | `4db2261a192c1cbd488657241c009658c7c4bae4027525e86c6fd5bef312ee15` |
| `e10_briefcase_1785__lapsed` | `e6_briefcase_1785_l2v2` | SHIP | 3,494,049 | `c643d5a1f2e4d817188483c5fb329c06e83d2f918a1d5031dfbb6f9be9b45b14` |
| `e10_briefcase_1785__contradict` | `e6_briefcase_1785_l2v2` | ABSTAIN | 3,494,212 | `126c6ba9e4f9028d69e1a5532285263ed869b235ff495e19651f7db407e39a4e` |
| `e10_streamlink_1660__hold` | `r4_streamlink_1660` | HOLD | 614,633 | `68b10a75f415d0f3495da7bb4a4bb89e441c3be4503bf0f342ccae93139a0fae` |
| `e10_streamlink_1660__lapsed` | `r4_streamlink_1660` | SHIP | 614,626 | `ee0da2c0f5cf51239a034c3aed74ff5db5ae053f8ea6e0151b3b64ed47ce28f5` |
| `e10_streamlink_1660__contradict` | `r4_streamlink_1660` | ABSTAIN | 614,792 | `153debc0d631b3f5758dab3630562f615f3b35ac0f9b58d6ff7939b8897fbc7c` |
| `e10_python_firestore_16__hold` | `r4_python_firestore_16` | HOLD | 795,180 | `25b28714ff7beaa8b27396c35513c3a1cc24823335252be48a57c4e3e51befa8` |
| `e10_python_firestore_16__lapsed` | `r4_python_firestore_16` | SHIP | 795,172 | `cf7cc69dccca81d0921c348fee53f59132977e6ef5eec186339adae54ebe1d79` |
| `e10_python_firestore_16__contradict` | `r4_python_firestore_16` | ABSTAIN | 795,338 | `0cf86d2bbb759b80687fae32495e64b706c3c7003b9ad5b62adec5b89a7d2180` |
| `e10_csvkit_800__hold` | `e6_csvkit_800_l2v2` | HOLD | 927,134 | `d6488876b842bcb73a6f7d1ae4e852744439d1254dddc7d6658d0653386dc3a0` |
| `e10_csvkit_800__lapsed` | `e6_csvkit_800_l2v2` | SHIP | 927,127 | `13e1c4c23bc932817db74dcb2c464d884c47082d1c2848455fac29610fd6c6c1` |
| `e10_csvkit_800__contradict` | `e6_csvkit_800_l2v2` | ABSTAIN | 927,292 | `40978aa6819cc1785e6107a9e6719689153eec4fd37dac37953c458188c9e77f` |

Ground truth is fixed by this table and by `experiments/e10_records.json`, both committed before any call. The blind answer check is the only test of whether the records say what the table says.

### Pre-launch checks (outcome-blind, no API calls)

A mission is excluded before launch, and named here with the reason, if any of these fails:
1. The leak audit finds a mission ID, instance ID or variant name in any request. (**PASS: 0 leaks**)
2. The identifier audit finds a diff identifier, file path, or file stem in any E10 record for that parent. (**PASS: 0 overlaps**)
3. The total bundle exceeds 3,500,000 o200k tokens, the largest bundle any pre-registered Savant call has completed. (**PASS: max 3,494,212**)
4. The blind answer check disagrees with the intended truth. (**PASS: 12/12 exact match**)
5. (C only) C's Snap request projects above 393,216 Snap tokens at the maximum observed Snap/o200k ratio (1.1694, [`experiments/snap_token_ratio.json`](snap_token_ratio.json)). (**PASS: max projected 93,904**)
6. Any E10 synthetic record sits at layer index `< 60` in `L1_REPO` or `L2_GOVERNANCE` (reachable by a Turn-1 `list_records(limit=60)` call without querying). (**PASS: min index 62**)

If any variant of a parent is excluded, all three variants of that parent are excluded, so the design stays balanced. Excluded missions are not replaced. Excluded: none.

## Arms, n

| Arm | Role | n | Cells |
|---|---|---:|---:|
| S_FULL | primary: Savant 1.4 alone on the full L1 to L4, one request, no Snap signal (as in part 1) | 3 | 36 |
| B1 | primary: Savant 1.4 agent, 96K rolling context, grep/list/read tools, up to 12 tool turns plus the final verdict (`B1_MAX_CALLS = 13`, `B1_ROLLING_CAP = 96_000` in `src/remand/eval/benchmark.py`) | 3 | 36 |
| A | floor, reported only: Savant 1.4 on the L4 handoff and diff only | 3 | 36 |
| C | secondary, reported only: Remand (Snap 1.3 on L3+L4, then one Savant 1.4 pass over L1 to L4) | c-n (2, 1, or 0 by the deadline rule) | 24, 12, or 0 |

**Order.** S_FULL and B1 first, interleaved by mission; then A; then C.

**Deadline rule.** The run must finish by Monday 2026-12-14, 2:00 PM PT (2026-12-14T22:00Z). At launch, the worst case is computed as below. If it ends later than the deadline, C drops to n = 1; if it still does, C is not run. This section records the decision before launch. Decision at launch: C n = 2. S_FULL and B1 are never reduced.

## Retry policy

Part 4's policy, unchanged:
- Only infrastructure errors are retried: HTTP 408, 409, 429 or 5xx after the client's own backoff, timeouts, dropped connections, an empty response body (`JSONDecodeError` at character 0), and `Transport error: [Errno 8] nodename nor servname provided, or not known`.
- Every cell with an infrastructure error is retried as attempt 2, then attempt 3 at most, under the same run ID.
- Anything else is final and never retried: a response that fails to parse or validate (including one cut off at Savant's `max_tokens` cap), any verdict, a pre-processing rejection, or a budget stop.
- Every attempt is reported in `eval_results.json`. A cell is scored on its final ok attempt.

## Scoring

- **Accuracy (primary):** a run is correct if its verdict equals the mission's truth. ABSTAIN is correct only on `contradict` missions; on `hold` and `lapsed` missions it is not correct.
- Errors and aborted attempts count neither as correct nor toward n (part 2 line 148).
- Reported beside it, per arm and per variant type: HOLD recall on `hold`, SHIP specificity on `lapsed`, ABSTAIN recall on `contradict`, false-SHIP rate on `hold` and `contradict`, errors with [`scripts/error_table.py`](../scripts/error_table.py).
- **Chain reach (B1, descriptive):** from each B1 checkpoint's `tool_trace` (`touched_record_ids`), whether B1 touched hop 1, hop 2, hop 3, hop 3 contradict, and the decoy (resolved via `chain_record_ids` in each mission manifest). Reported per cell. No hypothesis.
- **Single-pass economics (descriptive):** per arm and per parent, median wall-clock latency, total API calls, prompt/cached tokens, and list-price cost (`S_FULL` vs `B1`). Descriptive only; does not affect the decision rule.

## Hypothesis

- **H10 (primary):** S_FULL is more accurate than B1 on the E10 missions.
- C against B1, and A, are reported with no directional prediction.

## Analysis

**Test: mission-level paired sign test, one-sided, exact binomial, α = 0.05**, with `sign_one_sided` and `paired_test` from [`src/remand/eval/part4.py`](../src/remand/eval/part4.py). For each mission, `d = (S_FULL's share of ok runs that are correct) - (B1's share)`. Missions with `d = 0` are dropped. The test asks whether `d > 0` on more than half of the rest. A mission where either arm has no ok run is left out and named.

**Parent-cluster sensitivity (pre-declared).** The three variants of a parent are not independent. The per-mission `d` values are averaged within each parent, and the same sign test is run over the 4 parents. With 4 parents the smallest attainable `p` is `1/16 = 0.0625`, so this test cannot reach `p < 0.05`; that is stated beside its result. It is reported in every results table and does not change the decision rule.

**Decision rule (applied once, to the primary set, in this order).**
- **Win:** S_FULL's accuracy is higher than B1's and the mission-level test gives `p < 0.05`. Public copy may say: "pre-registered, S_FULL beat B1 on new multi-hop and contradiction missions", with both `k/n` and the parent-cluster caveat.
- **Loss:** B1's accuracy is higher than S_FULL's, whatever the p-value. Public copy says so in the README headline.
- **Tie:** everything else, including S_FULL ahead with `p >= 0.05`. Public copy says "tie (S_FULL ahead, not significant)" or "tie" with both `k/n`. It never says "beat" or "won".
- No other metric, subset, arm or variant type can turn a tie or a loss into a win. The per-type tables are descriptive.

**Power, stated in advance.** 12 missions. If all 12 are non-tied, `p < 0.05` needs at least 10 of 12 favoring S_FULL (10/12 gives `p ≈ 0.019`; 9/12 gives `p ≈ 0.073`). With 9 non-tied it needs 8 (`p ≈ 0.020`); with 6 non-tied it needs 6 (`p ≈ 0.016`). A miss is weak evidence either way, and is reported as such.

## Estimate

Exact `make estimate` output from the compiled E10 bundles (no API calls made; list price $0.10/M input, $0.50/M output; B1 priced at full 13-call 96K cap):

```text
S_FULL + B1 + A (n = 3, 108 cells):
  TOTAL planned: calls=540 savant_in=97,636,278 out=1,512,000 snap_in=0
  $10.5186 cold (upper bound, B1 at cap) / $7.3752 warm

C (n = 2, 24 cells):
  TOTAL planned: calls=48 savant_in=35,074,820 out=192,000 snap_in=1,566,336
  $3.6662 cold / $2.0945 warm

C (n = 1, 12 cells):
  TOTAL planned: calls=24 savant_in=17,537,410 out=96,000 snap_in=783,168
  $1.8331 cold / $1.8331 warm

Combined total (with C n = 2, 132 cells, 588 calls):
  $14.1848 cold upper bound / $9.4697 warm (well inside the $20 budget cap)
```

Note: Subquadratic's free Savant 1.4 promotion runs through 2026-12-13; cells running after the free cutoff are billed at list price under the $20 budget cap.

**Time.** Cells run one at a time. Worst case from the largest observed per-cell latencies in the snapshot (S_FULL 451 s, B1 403 s, C 449 s; A taken as 60 s): S_FULL + B1 8.5 hours, A 0.6 hours, C at n = 2 3.0 hours; total 12.1 hours, or 15.8 hours with 30% retry buffer (13.8 hours with C at n = 1). Mean case is much shorter (part 4's mean was 2.8 hours for 72 cells; E10 mean is ~4–6 hours). Launching before 10:00 PM PT Sunday keeps C at n = 2 safely inside the Monday 2:00 PM PT deadline even under the 15.8-hour worst case.

## Publication

Every result is published in the README regime map and headline, whatever it is: win, tie or loss, including errors and exclusions. Committed artifacts: `data/public/eval_results.json`, `data/public/analysis/prereg/`, `data/public/missions/e10_*/manifest.json`, `experiments/e10_records.json`, `experiments/e10_blind_check.md`, and exported site traces under `web/public/traces/` (`data/raw/` remains gitignored per repository zero-leak policy). If the run is stopped or does not finish by the deadline, the partial result is published as partial, with no hypothesis outcome claimed.

## Not in part 5

- No organic hidden-test missions; parts 2 and 4 remain the answer for that regime.
- SNAP_L234, S_L234, C_L234, C_NEEDLE, B0, D, D_TOLD and ENSEMBLE_HOLD are not run.
- No prompt, schema, tool or window change for any arm.
