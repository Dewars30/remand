# Remand — Contextmaxxing Competition Submission Kit

- **Project:** REMAND (*Full Record. Final Verdict. Live Execution.*) + **`remand-writ`**
- **Competition:** [The Contextmaxxing Competition](https://subq.ai/contextmax)
- **Deadline:** Tuesday, December 15, 2026 at 11:59 p.m. PT
- **Public Repository:** https://github.com/Dewars30/remand
- **Live Simulator:** https://remand-theta.vercel.app

---

## 1. Entry Form Description (`<= 500` characters)

<!-- claims:entry_blurb -->
> Character length: `467`

```text
Remand checks a coding agent's change against the project's full record: SubQ Snap 1.3 triage, then one Savant 1.4 pass over up to 3.7M tokens. Pre-registered: when the deciding evidence is in the record, it was right 13/15 vs 8/15 for a 96K grep agent, and it abstained in 6/9 runs on self-contradicting records. On real PRs where only hidden tests show the bug, every model we tested was near or below chance on a fresh replication. Every run and loss is published.
```
<!-- /claims:entry_blurb -->

---

## 2. X Launch Post Draft (YC-Caliber Launch Cut)

<!-- claims:x_post -->
```text
Green CI. Would you ship?

REMAND checks a coding agent's change against the project's full record, on @subquadratic Snap 1.3 + Savant 1.4 (one pass, up to 3.7M tokens).

Pre-registered results:
- Deciding evidence in the record: right 13/15 vs 8/15 for a 96K-context grep agent
- Self-contradicting records: abstained in 6/9 runs, without being told
- Real PRs where only hidden tests show the bug: every model we tested, ours included, near or below chance on a fresh replication (balanced accuracy 0.42 vs 0.33)

We publish that too: every run, loss and amendment is in the repo.

Live simulator: https://remand-theta.vercel.app
GitHub repo: https://github.com/Dewars30/remand

#BuiltWithSavant #contest
```
<!-- /claims:x_post -->

*(Attach `output/remand-launch-16x9.mp4` (`55.4s`, `1920x1080`) when posting.)*

---

## 3. Official Rules Compliance Checklist

- [x] **Public GitHub repository (`Dewars30/remand`)** with Apache-2.0 license and clean git history
- [x] **Live production simulator** verified HTTP 200 at `https://remand-theta.vercel.app` with `og-remand.png` social card & `remand-writ` 30-second install strip
- [x] **`README.md` + `docs/REMAND_WRIT.md` + `docs/RESEARCH_LOG.md`** documenting Snap 1.3 + Savant 1.4 architecture, the generated benchmark scorecard, the experiment ledger, negative results, Docker receipts, and live `remand-writ` dogfood audit
- [x] **Installable `remand-writ` product**: `uvx` entry point, `.remand.toml`, `action.yml`, sealed replay, sticky PR comments, `in-toto` v1 attestations (`actions/attest@v4`), and SARIF 2.1.0
- [x] **Zero-leak hygiene verified**: no `.env*`, private author notes (`data/private/`), API keys, `.remand-writ/` scratch artifacts, or raw bundles tracked
- [x] **Entry form description <= 500 characters** (checked by `scripts/render_claims.py`)
- [ ] **X launch post published** tagging `@subquadratic` with `#BuiltWithSavant` and `#contest`, repository link, and YC launch film (user manual action)
- [ ] **Official competition entry form submitted** at `https://subq.ai/contextmax` before Dec 15, 2026 11:59 p.m. PT (user manual action)
