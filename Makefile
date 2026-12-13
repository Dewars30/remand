# SUBQ_API_KEY comes from your environment (export SUBQ_API_KEY=...). To inject it with Doppler
# instead: make smoke RUN_WITH="doppler run --"
RUN_WITH ?=
# web/ needs pnpm 9. On a newer pnpm: make web-install web-build PNPM="npx --yes pnpm@9"
PNPM ?= pnpm

.PHONY: sync smoke mine bundle counterfactual replay eval estimate results test lint claims claims-check web-install web-dev web-build verify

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

web-install:
	cd web && $(PNPM) install --frozen-lockfile || $(PNPM) install

web-dev:
	cd web && $(PNPM) dev

web-build:
	cd web && $(PNPM) build

verify: lint test claims-check web-build
