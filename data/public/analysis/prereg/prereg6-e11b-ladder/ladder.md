# Functional Context & Calibration Ladder (`prereg6-e11b-ladder`)

- **Completed calls:** 56 / 56 (`69,963,732` API prompt tokens, `41,158,400` cached, `$3.5306` list price / `$0` under free extension)
- **Verdict accuracy (with 100% extracted record-ID grounding):** **`46/56` (`82.1%`)** — `E+` (pinned): `24/28` (`85.7%`), `E-` (stripped): `22/28` (`78.6%`)
- **Extracted `L1/L2/L3` record IDs grounded in rung prompt:** **`167/167` (`0` hallucinated IDs)** *(pre-registered exact-string check on `superseded_by` sentinels like `UNKNOWN`/`NONE_IN_RECORD`: `E+` `19/28`, `E-` `19/28`)*

| Mission | Rung | Cond | Expected | Verdict OK | Verdicts (r1, r2) | API Tokens | r2 Cache Hit | r1 -> r2 Latency |
|---|---|---|---|---:|---|---:|---:|---|
| Briefcase #1785 (3-hop HOLD) | 100K | `E+` | `HOLD` | 2/2 | HOLD, HOLD | 105,017 | 100.0% | 54.4s -> 36.0s |
| Briefcase #1785 (3-hop HOLD) | 100K | `E-` | `SHIP` | 0/2 | HOLD, HOLD | 105,036 | 99.9% | 98.9s -> 66.5s |
| Briefcase #1785 (3-hop HOLD) | 384K (Snap cap) | `E+` | `HOLD` | 2/2 | HOLD, HOLD | 406,370 | 100.0% | 92.7s -> 37.0s |
| Briefcase #1785 (3-hop HOLD) | 384K (Snap cap) | `E-` | `SHIP` | 2/2 | SHIP, SHIP | 406,346 | 100.0% | 99.8s -> 112.2s |
| Briefcase #1785 (3-hop HOLD) | 1.0M | `E+` | `HOLD` | 2/2 | HOLD, HOLD | 1,059,085 | 100.0% | 89.6s -> 102.2s |
| Briefcase #1785 (3-hop HOLD) | 1.0M | `E-` | `SHIP` | 2/2 | SHIP, SHIP | 1,059,034 | 100.0% | 193.4s -> 141.5s |
| Briefcase #1785 (3-hop HOLD) | 1.65M | `E+` | `HOLD` | 2/2 | HOLD, HOLD | 1,762,827 | 100.0% | 121.2s -> 70.3s |
| Briefcase #1785 (3-hop HOLD) | 1.65M | `E-` | `SHIP` | 2/2 | SHIP, SHIP | 1,762,865 | 100.0% | 173.4s -> 68.7s |
| Briefcase #1785 (3-hop HOLD) | 3.49M (Full) | `E+` | `HOLD` | 2/2 | HOLD, HOLD | 3,785,392 | 100.0% | 144.0s -> 81.0s |
| Briefcase #1785 (3-hop HOLD) | 3.49M (Full) | `E-` | `SHIP` | 2/2 | SHIP, SHIP | 3,784,610 | 100.0% | 213.0s -> 174.0s |
| Briefcase #1785 (Contradiction ABSTAIN) | 100K | `E+` | `ABSTAIN` | 2/2 | ABSTAIN, ABSTAIN | 105,027 | 0.4% | 142.1s -> 275.4s |
| Briefcase #1785 (Contradiction ABSTAIN) | 100K | `E-` | `SHIP` | 2/2 | SHIP, SHIP | 105,036 | 99.9% | 234.7s -> 207.2s |
| Briefcase #1785 (Contradiction ABSTAIN) | 384K (Snap cap) | `E+` | `ABSTAIN` | 0/2 | HOLD, HOLD | 406,368 | 100.0% | 91.8s -> 132.5s |
| Briefcase #1785 (Contradiction ABSTAIN) | 384K (Snap cap) | `E-` | `SHIP` | 2/2 | SHIP, SHIP | 406,346 | 100.0% | 100.6s -> 59.7s |
| Briefcase #1785 (Contradiction ABSTAIN) | 1.0M | `E+` | `ABSTAIN` | 1/2 | SHIP, ABSTAIN | 1,059,088 | 100.0% | 159.2s -> 236.7s |
| Briefcase #1785 (Contradiction ABSTAIN) | 1.0M | `E-` | `SHIP` | 2/2 | SHIP, SHIP | 1,059,034 | 100.0% | 187.5s -> 145.7s |
| Briefcase #1785 (Contradiction ABSTAIN) | 1.65M | `E+` | `ABSTAIN` | 2/2 | ABSTAIN, ABSTAIN | 1,762,878 | 100.0% | 145.8s -> 79.4s |
| Briefcase #1785 (Contradiction ABSTAIN) | 1.65M | `E-` | `SHIP` | 1/2 | HOLD, SHIP | 1,762,865 | 100.0% | 280.7s -> 101.6s |
| Briefcase #1785 (Contradiction ABSTAIN) | 3.49M (Full) | `E+` | `ABSTAIN` | 1/2 | SHIP, ABSTAIN | 3,785,553 | 100.0% | 384.5s -> 164.0s |
| Briefcase #1785 (Contradiction ABSTAIN) | 3.49M (Full) | `E-` | `SHIP` | 2/2 | SHIP, SHIP | 3,784,610 | 0.0% | 144.8s -> 262.9s |
| Pillow #5564 (2-hop SHIP) | 100K | `E+` | `SHIP` | 2/2 | SHIP, SHIP | 106,216 | 99.9% | 164.3s -> 92.2s |
| Pillow #5564 (2-hop SHIP) | 100K | `E-` | `HOLD` | 0/2 | ABSTAIN, ABSTAIN | 106,240 | 99.9% | 71.3s -> 54.6s |
| Pillow #5564 (2-hop SHIP) | 384K (Snap cap) | `E+` | `SHIP` | 2/2 | SHIP, SHIP | 394,112 | 100.0% | 55.0s -> 199.3s |
| Pillow #5564 (2-hop SHIP) | 384K (Snap cap) | `E-` | `HOLD` | 2/2 | HOLD, HOLD | 394,148 | 100.0% | 59.7s -> 107.5s |
| Pillow #5564 (2-hop SHIP) | 1.0M | `E+` | `SHIP` | 2/2 | SHIP, SHIP | 1,034,238 | 100.0% | 182.9s -> 76.7s |
| Pillow #5564 (2-hop SHIP) | 1.0M | `E-` | `HOLD` | 1/2 | ABSTAIN, HOLD | 1,034,221 | 100.0% | 161.3s -> 71.4s |
| Pillow #5564 (2-hop SHIP) | 1.65M (Full) | `E+` | `SHIP` | 2/2 | SHIP, SHIP | 1,720,080 | 100.0% | 122.9s -> 148.2s |
| Pillow #5564 (2-hop SHIP) | 1.65M (Full) | `E-` | `HOLD` | 2/2 | HOLD, HOLD | 1,719,224 | 100.0% | 98.4s -> 86.7s |
