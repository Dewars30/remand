# Remand · Contextmaxxing Competition

Remand reviews a coding agent's handoff against the project record and reports execution receipts separately from model advice. It ships a CLI, GitHub Action and MCP server; the web studies demonstrate how discovery, evidence and verification fit together.

**Both requests returned 200. One produced a broken URL.** In one 4,019,172-token request across 16 repositories, SubQ Savant flagged a mismatch between Uvicorn and Starlette. We reproduced it by changing a single HTTP header. The original search selection omitted both source files behind the URL. Give the search its symptom afterward and both cited passages fit into the same budget. The query comparison reconstructs evidence availability, while the original recorded Savant answers remain fixed.

[36s URL replay](https://x.com/TonyDiefenbach/status/2134171129036390650) · [Compare the two requests](https://remand-theta.vercel.app/checks) · [Context ladder (`/context`)](https://remand-theta.vercel.app/context) · [Put Remand on trial (`/trial`)](https://remand-theta.vercel.app/trial) · [Play the cases](https://remand-theta.vercel.app/) · [Judge walkthrough](JUDGES.md) · [Claims ledger](CLAIMS.md) · [60s walkthrough film](https://x.com/TonyDiefenbach/status/2133816500326985971) · [Launch post](https://x.com/TonyDiefenbach/status/2132565127333585088)

## Two minutes with the evidence

1. [Change the search query](https://remand-theta.vercel.app/checks#retrieval) and [change the test](https://remand-theta.vercel.app/checks#regression).
2. [Compare the file lists](https://remand-theta.vercel.app/checks#counting). Inspect where long context helped and where search found more. [Run the replay locally](JUDGES.md#reproduce-the-two-responses).
3. [Remove four deciding records](https://remand-theta.vercel.app/context). Compare Briefcase at 100K and full size, then switch to Conflict. [See the search comparison](https://remand-theta.vercel.app/context#search).
4. [Put Remand on trial](https://remand-theta.vercel.app/trial). Judge the font change, inspect the archived citation and compare five local policy outcomes. Switch the source of a fictional exception, then change only the quoted words.

[Read the article](https://x.com/TonyDiefenbach/status/2132638024056066449) · [Watch the film](https://x.com/TonyDiefenbach/status/2133816500326985971) · [December 18 update](https://x.com/TonyDiefenbach/status/2133962998548980116)

## How to read the results

- **The model comparison.** Savant read the assembled record in one request. The comparison used the same model with a 96K window and search tools. The separate Remand workflow adds Snap triage and runs configured checks first.
- **The limit.** The [E10 status shortcut](ADDENDUM_E11.md#the-e10-shortcut) makes the synthetic cases solvable from their format. The [hidden-test replication](../README.md#what-we-tested) shows why reviewers still need execution evidence.
- **The practical question.** A [live PR audit](DOCKET.md#who-approved-the-exception) found a design rule and a conflicting change. The excerpt it cited left the approval question open.

[Competition](https://subq.ai/contextmax) · [Public repository](https://github.com/Dewars30/remand) · [December 15 follow-up](https://x.com/TonyDiefenbach/status/2132733750794666066)

## Original evaluation

The results below come from the [committed analysis](../data/public/analysis/prereg/). The following entry description and social copy are generated templates. The linked public posts show the wording that was published.

<!-- claims:headline -->
> **Remand checks a coding agent's change against the project's full record.** When the deciding evidence is in that record, it was right 13/15 vs 8/15 for a 96K-context grep agent (pre-registered; 5 missions, 3 of them controlled counterfactuals built on synthetic records) and abstained in 6/9 runs on synthetic records that contradict themselves, without being told they conflict. In a pre-registered same-weights head-to-head on 12 new synthetic multi-hop and contradiction missions across 4 repos up to 3.5M tokens (Part 5, E10), Savant reading the full record beat the 96K grep agent 27/36 vs 14/36 (mission-level one-sided p = 0.0107) (9 to 1, 2 ties; 4-parent cluster check p = 0.125). Pre-declared cluster floor 0.0625, so the check cannot reach p < 0.05.
>
> On real PRs where only hidden upstream tests reveal the bug, every model we tested, ours included, was near or below chance on a fresh pre-registered replication (balanced accuracy Remand 0.42, grep agent 0.33, Savant alone 0.53; chance is 0.50). It did not replicate. **We publish that too.**
<!-- /claims:headline -->

<!-- claims:regime_map -->
| Regime | Evidence | Remand (C) | 96K grep agent (B1) | Other arms | What wins |
|---|---|---|---|---|---|
| **Same-weights multi-hop & contradiction chains (L2 -> L1)** | Part 5, E10: 12 synthetic multi-hop and contradiction variants (4 parent records); 3 repeats per primary arm and A, 2 for C | 18/24 (secondary, descriptive) | 14/36 (primary) | Savant alone 27/36 (primary), Diff only 12/36 (descriptive) | Savant reading the full record beat the 96K search agent 27/36 vs 14/36 on these synthetic multi-hop and contradiction missions (pre-registered, mission-level one-sided p = 0.0107) (9 to 1, 2 ties; 4-parent cluster check p = 0.125). Pre-declared cluster floor 0.0625, so the check cannot reach p < 0.05. |
| **The deciding evidence is in the record** | Part 1: 5 missions (3 controlled counterfactuals with synthetic records, 2 organic), n = 3 | 13/15 | 8/15 | Snap alone 15/15, Savant on L2–L4 14/15, Savant on everything 12/15 | Full-record reading beats the grep agent. Snap alone does best here, because each case has an explicit authorizing or forbidding record (synthetic in the controlled cases). |
| **The record contradicts itself** | Part 2, E8: 3 contradiction twins (synthetic), n = 3 | abstained in 6/9 runs | not run | Snap alone abstained in 0/9 | Full-record audit, the only arm that abstained; no prompt said the records conflict. The pre-registered per-twin test (H8b, 2 of 3 runs on every twin) held on 2/3 twins, so it is not supported. |
| **Real PRs, bug visible only to hidden upstream tests: fresh replication** | Part 4: 12 new missions, 7 repos, n = 2 | bal. acc. 0.42, false SHIP 6/12 | bal. acc. 0.33, false SHIP 6/12 | Savant alone 0.53 | Nothing: every arm is near or below chance. Not replicated (pooled one-sided p = 0.25 for false SHIPs). |
| **Same regime, first held-out sample** | Part 2, E6: 12 missions, 5 repos, n = 3 | bal. acc. 0.72, false SHIP 3/18 | bal. acc. 0.56, false SHIP 8/18 | Snap alone 0.50 (SHIP specificity 0/18) | Remand ahead but not significant (mission level 4 to 1, two-sided p = 0.38). Pooled with part 4: 0.60 vs 0.47. |
| **Largest bundles, full governance history (over 384K)** | Part 3, E9: 8 missions, n = 2 | bal. acc. 0.82 | bal. acc. 0.82 | Savant alone 0.80 | Tie. More context did not beat the grep agent here. |
| **One literal string in an untouched test (sqlglot #1394)** | An exploratory run (ledger row 5), then Part 1 mission 04, n = 3 | Part 1: 2/3 | Part 1: 0/3 | Replay of the held-out test decides it | Grep won the exploratory run and lost the pre-registered one. Deterministic replay of the upstream test is what reliably catches this kind of bug, which is why `remand-writ` runs replay before any model. |

In E6 and E9, Snap alone never said SHIP when SHIP was right: SHIP specificity 0/30 runs. It is a triage and escalation signal, not a verdict; Savant's pass is what makes a correct SHIP possible.
<!-- /claims:regime_map -->

---

## Entry form template


<!-- claims:entry_blurb -->
> Character length: `496`

```text
Remand is a release check for coding agents: it runs your tests, then reads the whole record (code, issues, PRs, the agent's session, to 3.5M tokens) in one Snap 1.3 triage and one Savant 1.4 request. No chunking or retrieval. It rules SHIP/HOLD/ABSTAIN with cited records and a hash-bound ledger (signing opt-in). On 12 pre-registered synthetic multi-hop/contradiction missions, the same Savant weights scored 75% (27/36) vs 39% (14/36) at 96K + search; on hidden-test bugs it did not replicate.
```
<!-- /claims:entry_blurb -->

---

## Launch and reply templates

[Published thread](https://x.com/TonyDiefenbach/status/2132565127333585088) · [Article link](https://x.com/TonyDiefenbach/status/2132638183083090264)


<!-- claims:x_post -->
The entry post, the one the contest counts (`262` weighted chars on X). Attach `output/remand-launch-16x9-FINAL.mp4` to it.

```text
Agent says "all tests pass." It rewrote the test.

Remand runs your tests for real, then asks one @subquadratic Savant pass to read the whole record: 3.5M tokens, no chunking.

Play: https://remand-theta.vercel.app
Code: https://github.com/Dewars30/remand
#BuiltWithSavant #contest
```

The 6-post reply thread under it (every post `<= 280` weighted chars on standard non-Premium X):

1.
```text
Preregistered E10: 12 synthetic multi-hop and contradiction variants from 4 parent records. Savant on the full record: 27/36. Same weights, 96K + search: 14/36. Mission-level p=0.0107 (9-1, 2 ties); 4-parent cluster p=0.125, inconclusive.

Watch one: https://remand-theta.vercel.app/#/runs
```

2.
```text
Remand's own pipeline on the same 12: 18/24 (75%), 1 false SHIP in 16, 9-1 against the search agent (descriptive, 2 repeats). One Savant pass after a separate Snap triage of 102K tokens of session.
```

3.
```text
The loss, published: on bugs only hidden upstream tests reveal (Part 4), every model was near or below chance (Remand 0.42, Savant alone 0.53, grep 0.33; chance 0.50). That is why remand-writ runs configured checks first.
```

4.
```text
Earlier parts:
- When the record decides (Part 1): 13/15 vs 8/15 for a 96K grep agent (3 of 5 missions synthetic)
- Contradictory synthetic records (E8): 6/9 unprompted abstentions (Snap 0/9)
- Snap alone cleared 0/30 correct organic PRs in E6/E9
```

5.
```text
Run it on your own repo:
uvx --from git+https://github.com/Dewars30/remand remand-writ --repo . --dry-run

Prereg, locked before the first call: https://github.com/Dewars30/remand/blob/main/experiments/PREREG_part5.md
Remand-Bench: 63 missions, 20 over 1M tokens, answer keys fixed before any call.
```

6. *(after the article publishes)*
```text
Full write-up, including the 5 AM build night where my own agent deleted a losing run: <ARTICLE-URL>
```
<!-- /claims:x_post -->

*(The published post attached `output/remand-launch-16x9-FINAL.mp4` (`~54s`, `1920x1080`).)*

---

## Submission checklist


- [x] **Public GitHub repository (`Dewars30/remand`)** with Apache-2.0 license and clean git history
- [x] **Live production simulator** verified HTTP 200 at `https://remand-theta.vercel.app` with the `og/landing.png` social card and per-score `/s/<n>` and `/h/<n>` share cards & `remand-writ` 30-second install strip
- [x] **`README.md` + `docs/REMAND_WRIT.md` + `docs/RESEARCH_LOG.md`** documenting Snap 1.3 + Savant 1.4 architecture, the pre-registered regime map and hypotheses, the experiment ledger, every loss including the failed part-4 replication, Docker receipts, and live `remand-writ` dogfood audit
- [x] **Installable `remand-writ` product**: `uvx` entry point, `.remand.toml`, `action.yml`, sealed replay, sticky PR comments, `in-toto` v1 attestations (`actions/attest@v4`), and SARIF 2.1.0
- [x] **Zero-leak hygiene verified**: no `.env*`, private author notes (`data/private/`), API keys, `.remand-writ/` scratch artifacts, or raw bundles tracked
- [x] **Entry form description <= 500 characters** (checked by `scripts/render_claims.py`)
- [x] **X launch post published** tagging `@subquadratic` with `#BuiltWithSavant` and `#contest`, repository link, and the launch film: https://x.com/TonyDiefenbach/status/2132565127333585088 (Dec 14, 2026)
- [x] **Official competition entry form submitted** at `https://subq.ai/contextmax` before Dec 15, 2026 11:59 p.m. PT
