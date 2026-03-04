SHELL := /bin/bash
UV_CACHE_DIR ?= ./.uv-cache

.PHONY: sync test lint type run-pipelines release-build release-check docker-run

sync:
	UV_CACHE_DIR=$(UV_CACHE_DIR) uv sync --frozen --all-groups

test:
	UV_CACHE_DIR=$(UV_CACHE_DIR) uv run pytest -q tests

lint:
	UV_CACHE_DIR=$(UV_CACHE_DIR) uv run ruff check .

type:
	UV_CACHE_DIR=$(UV_CACHE_DIR) uv run mypy analysis_core scripts

run-pipelines:
	./run_all_publication_pipelines.sh

release-build:
	UV_CACHE_DIR=$(UV_CACHE_DIR) uv run python scripts/make_public_release.py --mode build

release-check:
	UV_CACHE_DIR=$(UV_CACHE_DIR) uv run python scripts/make_public_release.py --mode check

docker-run:
	docker build -t nao-woz-reliability:latest .
	docker run --rm -it nao-woz-reliability:latest
