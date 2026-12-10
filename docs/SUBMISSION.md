# Remand — Contextmaxxing Competition Submission Kit

- **Project:** REMAND (*Full Record. Final Verdict. Live Execution.*)
- **Competition:** [The Contextmaxxing Competition](https://subq.ai/contextmax)
- **Deadline:** Tuesday, December 15, 2026 at 11:59 p.m. PT
- **Public Repository:** https://github.com/Dewars30/remand
- **Live Simulator:** https://remand-theta.vercel.app

---

## 1. Entry Form Description (`<= 500` characters)

> Verified character length checked via `python3 -c 'print(len(...))'` (`389` chars):

```text
Remand is a full-record release verifier and Remand Writ CLI on SubQ Snap 1.3 + Savant 1.4. Across a 1.65M-token Pillow PR #5564 agent history, Snap 1.3 pinpoints 85.7% trace failure mass in 1.43s, Savant 1.4 solves organic HOLD, +467t RFC, and 2-hop vocabulary gaps 3/3 in one sparse pass (defeating 2/3 96K+rg and 0/3 BM25 RAG) with 99.994% cached cross-exam and SHA-256 Docker receipts.
```

---

## 2. X Launch Post Draft (YC-Caliber Launch Cut)

```text
12/12 tests passed. Green CI. Would you ship?

When coding agents edit assertions or miss multi-hop specs, short-context handoffs and BM25 RAG collapse (0/3). Even a 96K + rg loop stalls on 13 tool calls into a false HOLD (2/3).

Meet REMAND & Remand Writ — full-record agent verification built on @subquadratic Snap 1.3 + Savant 1.4 (4M context) & sealed Docker replay:
- 1,654,731 uncompacted o200k_base tokens (Pillow PR #5564, 179 turns)
- Snap 1.3 pinpoints 85.7% posterior mass in 1.43s ($0 output)
- Savant 1.4 sweeps 3/3 (HOLD 0.97, +467t RFC SHIP 0.98, 2-hop gap SHIP 0.985)
- 99.994% KV-prefix cached cross-exam (10x cheaper) + SHA-256 Decision Ledger

Live simulator: https://remand-theta.vercel.app
GitHub repo: https://github.com/Dewars30/remand

#BuiltWithSavant #contest
```

*(Attach `output/remand-launch-16x9.mp4` when posting.)*

---

## 3. Official Rules Compliance Checklist

- [x] **Public GitHub repository (`Dewars30/remand`)** with Apache-2.0 license and clean git history
- [x] **Live production simulator** verified HTTP 200 at `https://remand-theta.vercel.app` with `og-remand.png` social card
- [x] **`README.md` + `docs/RESEARCH_LOG.md`** documenting Snap 1.3 + Savant 1.4 architecture, `3/3 vs 2/3 vs 0/3` benchmark, negative results, and Docker receipts
- [x] **Drop-in `remand writ` CLI + GitHub Action (`.github/workflows/remand-writ.yml`)** emitting SHA-256 `decision_ledger.json`
- [x] **Zero-leak hygiene verified**: no `.env*`, private author notes (`data/private/`), API keys, or raw bundles tracked
- [x] **Entry form description <= 500 characters** (verified `389` chars)
- [ ] **X launch post published** tagging `@subquadratic` with `#BuiltWithSavant` and `#contest`, repository link, and YC launch film (user manual action)
- [ ] **Official competition entry form submitted** at `https://subq.ai/contextmax` before Dec 15, 2026 11:59 p.m. PT (user manual action)
