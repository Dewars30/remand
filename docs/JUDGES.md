# Judge Walkthrough · Remand

Remand reviews a coding agent’s handoff with a project evidence record and a separate execution receipt. The CLI, GitHub Action and MCP server support that workflow. The three web studies test its components.

- **Product and workflow.** [challenge a real review and its citation](https://remand-theta.vercel.app/trial), then inspect the [CLI, Action and MCP documentation](REMAND_WRIT.md).
- **Research.** [inspect the original retrieval selection and hindsight controls](https://remand-theta.vercel.app/checks#retrieval), [the context removal experiment](https://remand-theta.vercel.app/context) and [the claims ledger](CLAIMS.md).
- **Reproduction.** compare the recorded HTTP responses below, then run both URL criteria locally.

## The first minute

1. [Compare the two requests](https://remand-theta.vercel.app/checks). Click **Compare the two requests**. Both returned 200. Look at what happened to the URL when we omitted one HTTP header.
   [Show what search could see](https://remand-theta.vercel.app/checks#retrieval). Compare the recorded selection with the hindsight symptom query at the same budget. Read the [coverage evidence](../data/public/analysis/prereg/prereg7-dec18/retrieval_coverage.json). Only the original 256K search was sent to Savant. Alternate queries show retrospective evidence coverage. A search informed by the URL symptom includes both cited passages.
2. [See the other findings](https://remand-theta.vercel.app/checks#seams). Savant saw 1,342 files across 16 repositories in one request. We reproduced five of seven findings. With BM25 search, the same model proposed six different findings. All six reproduced. The two lists share no identical file pair. A targeted search could still find the URL case.
3. [Open the file lists](https://remand-theta.vercel.app/checks#counting). In a separate comparison, expand `contextlib.contextmanager`. Search found six correct files the full record missed. The full record found three that search missed. Across all three questions the full record found 81 correct matches and search found 75. A parser provides the answer key for these narrow questions.

**Try a review yourself.** [Pick two of five pull requests](https://remand-theta.vercel.app/checks#b1) and compare the recorded tests. Then [challenge Remand’s own citation](https://remand-theta.vercel.app/trial) or [remove the deciding evidence](https://remand-theta.vercel.app/context). All browser results are recorded. No key or sign-in is needed.

## Change the regression requirement

[Choose the test in the browser](https://remand-theta.vercel.app/checks#regression), then run the same requirement locally with Python 3 (standard library only). [Download the executable check](https://raw.githubusercontent.com/Dewars30/remand/main/data/public/analysis/prereg/prereg7-dec18/s6_url_gate.py) or inspect the [source](../data/public/analysis/prereg/prereg7-dec18/s6_url_gate.py).

```bash
D=data/public/analysis/prereg/prereg7-dec18
python3 "$D/s6_url_gate.py" --criterion status "$D/s6_uds_replay.jsonl"
echo $? # 0: both status lines are 200
python3 "$D/s6_url_gate.py" --criterion url "$D/s6_uds_replay.jsonl"
echo $? # 1: the no-Host case lacks an absolute URL with a hostname
```

Each command prints both case results. URL scoring also requires status 200, the `http` scheme, a nonempty hostname and the `/inspect` path; malformed ports fail. Missing, duplicate or unknown cases, invalid JSON, or invalid field types exit 2 without printing partial case results. Input may also be supplied on stdin. This is an example caller requirement for an application that depends on the returned absolute URL. It does not establish what either upstream library guarantees.

The frozen [two-record replay](../data/public/analysis/prereg/prereg7-dec18/s6_uds_replay.jsonl) contains the observed responses. An offline Docker replay using the command below matched both lines during release preparation (image `sha256:401160be3e3cfd190e57e92d938eb8c6e2921ae4feac4ce69aadda6082647f86`). Re-run the comparison to check the reproduction independently.

## Reproduce the two responses

From the repository root, build with network access. The two libraries are pinned to Git revisions. The base image and supporting packages may change. The replay runs offline.

```bash
D=data/public/analysis/prereg/prereg7-dec18
docker build -f "$D/Dockerfile.s6" -t remand-s6 "$D"
docker run --rm -i --network=none --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m --memory=512m --cpus=1 \
  --pids-limit=64 -e PYTHONDONTWRITEBYTECODE=1 \
  remand-s6 python - < "$D/s6_uds_replay.py" | diff -u "$D/s6_uds_replay.jsonl" -
```

An empty diff means both recorded responses match, including the URL containing `:None`. The test covers an unusual HTTP/1.0 request over a Unix socket. We make no claim about severity or maintainer acceptance.

## Verify the public evidence

These checks validate the committed records and arithmetic. They cannot establish an independent timestamp or re-run a provider request.

```bash
# Offline with Python 3 and make
make evidence-check
python3 bench/verify.py

# Full local suite after installing dependencies with uv sync
make judge

# Compare the deployed pages and social preview to this checkout
node scripts/check_live.mjs
```

Use `node scripts/check_live.mjs --offline` to check local files only.

## Mapping to the official judging criteria

| Criterion | What to inspect | Live URL / 0-key check |
|---|---|---|
| **Use of long context** *(and §7 first tie-breaker: what a single long-context request adds beyond short context & retrieval)* | Same-weights Savant 1.4 head-to-head (`27/36` full single-pass vs `14/36` 96K iterative grep vs `10/36` 96K BM25 with `0/52` planted records retrieved), E11b removal ladder up to `3,785,553` API prompt tokens, `25/28` cache reuse (`≥99.9%`), and Part 7 **`4,019,172` API prompt tokens** (`3,854,852` local `o200k_base` estimate, zero padding, `99.99%` warm cache on all 3 L3 calls, real HTTP/1.0 S6 UDS replay, `5/7` vs `6/6` disjoint confirmed seams, L3 `81/81` = `100%` precision & `81/92` = `88.0%` recall, `L3-3` F1 `0.980` vs `0.894`). | `/checks#proof`, `/checks#ceiling`, `/checks#seams`, `/checks#counting`, `/context#search`, `docs/CLAIMS.md` |
| **Technical execution** | Hash-bound `decision_ledger.json`, deterministic replay gate (optional Docker `--network=none`), exact-quote & self-attestation policy, planning-only `remand-mcp` default, `in-toto` v1 attestation, SARIF 2.1.0, SSE streaming (terminal `finish_reason` enforced) + `prompt_cache_key`, self-contained browser replays with offline verifiers, and `63`-mission benchmark. | `make judge`, `python3 bench/verify.py`, `python3 scripts/verify_part7.py`, `python3 scripts/check_checks.py`, `PYTHONPATH=src python -B scripts/check_trial.py`, `node scripts/check_live.mjs` |
| **Usefulness** | Drop-in CLI (`uvx ... remand-writ`), GitHub Action (`action.yml`) with sticky PR comments & step summary, `remand-mcp` stdio server (4 tools), and skills for Claude Code, OpenCode, and Codex. Separates execution proof from model recommendation and supports free `--dry-run`. | `docs/REMAND_WRIT.md`, `action.yml`, `integrations/claude-code/remand/SKILL.md`, `integrations/opencode/SKILL.md`, `integrations/codex/SKILL.md` |
| **Originality** | Release-verification framing ("green CI is not an acquittal"), "Two Checks Left" compute-allocation UI (`10` open green-CI PRs, `5` featured ordered by `sha256(head_sha)`), "Put Remand on trial" audit of its own citation failure, shuffled cross-PR `ITEM_01..ITEM_N` Snap 1.3 relevance check (`net_lift = +0.7895`), and self-audit of Remand's own build transcript (E12). | `/checks`, `/trial`, `/`, `data/public/analysis/prereg/prereg6-e12-self-audit/self_audit.md` |

## Capability checklist

- [x] **CLI (`remand-writ`)** via `uvx` with free `--dry-run` and `.remand.toml` policy config
- [x] **MCP server (`remand-mcp`)** over stdio with 4 tools (`remand_size`, `remand_audit` [replay behavior by version](REMAND_WRIT.md#mcp-server-remand-mcp), `remand_verify_ledger`, `remand_check_citation`)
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
- **Dirty harness commits on some early runs:** `prereg2-E4b`, `prereg2-E8`, some `prereg2-E6`, 16 `prereg3-E9` `SNAP_L234`, and Part 5 secondary `A`/`C` stages logged `+dirty` (see [`docs/EXPERIMENT_LEDGER.md`](EXPERIMENT_LEDGER.md)); available registered checkpoint prompt hashes for Parts 1–5 match committed prompts. The Part 6 checkpoint hashes are outside this verifier's scope.
