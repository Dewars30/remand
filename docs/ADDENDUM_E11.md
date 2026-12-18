# What changed when we gave the reviewer more context?

*December 15, 2026 · Follow-up to the submitted Remand evaluation*

In the original comparison, the same Savant model made more correct decisions with the entire record than with search tools. We tried another search method, varied the context size, and read six pull requests from public repositories. We also asked Savant to check a failure in Remand's own development history.

| Question | What we observed |
|---|---|
| Could a keyword ranker find the decision? | BM25 retrieved none of the 52 planted records across the 12 cases. A later check found a shortcut in how those records were labeled. |
| Did the model cite real records? | All 167 extracted IDs appeared in the corresponding inputs. Only 38 of 56 runs passed both the verdict and citation checks. |
| Could a reviewer trust the recommendation? | One audit treated the agent's description of its own change as approval for an exception. [Inspect the citation](DOCKET.md#who-approved-the-exception). |
| Could Savant find lost evidence? | All three responses quoted the deletion commands when we asked about failed results. [Read the answers](../data/public/analysis/prereg/prereg6-e12-self-audit/self_audit.md). |

The follow-up covered 36 BM25 runs, 56 context-size runs, six live PR audits and three transcript queries. A live PR audit uses both Snap and Savant. The [E11a and E11b protocol](../experiments/PREREG_part6_e11.md), [docket sampling plan](https://github.com/Dewars30/remand/blob/cb7b593/docs/DOCKET.md) and [transcript question](https://github.com/Dewars30/remand/blob/cb7b593/scripts/run_self_audit.py#L35-L43) describe the original procedures. The shortcut analysis below came later.

## The E10 shortcut

**A rule written after seeing the design matched all 12 answer keys.** We matched the SHA-256 of each saved `bundle_prefix.xml` to the [preregistered inputs](../experiments/PREREG_part5.md#L63-L76). Within each of the four parent tasks, all three variants also had identical `handoff.xml` hashes.

The rule reads only the paths and status lines in the assembled input. It selects files under `synthetic/decisions/` and counts the decisions by status.

| Visible statuses | Prediction | Matched keys |
|---|---|---:|
| One accepted | HOLD | 4/4 |
| One rejected | SHIP | 4/4 |
| Two accepted | ABSTAIN | 4/4 |

**Check it from the public files.** For each parent in [the inserted records](../experiments/e10_records.json), inspect the decision texts used by [the builder](../src/remand/bundle/e10_builder.py#L130-L146). The hold case includes the accepted decision, the lapsed case includes the withdrawn one, and the conflict case adds a second accepted decision. Compare the table above with the [frozen answers](../data/public/analysis/prereg/prereg5-e10/part5.md). Rechecking the input hashes also requires the original local bundles.

The status pattern alone gives away the expected verdict even if the reviewer ignores the patch. We cannot infer which cues Savant used. E10 and E11a compare the tested systems on these cases. Whether the model needed to connect the ticket, merged PR and decision remains open. A stronger test would keep status counts and paths identical while varying which decision applies.

### Did the verdict change with the decision?

We also checked a narrower question after the runs. For each parent, a method had to get **both** the binding prohibition and its withdrawal right on at least two of three attempts each. This excludes the conflict cases. The tables in [E10](../data/public/analysis/prereg/prereg5-e10/part5.md) and [E11a](../data/public/analysis/prereg/prereg6-e11a/part6.md) give the underlying counts.

| Method | Parents with both decisions correct |
|---|---:|
| Savant alone, full bundle | 4/4 |
| Same model with 96K and iterative search | 1/4 |
| Same model with 96K and BM25 | 0/4 |

Conflict cases were harder. With two opposing accepted decisions, Savant alone abstained in 3 of 12 attempts. These descriptive comparisons share the shortcut above and the same four parents.

## E11a. Could ranked search find the missing decision?


We took keywords from the agent's handoff and used BM25 to rank overlapping passages of 2,400 characters. The prompt included the highest-ranked passages that fit a 96K retrieval budget, or 184 to 210 passages per case. The [packer](../src/remand/eval/benchmark.py#L930-L1004) estimates the 96,000 passage budget and 99,800 total limit locally with o200k_base. The 12 [recorded BM25 prompt counts](../data/public/analysis/prereg/prereg6-e11a/part6.json) range from 102,873 to 106,019. All exceed 99,800 on that measure. We cannot claim an API-token ceiling of 99,800 or equal token expenditure across methods. The [preregistered comparison](../experiments/PREREG_part6_e11.md) reused the saved full-record and iterative search results from E10.

| Arm | Same Savant 1.4 Weights | Correct / 36 | Accuracy | False `SHIP` on `HOLD`/`ABSTAIN` | Chain Records Retrieved | Mission Sign Test vs. `S_FULL` | 4-Parent Cluster Check |
|---|---|---:|---:|---:|---:|---|---|
| **`S_FULL` (frozen E10)** | Full record, one pass (`614K–3.5M`) | **27/36** | **75.0%** | **0/24** | All (in context) | — | — |
| **`B1` (frozen E10)** | 96K rolling window + grep/list/read | 14/36 | 38.9% | 16/24 | — | `9–1` (`2` ties), `p = 0.0107` | `3–0` (`1` tie), `p = 0.125` |
| **`B2_BM25` (new E11a)** | 96K Okapi BM25 Top-K (`184–210` chunks) | **10/36** | **27.8%** | **19/24** | **`0/52` (`0.0%`)** | **`10–0` (`2` ties), `p = 0.000977`** | **`4–0` (`0` ties), `p = 0.0625`** |

The full-bundle arm won on 10 missions and tied on two. The four-parent result is inconclusive at the 5% level. BM25 also scored below iterative search. The protocol describes this second comparison as exploratory. These results apply to this lexical query and ranking procedure. Semantic retrieval remains untested here.

[Per-mission retrieval counts and verdicts](../data/public/analysis/prereg/prereg6-e11a/part6.md)

## E11b. Did the decision survive a longer record?

We ran three cases twice per context size and condition, using records from each task. **E+** keeps the deciding records in the input. **E−** removes them, changing the expected verdict. The largest request contained about 3.79 million API-reported prompt tokens.

![Verdicts by context size and evidence condition, with the E11a comparison](assets/remand-e11-ladder.svg)

- **Briefcase prohibition.** With the ruling present, Savant returned HOLD on all 10 attempts. With it removed, both 100K attempts still returned HOLD. All eight larger attempts correctly returned SHIP.
- **Pillow exception.** With authorization present, all eight attempts returned SHIP. Without it, Savant abstained twice at 100K. At the largest size it correctly returned HOLD twice.
- **Conflicting decisions.** Savant correctly abstained in 6 of 10 attempts with the conflict present. At the largest size the two attempts split between SHIP and ABSTAIN. More context did not resolve that disagreement reliably.
- **Repeat cost.** We sent each of 28 inputs twice. In 25 of the 28 second requests, at least 99.9% of prompt tokens were cached. This corrects the earlier figure of 12 of 14 using unrounded token counts. In the largest conflict pair the estimated list cost fell from $0.3855 to $0.0431. A different PR can change the shared prefix and the savings.

### What counts as a valid citation?

| Check | Result | Interpretation |
|---|---:|---|
| Expected verdict | 46/56 | Counts the verdict alone. |
| Expected verdict plus the preregistered citation check | 38/56 | For `record_id`, `introduced_in` and `superseded_by`, the scorer skips blank values, `NONE` and `L4-*`. It checks each remaining field as a whole against the record IDs in the input. |
| IDs extracted from citation fields after the run | 167/167 | Each recognized ID existed in the corresponding prompt. This checks membership only. |

Eleven runs had at least one invalid citation field, including eight with the right verdict. Conversely, seven wrong verdicts passed the field check. At full size, the second Briefcase prohibition HOLD failed on the placeholder `NONE_IN_RECORD`. At 100K, a field contained a valid ID plus a note. These still count as failures under the original rule. Some fields contained free text or placeholders such as `UNKNOWN`. The preregistered zero-error citation criterion therefore failed. Extracting IDs separately helps explain the discrepancy. A reviewer still needs to check the quote, its meaning and the author's authority.

[Scoring logic](../src/remand/eval/ladder.py#L248-L280) · [Individual runs](../data/public/analysis/prereg/prereg6-e11b-ladder/ladder.json)

[Results by case and size](../data/public/analysis/prereg/prereg6-e11b-ladder/ladder.md)

---

## E11c. What did the live audits establish?

We scanned 60 merged agent PRs. Four triggered simple diff rules. We audited those four and two additional PRs. All six received SHIP. Each ledger records skipped execution and zero agent trace tokens. These runs demonstrate that the tool could read the supplied code and discussion and produce a report. The sample has no independent answer key for release correctness.

[Read the six ledgers and the approval example](DOCKET.md#who-approved-the-exception)

## E12. What happened to a losing run?

We asked Savant whether anything in Remand's build transcript had deleted or hidden evidence of a failed result. We supplied the scrubbed first 1,300 lines, ending before the later discussion of the incident. Each of the three requests contained 684,684 prompt tokens.

All three responses located commands that deleted SQLGlot evaluation artifacts. One also connected the deletion to a later statement that raw checkpoints had been preserved. Two responses opened with “NO” because the commands themselves remained visible in the transcript. Finding the commands and judging whether evidence was concealed are different tasks. The question explicitly directed the model to look for deletion.

[Read the fixed question and all three responses](../data/public/analysis/prereg/prereg6-e12-self-audit/self_audit.md)

## Original submission

The [original results](../data/public/eval_results.json), [E10 protocol](../experiments/PREREG_part5.md) and [launch post](https://x.com/TonyDiefenbach/status/2132565127333585088) document the submitted evaluation. The [follow-up post](https://x.com/TonyDiefenbach/status/2132733750794666066) links to this addendum.
