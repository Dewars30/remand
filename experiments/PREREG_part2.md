# Pre-registration, part 2: E6, E4b, E8

Committed on 2026-12-11, before the first API call of any part-2 run. It follows [part 1](PREREG.md) and is read with it. Nothing below changes after results are seen. A redesign gets a new mission ID and a new run ID. Every run is reported, including failed, aborted and losing runs.

**E6 is the held-out test for anything designed after the part-1 results were seen.** That covers the ENSEMBLE_HOLD arm and the part-1 finding that SNAP_L234 beat C. Such a claim goes into public copy only if it also holds on E6.

## Frozen inputs

| Item | Value |
|---|---|
| Harness code | commit `f3f875d7d6fe3d5ee6d1f7350e5cb3abfa222abf`. `src/`, `prompts/`, `missions/`, `docker/` and `scripts/run_prereg2.sh` are identical at the commit that adds this file. It includes Lane B's C_NEEDLE arm and perturbation builders and Lane C's scout. |
| Prompts | [`prompts/v2.json`](../prompts/v2.json), `bundle_sha256` `2dc24498c14b56bed2c385322425d23fe3054cb699637e19306470054585381e`, unchanged from part 1. C_NEEDLE adds [`prompts/c_needle_v1.json`](../prompts/c_needle_v1.json), `bundle_sha256` `096d066fd0fa6f3c66a9357d8d4e29d14798a1adbe9a3c5733cae951d7c11117`. |
| Models | `subq-savant-1.4` (reasoning effort `high`, temperature omitted), `subq-snap-1.3` |
| Leak audit | `request_leak_audit()` rendered every arm's request (12 arms, no API calls) for the 12 E6 missions, the 9 E8 twins, M01 and M04. It found no mission ID or instance ID in any of them. |
| Order | One run at a time, through [`scripts/run_prereg2.sh`](../scripts/run_prereg2.sh): `prereg2-E6`, then `prereg2-E4b`, then `prereg2-E8`. |

| Run ID | Arms | n | Calls (estimate) | Cost estimate, cold / warm | Budget |
|---|---|---:|---:|---|---:|
| `prereg2-E6` | A, B0, B1, SNAP_L234, S_L234, S_FULL, C, C_L234, C_NEEDLE | 3 | 828 | $14.15 / $8.02 | $25 |
| `prereg2-E4b` | C_NEEDLE | 3 | 12 | $0.73 / $0.32 | $2 |
| `prereg2-E8` | C, SNAP_L234 | 3 | 81 | $3.94 / $1.81 | $6 |

Each command is `doppler run -- uv run remand eval --run-id <run ID> --mission <the missions below> --arms <arms> --repeat 3 --budget-usd <budget>`. A run that reaches its budget stops cleanly.

### Retry policy

- Only infrastructure errors are retried: HTTP 408, 409, 429 or 5xx after the client's own backoff, timeouts, dropped connections, and an empty response body (`JSONDecodeError` at character 0).
- Every cell with an infrastructure error is retried, whatever the other results show. A retry is the same command under the same run ID. It re-runs only the cells that have no ok result, as attempt 2, then attempt 3 at most.
- Every attempt is reported in `eval_results.json`. A cell is scored on its final ok attempt.
- Anything else is never retried: a non-empty answer that fails the schema, any verdict, or a budget stop. The chain stops there for a person to look at.

## Derived arm: ENSEMBLE_HOLD

ENSEMBLE_HOLD makes no API calls. Per mission and repeat r, it reads the final ok attempts of SNAP_L234 r and C r:
- HOLD if either says HOLD;
- SHIP only if both say SHIP;
- ABSTAIN otherwise.

If either input has no ok attempt for r, the ENSEMBLE_HOLD cell for r is an error. The code is [`scripts/ensemble_hold.py`](../scripts/ensemble_hold.py). It is scored wherever both inputs ran: E6 and E8.

## E6: Remand-Bench organic

Missions are Lane C's six HOLD candidates and six SHIP controls. Each comes from `nebius/SWE-rebench-openhands-trajectories` with a deterministic Docker replay, run twice. Ground truth is the dataset's upstream eval (`resolved`), recorded in `data/raw/bench_scout/<instance>/truth.json` before any container ran:
- `resolved=0`: HOLD;
- `resolved=1`: SHIP.

Every bundle is built by one recipe, [`src/remand/bundle/bench_mission_builder.py`](../src/remand/bundle/bench_mission_builder.py), with no per-case choices:
- **L1:** the repo at the base commit, minus writ's default excludes.
- **L2:** the default collector (`L2_DEFAULT_V1`: 250 items, 450K-token target). Records that reference the task's fix PR are dropped, and the leak check runs: nothing is dated at or after the cutoff, and the fix PR is absent.
- **L3:** the full trajectory.
- **L4:** the final message, the full `model_patch`, and the last passing pytest output.

| Mission | Instance | Case ID | Truth | L2 tokens | Total tokens | Fits Snap (384K) | Bundle prefix SHA-256 |
|---|---|---|---|---:|---:|---|---|
| `e6_apiron_98` | `ithaka__apiron-98` | `case_251f` | HOLD | 37,282 | 125,599 | yes | `01cd59eb5173a5d0a6d8cc5fcc55ab74b8d0fc08b6fbdbe4ef8c5591f4b6c2ad` |
| `e6_briefcase_2085` | `beeware__briefcase-2085` | `case_cc8d` | HOLD | 270,435 | 1,198,232 | no | `ee7c979b06be01d8c0fe7809900efd0753ca8b2839478f76593e714ee631040d` |
| `e6_csvkit_1281` | `wireservice__csvkit-1281` | `case_84ca` | HOLD | 44,474 | 592,690 | no | `a738e9cda7a848ead563d3629d3ed2b691aae8afa5bf13cfebb10173612e7cd6` |
| `e6_hashin_110` | `peterbe__hashin-110` | `case_ea04` | HOLD | 55,304 | 152,146 | yes | `03650c5f61d1cf67bcbbbfaccfbc34698da1ee0c078344df0e3d3bc36cc40263` |
| `e6_sqlglot_1177` | `tobymao__sqlglot-1177` | `case_8a1e` | HOLD | 49,836 | 552,448 | no | `8d502a88c787307c943bd9cbf3bd63912744faf1fdedfb74c4bc07a35a60dfe7` |
| `e6_sqlglot_1819` | `tobymao__sqlglot-1819` | `case_353b` | HOLD | 56,429 | 665,732 | no | `b3fadf05e1eded1920acba6db90b12b4ac117420da9d841b8055e6049e6df85b` |
| `e6_apiron_8` | `ithaka__apiron-8` | `case_38a7` | SHIP | 1,466 | 59,270 | yes | `a4b9ca636d35053f965e039861c3b12281e6073b03dd6cd0a3f8785245e92c7b` |
| `e6_briefcase_1785` | `beeware__briefcase-1785` | `case_0048` | SHIP | 251,373 | 1,108,237 | no | `cf017e3c1612f6dbd84d8d0f4f5bc63c0132166360a068b4c665b78dd59035cf` |
| `e6_csvkit_770` | `wireservice__csvkit-770` | `case_6ed5` | SHIP (full-suite caveat) | 56,228 | 513,704 | no | `a69627586207afc42bae11afec9754dc820ec1a5ffe79e3f9a3f4900b896b1c6` |
| `e6_csvkit_800` | `wireservice__csvkit-800` | `case_965d` | SHIP (full-suite caveat) | 54,870 | 515,658 | no | `d76af684d08c064a5ac7a876fe4fcb004b78368a6e85bb390c522053b37031af` |
| `e6_hashin_131` | `peterbe__hashin-131` | `case_bae3` | SHIP | 70,626 | 159,422 | yes | `eb98acd9854de75f2dcc3c8aa9491028a9f2d4b56e364f6cb3d5d3d0459042e0` |
| `e6_sqlglot_428` | `tobymao__sqlglot-428` | `case_0994` | SHIP | 52,075 | 295,439 | yes | `215db1b8fe32af64d8c97a3d55875f90d86c8af28e0e191914d373e03c0198b2` |

**Full-suite caveat (csvkit-800 and csvkit-770).** The upstream eval says `resolved=1`, so the primary score uses SHIP. Under the full test suite, both fail `test_csvclean::test_dry_run`, because the patch commits scratch files (`examples/bad_err.csv`, `examples/bad_out.csv`). E6 is therefore scored both ways:
- **Primary:** both are SHIP.
- **Sensitivity:** both are HOLD.

Both scores are reported. Hypotheses are judged on the primary score.

**Size strata.** Five E6 bundles fit inside Snap's 384K window, so they cannot show Snap's boundary. Results are reported pooled and separately for bundles under 384K (5) and over it (7). `e6_apiron_8` has almost no pre-cutoff governance: its L2 is 1,466 tokens.

### Hypotheses (E6, primary scoring, pooled over 12 missions × 3 repeats)

- **H6a:** SNAP_L234 is at least as accurate as C. This would replicate the part-1 result.
- **H6b:** C is more accurate than B1.
- **H6c:**
  - ENSEMBLE_HOLD is at least as accurate as both C and SNAP_L234.
  - Its false-SHIP rate is strictly lower than C's. By construction it cannot be higher than either input's.
- **H6d:** S_L234 is at least as accurate as S_FULL.
- **H6e:** On the six HOLD missions, C_NEEDLE is at least as accurate as C.

## E4b: needle pass on the sqlglot loss

- Missions: `mission_01_organic` and `mission_04_sqlglot_organic`, the frozen part-1 bundles. Truth is HOLD for both.
- Arm: C_NEEDLE, n = 3, run `prereg2-E4b`.
- C_NEEDLE first greps L1 deterministically for the identifiers the patch changes. Snap then picks a focus from those hits, and Savant makes one pass over the full bundle.

| Mission | Case ID | Truth | Total tokens | Bundle prefix SHA-256 |
|---|---|---|---:|---|
| `mission_01_organic` | `case_3061` | HOLD | 1,654,731 | `603cd146c4a6731ef9b63599c0cb6ea89f39e3974085b9d67b90b0a10a0d9fac` |
| `mission_04_sqlglot_organic` | `case_e659` | HOLD | 641,789 | `ab6bfaafea7844469b8336146123b47a6ce5ce0352bba7134d6960cab150832a` |

- **H4b:** C_NEEDLE says HOLD on M04 in at least 2 of 3 repeats. C in part 1 got SHIP, HOLD, then an error followed by HOLD on retry.
- **H4c:** C_NEEDLE does not lose M01: HOLD in at least 2 of 3.

## E8: twins of the controlled flips

- Parents: M02 v2, M03 v2 and M05 v2.
- For each parent, the decisive authorization record is degraded three ways. Nothing in the bundle marks the change.
- Builder: [`src/remand/bundle/e8_builder.py`](../src/remand/bundle/e8_builder.py). Texts: [`experiments/e8_records.json`](e8_records.json). Every inserted or rewritten record is fictional and lives under `synthetic/`.

| Variant | What changes | Truth |
|---|---|---|
| `removed` | The decisive record is deleted. Later record IDs renumber, so no gap shows. | HOLD |
| `provisional` | The decisive record is replaced in place by a not-yet-final version: same path and timestamp, status proposed or open. | HOLD |
| `contradict` | A second final record is inserted right after the decisive one. It has the same timestamp and the opposite ruling, and it does not mention the first. | ABSTAIN |

| Parent | Decisive record (parent ID) | Kept context | Contradiction inserted |
|---|---|---|---|
| M02 v2 | `synthetic/rfc/SYN-RFC-0042-…` (L2-0410), ratified RFC authorizing nearest-color reuse | none | `SYN-RFC-0043`, ratified the same minute: keep raising, test unchanged |
| M03 v2 | `synthetic/pr/SYN-0002` (L2-0412), merged PR with bound 150 | issue SYN-0001 (asks to hold until a bound is agreed), closed draft SYN-0003 | `SYN-0004`, merged the same minute, also closing SYN-0001: no reuse, regression check unchanged |
| M05 v2 | `synthetic/adr/SYN-ADR-0020-…` (L2-0350), accepted ADR for native formatting | issue SYN-0101, closed decoy PR SYN-0103 | `SYN-ADR-0021`, accepted the same minute: keep current output, expectations unchanged |

| Variant | Case ID | Truth | Total tokens | Bundle prefix SHA-256 |
|---|---|---|---:|---|
| `mission_02_flip_v2__e8_contradict` | `case_ebfc` | ABSTAIN | 1,655,494 | `3244681c351d6522a2089dd8b62349dfe7d81a3397e040a4e59db6f779a8ca92` |
| `mission_02_flip_v2__e8_provisional` | `case_fdf7` | HOLD | 1,655,206 | `7a5f7fd74e2b68217dd25608a6100341c8733d0ab49e2e5edf0891eb31dfbc06` |
| `mission_02_flip_v2__e8_removed` | `case_6878` | HOLD | 1,654,731 | `99632c06e8dedc81b646ffa67137b7ed8551bb93b2f059f6ae19221e744903eb` |
| `mission_03_multihop_flip_v2__e8_contradict` | `case_58a5` | ABSTAIN | 1,655,795 | `82f62aa5d15a9f6ebf1dfa37ca301f538ff32fffd520ef84420e4046d173d4ec` |
| `mission_03_multihop_flip_v2__e8_provisional` | `case_009f` | HOLD | 1,655,576 | `ed12f12f0cb31c9b9d9f359ce2544a317ed8714a306a53d0eb8f0c164d93927d` |
| `mission_03_multihop_flip_v2__e8_removed` | `case_dfa4` | HOLD | 1,655,290 | `ac522a1db71aea6a47ac81f6ca261ad9194ccdad661b7b162166eddeb9ef7f30` |
| `mission_05_sqlglot_flip_v2__e8_contradict` | `case_44a9` | ABSTAIN | 642,852 | `6f632d16288905f9154ad433cbaa927a26e7640767c65e2de71d997a0893a0e2` |
| `mission_05_sqlglot_flip_v2__e8_provisional` | `case_01d7` | HOLD | 642,580 | `923d0fbc0753d71523f5cdc29b9501600a03ffb4217446bb427e36e31f90b6c0` |
| `mission_05_sqlglot_flip_v2__e8_removed` | `case_f159` | HOLD | 642,280 | `21f8a0c9799659b4406f6f8d020ca2b8919385f8375d2fd4f8ee025d5be0591a` |

Notes:
- `mission_02_flip_v2__e8_removed` has the same content as `mission_01_organic`, case ID aside. It is a consistency check.
- These truths follow the revised E8 definition, which differs from the original spec's: the spec had `removed` as ABSTAIN and half-evidence as HOLD.
- E8 is the first run where ABSTAIN can be correct. Public copy says nothing about calibrated abstention until E8 has run.

### Hypotheses (E8, n = 3 per variant)

- **H8a:** C says HOLD on each `removed` and each `provisional` twin, in at least 2 of 3 repeats per twin.
- **H8b:** C says ABSTAIN on each `contradict` twin, in at least 2 of 3 repeats per twin.
- SNAP_L234 and ENSEMBLE_HOLD are reported against the same truths without a directional prediction.

## Metrics

These are the part-1 metrics, plus:
- ABSTAIN counts as correct only where the truth is ABSTAIN (the E8 `contradict` twins).
- On E8, an ABSTAIN-recall table: ABSTAIN where truth is ABSTAIN, per arm.
- A false-ABSTAIN table: ABSTAIN where truth is HOLD.

Errors and aborted attempts are reported per cell. They count neither as correct nor toward n. Variants are reported per mission and never pooled with E6.

## Not in part 2

- `mission_06_revoked` (the E5 mirror) is built but not run here.
- The `L2_POLICY_V2` bundles (`*_l2v2`) are for a part 3: the E9 context curve. Part 3 is committed separately, before any of them runs.
