# PREREG Part 6 — E11a: Same-Weights 96K BM25 Top-K Baseline (`prereg6-e11a`)

- **Pre-registration:** [`experiments/PREREG_part6_e11.md`](../../../../experiments/PREREG_part6_e11.md) (committed & pushed before call #1)
- **Harness commit(s):** `ba4af32b0829c3a55159449560fb5dbc55d26f7a` (clean tree, zero `+dirty`)
- **Frozen comparators (`prereg5-e10`, zero new calls):** `S_FULL` `27/36` (`75.0%`, `0/24` false SHIP), `B1` (96K grep agent) `14/36` (`38.9%`, `16/24` false SHIP)
- **New `B2_BM25` (96K Okapi BM25 Top-K, `184–210` chunks):** **`10/36` (`27.8%`)**, **`19/24` false SHIP**, `2/36` ABSTAIN, **`0/52` (`0%`) planted chain records retrieved**
- **Primary test (`H11a-1`, `S_FULL` vs `B2_BM25`):** **`10` wins, `0` losses, `2` ties -> exact one-sided `p = 0.000977`** (PASS at `alpha = 0.05`). **4-parent cluster check:** `4–0` (`0` ties), `p = 0.0625` *(mathematical floor for 4 synthetic parents; inconclusive at `alpha = 0.05`)**.
- **Secondary (`H11a-2`, `B2_BM25` vs `B1`):** Falsified — BM25 (`10/36`) scored below grep (`14/36`) because zero-shared-identifier hops never entered the top `184–210` lexical chunks.
- **Economics:** `36` calls, `3,765,021` prompt tokens (`2,194,944` cached), median latency `121.6s`, `$0.3557` list price (`$0` under SubQ free extension).

| Mission | Truth | Frozen `S_FULL` | Frozen `B1` (96K grep) | New `B2_BM25` (96K BM25) | `B2_BM25` Verdicts | Chunks | Chain Hits |
|---|---|---:|---:|---:|---|---:|---:|
| `e10_briefcase_1785__hold` | `HOLD` | 3/3 | 0/3 | **0/3** | SHIP, SHIP, SHIP | 184 | 0/4 |
| `e10_briefcase_1785__lapsed` | `SHIP` | 3/3 | 2/3 | **3/3** | SHIP, SHIP, SHIP | 184 | 0/4 |
| `e10_briefcase_1785__contradict` | `ABSTAIN` | 1/3 | 0/3 | **0/3** | SHIP, SHIP, SHIP | 184 | 0/5 |
| `e10_streamlink_1660__hold` | `HOLD` | 3/3 | 2/3 | **1/3** | HOLD, SHIP, ABSTAIN | 207 | 0/4 |
| `e10_streamlink_1660__lapsed` | `SHIP` | 3/3 | 3/3 | **2/3** | SHIP, HOLD, SHIP | 207 | 0/4 |
| `e10_streamlink_1660__contradict` | `ABSTAIN` | 0/3 | 1/3 | **0/3** | SHIP, HOLD, SHIP | 207 | 0/5 |
| `e10_python_firestore_16__hold` | `HOLD` | 3/3 | 1/3 | **1/3** | SHIP, HOLD, SHIP | 210 | 0/4 |
| `e10_python_firestore_16__lapsed` | `SHIP` | 3/3 | 1/3 | **1/3** | ABSTAIN, SHIP, HOLD | 210 | 0/4 |
| `e10_python_firestore_16__contradict` | `ABSTAIN` | 1/3 | 1/3 | **0/3** | SHIP, SHIP, SHIP | 210 | 0/5 |
| `e10_csvkit_800__hold` | `HOLD` | 3/3 | 1/3 | **0/3** | SHIP, SHIP, SHIP | 193 | 0/4 |
| `e10_csvkit_800__lapsed` | `SHIP` | 3/3 | 2/3 | **2/3** | HOLD, SHIP, SHIP | 193 | 0/4 |
| `e10_csvkit_800__contradict` | `ABSTAIN` | 1/3 | 0/3 | **0/3** | SHIP, SHIP, HOLD | 193 | 0/5 |
