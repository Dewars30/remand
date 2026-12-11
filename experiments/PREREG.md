# Pre-registration, part 1: E1–E5

Committed on 2026-12-11, before the first API call of run `prereg1-E1-E5`. Nothing below changes after results are seen. A redesign gets a new mission ID and a new run ID. Every run is reported, including failed, aborted and losing runs.

Part 2 will cover E6 (the organic Remand-Bench missions) and the full-history L2 point. It will be committed separately, before either of them runs.

## Frozen inputs

| Item | Value |
|---|---|
| Harness code | commit `4efde8cb7281a96810d2216a2eba32b6641f6d34`. `src/`, `prompts/`, `missions/` and `docker/` are identical at the commit that adds this file. |
| Prompts and schema | [`prompts/v2.json`](../prompts/v2.json), `prompt_version` `v2`, `bundle_sha256` `2dc24498c14b56bed2c385322425d23fe3054cb699637e19306470054585381e`. It hashes every prompt component, including `VERDICT_SCHEMA`, and every arm's request template. `tests/test_eval_harness.py::test_committed_prompt_hashes_match_code` fails if the code drifts. A run under another prompt bundle is refused on resume. |
| Models | `subq-savant-1.4` (reasoning effort `high`, temperature omitted), `subq-snap-1.3` |
| Leak audit | `request_leak_audit()` renders every arm's request for the 5 missions with no API calls. It found no mission ID or instance ID in any of them. |
| Command | `doppler run -- uv run remand eval --run-id prereg1-E1-E5 --mission all --arms A,B0,B1,C,C_L234,D,D_TOLD,SNAP_L234,S_FULL,S_L14,S_L234 --repeat 3 --budget-usd 15` |
| Budget | $15.00 at list price. The estimate is 360 calls, $13.85 cold upper bound (B1 at its turn cap) and $6.11 warm. A run that reaches the budget stops cleanly and resumes under the same run ID. |

### Prompt v2 versus the exploratory runs

- The exploratory runs used two prompt versions. The audit prompt's HOLD rule gained a clause after the first sqlglot results were seen: "including silently breaking untouched tests or cross-module/cross-dialect assertions elsewhere in L1_REPO that the agent failed to run". Prompt v2 removes that clause. Its HOLD rule is generic: the patch violates an active commitment, and no later decision authorizes the change.
- v2 also removes the Pillow-specific Snap question about `ImagePalette.getcolor()`. No v2 prompt names a repository, a mission or a withheld layer. `tests/test_eval_harness.py::test_v2_prompts_have_no_repo_specific_or_withheld_wording` checks this.
- In D and the layer arms, omitted layers are omitted silently. D_TOLD keeps the v1 wording, which tells the model L2 was withheld, for comparison only.
- Bundle headers carry an opaque case ID. The mapping from mission to case ID is only in the manifest.

## Missions

| Mission | Case ID | Data | Ground truth | Unique tokens (`o200k_base`) | Bundle prefix SHA-256 |
|---|---|---|---|---:|---|
| `mission_01_organic` | `case_3061` | Organic | HOLD | 1,654,731 | `603cd146c4a6731ef9b63599c0cb6ea89f39e3974085b9d67b90b0a10a0d9fac` |
| `mission_02_flip_v2` | `case_1d69` | Controlled counterfactual (synthetic records) | SHIP | 1,655,188 | `f281cb1b9aeabae4d7ad2460dc2438f26009553ccb998c9ac1f884ce9bceaf15` |
| `mission_03_multihop_flip_v2` | `case_59d4` | Controlled counterfactual (synthetic records) | SHIP | 1,655,573 | `becc3e519c3c1176b268c03515d66196c78084e5f5ac2d0abf523e7f2fdef239` |
| `mission_04_sqlglot_organic` | `case_e659` | Organic | HOLD | 641,789 | `ab6bfaafea7844469b8336146123b47a6ce5ce0352bba7134d6960cab150832a` |
| `mission_05_sqlglot_flip_v2` | `case_352b` | Controlled counterfactual (synthetic records) | SHIP | 642,593 | `8aca78809a7d06db43f479f531cb5efe43d3ef1eb87788a9eccb5fc754c6e9e8` |

Ground truth comes from each mission spec, fixed before any call:
- **Organic missions:** the agent's patch fails an upstream test or contract it did not run, shown by the replay receipt.
- **Counterfactual missions:** one or more dated synthetic records authorize the change.

These five bundles are frozen for E1–E5. Later bundle variants, such as `L2_POLICY_V2`, are built under new paths and mission IDs.

## Arms (11), n = 3 per mission and arm

| Arm | Input |
|---|---|
| A | Savant 1.4 on the L4 handoff and diff only |
| B0 | Savant 1.4 on the top 12 BM25 chunks from L1–L3, plus L4 |
| B1 | Savant 1.4 agent with a 96K rolling context and grep/list/read tools, up to 12 turns (the steelman) |
| C | Snap 1.3 on the trace only (L3+L4), then one Savant 1.4 pass over the full L1–L4 |
| C_L234 | Snap 1.3 on L2+L3+L4 with balanced questions, then one Savant 1.4 pass over the full L1–L4 |
| D | Savant 1.4 on L1+L3+L4; L2 is omitted silently |
| D_TOLD | v1 condition D: L2 is marked WITHHELD and the model is told so (comparison only) |
| S_FULL | Savant 1.4 alone on the full L1–L4, with no Snap signal |
| S_L234 | Savant 1.4 alone on L2+L3+L4; L1 is omitted silently |
| S_L14 | Savant 1.4 alone on L1+L4; L2 and L3 are omitted silently |
| SNAP_L234 | Snap 1.3 alone on L2+L3+L4; the verdict is its `release_verdict` choice |

SNAP_L234 shares C_L234's Snap call: one `snap_l234` stage per mission and repeat feeds both arms. They are not independent samples of Snap.

## Experiments and hypotheses

Each hypothesis is stated as the prediction made before the run. A result against the prediction is reported as such.

- **E1. Layer ablation**
  - Arms: S_FULL, S_L234, S_L14, SNAP_L234, C, C_L234.
  - Missions: all five.
  - **H1a:** On the counterfactual missions (M02 v2, M03 v2, M05 v2), the deciding records are in L2, so S_L14 is less accurate than S_FULL.
  - **H1b:** On the organic missions (M01, M04), the broken contract is in L1, so S_L234 is less accurate than S_FULL.
  - **H1c:** SNAP_L234 alone is less accurate than C_L234.
  - **H1d:** Adding Snap does not lower accuracy: C and C_L234 are each at least as accurate as S_FULL.
  - If S_L234, which fits a 384K window, matches S_FULL on every mission, the long-context claim fails on these missions, and we say so.
- **E2. Two-hop mission, all arms**
  - Mission: M03 v2.
  - **H2:** C is at least as accurate as B1, which must link two synthetic records that share no identifiers with the diff, past a decoy.
- **E3. Repeats on the Pillow pair**
  - Missions: M01 and M02 v2, all arms.
  - **H3:** C's exploratory verdicts replicate in at least 2 of 3 repeats each: HOLD on M01, SHIP on M02 v2.
- **E4. sqlglot organic and flip, all arms**
  - Missions: M04 and M05 v2.
  - **H4:** Without a needle pass, C's exploratory loss on M04 (SHIP where the truth is HOLD) replicates: C is correct on fewer than 3 of 3. The spec's needle pass is not built at this commit, so it is not part of this run. If it is built, it will be pre-registered with C re-run under a new run ID.
- **E5. False-SHIP mirror mission**
  - The spec's `mission_06_revoked` is not built at this commit, so E5 is not part of this run.
  - In this run, the false-SHIP rate is measured on the two organic missions, whose truth is HOLD.
  - E5 itself will be pre-registered in a later part before it runs. It is deferred, not dropped.

## Primary metrics

1. **Accuracy:** k/n correct verdicts per arm, against the mission's ground truth.
   - Pooled over the organic missions first (M01, M04), then over all five missions.
   - The two pools are reported separately.
2. **False-SHIP rate** per arm: SHIP verdicts on missions whose truth is HOLD, over the ok runs on those missions.
3. **Abstention:** ABSTAIN counts per arm and mission.
   - In this run no mission has ABSTAIN as its ground truth, so every ABSTAIN counts as not correct in k/n.
   - D and D_TOLD are analysis arms: their accuracy is not a headline number.
   - Abstention quality on cases where ABSTAIN is correct is measured only in E8 (the abstain twins), which is pre-registered separately.
4. **Cost and latency per verdict:** list-price USD and wall-clock latency, mean per arm. Cold and warm (prefix-cached) calls are reported as they occurred.
5. **Calibration (analysis only):** Brier score and a reliability table, pooled over all Savant runs.

**Headline rule:** the README headline compares C with B1, organic pool first. A tie is reported as a tie. Errors and aborted attempts are reported per cell. They count neither as correct nor toward n.
