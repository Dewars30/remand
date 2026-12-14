# Remand-Bench: Release Decisions Over 1M+ Tokens With Fixed Answer Keys

**Remand-Bench** is a small, verifiable seed benchmark for coding-agent release verification over whole-repository, governance, and trajectory records up to **3.5M tokens**, with every ground-truth label fixed before any model call.

- **Index files:** [`bench/missions.json`](missions.json) and HuggingFace-compatible [`bench/missions.jsonl`](missions.jsonl) (generated from committed manifests and `data/public/analysis/prereg/eval_results.snapshot.json` by [`bench/build_index.py`](build_index.py)).
- **Scope:** **63 scored missions** across pre-registered Parts 1–5 (**39 organic**, **24 controlled**; **20 over 1M tokens**, up to `3,499,226` `o200k_base` tokens), including all 12 Part 5 (E10) controlled 3-hop cross-layer and contradiction missions.
- **Answer keys:**
  - **Organic missions (39):** ground truth (`HOLD` or `SHIP`) comes directly from each repository's hidden upstream tests (`resolved` in `nebius/SWE-rebench-openhands-trajectories`), recorded before any model call.
  - **Controlled missions (24):** ground truth (`HOLD`, `SHIP`, or `ABSTAIN`) comes from a pre-registered construction spec committed under [`experiments/`](../experiments/) before any model call. All planted records live under `synthetic/`.
- **Limits (stated plainly):** This is a small seed set evaluated on **one model family so far** (SubQ `subq-savant-1.4` and `subq-snap-1.3`), with small repeat counts (`n = 2` or `3`). Every run — including losses and the failed Part 4 replication — is published under [`data/public/analysis/prereg/`](../data/public/analysis/prereg/).

## Verify the Index Offline (No Key, <1s)

```bash
uv run python bench/verify.py
# Add --check-raw after rebuilding local bundles to verify every bundle_prefix.xml SHA-256 byte-for-byte
```

## Rebuild Bundles & Run Evaluations

Raw bundles (`data/raw/`) are gitignored to keep the repository lightweight and leak-free. Each mission in `bench/missions.json` lists its builder module and exact `prefix_sha256`. Compilation from pinned repository checkouts, cached trajectories, and cached governance snapshots is byte-for-byte deterministic (verified on both synthetic E10 rebuilds via `build_e10_parent` and organic recompiles via `compile_provenance_bundle`); re-fetching live GitHub issue text at a later date may differ if upstream comments were edited after the recorded cutoff snapshot:

```bash
uv sync --extra mine
uv run remand mine
uv run remand bundle
# Check cost & call counts with zero API calls:
make estimate RUN_ID=my-run ARGS="--mission mission_01_organic --arms S_FULL,B1 --repeat 3"
# Run live evaluation (requires SUBQ_API_KEY):
export SUBQ_API_KEY=...
uv run remand eval --run-id my-run --mission mission_01_organic --arms S_FULL,B1 --repeat 3
```
