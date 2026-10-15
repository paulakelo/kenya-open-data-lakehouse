"""Manual DAG for human-triggered KNBS PDF ingestion and processing.

KNBS has no confirmed open license and restricts automated bots/crawlers.
Consequently, KNBS datasets are NEVER fetched automatically on a cron schedule.
A human operator manually downloads the official publication and triggers this DAG
with the local file path parameter.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.models.param import Param
from airflow.operators.bash import BashOperator

REPO_ROOT = os.environ.get(
    "LAKEHOUSE_REPO_ROOT",
    str(Path(__file__).resolve().parents[2]),
)

default_args = {
    "owner": "lakehouse",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
    "execution_timeout": timedelta(minutes=15),
}

with DAG(
    dag_id="kenya_open_data_knbs_manual",
    default_args=default_args,
    description="Manual pipeline for operator-triggered KNBS PDF ingestion and modeling",
    schedule=None,  # Strictly manual: NO automatic scheduling or web scraping
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["kenya", "knbs", "manual"],
    params={
        "dataset_name": Param(
            "knbs_gcp2025",
            type="string",
            enum=["knbs_census2019_vol1", "knbs_gcp2025"],
            description="Target KNBS dataset to ingest",
        ),
        "file_path": Param(
            "",
            type="string",
            description="Absolute local path to downloaded KNBS PDF report",
        ),
    },
) as dag:
    # 1. Ingest manual PDF with fingerprint and magic byte verification
    ingest_knbs = BashOperator(
        task_id="ingest_knbs_pdf",
        bash_command=(
            f"cd {REPO_ROOT} && "
            "uv run lakehouse ingest {{ params.dataset_name }} --file '{{ params.file_path }}'"
        ),
    )

    # 2. Build Bronze Layer (Contract checks & typed Parquet)
    bronze_knbs = BashOperator(
        task_id="build_bronze_knbs",
        bash_command=(
            f"cd {REPO_ROOT} && uv run lakehouse build-bronze {{{{ params.dataset_name }}}}"
        ),
    )

    # 3. Rebuild County Crosswalk
    rebuild_crosswalk = BashOperator(
        task_id="rebuild_county_crosswalk",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse crosswalk --write",
    )

    # 4. dbt Silver & Gold Rebuild in DuckDB
    dbt_build = BashOperator(
        task_id="dbt_build_and_test",
        bash_command=f"cd {REPO_ROOT} && uv run dbt build --project-dir dbt --profiles-dir dbt",
    )

    # 5. Refresh PostgreSQL Serving Layer
    serve_load = BashOperator(
        task_id="serving_atomic_load",
        bash_command=f"cd {REPO_ROOT} && uv run lakehouse serve-load",
    )

    ingest_knbs >> bronze_knbs >> rebuild_crosswalk >> dbt_build >> serve_load
