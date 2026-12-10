.PHONY: sync smoke mine bundle counterfactual replay eval test lint web-install web-dev web-build verify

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
	uv run ruff check src tests
	uv run ruff format --check src tests

web-install:
	cd web && pnpm install --frozen-lockfile || pnpm install

web-dev:
	cd web && pnpm dev

web-build:
	cd web && pnpm build

verify: lint test web-build
