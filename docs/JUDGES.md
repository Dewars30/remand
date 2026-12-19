# Judge Walkthrough · Remand

Verify committed Remand claims, replays, hashes, and schemas locally with **zero API keys and zero sign-in**. Offline scripts validate the committed public evidence capsule, arithmetic, and fixtures; they do not re-call provider APIs or establish third-party timestamping.

## 60-second walkthrough (browser only)

1. **One `4,019,172`-token pass → real Starlette/Uvicorn HTTP/1.0 replay + 5 featured PRs (from 10)** — <https://remand-theta.vercel.app/checks>
   Inspect the real offline Unix-domain-socket reproduction of seam **S6** (`HTTP/1.0` without `Host` → `:None` vs `Host` control), the side-by-side comparators (`5/7` vs `6/6` disjoint seams, `10/10` open-PR agreement, `81/81` precision & `81/92` = `88.0%` recall), then pick two of the five featured green agent handoffs from ten. Scroll down for the `4,019,172`-token pinned prefix telemetry, both seam tables, Level-3 "Count the Hay", shuffled cross-PR Snap relevance, and the full watchlist.
2. **Context-size ladder & search comparison** — <https://remand-theta.vercel.app/context>
   Switch Briefcase between `100K` and full (`3.79M` API prompt tokens) with and without the deciding records, inspect the token-offset atlas, then jump to `#search` for the `27/36` vs `14/36` vs `10/36` breakdown by decision type.
3. **Put Remand on trial** — <https://remand-theta.vercel.app/trial>
   Inspect the real `minthold/games#113` audit where the replay was skipped and the PR description was treated as approval, then compare the five local citation/self-attestation policy outcomes.
4. **Play five cases** — <https://remand-theta.vercel.app/>
   Interactive playable simulator of recorded `SHIP` / `HOLD` / `ABSTAIN` handoffs.

## 5-minute walkthrough (0-key local verification)

```bash
git clone https://github.com/Dewars30/remand.git && cd remand

# 1. Verify all 63 Remand-Bench mission entries against committed manifests and snapshot
python3 bench/verify.py

# 2. Verify live routes, OG/SVG assets, SHA-256 parity with data/public/*.html, and mission count
node scripts/check_live.mjs

# 3. Verify checks_data.json schema, net_lift math, secret scan, and byte-for-byte /checks HTML
python3 scripts/check_checks.py

# 4. Verify the Part 7 public evidence capsule (SHA-256 hashes, ledger_public.jsonl, S6 replay, secret/path scan)
python3 scripts/verify_part7.py

# 5. Run the full judge bundle (once dependencies are synced via `uv sync`)
make judge

# 6. Replay the 5 Writ v1.0.3 citation/self-attestation/replay-gate fixtures locally
PYTHONPATH=src python -B scripts/check_trial.py
```

For offline-only checks of `bench/missions.json` and local HTML files, pass `node scripts/check_live.mjs --offline`.

## Mapping to the official judging criteria

| Criterion | What to inspect | Live URL / 0-key check |
|---|---|---|
| **Use of long context** *(and §7 first tie-breaker: what a single long-context request adds beyond short context & retrieval)* | Same-weights Savant 1.4 head-to-head (`27/36` full single-pass vs `14/36` 96K iterative grep vs `10/36` 96K BM25 with `0/52` planted records retrieved), E11b removal ladder up to `3,785,553` API prompt tokens, `25/28` cache reuse (`≥99.9%`), and Part 7 **`4,019,172` API prompt tokens** (`3,854,852` local `o200k_base` estimate, zero padding, `99.99%` warm cache on all 3 L3 calls, real HTTP/1.0 S6 UDS replay, `5/7` vs `6/6` disjoint confirmed seams, L3 `81/81` = `100%` precision & `81/92` = `88.0%` recall, `L3-3` F1 `0.980` vs `0.894`). | `/checks#proof`, `/checks#ceiling`, `/checks#seams`, `/checks#counting`, `/context#search`, `docs/CLAIMS.md` |
| **Technical execution** | Hash-bound `decision_ledger.json`, deterministic replay gate (optional Docker `--network=none`), exact-quote & self-attestation policy, planning-only `remand-mcp` default, `in-toto` v1 attestation, SARIF 2.1.0, SSE streaming (terminal `finish_reason` enforced) + `prompt_cache_key`, strict-CSP zero-CDN standalone replays with offline verifiers, and `63`-mission benchmark. | `make judge`, `python3 bench/verify.py`, `python3 scripts/verify_part7.py`, `python3 scripts/check_checks.py`, `PYTHONPATH=src python -B scripts/check_trial.py`, `node scripts/check_live.mjs` |
| **Usefulness** | Drop-in CLI (`uvx ... remand-writ`), GitHub Action (`action.yml`) with sticky PR comments & step summary, `remand-mcp` stdio server (4 tools), and skills for Claude Code, OpenCode, and Codex. Separates execution proof from model recommendation and supports free `--dry-run`. | `docs/REMAND_WRIT.md`, `action.yml`, `integrations/claude-code/remand/SKILL.md`, `integrations/opencode/SKILL.md`, `integrations/codex/SKILL.md` |
| **Originality** | Release-verification framing ("green CI is not an acquittal"), adversarial "Two Checks Left" compute-allocation UI (`10` open green-CI PRs, `2` confirmed Docker probes), "Put Remand on trial" audit of its own citation failure, blind `ITEM_01..ITEM_N` Snap 1.3 distractor verification (`net_lift = +0.7895`), and self-audit of Remand's own build transcript (E12). | `/checks`, `/trial`, `/`, `data/public/analysis/prereg/prereg6-e12-self-audit/self_audit.md` |

## Capability checklist

- [x] **CLI (`remand-writ`)** via `uvx` with free `--dry-run` and `.remand.toml` policy config
- [x] **MCP server (`remand-mcp`)** over stdio with 4 tools (`remand_size`, `remand_audit` planning-only by default — ignores `.remand.toml` replay unless `replay_cmd` is explicitly supplied, `remand_verify_ledger`, `remand_check_citation`)
- [x] **Agent skills** for Claude Code (`integrations/claude-code/remand/SKILL.md`), OpenCode (`integrations/opencode/SKILL.md`), and Codex (`integrations/codex/SKILL.md`)
- [x] **GitHub Action** (`action.yml`) with sticky PR comments, `$GITHUB_STEP_SUMMARY`, and opt-in `actions/attest`
- [x] **Supply-chain & security exports**: `in-toto` v1 Attestation Statement and SARIF 2.1.0
- [x] **Sealed replay**: `--replay-cmd` with optional `--replay-docker-image` (`--network=none`)
- [x] **Long-context transport**: SSE streaming (terminal `finish_reason` required) and `prompt_cache_key` prefix reuse
- [x] **Citation & self-attestation guard**: verifies record IDs, exact quotes, and blocks a PR from serving as its own superseding approval (`v1.0.3` / `v1.1.1`, plus `citation_guard_warning` and `hold_citation_warning`)
- [x] **Dual-model pipeline**: SubQ Snap 1.3 triage + Savant 1.4 single-pass audit (plus shuffled cross-PR Snap 1.3 relevance check)
- [x] **Pre-registrations**: Parts 1–6 committed before their governed calls (`experiments/PREREG*.md`); Part 7 privately frozen before calls with public summary and capsule committed afterward (script amendments disclosed in `experiments/PREREG_part7.md`)
- [x] **4 live web views**: `/`, `/context`, `/trial`, `/checks` (verified by `scripts/check_live.mjs`)

## Published losses & caveats

We publish every miss alongside every win (full ledger in [`docs/CLAIMS.md`](CLAIMS.md)):

- **Part 4 did not replicate:** on 12 fresh real PRs where only hidden upstream tests reveal the bug, every arm was near or below chance (bal. acc. Remand `0.42`, grep `0.33`, Savant alone `0.53`; chance `0.50`; pooled one-sided `p = 0.25` for false `SHIP`s). That is why `remand-writ` runs deterministic replay before any model.
- **Part 1 falsification triggered:** `S_L234` (at most `167,819` tokens, fitting 384K) matched or beat `S_FULL` on `5/5` missions (`14/15` vs `12/15`), so the 4M ceiling was not what decided Part 1.
- **E10 status shortcut:** counting accepted vs rejected files under `synthetic/decisions/` predicts all `12/12` answer keys without reading the patch. We cannot tell which cues Savant used on E10/E11a.
- **Small cluster size & BM25 budget overrun (E10/E11a):** only 4 parent repos (cluster `p` floor `0.0625`, so the 4-parent check cannot reach `p < 0.05`). Recorded BM25 prompts (`102,873–106,019`) exceeded the `99,800` local total limit; semantic retrieval was not tested.
- **E11b citation-field check failed its zero-error bar:** `46/56` verdicts were right, `38/56` also passed the whole-field citation check, `11` runs had ≥1 invalid field (placeholders/notes like `NONE_IN_RECORD`), and `7` wrong verdicts passed it. On conflicting decisions at full size, Savant split `SHIP`/`ABSTAIN`.
- **E8, E9, and Snap alone:** E8 per-twin abstention H8b held on `2/3` twins (not supported); E9 tied at `0.82` vs `0.82`; Snap alone never returned `SHIP` when `SHIP` was right (`0/30` in E6/E9).
- **Live audit self-citation & heading fix (E11c / PR #12):** `minthold/games#113` cited its own PR description with a skipped replay, and v1.0.2 printed `PASS · SHIP`. Fixed in `v1.0.3` to render `Replay SKIPPED · Recommendation SHIP` and enforce exact-quote + self-attestation checks.
- **Part 7 caveats (`4.02M` seams, Level-3, open PRs, Snap, provenance):** BM25's `256K` seam run found `6/6` *disjoint* confirmed seams (`0/7` overlap with the `4.02M` pass); `S4`/`S5` compare `pydantic` vs `pydantic-core` inside one monorepo; `S6` triggers only on HTTP/1.0 without a `Host` header (not a severity/vulnerability claim); `L3` micro recall is `81/92` (`88.0%`) and the deterministic AST oracle beats both models; `L3-2` (`contextlib.contextmanager`) lost to `256K` BM25 (`0.800` vs `0.809` F1); `B1` binary verdicts tied `10/10` (`3 HOLD / 7 SHIP`), `pypose#424`'s confirmed probe tests `torch.addcdiv(..., out=out)` rather than CUDA graphs, `gfw-common#116` intentionally removed `create_external_table` while leaving a stale example caller, `deleterr#463` failed its probe, `larskotthoff/notmuch-sync#21` had 1 unverified quote (`53/54`), and `keycardai/python-sdk#619` returned `confidence=0.0` (kept raw); `B3` `net_lift=+0.7895` measures shuffled cross-PR relevance (`48/57` cited vs `3/57` unrelated distractors), **not** semantic verification or human approval (`minthold/games#113` scored `1/1` while `v1.0.3` deterministic self-attestation rejected it). Part 7's public summary/capsule were committed after calls with `assemble.py` export edit disclosed.
- **Dirty harness commits on some early runs:** `prereg2-E4b`, `prereg2-E8`, some `prereg2-E6`, 16 `prereg3-E9` `SNAP_L234`, and Part 5 secondary `A`/`C` stages logged `+dirty` (see [`docs/EXPERIMENT_LEDGER.md`](EXPERIMENT_LEDGER.md)); all prompt hashes still match committed prompts.
