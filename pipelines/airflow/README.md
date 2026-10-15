# Apache Airflow Orchestration Layer

This directory houses the Apache Airflow orchestration engine for the **Kenya Open Data Lakehouse**. It provides pipeline scheduling, retry backoff, execution monitoring, and task visibility without coupling orchestration into the core data processing codebase.

---

## 1. Architecture & Dependency Isolation

### Why Isolation in `pipelines/airflow/`?

Apache Airflow relies on an official constraints mechanism that pins over 150 dependency packages to specific versions (e.g., `pyarrow==18.1.0`, `duckdb==1.4.4`, `psycopg2-binary==2.9.11`).

Our core analytical lakehouse requires modern libraries:
- `pyarrow>=26.0.0`
- `duckdb>=1.5.6`
- `psycopg[binary]>=3.2.0`
- `dbt-duckdb>=1.11.0`

Installing Airflow directly into the root lakehouse environment causes resolution conflicts. By isolating Airflow in `pipelines/airflow/` with its own `pyproject.toml` and Python 3.11 virtual environment, we maintain:
1. **Zero Dependency Hell**: The lakehouse runs on cutting-edge Arrow/DuckDB; Airflow runs inside its pinned constraint sandbox.
2. **Clean Separation of Concerns**: Airflow is strictly a scheduler and control plane. It does not perform in-memory data processing.
3. **CLI-Driven Subprocess Invocation**: Airflow tasks trigger our core CLI:

   ```bash
   uv run --project ../.. lakehouse ingest worldbank_population
   uv run --project ../.. lakehouse build-bronze worldbank_population
   uv run --project ../.. dbt build --project-dir dbt --profiles-dir dbt
   uv run --project ../.. lakehouse serve-load
   ```

4. **Standalone Portability**: The entire data pipeline can be executed, tested, and automated via `make` or CLI without Airflow running.

---

## 2. DAG Catalog

### 1. Automated Weekly Pipeline (`kenya_open_data_automated_weekly`)

- **Schedule**: `0 3 * * 1` (Mondays at 03:00 UTC).
- **Catchup**: `False` (prevents backfill cascades on initial startup).
- **Retries**: 2 retries with exponential backoff (`retries=2`, `retry_delay=5m`, `retry_exponential_backoff=True`).
- **Timeout**: 15 minutes per task.
- **Workflow**:
  1. `ingest_worldbank_population` & `ingest_worldbank_growth` (HTTP APIs)
  2. `ingest_geoboundaries_adm1` (geoBoundaries API)
  3. `bronze_worldbank_population`, `bronze_worldbank_growth`, `bronze_geoboundaries_adm1` (Contract checks & typed Parquet)
  4. `build_county_crosswalk` (Canonical county alignment)
  5. `dbt_build_and_test` (dbt external Silver & Gold models in DuckDB)
  6. `serving_db_migrate` (PostgreSQL DDL migrations)
  7. `serving_atomic_load` (Atomic in-transaction staging and swap)
  8. `notify_pipeline_complete` (Completion notification)

### 2. Manual KNBS Ingestion (`kenya_open_data_knbs_manual`)

- **Compliance Rule**: KNBS has no confirmed open license and restricts automated bots/crawlers. Automated HTTP scraping against `knbs.or.ke` is strictly prohibited.
- **Schedule**: `None` (Manual trigger only).
- **Parameters**:
  - `dataset_name`: `knbs_gcp2025` or `knbs_census2019_vol1`
  - `file_path`: Absolute local path to the downloaded PDF publication.
- **Workflow**:
  `ingest_knbs_pdf` &rarr; `build_bronze_knbs` &rarr; `rebuild_county_crosswalk` &rarr; `dbt_build_and_test` &rarr; `serving_atomic_load`.

---

## 3. Operational Guide

### Installation

Sync the isolated Python 3.11 environment:

```bash
make airflow-install
```

### Starting Airflow Standalone

Starts Airflow scheduler, webserver, and triggerer in a single lightweight standalone process:

```bash
make airflow-up
```

- **Web UI**: [http://localhost:8080](http://localhost:8080)
- **Admin Password**: Displayed in terminal or read from `pipelines/airflow/standalone_admin_password.txt`.
- **Logs**: Streamed to `pipelines/airflow/airflow.log`.

### Stopping Airflow

Gracefully stops the background Airflow process:

```bash
make airflow-down
```

### Running DAG Validation Tests

Runs DAG import integrity, task dependency, and security checks:

```bash
make airflow-test
```

---

## 4. Security & Idempotency Guarantees

1. **No Hardcoded Secrets**: Airflow DAG files contain zero database passwords, cloud tokens, or secrets. All runtime credentials are read strictly from `.env` or system environment variables by the invoked CLI.
2. **Safe Reruns (No-Op on Unchanged Data)**: Ingestion tasks verify the SHA-256 fingerprint of newly fetched payloads against the latest manifest. If source data has not changed, the run logs `"no change since <run>; nothing written"` and returns without creating duplicate partitions.
