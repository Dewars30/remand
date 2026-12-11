# Remand — Contextmaxxing Competition Submission Kit

- **Project:** REMAND (*Full Record. Final Verdict. Live Execution.*) + **`remand-writ`**
- **Competition:** [The Contextmaxxing Competition](https://subq.ai/contextmax)
- **Deadline:** Tuesday, December 15, 2026 at 11:59 p.m. PT
- **Public Repository:** https://github.com/Dewars30/remand
- **Live Simulator:** https://remand-theta.vercel.app

---

## 1. Entry Form Description (`<= 500` characters)

<!-- claims:entry_blurb -->
> Character length: `401`

```text
Remand is a full-record release verifier and remand-writ CLI / GitHub Action on SubQ Snap 1.3 + Savant 1.4. On Pillow PR #5564's 1.65M-token record, Snap 1.3 puts 85.7% of its turn posterior on two turns in 1.4s. Exploratory runs: Remand 2/2, 96K+rg agent 2/2, BM25 RAG 0/2; pre-registered repeats pending. 99.997% prefix-cache reuse, sealed Docker replay. Every run, including losses, is in the repo.
```
<!-- /claims:entry_blurb -->

---

## 2. X Launch Post Draft (YC-Caliber Launch Cut)

<!-- claims:x_post -->
```text
13 passed in 0.07s. Green CI. Would you ship?

REMAND & `remand-writ`: full-record agent verification on @subquadratic Snap 1.3 + Savant 1.4 (4M context) with sealed execution replay.
- 1,654,731 uncompacted o200k_base tokens (Pillow PR #5564)
- Snap 1.3 puts 85.7% of its turn posterior on two turns in 1.4s
- Savant 1.4: HOLD 0.97 on the organic case, SHIP 0.98 when a synthetic RFC supersedes the rule (exploratory runs)
- Exploratory runs, correct: Remand 2/2, 96K+rg agent 2/2, BM25 RAG 0/2 (pre-registered repeats pending)
- 99.997% prefix-cache reuse on follow-up questions
- Every run, including the ones we lost, in docs/EXPERIMENT_LEDGER.md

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
