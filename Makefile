.PHONY: setup lint typecheck test check dbt-build dbt-test dbt-docs dbt-ci db-up db-down db-migrate serve-load test-integration

setup:
	uv sync

lint:
	uv run ruff check . && uv run ruff format --check .

typecheck:
	uv run mypy

test:
	uv run pytest -m "not integration"

dbt-build:
	mkdir -p data/silver data/gold
	uv run lakehouse crosswalk --write
	uv run dbt build --project-dir dbt --profiles-dir dbt

dbt-test:
	uv run dbt test --project-dir dbt --profiles-dir dbt

dbt-docs:
	uv run dbt docs generate --project-dir dbt --profiles-dir dbt
	@echo "=========================================================================="
	@echo "HUMAN STEP: Run 'uv run dbt docs serve --project-dir dbt --profiles-dir dbt'"
	@echo "View Lineage Graph in browser, capture screenshot, and save as docs/assets/lineage_graph.png"
	@echo "=========================================================================="

dbt-ci:
	uv run python scripts/create_synthetic_fixtures.py
	mkdir -p tests/data/synthetic_lake/silver tests/data/synthetic_lake/gold
	LAKE_ROOT=tests/data/synthetic_lake uv run lakehouse crosswalk --write
	LAKE_ROOT=tests/data/synthetic_lake uv run dbt build --project-dir dbt --profiles-dir dbt

db-up:
	podman-compose up -d

db-down:
	podman-compose down

db-migrate:
	uv run lakehouse db-migrate

serve-load:
	uv run lakehouse serve-load

test-integration:
	uv run pytest -m "integration"

check: lint typecheck test dbt-ci