"""Automated weekly pipeline for Kenya Open Data Lakehouse.

Orchestrates automated sources (World Bank indicators, geoBoundaries),
bronze transformations, dbt silver/gold models, and PostgreSQL serving layer loading.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator

# Repository root path resolved dynamically or from environment
REPO_ROOT = os.environ.get(
    "LAKEHOUSE_REPO_ROOT",
    str(Path(__file__).resolve().parents[2]),
)

default_args = {
    "owner": "lakehouse",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=30),
    "execution_timeout": timedelta(minutes=15),
}

with DAG(
    dag_id="kenya_open_data_automated_weekly",
    default_args=default_args,
    description="Automated weekly ingest, bronze, dbt, and serving load for Kenya public data",
    schedule="0 3 * * 1",  # Weekly on Mondays at 03:00 UTC
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["kenya", "lakehouse", "weekly", "automated"],
) as dag:
    # 1. Automated Ingestion Tasks (HTTP APIs)
    ingest_worldbank_pop = BashOperator(
        task_id="ingest_worldbank_population",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse ingest worldbank_population",
    )

    ingest_worldbank_growth = BashOperator(
        task_id="ingest_worldbank_growth",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse ingest worldbank_growth",
    )

    ingest_geoboundaries = BashOperator(
        task_id="ingest_geoboundaries_adm1",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse ingest geoboundaries_adm1",
    )

    # 2. Bronze Transformation Tasks (Contract validation & typed Parquet)
    bronze_worldbank_pop = BashOperator(
        task_id="bronze_worldbank_population",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse build-bronze worldbank_population",
    )

    bronze_worldbank_growth = BashOperator(
        task_id="bronze_worldbank_growth",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse build-bronze worldbank_growth",
    )

    bronze_geoboundaries = BashOperator(
        task_id="bronze_geoboundaries_adm1",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse build-bronze geoboundaries_adm1",
    )

    # 3. County Crosswalk Alignment
    build_crosswalk = BashOperator(
        task_id="build_county_crosswalk",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse crosswalk --write",
    )

    # 4. dbt Silver & Gold Modeling in DuckDB
    dbt_build = BashOperator(
        task_id="dbt_build_and_test",
        bash_command=f"cd {REPO_ROOT} && uv run dbt build --project-dir dbt --profiles-dir dbt",
    )

    # 5. PostgreSQL Serving Layer (Migrations + Atomic Swap Load)
    db_migrate = BashOperator(
        task_id="serving_db_migrate",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse db-migrate",
    )

    serve_load = BashOperator(
        task_id="serving_atomic_load",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse serve-load",
    )

    notify_success = BashOperator(
        task_id="notify_pipeline_complete",
        bash_command='echo "Weekly pipeline completed successfully at $(date -u)"',
    )

    # Topological execution dependencies
    ingest_worldbank_pop >> bronze_worldbank_pop
    ingest_worldbank_growth >> bronze_worldbank_growth
    ingest_geoboundaries >> bronze_geoboundaries

    [bronze_worldbank_pop, bronze_worldbank_growth, bronze_geoboundaries] >> build_crosswalk
    build_crosswalk >> dbt_build >> db_migrate >> serve_load >> notify_success
