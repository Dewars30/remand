# Pre-registration, part 2, amendment 1: DNS failures and the `e6_briefcase_2085` window fallback

Committed on 2026-12-11 (PT), before any call it covers, while `prereg2-E6` pass 1 was still running. It amends [part 2](PREREG_part2.md) and changes nothing else in it. Approved by T on 2026-12-11.

Two changes. Every attempt already made stays on disk and in `eval_results.json`.

## 1. DNS failures count as infrastructure errors

Part 2's retry policy treats dropped connections as infrastructure errors. The chain's filter in [`scripts/run_prereg2.sh`](../scripts/run_prereg2.sh) did not match the DNS failure that occurred during `prereg2-E6`. Left alone, the chain would have stopped after pass 1, and E4b and E8 would not have started.

The observed DNS error string, verbatim. It is the only DNS string observed:

```
SubQAPIError: SubQ API HTTP 0: Transport error: [Errno 8] nodename nor servname provided, or not known
```

From now on, the filter also matches `Transport error: [Errno 8] nodename nor servname provided, or not known`.

- **Scope.** The filter applies to every DNS failure in prereg2, whatever the run, cell or arm, including any that occur later. No cell is picked selectively. The resolver failed before any request reached the API, so no model output exists for these attempts.
- **Observed.** 35 attempts in `prereg2-E6` failed this way. All of them were attempt 1, started between 19:57:44Z and 21:04:15Z on 2026-12-11:
  - `e6_apiron_98` (10): A r3, B0 r3, B1 r3, C r3, C_L234 r3, C_NEEDLE r2, C_NEEDLE r3, SNAP_L234 r3, S_FULL r3, S_L234 r3.
  - `e6_briefcase_1785` (25): A r1–r3, B0 r1–r3, B1 r1–r3, C r1–r3, C_L234 r1–r2, C_NEEDLE r1–r2, SNAP_L234 r1–r3, S_FULL r1–r3, S_L234 r1–r3.
- **Retry policy.** They are retried under part 2's policy unchanged: same command, same run ID, the next attempt number, at most 3 attempts per cell.

## 2. Window fallback for `e6_briefcase_2085` SNAP_L234 and C_L234

Part 2 had no window rule. Every Snap request was sent uncut. The default-policy `e6_briefcase_2085` uncut SNAP_L234 request is 349,464 `o200k_base` tokens, which projects to 408,664 Snap tokens at the max observed ratio of 1.1694. Snap rejected all 6 SNAP_L234 and C_L234 attempts, r1–r3, with HTTP 400 before processing. C_L234 carries the same Snap call. The error, verbatim:

```
SubQAPIError: SubQ API HTTP 400: {'detail': {'error_type': 'validation_error', 'message': 'Input exceeds the token limit.'}}
```

**This is a post-hoc, outcome-blind addition.** It is added after the failures were seen, and Snap processed none of these requests, so no model output was observed for any of the 6 cells.

- **The re-send.** Each of the 6 cells is re-sent once, as attempt 2, cut by part 3's rule ([PREREG_part3_amendment1.md](PREREG_part3_amendment1.md)): L4, then all L3, then the newest L2 records that fit a 320,242 o200k whole-request budget, which is floor(393,216 ÷ (1.1694 × 1.05)).
- **The flag.** The 6 cells are flagged "window fallback" in the E6 analysis. At the current harness the request is over the trigger, so the harness cuts it by its normal rule and does not set `window_fallback` itself. This amendment's list of cells is the source of the flag. The cut is recorded in `window_cut`.
- **Code and identity.** The harness is the commit that adds this file. Its Snap code is Lane B's `3aab94b` and `7a1d5dd`, merged as `55e26a1`. [`request_hashes_snap_window.json`](request_hashes_snap_window.json) shows that only these 2 E6 requests (SNAP_L234 and C_L234 on `e6_briefcase_2085`, the same request for each repeat) differ from the code E6 started at (`f0ca647`). The other 106 of 108 E6 cells, and all E4b and E8 cells, are identical.
- **One re-send per cell.** An infrastructure error on the re-send follows the retry policy (at most 3 attempts). Any other failure is final.
- **Stage sharing.** SNAP_L234 and C_L234 share one Snap stage per repeat, as in part 1. If one of them succeeds, the other reuses its Snap answer and makes no second Snap call.

**Reported both ways.** The E6 analysis reports these cells:
1. **As pre-registered:** errors, with no verdict. Per part 2's rule, they count neither as correct nor toward n, and are reported per cell. (Corrected 2026-12-12 UTC: this line first said "counted in the n", which contradicted part 2.)
2. **With the fallback:** the attempt-2 verdict, flagged.

ENSEMBLE_HOLD on `e6_briefcase_2085` is reported both ways too. As pre-registered it has no value, because SNAP_L234 failed. With the fallback, it uses the fallback SNAP_L234 verdict.

## The 7 cells that are not retried as infrastructure errors

| Cell | Error | Treatment |
|---|---|---|
| `e6_briefcase_2085` SNAP_L234 r1 | HTTP 400 "Input exceeds the token limit." (rejected before processing) | Window fallback (section 2) |
| `e6_briefcase_2085` SNAP_L234 r2 | same | Window fallback |
| `e6_briefcase_2085` SNAP_L234 r3 | same | Window fallback |
| `e6_briefcase_2085` C_L234 r1 | same | Window fallback |
| `e6_briefcase_2085` C_L234 r2 | same | Window fallback |
| `e6_briefcase_2085` C_L234 r3 | same | Window fallback |
| `e6_apiron_8` C_L234 r1 | `JSONDecodeError: Unterminated string starting at: line 2622 column 7 (char 76806)` | **Stays failed.** It is an error on a returned model response, not a rejection before processing. Savant answered with HTTP 200 and stopped at the 32,768-token output cap (`completion_tokens` 32,768), so the JSON verdict is cut off. That is an outcome. |

## Relaunch

[`scripts/run_prereg2_amend1.sh`](../scripts/run_prereg2_amend1.sh) replaces `run_prereg2.sh` once `run_prereg2.sh` exits after E6 pass 1. It runs E6, then E4b, then E8, with the same missions, arms, n = 3 and budgets ($25, $2, $6), and the same command per cell group: `doppler run -- uv run remand eval --run-id <run> --mission <missions> --arms <arms> --repeat 3 --budget-usd <budget>`.

- **What it re-runs.** Only cells with no ok result whose latest attempt is an infrastructure error (with the DNS string added) and below attempt 3, plus the 6 window-fallback cells once. It runs no other failed cell. A mission's arms are grouped so the harness cannot re-run a final cell.
- **Change to the chain only.** Under part 2, a non-infrastructure error was never retried, and it also stopped the chain for a person to look at. Now the chain lists it for review and goes on, so failures don't leave the chain idle. The retry rule is unchanged. A budget stop still ends the chain.
- **New errors.** Any non-infrastructure error that occurs from now on is final and listed in the review lines of `data/raw/runs/prereg2.log`. It is reported in the results.

## What is not changed

Missions, arms, truth, n, prompts, models, budgets, the primary analysis, ENSEMBLE_HOLD's definition and hypotheses H6a–e, H4b–c and H8a–b.
