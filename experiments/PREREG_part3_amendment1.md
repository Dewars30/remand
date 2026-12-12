# Pre-registration, part 3, amendment 1: Snap-at-window budget measured in Snap tokens

Committed on 2026-12-11 (PT), before any attempt-2 call it covers. It amends [part 3](PREREG_part3.md) and changes nothing else in it. Approved by T on 2026-12-11.

## What failed

On every over-window bundle, every SNAP_L234 request in run `prereg3-E9` (harness `f6856e7e818e19c83e19bdfbaaf3c9815efea308`) returned HTTP 400 `validation_error`, "Input exceeds the token limit." Snap rejected each request before processing it.

The cause is a tokenizer mismatch. The over-window rule fit the state into Snap's 393,216-token window using `o200k_base` counts, and Snap's own tokenizer counts more tokens for the same text. On `mission_01_organic_l2v2` the request was 367,586 o200k tokens of state plus about 6,000 o200k tokens of questions, which is over the limit by Snap's count.

## What changes and what does not

Snap processed none of these requests, so no model output was observed for any of the 16 cells. The rule stays as pre-registered: L4, then all L3, then the most recent L2 records that fit. It is still reported as "Snap at window", with the cut recorded in `window_cut`.

Two things change, both measurements:

- **The fit.** It is now checked against Snap's count, estimated from the observed ratio between Snap's count and the o200k count.
- **The trigger.** Part 3 triggered the rule when the manifest's L2+L3+L4 exceeded 384K `o200k_base` tokens. The trigger is now the rendered uncut request (state + questions, in o200k tokens) times the max observed ratio, compared with 393,216.

In E9 both triggers pick the same 8 bundles, so the set of cut cells is the one part 3 projected.

## The new budget: trigger and margin rule (option 3)

The rule, as T set it:

> "Cut trigger: uncut SNAP_L234 request > 393,216 Snap tokens at the max observed ratio (1.1694), no margin. Cut bundles are fitted to the 1.05-margin budget (320,242 o200k)."

| Item | Value |
|---|---|
| Trigger | The rendered uncut SNAP_L234 request (state + JSON questions, o200k) × 1.1694 > 393,216. No margin is applied to the trigger. |
| Ratio sample | Every completed Snap call in prereg1 (E1–E5) and prereg2-E6 when the fix was written (n = 78): Snap's `input_tokens` ÷ o200k tokens of the same re-rendered request. See [`snap_token_ratio.json`](snap_token_ratio.json), produced by [`scripts/snap_token_ratio.py`](../scripts/snap_token_ratio.py). |
| Ratio | min 1.0871, median 1.118, max 1.1694. By call type: `snap_l234` n = 30, max 1.1694; `snap_trace` n = 32, max 1.1316; `needle` n = 16, max 1.123. The largest calibrated request is `e6_briefcase_1785` `snap_l234`: 311,130 o200k, 354,140 Snap. |
| Budget for cut bundles | The whole request (state, questions and every choice option) must be at most floor(393,216 ÷ (1.1694 × 1.05)) = 320,242 o200k. Question tokens count inside the budget, so there is no separate reserve: the state budget is 320,242 minus that bundle's question tokens. The highest projected Snap count is therefore 393,216 ÷ 1.05 = 374,491. |
| Recorded per call | `window_cut` records the ratio, the margin, the request budget, state and question tokens, the projected Snap tokens (full and sent), `l2_records_cut`, `l2_tokens_cut` and `oldest_l2_kept`. |
| Harness commit | **Phase over** (the 16 cells) starts at the commit that adds this file. Its code is Lane B's budget fix `3aab94b`, merged into `hardening/pre-submission`. **Phase under** (window fallback) starts after Lane B's fallback is merged: `cc55145`, plus a follow-up that flags a cell only if its failed earlier attempt was uncut under the current rule. That merge changes no first request; Lane B rendered 348 of 348 identical against `3aab94b`. Over-phase cells that run after that merge therefore send the same requests. Every checkpoint records the commit it ran at. |
| Request identity | [`request_hashes_snap_window.json`](request_hashes_snap_window.json), against the code each run started at (`42ea3d3` for part 1, `f0ca647` for part 2, `f6856e7` for E9). prereg1: 55/55 cells identical. E4b: 2/2 identical. E8: 18/18 identical. E9: 57/65 identical; the 8 changed cells are SNAP_L234 on the 8 over-window bundles, the same request for each repeat, so the 16 cells re-run here. E6: 106/108 identical; see "Part 2 cells this does not cover" below. `test_committed_prompt_hashes_match_code` passes with `prompts/v2.json` unchanged. Lane A independently re-rendered all 65 E9 requests at `3aab94b` (no API calls), and all 65 hashes match the file. |

Projected cut per bundle under the new budget (no API calls):

| Bundle | State sent + questions = request (o200k) | Projected Snap tokens | L2 records cut | L2 tokens cut |
|---|---:|---:|---:|---:|
| `mission_01_organic_l2v2` | 315,724 + 4,502 = 320,226 | 374,473 | 3,893 of 4,119 | 1,692,363 |
| `e6_briefcase_1785_l2v2` | 312,837 + 6,563 = 319,400 | 373,507 | 4,047 of 4,582 | 2,376,786 |
| `e6_briefcase_2085_l2v2` | 311,206 + 6,437 = 317,643 | 371,452 | 4,375 of 4,836 | 2,315,529 |
| `e6_csvkit_1281_l2v2` | 311,216 + 8,930 = 320,146 | 374,379 | 2,598 of 3,296 | 679,302 |
| `e6_csvkit_770_l2v2` | 308,701 + 11,495 = 320,196 | 374,438 | 1,068 of 2,109 | 185,773 |
| `e6_csvkit_800_l2v2` | 308,751 + 11,324 = 320,075 | 374,296 | 1,156 of 2,198 | 205,937 |
| `e6_sqlglot_1177_l2v2` | 308,983 + 11,108 = 320,091 | 374,315 | 2,205 of 3,187 | 425,142 |
| `e6_sqlglot_1819_l2v2` | 309,791 + 9,722 = 319,513 | 373,639 | 3,666 of 4,508 | 799,117 |

These cuts are larger than part 3's projection, which budgeted in o200k with a 16K reserve. Part 3's mission table stays as the record of what was projected then.

## Part 2 cells this does not cover

In `prereg2-E6`, the default-policy `e6_briefcase_2085` sends an uncut Snap request of 349,464 o200k, projected at 408,664 Snap tokens. Snap rejected all 6 of its SNAP_L234 and C_L234 attempts (r1–r3) with the same HTTP 400. Under the new code those 2 requests are cut, so they are the only changed part-2 requests, and they are ones Snap refused. C_L234's Savant request changes only because it carries the Snap answer. Those 6 cells belong to part 2, so this part-3 amendment does not re-run them. They stay reported as errors unless a separate part-2 amendment says otherwise.

## `e6_sqlglot_428_l2v2` is sent uncut

Its uncut request projects to under 393,216 Snap tokens, so it is under the trigger. Its manifest L2+L3+L4 is 331,966 o200k, which also keeps it in the under-384K size group. Its SNAP_L234 request goes out uncut and byte-identical to the pre-registered one. The full request is 333,049 o200k tokens: 316,577 of state and 16,472 of questions. At the max ratio (1.1694) that projects to 389,468 Snap tokens, against the 393,216 limit. That is under 1% of headroom, with none of the 1.05 margin.

## Pre-declared window fallback

If any uncut SNAP_L234 request in `prereg3-E9` returns HTTP 400 "Input exceeds the token limit":

- It is re-sent once, as that cell's next attempt.
- The re-send is fitted to the 320,242-token margin budget by the same rule (L4, all L3, then the newest L2 that fits). The cut is recorded in `window_cut`.
- Both attempts are reported, and the cell is flagged "window fallback" in `eval_results.json` and in the analysis.
- No cell gets a second fallback. If the fallback attempt fails, the cell is reported as failed.
- How the harness applies it (`window_fallback_after`): a SNAP_L234 cell qualifies when its latest attempt in the run failed with "exceeds the token limit", that attempt was uncut under the current rule, and no earlier attempt was a fallback. The harness records `meta.window_fallback_after_attempt`, `window_cut.fallback` and `window_cut.fallback_after_attempt`, and sets `EvalRun.window_fallback` in eval_results v2. ENSEMBLE_HOLD inherits the flag. The 16 over-window cells are amendment re-runs, not fallbacks, and carry no flag.
- [`scripts/run_prereg3_amend1.sh`](../scripts/run_prereg3_amend1.sh) phase `under` sends the fallback, once, after both of that bundle's SNAP_L234 cells are settled. It does not send it if doing so would re-run a cell that failed some other way.

Size groups stay as pre-registered, using the manifest's o200k L2+L3+L4, separately from the trigger. A cell that falls back stays in its group, so `e6_sqlglot_428_l2v2` stays in the under-384K group either way.

## What is re-run

SNAP_L234 on the 8 over-window bundles, repeats 1 and 2, gets one more attempt. That is 16 cells, plus any cell that triggers the window fallback:

`mission_01_organic_l2v2`, `e6_briefcase_1785_l2v2`, `e6_briefcase_2085_l2v2`, `e6_csvkit_1281_l2v2`, `e6_csvkit_770_l2v2`, `e6_csvkit_800_l2v2`, `e6_sqlglot_1177_l2v2`, `e6_sqlglot_1819_l2v2`.

Each runs under the same run id, `prereg3-E9`, as attempt 2. The command is `doppler run -- uv run remand eval --run-id prereg3-E9 --mission <m> --arms SNAP_L234 --repeat 2 --budget-usd 30`, launched through [`scripts/run_prereg3_amend1.sh`](../scripts/run_prereg3_amend1.sh) phase `over`.

- A mission is re-run only after both of its attempt-1 errors are on disk, so attempt numbering cannot collide with the main pass.
- If attempt 2 hits an infrastructure error, part 2's retry policy applies, with at most 3 attempts per cell. If attempt 2 fails any other way, it is reported and not retried.
- Snap's reported `snap_input_tokens` for every attempt-2 call is logged next to the 393,216 limit, to show the margin held.

## What is not changed

- The 16 attempt-1 errors stay on disk and in `eval_results.json`.
- No other cell is re-run. That includes every other arm, and SNAP_L234 on the 5 bundles under the window unless it triggers the window fallback.
- Apart from the window fallback above, no uncut request is changed or re-sent.
- Arms, missions, truth, n, the primary metric, the analysis and hypothesis H9 are unchanged.
- In the analysis, SNAP_L234 at window means the attempt-2 result for these 16 cells. For a window-fallback cell, it means the fallback attempt's result, with the flag shown.
