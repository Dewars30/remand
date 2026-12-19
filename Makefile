# SUBQ_API_KEY comes from your environment (export SUBQ_API_KEY=...). To inject it with Doppler
# instead: make smoke RUN_WITH="doppler run --"
RUN_WITH ?=
# web/ needs pnpm 9. On a newer pnpm: make web-install web-build PNPM="npx --yes pnpm@9"
PNPM ?= pnpm

.PHONY: traces motion-check sync smoke mine bundle counterfactual replay eval estimate results test lint claims claims-check web-install web-dev web-build share-images share-check verify judge evidence-check

sync:
	uv sync

smoke:
	$(RUN_WITH) uv run remand smoke

mine:
	uv run remand mine

bundle:
	uv run remand bundle

counterfactual:
	uv run remand counterfactual

replay:
	uv run remand replay

# Usage: make eval RUN_ID=e1-layer-ablation ARGS="--mission all --arms S_FULL,S_L234 --repeat 3"
eval:
	$(if $(RUN_ID),,$(error RUN_ID is required, e.g. make eval RUN_ID=e1 ARGS="--repeat 3"))
	$(RUN_WITH) uv run remand eval --run-id $(RUN_ID) $(ARGS)

# Planned calls and list-price cost, no API calls (no key needed).
estimate:
	uv run remand eval --estimate $(if $(RUN_ID),--run-id $(RUN_ID),) $(ARGS)

# Rebuild data/public/eval_results.json (v2) from every run's checkpoints. No API calls.
results:
	uv run remand results

test:
	uv run pytest -q

lint:
	uv run ruff check src tests scripts
	uv run ruff format --check src tests scripts

# Render every public number (README, docs/SUBMISSION.md, web claims) from data/public.
claims:
	uv run python scripts/render_claims.py

claims-check:
	uv run python scripts/render_claims.py --check

# Export the public run-trace subset the site plays back (reads the main checkout's data/raw).
traces:
	uv run python scripts/export_site_traces.py

# Fail on decorative or invented motion in the site (see scripts/check_truthful_motion.sh).
motion-check:
	bash scripts/check_truthful_motion.sh

web-install:
	cd web && $(PNPM) install --frozen-lockfile || $(PNPM) install

web-dev:
	cd web && $(PNPM) dev

web-build:
	cd web && $(PNPM) build

# Re-render the share images from the real score card (needs a local Chromium).
share-images:
	cd web && SHARE_IMAGES_OPTIONAL=1 pnpm build
	node scripts/render_og.mjs --serve
	cd web && pnpm build

# Each /s/<n>.html points at its own score image; the landing preview stays spoiler-free.
share-check:
	uv run python scripts/check_share_pages.py
	uv run python scripts/check_clean_urls.py

verify: lint test claims-check motion-check web-build share-check

evidence-check:
	python3 scripts/verify_part7.py
	python3 scripts/verify_retrieval_coverage.py
	python3 data/public/analysis/prereg/prereg7-dec18/s6_url_gate.py --criterion status data/public/analysis/prereg/prereg7-dec18/s6_uds_replay.jsonl
	@rc=0; python3 data/public/analysis/prereg/prereg7-dec18/s6_url_gate.py --criterion url data/public/analysis/prereg/prereg7-dec18/s6_uds_replay.jsonl || rc=$$?; test "$$rc" -eq 1
	python3 scripts/check_checks.py

judge: evidence-check
	uv run python bench/verify.py
	PYTHONPATH=src uv run python -B scripts/check_trial.py
	uv run python scripts/render_claims.py --check
	uv run pytest -q
