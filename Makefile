.PHONY: setup lint typecheck test check dbt-build dbt-test dbt-docs dbt-ci db-up db-down db-migrate serve-load test-integration airflow-install airflow-test airflow-up airflow-down api-build api-test api-run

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

airflow-install:
	uv sync --project pipelines/airflow --python 3.11

airflow-test:
	tmpdir=$$(mktemp -d) && trap 'rm -rf "$$tmpdir"' EXIT && AIRFLOW_HOME="$$tmpdir" AIRFLOW__CORE__LOAD_EXAMPLES=False uv run --project pipelines/airflow pytest pipelines/airflow/tests/

airflow-up:
	@echo "Starting Airflow standalone in pipelines/airflow/..."
	@mkdir -p pipelines/airflow/logs
	@AIRFLOW_HOME=$(CURDIR)/pipelines/airflow \
	AIRFLOW__CORE__DAGS_FOLDER=$(CURDIR)/pipelines/airflow/dags \
	AIRFLOW__CORE__LOAD_EXAMPLES=False \
	nohup uv run --project pipelines/airflow airflow standalone > pipelines/airflow/airflow.log 2>&1 & echo $$! > pipelines/airflow/airflow.pid
	@echo "Airflow started with PID $$(cat pipelines/airflow/airflow.pid). Logs: pipelines/airflow/airflow.log"
	@echo "Web UI: http://localhost:8080"
	@echo "Credentials: pipelines/airflow/standalone_admin_password.txt"

airflow-down:
	@if [ -f pipelines/airflow/airflow.pid ]; then \
		echo "Stopping Airflow (PID $$(cat pipelines/airflow/airflow.pid))..."; \
		kill $$(cat pipelines/airflow/airflow.pid) 2>/dev/null || true; \
		pkill -f "airflow" 2>/dev/null || true; \
		rm -f pipelines/airflow/airflow.pid; \
		echo "Airflow stopped."; \
	else \
		echo "Airflow PID file not found. Running pkill fallback..."; \
		pkill -f "airflow" 2>/dev/null || true; \
	fi

api-build:
	cd services/api && go build -o bin/server cmd/server/main.go

api-test:
	cd services/api && go test -v -race ./...

api-run:
	cd services/api && go run cmd/server/main.go

check: lint typecheck test dbt-ci airflow-test api-test