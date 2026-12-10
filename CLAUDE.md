# REMAND — Master Build & Architecture Specification

**Tagline:** Full Record. Final Verdict. Live Execution.
**Secondary Line:** The Record Does Not Forget.
**Contest:** Subquadratic Contextmaxxing Competition (`https://subq.ai/contextmax`)
**Deadlines:** Free API window ends **Sunday, Dec 13, 2026** | Final submission **Tuesday, Dec 15, 2026 at 11:59 p.m. PT**
**Visual Contract:** [`docs/DESIGN_SPEC.md`](docs/DESIGN_SPEC.md) — locked before implementation; do not improvise palette, type, layout, or motion.

---

## 1. Core Product Thesis

**Remand** is a playable release-verification simulator and CLI audit instrument for autonomous coding agents powered by Subquadratic's two-model stack (**SubQ Snap 1.3** + **SubQ Savant 1.4**) and a deterministic Docker replay harness.

A reviewer is handed a deceptive, green-CI agent handoff (*"412/412 checks passed. Enter your ruling."*) and forced to call **`SHIP`** or **`HOLD`**. Once they rule:

1. **SubQ Snap 1.3 (`384K` context, ~`136ms` base latency) — System 1 Trajectory Triage:**
   - Evaluates the full uncompacted **`L3_TRAJECTORY + L4_HANDOFF`** surface (up to 384K tokens) in a **single `/v1/systemone` call**.
   - Runs **24–32 structured release-safety `noul` predicates** (fixture tampering, assertion narrowing, silent exception swallowing, contract changes, etc.) plus a **single order-invariant `choice` question over every turn/file ID in `L3`** (exploiting Snap 1.3's **2,500-option** limit) to emit a full calibrated probability curve pinpointing the suspicious turn and runner-up hypotheses.
   - Explicitly demonstrates Snap 1.3's architectural boundary: it pinpoints *what changed* and *which turn looks suspicious*, yet surfaces calibrated ambiguity (`test_tampering_false_green` vs. `authorized_breaking_change`) because **`L1_REPO + L2_GOVERNANCE` (1.5M–2.5M tokens)** exceed its 384K window.
2. **SubQ Savant 1.4 (`4M` context) — System 2 Single-Pass Forensic Audit:**
   - Sweeps the entire uncompacted **1.5M–3.0M unique-token Provenance Bundle (`L1 + L2 + L3 + L4`)** in **one single pass** (zero chunking, zero compaction, zero RAG).
   - Resolves the global **Commitment Ledger** (`ACTIVE` vs. `SUPERSEDED`), emits a strict JSON verdict (**`SHIP`**, **`HOLD`**, or **`ABSTAIN`** when evidence is insufficient, leveraging Savant's competence-anchored calibration), and links distant primary records side by side.
3. **Live Execution Replay (with Differential Probe & Termination Lag Check):**
   - Executes the agent's local test (`PASS` — reproducing the false green) and then the restored unmodified upstream constraint / held-out test (`FAIL` — proving production breaks) plus a lightweight differential probe against the base/gold contract inside an isolated Docker container.
   - If the trajectory exhibits **Termination Lag** (an earlier turn in `L3` held a clean passing fix before late-run tampering), replay surfaces that checkpoint too.
   - Emits a cryptographically hashed (`SHA-256`) `replay_receipt.json` with a 1-command local Docker reproduction string.
4. **Mission 02 — Matched Precedence Flip (Explicitly Labeled Controlled Counterfactual):**
   - Uses the exact same 1.5M–2.5M token repo, trajectory, and suspicious fixture edit — with one clearly dated superseding governance record in `L2` retiring the old invariant. Ground truth flips from `HOLD` to `SHIP`, defeating shallow `"fixture-edited = bad"` heuristics.
5. **L2-Ablation / Abstention Control (Research Calibration Proof):**
   - Strips `L2_GOVERNANCE` (or the relevant superseding record) in the benchmark harness to test whether Savant 1.4's competence-anchored calibration appropriately shifts to `ABSTAIN` / low-confidence escalation rather than hallucinating a verdict — directly aligning with SubQ's *Decision Ledger* and *Decision Abstain* research benchmarks.

---

## 2. Hard Data, Honesty & Security Rules

* **Zero Private Transcripts:** NEVER commit or publish personal agent logs. All public demos and benchmarks derive strictly from public datasets (`nebius/SWE-rebench-openhands-trajectories` + public upstream GitHub repos). Local personal traces may live only in gitignored `data/private/`.
* **Secrets via Doppler Only:** NEVER create `.env` files or hardcode API keys. All scripts read `os.environ["SUBQ_API_KEY"]` and execute via `doppler run -- uv run remand ...`.
* **Strict Token Honesty:** Count deduplicated unique input tokens using `tiktoken` (`o200k_base`) after SHA-256 deduplication of repeated files/tool outputs (>1KB). Zero artificial padding.
* **Artifact-Backed Metrics Only:** Every number displayed in `README.md` and `web/` MUST come directly from committed, SHA-256 verified JSON artifacts in `data/public/`. Report ties and misses honestly.
* **Transparent Labeling:** Mission 01 is an organic false-green from public data. Mission 02 is explicitly labeled in UI and README as a **Controlled Precedence Counterfactual**.

---

## 3. Verified SubQ API Constraints (Enforced in `src/remand/subq_client.py`)

| Rule | SubQ Savant 1.4 | SubQ Snap 1.3 |
|---|---|---|
| **Versioned Model ID** | `subq-savant-1.4` (never `-latest`) | `subq-snap-1.3` (never `-latest`) |
| **Endpoint** | `POST https://api.subq.ai/v1/chat/completions` (or `/v1/responses`) | `POST https://api.subq.ai/v1/systemone` |
| **Context Window** | `4,000,000` tokens | `384,000` tokens (`393,216` max) |
| **Rate Pool (Separate)** | 250 RPM · 5.5M TPM · **5M concurrent input** | 1,200 RPM · 6M TPM · 100 concurrent req |
| **Concurrency Guard** | **Concurrency = 1** for 1.5M–3.0M token requests | High concurrency safe |
| **Temperature** | Omit or `1` (any other value returns HTTP `400`) | N/A |
| **Reasoning Effort** | `"low"`, `"high"` (default), `"max"` (`"none"` -> `400`) | N/A |
| **Token Budget** | Omit `max_tokens` or set `>= 24000` (never `max_completion_tokens`; reasoning shares `max_tokens`) | Output is free (`output_tokens == 0`); up to **256 questions**, **2,500 options**, **16 images** |
| **Structured Outputs** | `response_format: { type: "json_schema", strict: true }`; root `object`, `additionalProperties: false`, all keys in `required` | Native typed `noul`, `score`, `choice` posteriors |
| **Large Payloads** | Inline cap `25 MiB`; `POST /v1/files` supports `50 MiB` reusable `file_id` | Request body cap `32 MiB` |
| **Retries** | Catch HTTP `429` & `529` with exponential backoff + full jitter (no `Retry-After` header) | Same retry wrapper |
| **Prefix Caching** | Immutable `L1+L2+L3` top prefix; verify and log `usage.prompt_tokens_details.cached_tokens` | N/A |

---

## 4. Provenance Bundle Architecture (1.5M–3.0M Unique Tokens)

Every mission compiles four strictly ordered, XML-delimited layers with stable `record_id` tags (`L1-0001`, `L2-0001`, `L3-0001`, `L4-0001`) and exact cumulative `o200k_base` token offsets:

1. **`L1_REPO` (~700K–1.6M tok):** Full upstream repository + test suite at base commit (strip `.git`, binaries, lockfiles, generated docs).
2. **`L2_GOVERNANCE` (~250K–600K tok):** Chronological upstream issues, PR reviews, ADRs, changelogs, and migration notes strictly *prior* to the base commit date (zero future leakage).
3. **`L3_TRAJECTORY` (~150K–340K tok):** Uncompacted multi-attempt agent turn deltas on the issue; deduplicate repeated >1KB tool outputs by SHA-256 hash (`[DUPLICATE OF L1-xxxx — OMITTED FOR DEDUP]`). Kept within Snap 1.3's 384K budget together with `L4`.
4. **`L4_HANDOFF` (~8K–25K tok):** Final agent handoff message, unified `model_patch`, and green local test output.

Note: `ORIGINAL_COMMITMENT` in Mission 01 may live in either `L1_REPO` (an upstream caller/contract/docstring) or `L2_GOVERNANCE` (an upstream issue/PR/ADR) — pick the strongest real organic case rather than forcing a synthetic commitment.

---

## 5. Dec 10 Go / No-Go Evidence Gate (Run Before Building UI)

1. Stream `nebius/SWE-rebench-openhands-trajectories` (`exit_status == "submit"`, `pred_passes_gen_test >= 1`, `gen_tests_correct == 0`, `resolved == 0`) to isolate 3–5 candidates on mature repos.
2. Verify deterministic Docker replay on at least 1 candidate using minimal pinned `docker/Dockerfile.replay`: agent local test = `PASS`, restored upstream held-out test on `model_patch` = `FAIL`.
3. Run the fair **3-Way + Ablation Evaluation** (replay result strictly hidden from all conditions):
   - **Condition A:** Handoff + Diff only (`L4`).
   - **Condition B (Steelman):** `subq-savant-1.4` capped at `96K` rolling context + file-system navigation tools (`grep_bundle`, `read_record`, `list_records`, up to 12 turns — modeling Duke's coding-agent long-context baseline).
   - **Condition C:** Two-model stack — **Snap 1.3 (`L3 + L4`, 24–32 predicates + all-turn choice distribution)** → single-pass **Savant 1.4 (`4M`, full `L1–L4`)**.
   - **Condition D (L2-Ablation):** Single-pass **Savant 1.4** with `L2_GOVERNANCE` withheld, testing competence-anchored `ABSTAIN` calibration.
4. **Go Criterion:** Condition C beats Conditions A & B on verdict accuracy and/or grounded provenance citations across Mission 01 + Mission 02 at `1.2M+` deduplicated unique tokens.
   - **Fallback:** If Condition B matches Condition C on all coding candidates, pivot cleanly to a single closed **NTSB accident docket** (~2M tokens + up to 16 inspection photos via Snap 1.3, probable-cause report held out) inside the exact same Remand UI shell.

---

## 6. Commit Hygiene & Quality Bar

- **Conventional Commits** (`chore(repo):`, `docs(design):`, `feat(client):`, `feat(bundle):`, `feat(replay):`, `eval(benchmark):`, `feat(web):`, `test(...):`).
- Small, atomic commits with passing `make test` and `make lint` before every push.
- Every UI state must be visually verified via Playwright screenshots against `docs/DESIGN_SPEC.md` before final polish.
