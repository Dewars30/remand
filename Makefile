.PHONY: sync smoke mine bundle counterfactual replay eval test lint claims claims-check web-install web-dev web-build verify

sync:
	uv sync

smoke:
	doppler run -- uv run remand smoke

mine:
	uv run remand mine

bundle:
	uv run remand bundle

counterfactual:
	uv run remand counterfactual

replay:
	uv run remand replay

eval:
	doppler run -- uv run remand eval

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
	cd web && pnpm install --frozen-lockfile || pnpm install

web-dev:
	cd web && pnpm dev

web-build:
	cd web && pnpm build

verify: lint test claims-check web-build
