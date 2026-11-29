# Shortcuts for the commands in README.md. Fixture mode by default: Mock Grok, no key, $0.
.PHONY: help dev api seed worker test lint contract cloud

help:  ## list targets
	@grep -E '^[a-z-]+:.*##' Makefile | sed 's/:.*##/\t/'

dev:  ## Temporal dev server on :7233, UI on :8233 (terminal 1)
	temporal server start-dev

api:  ## console :8080 + worker + mocks in one process, admin API on (terminal 2)
	SOC_ADMIN=1 uv run python -m soc api --with-worker

seed:  ## push the 8 demo alerts onto the queue
	uv run python -m soc seed

worker:  ## a standalone worker (scale out by running more)
	uv run python -m soc worker

test:  ## the whole suite: time-skipping tests + one HTTP e2e on a local dev server
	uv run pytest -q

contract:  ## re-export the published API contract (contracts/openapi.json) after an API change
	uv run python scripts/export_openapi.py

lint:  ## what CI runs besides the tests
	uv run ruff check . && uv run ruff format --check . && uv run mypy src services

cloud:  ## console + worker against Temporal Cloud (see docs/CLOUD.md; needs your env vars)
	@test -n "$$TEMPORAL_ADDRESS" -a -n "$$TEMPORAL_NAMESPACE" -a -n "$$TEMPORAL_API_KEY" || \
		{ echo "Set TEMPORAL_ADDRESS, TEMPORAL_NAMESPACE and TEMPORAL_API_KEY first (docs/CLOUD.md)"; exit 2; }
	uv run python -m soc api --with-worker
