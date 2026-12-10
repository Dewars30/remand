# Security & Data Hygiene Policy

## Secret Management
- **Zero committed secrets:** `.env` files are strictly gitignored and prohibited in this repository.
- **Runtime injection:** All Python pipeline commands read `os.environ["SUBQ_API_KEY"]` directly and are invoked via `doppler run -- ...` (or an explicit environment variable supplied by the operator).
- **Browser safety:** The hosted web simulator never embeds or transmits an operator API key. Optional live-API inspection requires the visitor to supply their own key in memory for the current session only, never persisted to disk or server storage.

## Public Data Boundary
- **Zero private transcripts:** All published missions, benchmarks, and artifacts in `data/public/` originate exclusively from public upstream open-source repositories and public benchmark trajectories (`nebius/SWE-rebench-openhands-trajectories` / `nebius/SWE-rebench`).
- Local personal traces, if used for private validation, live strictly inside gitignored `data/private/`.
- CI enforces an automated leak check blocking `.env` files, `data/private/` paths, and accidental API-key patterns from entering git history.

## Deterministic Replay Isolation
- Hosted playback streams cryptographically hashed (`SHA-256`) replay receipts generated offline inside isolated containers — eliminating server-side remote code execution (RCE) risk on the public web app.
- Local reproduction runs inside an isolated Docker container (`docker/Dockerfile.replay`) pinned to an explicit upstream commit SHA and patch digest, with no host network or host credential mounts.
