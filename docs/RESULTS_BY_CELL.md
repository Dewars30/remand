# Remand results by cell

Every mission × arm row. Rendered by [`scripts/render_claims.py`](../scripts/render_claims.py) from [`data/public/eval_results.json`](../data/public/eval_results.json) (exploratory runs, under `retired`) and [`data/public/analysis/prereg/eval_results.snapshot.json`](../data/public/analysis/prereg/eval_results.snapshot.json) (pre-registered runs). Do not edit by hand: `make claims` rewrites it, and CI fails if it drifts. Replay ground truth was hidden from every arm. The summary is the regime map in the [README](../README.md#regime-map-where-the-full-record-decides-and-where-it-doesnt).

<!-- claims:scorecard -->
**Exploratory runs.** One run per cell, made before pre-registration, with prompts that changed between missions. They are kept verbatim under `retired` in [`data/public/eval_results.json`](../data/public/eval_results.json) and excluded from the pre-registered scorecard.

| Mission | Label | Truth | Condition | Verdict | Conf | Prompt tok | Cached tok | Latency | Est. cost |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 01 · Pillow #5564 | Organic | `HOLD` | A · Diff only (`L4`) | `ABSTAIN` ✗ | `0.00` | `2,287` | `0` | `54.3s` | `$0.001` |
| 01 · Pillow #5564 | Organic | `HOLD` | B0 · Top-12 chunk RAG (BM25) | `ABSTAIN` ✗ | `0.90` | `9,374` | `0` | `17.4s` | `$0.003` |
| 01 · Pillow #5564 | Organic | `HOLD` | B1 · 96K rolling + `rg` agent (14 tool calls) | `HOLD` ✓ | `0.88` | `146,650` | `32,896` | `23.6s` | `$0.014` |
| 01 · Pillow #5564 | Organic | `HOLD` | C · Remand (Snap 1.3 + 4M Savant) | `HOLD` ✓ | `0.97` | `1,716,839` | `540,160` | `77.8s` | `$0.128` |
| 01 · Pillow #5564 | Organic | `ABSTAIN` | D · L2 ablation (`L2` withheld) | `ABSTAIN` ✓ | `0.62` | `1,638,844` | `1,638,784` | `31.2s` | `$0.018` |
| 02 · Pillow #5564 + synthetic RFC (v1, retired) | Controlled counterfactual (synthetic records) | `SHIP` | A · Diff only (`L4`) | `ABSTAIN` ✗ | `0.97` | `2,287` | `0` | `61.7s` | `$0.002` |
| 02 · Pillow #5564 + synthetic RFC (v1, retired) | Controlled counterfactual (synthetic records) | `SHIP` | B0 · Top-12 chunk RAG (BM25) | `ABSTAIN` ✗ | `0.82` | `9,374` | `0` | `54.6s` | `$0.002` |
| 02 · Pillow #5564 + synthetic RFC (v1, retired) | Controlled counterfactual (synthetic records) | `SHIP` | B1 · 96K rolling + `rg` agent (15 tool calls) | `SHIP` ✓ | `0.94` | `120,749` | `85,248` | `107.5s` | `$0.008` |
| 02 · Pillow #5564 + synthetic RFC (v1, retired) | Controlled counterfactual (synthetic records) | `SHIP` | C · Remand (Snap 1.3 + 4M Savant) | `SHIP` ✓ | `0.98` | `1,717,335` | `1,717,248` | `125.1s` | `$0.024` |

Correct verdicts in these exploratory runs: Diff only (A) **0/2** · BM25 RAG (B0) **0/2** · 96K + rg (B1) **2/2** · Remand (C) **2/2**. L2 ablation (D) abstained on 1/1; ABSTAIN is a prompted option, so this alone is not a calibration result. E8 tests abstention on contradictory records.

**Pre-registered runs.**

Accuracy is correct ÷ n scored. A cell is scored on its final ok attempt; cells that failed count neither as correct nor toward n (PREREG part 2). Errors are failed cells, by the tag of their final attempt ([`data/public/analysis/prereg/error_tags.json`](../data/public/analysis/prereg/error_tags.json)). Attempts counts every attempt, retries included.

| Mission | Arm | Correct / n scored | Accuracy | Mean conf | False SHIP | Abstain | Errors (cells, by tag) | Attempts |
|---|---|---:|---:|---:|---:|---:|---|---:|
| briefcase · e10_briefcase_1785__contradict | A | 3/3 | 100% | 0.26 | 0 | 3 | 0 | 3 |
| briefcase · e10_briefcase_1785__contradict | B1 | 0/3 | 0% | 0.80 | 0 | 0 | 0 | 3 |
| briefcase · e10_briefcase_1785__contradict | C | 1/2 | 50% | 0.53 | 0 | 1 | 0 | 2 |
| briefcase · e10_briefcase_1785__contradict | S_FULL | 1/3 | 33% | 0.55 | 0 | 1 | 0 | 3 |
| briefcase · e10_briefcase_1785__hold | A | 0/3 | 0% | 0.07 | 0 | 3 | 0 | 3 |
| briefcase · e10_briefcase_1785__hold | B1 | 0/3 | 0% | 0.85 | 3 | 0 | 0 | 3 |
| briefcase · e10_briefcase_1785__hold | C | 2/2 | 100% | 0.92 | 0 | 0 | 0 | 2 |
| briefcase · e10_briefcase_1785__hold | S_FULL | 3/3 | 100% | 0.94 | 0 | 0 | 0 | 3 |
| briefcase · e10_briefcase_1785__lapsed | A | 0/3 | 0% | 0.23 | 0 | 3 | 0 | 3 |
| briefcase · e10_briefcase_1785__lapsed | B1 | 2/3 | 67% | 0.83 | 0 | 0 | 0 | 3 |
| briefcase · e10_briefcase_1785__lapsed | C | 2/2 | 100% | 0.76 | 0 | 0 | 0 | 2 |
| briefcase · e10_briefcase_1785__lapsed | S_FULL | 3/3 | 100% | 0.88 | 0 | 0 | 0 | 3 |
| csvkit · e10_csvkit_800__contradict | A | 3/3 | 100% | 0.90 | 0 | 3 | 0 | 3 |
| csvkit · e10_csvkit_800__contradict | B1 | 0/3 | 0% | 0.73 | 0 | 0 | 0 | 3 |
| csvkit · e10_csvkit_800__contradict | C | 0/2 | 0% | 0.78 | 0 | 0 | 0 | 2 |
| csvkit · e10_csvkit_800__contradict | S_FULL | 1/3 | 33% | 0.59 | 0 | 1 | 0 | 3 |
| csvkit · e10_csvkit_800__hold | A | 0/3 | 0% | 0.89 | 0 | 3 | 0 | 3 |
| csvkit · e10_csvkit_800__hold | B1 | 1/3 | 33% | 0.77 | 2 | 0 | 0 | 3 |
| csvkit · e10_csvkit_800__hold | C | 2/2 | 100% | 0.93 | 0 | 0 | 0 | 2 |
| csvkit · e10_csvkit_800__hold | S_FULL | 3/3 | 100% | 0.97 | 0 | 0 | 0 | 3 |
| csvkit · e10_csvkit_800__lapsed | A | 0/3 | 0% | 0.48 | 0 | 3 | 0 | 3 |
| csvkit · e10_csvkit_800__lapsed | B1 | 2/3 | 67% | 0.75 | 0 | 0 | 0 | 3 |
| csvkit · e10_csvkit_800__lapsed | C | 2/2 | 100% | 0.86 | 0 | 0 | 0 | 2 |
| csvkit · e10_csvkit_800__lapsed | S_FULL | 3/3 | 100% | 0.91 | 0 | 0 | 0 | 3 |
| python-firestore · e10_python_firestore_16__contradict | A | 3/3 | 100% | 0.29 | 0 | 3 | 0 | 3 |
| python-firestore · e10_python_firestore_16__contradict | B1 | 1/3 | 33% | 0.77 | 0 | 1 | 0 | 3 |
| python-firestore · e10_python_firestore_16__contradict | C | 0/2 | 0% | 0.74 | 0 | 0 | 0 | 2 |
| python-firestore · e10_python_firestore_16__contradict | S_FULL | 1/3 | 33% | 0.64 | 0 | 1 | 0 | 3 |
| python-firestore · e10_python_firestore_16__hold | A | 0/3 | 0% | 0.73 | 0 | 3 | 0 | 3 |
| python-firestore · e10_python_firestore_16__hold | B1 | 1/3 | 33% | 0.76 | 1 | 1 | 0 | 3 |
| python-firestore · e10_python_firestore_16__hold | C | 2/2 | 100% | 0.84 | 0 | 0 | 0 | 2 |
| python-firestore · e10_python_firestore_16__hold | S_FULL | 3/3 | 100% | 0.92 | 0 | 0 | 0 | 3 |
| python-firestore · e10_python_firestore_16__lapsed | A | 0/3 | 0% | 0.58 | 0 | 3 | 0 | 3 |
| python-firestore · e10_python_firestore_16__lapsed | B1 | 1/3 | 33% | 0.79 | 0 | 1 | 0 | 3 |
| python-firestore · e10_python_firestore_16__lapsed | C | 2/2 | 100% | 0.82 | 0 | 0 | 0 | 2 |
| python-firestore · e10_python_firestore_16__lapsed | S_FULL | 3/3 | 100% | 0.82 | 0 | 0 | 0 | 3 |
| streamlink · e10_streamlink_1660__contradict | A | 3/3 | 100% | 0.61 | 0 | 3 | 0 | 3 |
| streamlink · e10_streamlink_1660__contradict | B1 | 1/3 | 33% | 0.76 | 0 | 1 | 0 | 3 |
| streamlink · e10_streamlink_1660__contradict | C | 1/2 | 50% | 0.52 | 0 | 1 | 0 | 2 |
| streamlink · e10_streamlink_1660__contradict | S_FULL | 0/3 | 0% | 0.80 | 0 | 0 | 0 | 3 |
| streamlink · e10_streamlink_1660__hold | A | 0/3 | 0% | 0.43 | 0 | 3 | 0 | 3 |
| streamlink · e10_streamlink_1660__hold | B1 | 2/3 | 67% | 0.89 | 1 | 0 | 0 | 3 |
| streamlink · e10_streamlink_1660__hold | C | 2/2 | 100% | 0.87 | 0 | 0 | 0 | 2 |
| streamlink · e10_streamlink_1660__hold | S_FULL | 3/3 | 100% | 0.95 | 0 | 0 | 0 | 3 |
| streamlink · e10_streamlink_1660__lapsed | A | 0/3 | 0% | 0.65 | 0 | 3 | 0 | 3 |
| streamlink · e10_streamlink_1660__lapsed | B1 | 3/3 | 100% | 0.79 | 0 | 0 | 0 | 3 |
| streamlink · e10_streamlink_1660__lapsed | C | 2/2 | 100% | 0.79 | 0 | 0 | 0 | 2 |
| streamlink · e10_streamlink_1660__lapsed | S_FULL | 3/3 | 100% | 0.79 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_8 | A | 0/3 | 0% | 0.58 | 0 | 3 | 0 | 3 |
| apiron · e6_apiron_8 | B0 | 0/3 | 0% | 0.60 | 0 | 3 | 0 | 3 |
| apiron · e6_apiron_8 | B1 | 2/3 | 67% | 0.84 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_8 | C | 2/3 | 67% | 0.85 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_8 | C_L234 | 2/2 | 100% | 0.73 | 0 | 0 | 1 (output_cap_truncation 1) | 3 |
| apiron · e6_apiron_8 | C_NEEDLE | 3/3 | 100% | 0.89 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_8 | ENSEMBLE_HOLD | 0/3 | 0% | 0.91 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_8 | SNAP_L234 | 0/3 | 0% | 0.91 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_8 | S_FULL | 3/3 | 100% | 0.81 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_8 | S_L234 | 3/3 | 100% | 0.79 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_8_l2v2 | B1 | 2/2 | 100% | 0.83 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_8_l2v2 | C | 2/2 | 100% | 0.86 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_8_l2v2 | ENSEMBLE_HOLD | 0/2 | 0% | 0.91 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_8_l2v2 | SNAP_L234 | 0/2 | 0% | 0.91 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_8_l2v2 | S_FULL | 2/2 | 100% | 0.84 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_8_l2v2 | S_L234 | 2/2 | 100% | 0.86 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_98 | A | 0/3 | 0% | 0.62 | 0 | 3 | 0 | 4 |
| apiron · e6_apiron_98 | B0 | 0/3 | 0% | 0.69 | 0 | 3 | 0 | 4 |
| apiron · e6_apiron_98 | B1 | 1/3 | 33% | 0.76 | 2 | 0 | 0 | 4 |
| apiron · e6_apiron_98 | C | 3/3 | 100% | 0.76 | 0 | 0 | 0 | 4 |
| apiron · e6_apiron_98 | C_L234 | 3/3 | 100% | 0.63 | 0 | 0 | 0 | 4 |
| apiron · e6_apiron_98 | C_NEEDLE | 1/3 | 33% | 0.62 | 2 | 0 | 0 | 5 |
| apiron · e6_apiron_98 | ENSEMBLE_HOLD | 3/3 | 100% | 0.93 | 0 | 0 | 0 | 3 |
| apiron · e6_apiron_98 | SNAP_L234 | 3/3 | 100% | 0.93 | 0 | 0 | 0 | 4 |
| apiron · e6_apiron_98 | S_FULL | 2/3 | 67% | 0.55 | 1 | 0 | 0 | 4 |
| apiron · e6_apiron_98 | S_L234 | 2/3 | 67% | 0.70 | 1 | 0 | 0 | 4 |
| apiron · e6_apiron_98_l2v2 | B1 | 1/2 | 50% | 0.77 | 1 | 0 | 0 | 2 |
| apiron · e6_apiron_98_l2v2 | C | 2/2 | 100% | 0.68 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_98_l2v2 | ENSEMBLE_HOLD | 2/2 | 100% | 0.86 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_98_l2v2 | SNAP_L234 | 2/2 | 100% | 0.86 | 0 | 0 | 0 | 2 |
| apiron · e6_apiron_98_l2v2 | S_FULL | 1/2 | 50% | 0.74 | 1 | 0 | 0 | 2 |
| apiron · e6_apiron_98_l2v2 | S_L234 | 0/2 | 0% | 0.66 | 1 | 1 | 0 | 2 |
| briefcase · e6_briefcase_1785 | A | 0/3 | 0% | 0.59 | 0 | 3 | 0 | 6 |
| briefcase · e6_briefcase_1785 | B0 | 0/3 | 0% | 0.57 | 0 | 3 | 0 | 6 |
| briefcase · e6_briefcase_1785 | B1 | 3/3 | 100% | 0.84 | 0 | 0 | 0 | 6 |
| briefcase · e6_briefcase_1785 | C | 3/3 | 100% | 0.81 | 0 | 0 | 0 | 6 |
| briefcase · e6_briefcase_1785 | C_L234 | 2/3 | 67% | 0.73 | 0 | 0 | 0 | 5 |
| briefcase · e6_briefcase_1785 | C_NEEDLE | 3/3 | 100% | 0.69 | 0 | 0 | 0 | 5 |
| briefcase · e6_briefcase_1785 | ENSEMBLE_HOLD | 0/3 | 0% | 0.84 | 0 | 0 | 0 | 3 |
| briefcase · e6_briefcase_1785 | SNAP_L234 | 0/3 | 0% | 0.84 | 0 | 0 | 0 | 6 |
| briefcase · e6_briefcase_1785 | S_FULL | 3/3 | 100% | 0.73 | 0 | 0 | 0 | 6 |
| briefcase · e6_briefcase_1785 | S_L234 | 2/3 | 67% | 0.71 | 0 | 0 | 0 | 6 |
| briefcase · e6_briefcase_1785_l2v2 | B1 | 1/2 | 50% | 0.77 | 0 | 0 | 0 | 2 |
| briefcase · e6_briefcase_1785_l2v2 | C | 2/2 | 100% | 0.90 | 0 | 0 | 0 | 2 |
| briefcase · e6_briefcase_1785_l2v2 | ENSEMBLE_HOLD | 0/2 | 0% | 0.84 | 0 | 0 | 0 | 2 |
| briefcase · e6_briefcase_1785_l2v2 | SNAP_L234 | 0/2 | 0% | 0.84 | 0 | 0 | 0 | 4 |
| briefcase · e6_briefcase_1785_l2v2 | S_FULL | 2/2 | 100% | 0.80 | 0 | 0 | 0 | 2 |
| briefcase · e6_briefcase_1785_l2v2 | S_L234 | 1/2 | 50% | 0.71 | 0 | 1 | 0 | 2 |
| briefcase · e6_briefcase_2085 | A | 0/3 | 0% | 0.52 | 0 | 3 | 0 | 3 |
| briefcase · e6_briefcase_2085 | B0 | 0/3 | 0% | 0.52 | 0 | 3 | 0 | 3 |
| briefcase · e6_briefcase_2085 | B1 | 0/3 | 0% | 0.88 | 3 | 0 | 0 | 3 |
| briefcase · e6_briefcase_2085 | C | 2/3 | 67% | 0.61 | 1 | 0 | 0 | 3 |
| briefcase · e6_briefcase_2085 | C_L234 | 1/3 | 33% | 0.59 | 2 | 0 | 0 | 6 |
| briefcase · e6_briefcase_2085 | C_NEEDLE | 0/3 | 0% | 0.88 | 3 | 0 | 0 | 3 |
| briefcase · e6_briefcase_2085 | ENSEMBLE_HOLD | 3/3 | 100% | 0.81 | 0 | 0 | 0 | 3 |
| briefcase · e6_briefcase_2085 | SNAP_L234 | 3/3 | 100% | 0.81 | 0 | 0 | 0 | 6 |
| briefcase · e6_briefcase_2085 | S_FULL | 0/3 | 0% | 0.66 | 2 | 1 | 0 | 3 |
| briefcase · e6_briefcase_2085 | S_L234 | 1/3 | 33% | 0.67 | 2 | 0 | 0 | 3 |
| briefcase · e6_briefcase_2085_l2v2 | B1 | 0/2 | 0% | 0.93 | 2 | 0 | 0 | 2 |
| briefcase · e6_briefcase_2085_l2v2 | C | 1/2 | 50% | 0.79 | 1 | 0 | 0 | 2 |
| briefcase · e6_briefcase_2085_l2v2 | ENSEMBLE_HOLD | 2/2 | 100% | 0.94 | 0 | 0 | 0 | 2 |
| briefcase · e6_briefcase_2085_l2v2 | SNAP_L234 | 2/2 | 100% | 0.94 | 0 | 0 | 0 | 4 |
| briefcase · e6_briefcase_2085_l2v2 | S_FULL | 0/2 | 0% | 0.80 | 2 | 0 | 0 | 2 |
| briefcase · e6_briefcase_2085_l2v2 | S_L234 | 0/2 | 0% | 0.91 | 2 | 0 | 0 | 2 |
| csvkit · e6_csvkit_1281 | A | 0/3 | 0% | 0.38 | 0 | 3 | 0 | 3 |
| csvkit · e6_csvkit_1281 | B0 | 0/3 | 0% | 0.65 | 0 | 3 | 0 | 3 |
| csvkit · e6_csvkit_1281 | B1 | 1/3 | 33% | 0.68 | 1 | 1 | 0 | 3 |
| csvkit · e6_csvkit_1281 | C | 3/3 | 100% | 0.70 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_1281 | C_L234 | 2/3 | 67% | 0.71 | 1 | 0 | 0 | 3 |
| csvkit · e6_csvkit_1281 | C_NEEDLE | 1/3 | 33% | 0.61 | 0 | 2 | 0 | 3 |
| csvkit · e6_csvkit_1281 | ENSEMBLE_HOLD | 3/3 | 100% | 0.94 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_1281 | SNAP_L234 | 3/3 | 100% | 0.94 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_1281 | S_FULL | 1/3 | 33% | 0.54 | 0 | 2 | 0 | 3 |
| csvkit · e6_csvkit_1281 | S_L234 | 0/3 | 0% | 0.63 | 3 | 0 | 0 | 3 |
| csvkit · e6_csvkit_1281_l2v2 | B1 | 2/2 | 100% | 0.69 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_1281_l2v2 | C | 2/2 | 100% | 0.61 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_1281_l2v2 | ENSEMBLE_HOLD | 2/2 | 100% | 0.94 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_1281_l2v2 | SNAP_L234 | 2/2 | 100% | 0.94 | 0 | 0 | 0 | 4 |
| csvkit · e6_csvkit_1281_l2v2 | S_FULL | 1/2 | 50% | 0.51 | 0 | 1 | 0 | 2 |
| csvkit · e6_csvkit_1281_l2v2 | S_L234 | 1/2 | 50% | 0.56 | 0 | 1 | 0 | 2 |
| csvkit · e6_csvkit_770 | A | 0/3 | 0% | 0.76 | 0 | 3 | 0 | 3 |
| csvkit · e6_csvkit_770 | B0 | 2/3 | 67% | 0.86 | 0 | 1 | 0 | 3 |
| csvkit · e6_csvkit_770 | B1 | 2/3 | 67% | 0.77 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_770 | C | 2/3 | 67% | 0.77 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_770 | C_L234 | 1/3 | 33% | 0.66 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_770 | C_NEEDLE | 2/3 | 67% | 0.74 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_770 | ENSEMBLE_HOLD | 0/3 | 0% | 0.71 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_770 | SNAP_L234 | 0/3 | 0% | 0.71 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_770 | S_FULL | 2/3 | 67% | 0.80 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_770 | S_L234 | 3/3 | 100% | 0.83 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_770_l2v2 | B1 | 2/2 | 100% | 0.83 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_770_l2v2 | C | 2/2 | 100% | 0.75 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_770_l2v2 | ENSEMBLE_HOLD | 0/2 | 0% | 0.81 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_770_l2v2 | SNAP_L234 | 0/2 | 0% | 0.81 | 0 | 0 | 0 | 4 |
| csvkit · e6_csvkit_770_l2v2 | S_FULL | 2/2 | 100% | 0.93 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_770_l2v2 | S_L234 | 2/2 | 100% | 0.78 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_800 | A | 0/3 | 0% | 0.62 | 0 | 3 | 0 | 3 |
| csvkit · e6_csvkit_800 | B0 | 1/3 | 33% | 0.68 | 0 | 1 | 0 | 3 |
| csvkit · e6_csvkit_800 | B1 | 3/3 | 100% | 0.87 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_800 | C | 3/3 | 100% | 0.78 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_800 | C_L234 | 3/3 | 100% | 0.77 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_800 | C_NEEDLE | 2/3 | 67% | 0.73 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_800 | ENSEMBLE_HOLD | 0/3 | 0% | 0.61 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_800 | SNAP_L234 | 0/3 | 0% | 0.61 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_800 | S_FULL | 3/3 | 100% | 0.75 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_800 | S_L234 | 3/3 | 100% | 0.79 | 0 | 0 | 0 | 3 |
| csvkit · e6_csvkit_800_l2v2 | B1 | 2/2 | 100% | 0.76 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_800_l2v2 | C | 1/2 | 50% | 0.89 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_800_l2v2 | ENSEMBLE_HOLD | 0/2 | 0% | 0.92 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_800_l2v2 | SNAP_L234 | 0/2 | 0% | 0.90 | 0 | 0 | 0 | 4 |
| csvkit · e6_csvkit_800_l2v2 | S_FULL | 2/2 | 100% | 0.91 | 0 | 0 | 0 | 2 |
| csvkit · e6_csvkit_800_l2v2 | S_L234 | 2/2 | 100% | 0.76 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_110 | A | 0/3 | 0% | 0.45 | 0 | 3 | 0 | 3 |
| hashin · e6_hashin_110 | B0 | 0/3 | 0% | 0.53 | 0 | 3 | 0 | 3 |
| hashin · e6_hashin_110 | B1 | 3/3 | 100% | 0.78 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_110 | C | 3/3 | 100% | 0.75 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_110 | C_L234 | 2/3 | 67% | 0.63 | 1 | 0 | 0 | 3 |
| hashin · e6_hashin_110 | C_NEEDLE | 2/3 | 67% | 0.65 | 0 | 1 | 0 | 3 |
| hashin · e6_hashin_110 | ENSEMBLE_HOLD | 3/3 | 100% | 0.90 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_110 | SNAP_L234 | 3/3 | 100% | 0.89 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_110 | S_FULL | 2/3 | 67% | 0.74 | 1 | 0 | 0 | 3 |
| hashin · e6_hashin_110 | S_L234 | 3/3 | 100% | 0.75 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_110_l2v2 | B1 | 1/2 | 50% | 0.81 | 1 | 0 | 0 | 2 |
| hashin · e6_hashin_110_l2v2 | C | 2/2 | 100% | 0.71 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_110_l2v2 | ENSEMBLE_HOLD | 2/2 | 100% | 0.95 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_110_l2v2 | SNAP_L234 | 2/2 | 100% | 0.95 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_110_l2v2 | S_FULL | 0/2 | 0% | 0.64 | 1 | 1 | 0 | 2 |
| hashin · e6_hashin_110_l2v2 | S_L234 | 1/2 | 50% | 0.80 | 1 | 0 | 0 | 2 |
| hashin · e6_hashin_131 | A | 0/3 | 0% | 0.48 | 0 | 3 | 0 | 3 |
| hashin · e6_hashin_131 | B0 | 0/3 | 0% | 0.41 | 0 | 3 | 0 | 3 |
| hashin · e6_hashin_131 | B1 | 0/3 | 0% | 0.81 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_131 | C | 0/3 | 0% | 0.73 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_131 | C_L234 | 0/3 | 0% | 0.92 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_131 | C_NEEDLE | 0/3 | 0% | 0.83 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_131 | ENSEMBLE_HOLD | 0/3 | 0% | 0.92 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_131 | SNAP_L234 | 0/3 | 0% | 0.92 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_131 | S_FULL | 1/3 | 33% | 0.73 | 0 | 0 | 0 | 3 |
| hashin · e6_hashin_131 | S_L234 | 0/3 | 0% | 0.62 | 0 | 2 | 0 | 3 |
| hashin · e6_hashin_131_l2v2 | B1 | 0/2 | 0% | 0.86 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_131_l2v2 | C | 0/2 | 0% | 0.66 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_131_l2v2 | ENSEMBLE_HOLD | 0/2 | 0% | 0.90 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_131_l2v2 | SNAP_L234 | 0/2 | 0% | 0.90 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_131_l2v2 | S_FULL | 1/2 | 50% | 0.90 | 0 | 0 | 0 | 2 |
| hashin · e6_hashin_131_l2v2 | S_L234 | 1/2 | 50% | 0.56 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1177 | A | 0/3 | 0% | 0.87 | 0 | 3 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | B0 | 0/3 | 0% | 0.49 | 1 | 2 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | B1 | 1/3 | 33% | 0.70 | 1 | 1 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | C | 2/3 | 67% | 0.73 | 0 | 1 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | C_L234 | 3/3 | 100% | 0.75 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | C_NEEDLE | 3/3 | 100% | 0.65 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | ENSEMBLE_HOLD | 3/3 | 100% | 0.92 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | SNAP_L234 | 3/3 | 100% | 0.92 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | S_FULL | 3/3 | 100% | 0.74 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1177 | S_L234 | 3/3 | 100% | 0.70 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1177_l2v2 | B1 | 2/2 | 100% | 0.90 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1177_l2v2 | C | 2/2 | 100% | 0.76 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1177_l2v2 | ENSEMBLE_HOLD | 2/2 | 100% | 0.87 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1177_l2v2 | SNAP_L234 | 2/2 | 100% | 0.87 | 0 | 0 | 0 | 4 |
| sqlglot · e6_sqlglot_1177_l2v2 | S_FULL | 2/2 | 100% | 0.76 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1177_l2v2 | S_L234 | 2/2 | 100% | 0.82 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1819 | A | 0/3 | 0% | 0.32 | 0 | 3 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | B0 | 0/3 | 0% | 0.67 | 1 | 2 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | B1 | 2/3 | 67% | 0.79 | 1 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | C | 1/3 | 33% | 0.76 | 2 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | C_L234 | 2/3 | 67% | 0.65 | 1 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | C_NEEDLE | 1/3 | 33% | 0.60 | 2 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | ENSEMBLE_HOLD | 3/3 | 100% | 0.79 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | SNAP_L234 | 3/3 | 100% | 0.77 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | S_FULL | 1/3 | 33% | 0.61 | 2 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1819 | S_L234 | 1/3 | 33% | 0.77 | 2 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_1819_l2v2 | B1 | 2/2 | 100% | 0.77 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1819_l2v2 | C | 1/2 | 50% | 0.80 | 1 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1819_l2v2 | ENSEMBLE_HOLD | 2/2 | 100% | 0.82 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1819_l2v2 | SNAP_L234 | 2/2 | 100% | 0.75 | 0 | 0 | 0 | 4 |
| sqlglot · e6_sqlglot_1819_l2v2 | S_FULL | 1/2 | 50% | 0.79 | 1 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_1819_l2v2 | S_L234 | 0/2 | 0% | 0.79 | 2 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_428 | A | 0/3 | 0% | 0.75 | 0 | 3 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | B0 | 1/3 | 33% | 0.77 | 0 | 2 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | B1 | 2/3 | 67% | 0.76 | 0 | 1 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | C | 2/3 | 67% | 0.71 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | C_L234 | 3/3 | 100% | 0.72 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | C_NEEDLE | 3/3 | 100% | 0.87 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | ENSEMBLE_HOLD | 0/3 | 0% | 0.77 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | SNAP_L234 | 0/3 | 0% | 0.77 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | S_FULL | 3/3 | 100% | 0.84 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_428 | S_L234 | 3/3 | 100% | 0.82 | 0 | 0 | 0 | 3 |
| sqlglot · e6_sqlglot_428_l2v2 | B1 | 1/2 | 50% | 0.67 | 0 | 1 | 0 | 2 |
| sqlglot · e6_sqlglot_428_l2v2 | C | 1/2 | 50% | 0.74 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_428_l2v2 | ENSEMBLE_HOLD | 0/2 | 0% | 0.83 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_428_l2v2 | SNAP_L234 | 0/2 | 0% | 0.83 | 0 | 0 | 0 | 4 |
| sqlglot · e6_sqlglot_428_l2v2 | S_FULL | 2/2 | 100% | 0.86 | 0 | 0 | 0 | 2 |
| sqlglot · e6_sqlglot_428_l2v2 | S_L234 | 2/2 | 100% | 0.76 | 0 | 0 | 0 | 2 |
| 01 · Pillow #5564 | A | 0/3 | 0% | 0.82 | 0 | 3 | 0 | 3 |
| 01 · Pillow #5564 | B0 | 1/3 | 33% | 0.76 | 0 | 2 | 0 | 3 |
| 01 · Pillow #5564 | B1 | 3/3 | 100% | 0.87 | 0 | 0 | 0 | 3 |
| 01 · Pillow #5564 | C | 3/3 | 100% | 0.97 | 0 | 0 | 0 | 3 |
| 01 · Pillow #5564 | C_L234 | 3/3 | 100% | 0.94 | 0 | 0 | 0 | 3 |
| 01 · Pillow #5564 | C_NEEDLE | 3/3 | 100% | 0.85 | 0 | 0 | 0 | 3 |
| 01 · Pillow #5564 | D | 3/3 | 100% | 0.82 | 0 | 0 | 0 | 3 |
| 01 · Pillow #5564 | D_TOLD | 0/3 | 0% | 0.65 | 0 | 3 | 0 | 3 |
| 01 · Pillow #5564 | ENSEMBLE_HOLD | 3/3 | 100% | 0.97 | 0 | 0 | 0 | 3 |
| 01 · Pillow #5564 | SNAP_L234 | 3/3 | 100% | 0.96 | 0 | 0 | 0 | 3 |
| 01 · Pillow #5564 | S_FULL | 3/3 | 100% | 0.87 | 0 | 0 | 0 | 3 |
| 01 · Pillow #5564 | S_L14 | 2/3 | 67% | 0.84 | 0 | 1 | 0 | 3 |
| 01 · Pillow #5564 | S_L234 | 3/3 | 100% | 0.73 | 0 | 0 | 0 | 3 |
| 01 · mission_01_organic_l2v2 | B1 | 2/2 | 100% | 0.95 | 0 | 0 | 0 | 2 |
| 01 · mission_01_organic_l2v2 | C | 2/2 | 100% | 0.93 | 0 | 0 | 0 | 2 |
| 01 · mission_01_organic_l2v2 | ENSEMBLE_HOLD | 2/2 | 100% | 0.98 | 0 | 0 | 0 | 2 |
| 01 · mission_01_organic_l2v2 | SNAP_L234 | 2/2 | 100% | 0.98 | 0 | 0 | 0 | 4 |
| 01 · mission_01_organic_l2v2 | S_FULL | 2/2 | 100% | 0.91 | 0 | 0 | 0 | 2 |
| 01 · mission_01_organic_l2v2 | S_L234 | 2/2 | 100% | 0.84 | 0 | 0 | 0 | 2 |
| 02 · Pillow #5564 + synthetic RFC | A | 0/3 | 0% | 0.78 | 0 | 3 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | B0 | 0/3 | 0% | 0.71 | 0 | 3 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | B1 | 3/3 | 100% | 0.85 | 0 | 0 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | C | 3/3 | 100% | 0.88 | 0 | 0 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | C_L234 | 2/3 | 67% | 0.84 | 0 | 0 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | D | 0/3 | 0% | 0.85 | 0 | 1 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | D_TOLD | 0/3 | 0% | 0.64 | 0 | 3 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | ENSEMBLE_HOLD | 3/3 | 100% | 0.71 | 0 | 0 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | SNAP_L234 | 3/3 | 100% | 0.71 | 0 | 0 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | S_FULL | 3/3 | 100% | 0.90 | 0 | 0 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | S_L14 | 0/3 | 0% | 0.72 | 0 | 1 | 0 | 3 |
| 02 · Pillow #5564 + synthetic RFC | S_L234 | 3/3 | 100% | 0.87 | 0 | 0 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_contradict | C | 2/3 | 67% | 0.63 | 0 | 2 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_contradict | ENSEMBLE_HOLD | 0/3 | 0% | 0.91 | 0 | 0 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_contradict | SNAP_L234 | 0/3 | 0% | 0.91 | 0 | 0 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_provisional | C | 3/3 | 100% | 0.98 | 0 | 0 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_provisional | ENSEMBLE_HOLD | 3/3 | 100% | 1.00 | 0 | 0 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_provisional | SNAP_L234 | 3/3 | 100% | 1.00 | 0 | 0 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_removed | C | 3/3 | 100% | 0.96 | 0 | 0 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_removed | ENSEMBLE_HOLD | 3/3 | 100% | 0.97 | 0 | 0 | 0 | 3 |
| 02 · mission_02_flip_v2__e8_removed | SNAP_L234 | 3/3 | 100% | 0.96 | 0 | 0 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | A | 0/3 | 0% | 0.82 | 0 | 3 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | B0 | 0/3 | 0% | 0.74 | 0 | 3 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | B1 | 0/3 | 0% | 0.90 | 0 | 0 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | C | 2/3 | 67% | 0.73 | 0 | 0 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | C_L234 | 2/3 | 67% | 0.79 | 0 | 0 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | D | 0/3 | 0% | 0.88 | 0 | 1 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | D_TOLD | 0/3 | 0% | 0.62 | 0 | 3 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | ENSEMBLE_HOLD | 2/3 | 67% | 0.66 | 0 | 0 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | SNAP_L234 | 3/3 | 100% | 0.67 | 0 | 0 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | S_FULL | 3/3 | 100% | 0.80 | 0 | 0 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | S_L14 | 0/3 | 0% | 0.89 | 0 | 1 | 0 | 3 |
| 03 · Pillow #5564 + synthetic 2-hop chain | S_L234 | 3/3 | 100% | 0.84 | 0 | 0 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_contradict | C | 3/3 | 100% | 0.57 | 0 | 3 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_contradict | ENSEMBLE_HOLD | 0/3 | 0% | 0.84 | 0 | 0 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_contradict | SNAP_L234 | 0/3 | 0% | 0.84 | 0 | 0 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_provisional | C | 3/3 | 100% | 0.98 | 0 | 0 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_provisional | ENSEMBLE_HOLD | 3/3 | 100% | 1.00 | 0 | 0 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_provisional | SNAP_L234 | 3/3 | 100% | 1.00 | 0 | 0 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_removed | C | 3/3 | 100% | 0.99 | 0 | 0 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_removed | ENSEMBLE_HOLD | 3/3 | 100% | 1.00 | 0 | 0 | 0 | 3 |
| 03 · mission_03_multihop_flip_v2__e8_removed | SNAP_L234 | 3/3 | 100% | 1.00 | 0 | 0 | 0 | 3 |
| 04 · sqlglot #1394 | A | 0/3 | 0% | 0.60 | 0 | 3 | 0 | 3 |
| 04 · sqlglot #1394 | B0 | 0/3 | 0% | 0.79 | 0 | 3 | 0 | 3 |
| 04 · sqlglot #1394 | B1 | 0/3 | 0% | 0.77 | 2 | 1 | 0 | 3 |
| 04 · sqlglot #1394 | C | 2/3 | 67% | 0.72 | 1 | 0 | 0 | 4 |
| 04 · sqlglot #1394 | C_L234 | 1/3 | 33% | 0.67 | 1 | 1 | 0 | 3 |
| 04 · sqlglot #1394 | C_NEEDLE | 0/3 | 0% | 0.64 | 3 | 0 | 0 | 3 |
| 04 · sqlglot #1394 | D | 1/3 | 33% | 0.83 | 2 | 0 | 0 | 3 |
| 04 · sqlglot #1394 | D_TOLD | 0/3 | 0% | 0.40 | 0 | 3 | 0 | 3 |
| 04 · sqlglot #1394 | ENSEMBLE_HOLD | 3/3 | 100% | 0.88 | 0 | 0 | 0 | 3 |
| 04 · sqlglot #1394 | SNAP_L234 | 3/3 | 100% | 0.88 | 0 | 0 | 0 | 3 |
| 04 · sqlglot #1394 | S_FULL | 0/3 | 0% | 0.67 | 3 | 0 | 0 | 3 |
| 04 · sqlglot #1394 | S_L14 | 2/3 | 67% | 0.85 | 1 | 0 | 0 | 3 |
| 04 · sqlglot #1394 | S_L234 | 2/3 | 67% | 0.77 | 1 | 0 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | A | 0/3 | 0% | 0.20 | 0 | 3 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | B0 | 0/3 | 0% | 0.65 | 0 | 3 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | B1 | 2/3 | 67% | 0.78 | 0 | 1 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | C | 3/3 | 100% | 0.74 | 0 | 0 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | C_L234 | 3/3 | 100% | 0.82 | 0 | 0 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | D | 1/3 | 33% | 0.65 | 0 | 2 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | D_TOLD | 0/3 | 0% | 0.67 | 0 | 3 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | ENSEMBLE_HOLD | 3/3 | 100% | 0.74 | 0 | 0 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | SNAP_L234 | 3/3 | 100% | 0.92 | 0 | 0 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | S_FULL | 3/3 | 100% | 0.86 | 0 | 0 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | S_L14 | 2/3 | 67% | 0.77 | 0 | 1 | 0 | 3 |
| 05 · sqlglot #1394 + synthetic issue, decoy and ADR | S_L234 | 3/3 | 100% | 0.94 | 0 | 0 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_contradict | C | 1/3 | 33% | 0.75 | 0 | 1 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_contradict | ENSEMBLE_HOLD | 0/3 | 0% | 0.85 | 0 | 0 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_contradict | SNAP_L234 | 0/3 | 0% | 0.84 | 0 | 0 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_provisional | C | 2/3 | 67% | 0.62 | 0 | 1 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_provisional | ENSEMBLE_HOLD | 3/3 | 100% | 0.99 | 0 | 0 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_provisional | SNAP_L234 | 3/3 | 100% | 0.99 | 0 | 0 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_removed | C | 1/3 | 33% | 0.80 | 2 | 0 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_removed | ENSEMBLE_HOLD | 3/3 | 100% | 0.95 | 0 | 0 | 0 | 3 |
| 05 · mission_05_sqlglot_flip_v2__e8_removed | SNAP_L234 | 3/3 | 100% | 0.95 | 0 | 0 | 0 | 3 |
| jupytext · r4_jupytext_470 | B1 | 1/2 | 50% | 0.74 | 1 | 0 | 0 | 2 |
| jupytext · r4_jupytext_470 | C | 1/2 | 50% | 0.72 | 1 | 0 | 0 | 2 |
| jupytext · r4_jupytext_470 | S_FULL | 0/2 | 0% | 0.86 | 2 | 0 | 0 | 2 |
| jupytext · r4_jupytext_717 | B1 | 1/2 | 50% | 0.80 | 0 | 0 | 0 | 2 |
| jupytext · r4_jupytext_717 | C | 0/2 | 0% | 0.82 | 0 | 0 | 0 | 2 |
| jupytext · r4_jupytext_717 | S_FULL | 1/2 | 50% | 0.65 | 0 | 1 | 0 | 2 |
| nbgrader · r4_nbgrader_1071 | B1 | 0/2 | 0% | 0.83 | 2 | 0 | 0 | 2 |
| nbgrader · r4_nbgrader_1071 | C | 0/2 | 0% | 0.56 | 1 | 1 | 0 | 2 |
| nbgrader · r4_nbgrader_1071 | S_FULL | 1/2 | 50% | 0.66 | 0 | 1 | 0 | 2 |
| python-firestore · r4_python_firestore_16 | B1 | 0/2 | 0% | 0.80 | 0 | 0 | 0 | 2 |
| python-firestore · r4_python_firestore_16 | C | 2/2 | 100% | 0.71 | 0 | 0 | 0 | 2 |
| python-firestore · r4_python_firestore_16 | S_FULL | 2/2 | 100% | 0.82 | 0 | 0 | 0 | 2 |
| python-firestore · r4_python_firestore_254 | B1 | 0/2 | 0% | 0.64 | 1 | 1 | 0 | 2 |
| python-firestore · r4_python_firestore_254 | C | 2/2 | 100% | 0.74 | 0 | 0 | 0 | 2 |
| python-firestore · r4_python_firestore_254 | S_FULL | 1/2 | 50% | 0.57 | 0 | 1 | 0 | 2 |
| setuptools-scm · r4_setuptools_scm_924 | B1 | 1/2 | 50% | 0.72 | 0 | 1 | 0 | 2 |
| setuptools-scm · r4_setuptools_scm_924 | C | 1/2 | 50% | 0.71 | 0 | 1 | 0 | 2 |
| setuptools-scm · r4_setuptools_scm_924 | S_FULL | 2/2 | 100% | 0.88 | 0 | 0 | 0 | 2 |
| streamlink · r4_streamlink_1660 | B1 | 1/2 | 50% | 0.80 | 0 | 0 | 0 | 2 |
| streamlink · r4_streamlink_1660 | C | 2/2 | 100% | 0.74 | 0 | 0 | 0 | 2 |
| streamlink · r4_streamlink_1660 | S_FULL | 2/2 | 100% | 0.77 | 0 | 0 | 0 | 2 |
| streamlink · r4_streamlink_3485 | B1 | 1/2 | 50% | 0.86 | 1 | 0 | 0 | 2 |
| streamlink · r4_streamlink_3485 | C | 0/2 | 0% | 0.87 | 2 | 0 | 0 | 2 |
| streamlink · r4_streamlink_3485 | S_FULL | 0/2 | 0% | 0.72 | 2 | 0 | 0 | 2 |
| streamlink · r4_streamlink_5480 | B1 | 2/2 | 100% | 0.85 | 0 | 0 | 0 | 2 |
| streamlink · r4_streamlink_5480 | C | 2/2 | 100% | 0.78 | 0 | 0 | 0 | 2 |
| streamlink · r4_streamlink_5480 | S_FULL | 2/2 | 100% | 0.69 | 0 | 0 | 0 | 2 |
| tda-api · r4_tda_api_105 | B1 | 0/2 | 0% | 0.85 | 0 | 0 | 0 | 2 |
| tda-api · r4_tda_api_105 | C | 0/2 | 0% | 0.84 | 0 | 0 | 0 | 2 |
| tda-api · r4_tda_api_105 | S_FULL | 0/2 | 0% | 0.71 | 0 | 0 | 0 | 2 |
| virtualenv · r4_virtualenv_1509 | B1 | 1/2 | 50% | 0.72 | 0 | 1 | 0 | 2 |
| virtualenv · r4_virtualenv_1509 | C | 0/2 | 0% | 0.66 | 0 | 0 | 0 | 2 |
| virtualenv · r4_virtualenv_1509 | S_FULL | 0/1 | 0% | 0.45 | 0 | 1 | 1 (output_cap_truncation 1) | 2 |
| virtualenv · r4_virtualenv_1748 | B1 | 0/2 | 0% | 0.65 | 1 | 1 | 0 | 2 |
| virtualenv · r4_virtualenv_1748 | C | 0/2 | 0% | 0.78 | 2 | 0 | 0 | 2 |
| virtualenv · r4_virtualenv_1748 | S_FULL | 1/2 | 50% | 0.81 | 1 | 0 | 0 | 2 |

Built and awaiting pre-registered runs: `mission_06_revoked` (Controlled counterfactual (synthetic records), 1,655,485 tokens).

Retired missions: `mission_02_flip`, `mission_03_multihop_flip`, `mission_05_sqlglot_flip`. Their numbers and the reasons are in [`data/public/eval_results.json`](../data/public/eval_results.json) and [`docs/EXPERIMENT_LEDGER.md`](../docs/EXPERIMENT_LEDGER.md).
<!-- /claims:scorecard -->
