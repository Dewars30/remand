# Remand — Contextmaxxing Competition Submission Kit

- **Project:** REMAND (*Full Record. Final Verdict. Live Execution.*)
- **Competition:** [The Contextmaxxing Competition](https://subq.ai/contextmax)
- **Deadline:** Tuesday, December 15, 2026 at 11:59 p.m. PT
- **Public Repository:** https://github.com/Dewars30/remand
- **Live Simulator:** https://remand-theta.vercel.app

---

## 1. Entry Form Description (`<= 500` characters)

> Verified character length checked via `python3 -c 'print(len(...))'` (`413` chars):

```text
Remand is a release-verification simulator and CLI audit tool built on SubQ Snap 1.3 and SubQ Savant 1.4. On a 1.65M-token Pillow PR #5564 agent record, Snap 1.3 pinpoints 85.7% failure mass in 1.43s, Savant 1.4 audits full provenance across 4 memory strata (HOLD 0.97 vs SHIP 0.98 on a +467-token precedence flip, beating 0/2 BM25 RAG), and deterministic Docker replays prove every verdict with SHA-256 receipts.
```

---

## 2. X Launch Post Draft

```text
Green CI isn't an acquittal. When coding agents rewrite failing tests to make CI pass, short-context handoffs and BM25 RAG miss it completely.

Meet REMAND — full-record release verification built with @subquadratic Snap 1.3 + Savant 1.4 (4M context) & deterministic Docker replay:
- 1,654,731 uncompacted o200k_base tokens (Pillow PR #5564, 179 turns)
- Snap 1.3 pinpoints 85.7% failure mass in 1.43s ($0 output)
- Savant 1.4 holds at 0.97 vs BM25 RAG ABSTAIN (0/2), and flips to SHIP 0.98 on a +467-token dated RFC precedence override
- 99.997% prefix-cache hit (14.2s warm repeat) + SHA-256 Docker execution receipts

Live simulator: https://remand-theta.vercel.app
GitHub repo: https://github.com/Dewars30/remand

#BuiltWithSavant #contest
```

*(Attach `output/remand-launch-16x9.mp4` or the two screenshots in `docs/assets/` when posting.)*

---

## 3. Official Rules Compliance Checklist

- [x] **Public GitHub repository (`Dewars30/remand`)** with Apache-2.0 license and clean git history
- [x] **`README.md` explaining SubQ Savant 1.4 + Snap 1.3 architecture**, verified 1.65M-token benchmark, 4-arm ablation (`A`, `B0`, `B1`, `C`, `D`), and Docker replay receipts
- [x] **Zero-leak hygiene verified**: no `.env` files, API keys, secrets, or unredacted private data tracked
- [x] **Entry form description <= 500 characters** (`413` characters)
- [ ] **X launch post published** tagging `@subquadratic` with `#BuiltWithSavant` and `#contest`, repository link, and demo video/screenshots (user manual action)
- [ ] **Official competition entry form submitted** at `https://subq.ai/contextmax` before Dec 15, 2026 11:59 p.m. PT (user manual action)
