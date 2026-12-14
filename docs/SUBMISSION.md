# Remand — Contextmaxxing Competition Submission Kit

- **Project:** REMAND (*Full Record. Final Verdict. Live Execution.*) + **`remand-writ`**
- **Competition:** [The Contextmaxxing Competition](https://subq.ai/contextmax)
- **Deadline:** Tuesday, December 15, 2026 at 11:59 p.m. PT
- **Public Repository:** https://github.com/Dewars30/remand
- **Live Simulator:** https://remand-theta.vercel.app

---

## 0. Headline and regime map

Rendered from [`data/public/analysis/prereg/`](../data/public/analysis/prereg/) by `scripts/render_claims.py`; the full write-up, with links to every pre-registration and loss, is in the [README](../README.md#what-we-tested).

<!-- claims:headline -->
> **Remand checks a coding agent's change against the project's full record.** When the deciding evidence is in that record, it was right 13/15 vs 8/15 for a 96K-context grep agent (pre-registered; 5 missions, 3 of them controlled counterfactuals built on synthetic records) and abstained in 6/9 runs on synthetic records that contradict themselves, without being told they conflict. In a pre-registered same-weights head-to-head on 12 new synthetic multi-hop and contradiction missions across 4 repos up to 3.5M tokens (Part 5, E10), Savant reading the full record beat the 96K grep agent 27/36 vs 14/36 (mission-level one-sided p = 0.0107) (9 to 1, 2 ties; 4-parent cluster check p = 0.125). Pre-declared cluster floor 0.0625, so the check cannot reach p < 0.05.
>
> On real PRs where only hidden upstream tests reveal the bug, every model we tested, ours included, was near or below chance on a fresh pre-registered replication (balanced accuracy Remand 0.42, grep agent 0.33, Savant alone 0.53; chance is 0.50). It did not replicate. **We publish that too.**
<!-- /claims:headline -->

<!-- claims:regime_map -->
| Regime | Evidence | Remand (C) | 96K grep agent (B1) | Other arms | What wins |
|---|---|---|---|---|---|
| **Same-weights multi-hop & contradiction chains (L2 -> L1)** | Part 5, E10: 12 new synthetic multi-hop and contradiction missions (4 repos), n = 3 | 18/24 | 14/36 | Savant alone 27/36, Diff only 12/36 | Savant reading the full record beat the 96K search agent 27/36 vs 14/36 on these synthetic multi-hop and contradiction missions (pre-registered, mission-level one-sided p = 0.0107) (9 to 1, 2 ties; 4-parent cluster check p = 0.125). Pre-declared cluster floor 0.0625, so the check cannot reach p < 0.05. |
| **The deciding evidence is in the record** | Part 1: 5 missions (3 controlled counterfactuals with synthetic records, 2 organic), n = 3 | 13/15 | 8/15 | Snap alone 15/15, Savant on L2–L4 14/15, Savant on everything 12/15 | Full-record reading beats the grep agent. Snap alone does best here, because each case has an explicit authorizing or forbidding record (synthetic in the controlled cases). |
| **The record contradicts itself** | Part 2, E8: 3 contradiction twins (synthetic), n = 3 | abstained in 6/9 runs | not run | Snap alone abstained in 0/9 | Full-record audit, the only arm that abstained; no prompt said the records conflict. The pre-registered per-twin test (H8b, 2 of 3 runs on every twin) held on 2/3 twins, so it is not supported. |
| **Real PRs, bug visible only to hidden upstream tests: fresh replication** | Part 4: 12 new missions, 7 repos, n = 2 | bal. acc. 0.42, false SHIP 6/12 | bal. acc. 0.33, false SHIP 6/12 | Savant alone 0.53 | Nothing: every arm is near or below chance. Not replicated (pooled one-sided p = 0.25 for false SHIPs). |
| **Same regime, first held-out sample** | Part 2, E6: 12 missions, 5 repos, n = 3 | bal. acc. 0.72, false SHIP 3/18 | bal. acc. 0.56, false SHIP 8/18 | Snap alone 0.50 (SHIP specificity 0/18) | Remand ahead but not significant (mission level 4 to 1, two-sided p = 0.38). Pooled with part 4: 0.60 vs 0.47. |
| **Largest bundles, full governance history (over 384K)** | Part 3, E9: 8 missions, n = 2 | bal. acc. 0.82 | bal. acc. 0.82 | Savant alone 0.80 | Tie. More context did not beat the grep agent here. |
| **One literal string in an untouched test (sqlglot #1394)** | An exploratory run (ledger row 5), then Part 1 mission 04, n = 3 | Part 1: 2/3 | Part 1: 0/3 | Replay of the held-out test decides it | Grep won the exploratory run and lost the pre-registered one. Deterministic replay of the upstream test is what reliably catches this kind of bug, which is why `remand-writ` runs replay before any model. |

In E6 and E9, Snap alone never said SHIP when SHIP was right: SHIP specificity 0/30 runs. It is a triage and escalation signal, not a verdict; Savant's pass is what makes a correct SHIP possible.
<!-- /claims:regime_map -->

---

## 1. Entry Form Description (`<= 500` characters)

<!-- claims:entry_blurb -->
> Character length: `496`

```text
Remand and remand-writ check coding-agent PRs against the project's full record: Snap 1.3 triages, one Savant 1.4 pass reads up to 3.7M tokens, and sealed Docker replay runs upstream tests with in-toto receipts. Across 2,554 pre-registered calls: same-weights Savant beat 96K grep 27/36 vs 14/36 (p=0.0107) (9 to 1, 2 ties; 4-parent cluster check p = 0.125) on 12 new synthetic multi-hop and contradiction missions, with a published failed replication on hidden-test bugs (why replay runs first).
```
<!-- /claims:entry_blurb -->

---

## 2. X entry post and first reply

<!-- claims:x_post -->
The entry post, the one the contest counts (`274` weighted chars on X). Attach the launch film to it.

```text
Coding agents say "all tests pass." Remand checks the whole record.

Pre-registered, same Savant 1.4 weights, 12 new synthetic multi-hop or contradiction missions:
Full record: 27/36
96K window + search: 14/36

https://github.com/Dewars30/remand
@subquadratic #BuiltWithSavant #contest
```

The 5-post reply thread under it (every post `<= 280` weighted chars on standard non-Premium X):

1.
```text
E10, pre-registered before any call: 12 new missions with synthetic records, where the deciding fact sits at the end of a 3-hop chain across L2 and L1, or the record contradicts itself. Savant 1.4, full record, one request: 27/36. Same weights, 96K window + grep: 14/36.
```

2.
```text
Sign test p = 0.0107 (9 to 1, 2 ties; 4-parent cluster check p = 0.125). The 12 missions come from 4 parent records. Prereg, locked before the first call and unchanged since: https://github.com/Dewars30/remand/blob/main/experiments/PREREG_part5.md
```

3.
```text
Earlier parts:
- When the record decides (Part 1): 13/15 vs 8/15 for a 96K grep agent (3 of 5 missions synthetic)
- Contradictory synthetic records (E8): 6/9 unprompted abstentions (Snap 0/9)
- Snap alone never cleared a correct organic PR (0/30), so Savant makes the call
```

4.
```text
The loss, published: on bugs only hidden tests reveal (Part 4), every model was near or below chance (Remand 0.42, Savant alone 0.53, grep 0.33; chance 0.50). That's why remand-writ runs the replay first.
```

5.
```text
Play it: https://remand-theta.vercel.app
Every run and every loss, plus the CLI, GitHub Action and Claude Code skill: https://github.com/Dewars30/remand
Remand-Bench: 63 missions, 20 over 1M tokens, answer keys fixed before any call.
```
<!-- /claims:x_post -->

*(Attach `output/remand-launch-16x9.mp4` (`54.5s`, `1920x1080`) when posting.)*

---

## 3. Official Rules Compliance Checklist

- [x] **Public GitHub repository (`Dewars30/remand`)** with Apache-2.0 license and clean git history
- [x] **Live production simulator** verified HTTP 200 at `https://remand-theta.vercel.app` with the `og/landing.png` social card and per-score `/s/<n>` and `/h/<n>` share cards & `remand-writ` 30-second install strip
- [x] **`README.md` + `docs/REMAND_WRIT.md` + `docs/RESEARCH_LOG.md`** documenting Snap 1.3 + Savant 1.4 architecture, the pre-registered regime map and hypotheses, the experiment ledger, every loss including the failed part-4 replication, Docker receipts, and live `remand-writ` dogfood audit
- [x] **Installable `remand-writ` product**: `uvx` entry point, `.remand.toml`, `action.yml`, sealed replay, sticky PR comments, `in-toto` v1 attestations (`actions/attest@v4`), and SARIF 2.1.0
- [x] **Zero-leak hygiene verified**: no `.env*`, private author notes (`data/private/`), API keys, `.remand-writ/` scratch artifacts, or raw bundles tracked
- [x] **Entry form description <= 500 characters** (checked by `scripts/render_claims.py`)
- [ ] **X launch post published** tagging `@subquadratic` with `#BuiltWithSavant` and `#contest`, repository link, and the launch film (user manual action)
- [ ] **Official competition entry form submitted** at `https://subq.ai/contextmax` before Dec 15, 2026 11:59 p.m. PT (user manual action)
