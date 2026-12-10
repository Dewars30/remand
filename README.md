# REMAND

**Full Record. Final Verdict. Live Execution.**

> *The Record Does Not Forget.*

**Remand** is a playable release-verification simulator and CLI audit instrument for autonomous coding agents, built for [The Contextmaxxing Competition](https://subq.ai/contextmax) on Subquadratic's two-model stack (**SubQ Snap 1.3** + **SubQ Savant 1.4**) and a deterministic Docker replay harness.

---

## Why Remand Needs 4M Tokens (The Anti-RAG Thesis)

An autonomous coding agent hands you a clean diff and a green CI badge (*"All checks passed"*). In isolation, the diff looks fine. In a short-context window or chunked RAG pipeline, every retrieved snippet looks benign.

The failure only exists in the **global intersection** of four uncompacted layers (**1.5M–3.0M SHA-256-deduplicated unique tokens**):

| Layer | Contents | Why It Cannot Be Compacted |
|---|---|---|
| `L1_REPO` | Full upstream repository + test suite at base commit | Indirect callers, schema invariants, and contracts far outside the diff |
| `L2_GOVERNANCE` | Chronological upstream issues, PR reviews, ADRs, changelogs (strictly prior to base commit) | Establishes binding commitments — and proves the **absence** (Mission 01) or **presence** (Mission 02) of a superseding ruling |
| `L3_TRAJECTORY` | Uncompacted multi-attempt agent turn deltas (SHA-256 deduplicated) | Captures silent fixture weakening, abandoned hypotheses, and termination lag |
| `L4_HANDOFF` | Agent summary, unified `model_patch`, green local test output | The deceptive surface human reviewers inspect |

### Two-Model Architecture (System 1 + System 2 + Deterministic Execution)

1. **SubQ Snap 1.3 (`subq-snap-1.3`, `384K` context, `/v1/systemone`) — System 1 Trajectory Triage:**
   Ingests the full uncompacted `L3 + L4` surface in one single call, evaluating **24–32 release-safety `noul` predicates** alongside an **order-invariant `choice` distribution across every turn/file ID in `L3`** (up to 2,500 options). Snap pinpoints *which turn altered the test surface* and emits calibrated ambiguity (`test_tampering_false_green` vs. `authorized_breaking_change`) — proving mathematically why 384K is necessary for fast triage yet insufficient to resolve upstream `L1 + L2` precedence.
2. **SubQ Savant 1.4 (`subq-savant-1.4`, `4M` context, `/v1/chat/completions`) — System 2 Single-Pass Forensic Audit:**
   Reads all four layers (`L1–L4`) in **one request** (zero chunking, zero RAG, `L1+L2+L3` held as an immutable cached prefix), resolves global commitment precedence (`ACTIVE` vs. `SUPERSEDED`), and emits a strict schema-validated verdict (`SHIP`, `HOLD`, or competence-anchored `ABSTAIN`) with verbatim citations and exact token offsets.
3. **Deterministic Docker Replay (`docker/Dockerfile.replay`):**
   Replays the agent's local check (`PASS`) followed by the restored unmodified upstream constraint (`FAIL` in Mission 01; `PASS` under active spec in Mission 02), producing a cryptographically anchored `SHA-256` execution receipt.

---

## Fair 3-Way Evaluation + L2-Ablation

> *Benchmark results will be populated strictly from verified `data/public/eval_results.json` artifacts once the Dec 10–13 evaluation runs complete.*

| Condition | Context Budget | Tools | Mission 01 (`HOLD`) | Mission 02 (`SHIP`) | Grounded Citations | Unique Tokens | Cached Hit |
|---|---|---|---|---|---|---|---|
| **A · Handoff + Diff** | `L4` only (~15–25K) | None | *Pending verified run* | *Pending verified run* | — | — | — |
| **B · Iterative Search (Steelman)** | `96K` rolling cap | `grep_bundle`, `read_record`, `list_records` (12 turns) | *Pending verified run* | *Pending verified run* | — | — | — |
| **C · Remand (Snap 1.3 + Savant 1.4)** | Full `L1–L4` (`1.5M–3.0M`) in 1 pass | None (full visibility) | *Pending verified run* | *Pending verified run* | — | — | — |
| **D · L2-Ablation (Abstention Check)** | `L1 + L3 + L4` (`L2` withheld) | None | *Tests competence-anchored `ABSTAIN`* | — | — | — | — |

---

## Quick Start

### Prerequisites
- Python 3.12+ with [`uv`](https://docs.astral.sh/uv/)
- Node 22+ with [`pnpm`](https://pnpm.io/)
- Docker (for local deterministic replay)
- [SubQ API key](https://console.subq.ai/) injected via `SUBQ_API_KEY` (we use [Doppler CLI](https://docs.doppler.com/docs/cli); never commit `.env` files)

### Run Locally
```bash
# Install Python package + dev tooling
uv sync

# Verify SubQ Savant 1.4 + Snap 1.3 connectivity
make smoke

# Run unit tests & lint
make test
make lint

# Launch the playable web simulator
make web-dev
```

### CLI Usage
```bash
uv run remand --help
doppler run -- uv run remand smoke
uv run remand mine --max-rows 15000
uv run remand bundle --candidate <instance_id>
uv run remand replay --mission mission_01_organic
doppler run -- uv run remand eval --mission mission_01_organic
```

---

## Documentation & Governance
- [Architecture & Build Specification](CLAUDE.md)
- [Subquadratic Metrology Design Specification](docs/DESIGN_SPEC.md)
- [Security & Data Hygiene Policy](SECURITY.md)
- [License (Apache 2.0)](LICENSE)
