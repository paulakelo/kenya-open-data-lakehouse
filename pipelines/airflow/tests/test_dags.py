"""Unit tests for Airflow DAG structure, integrity, dependencies, and security."""

from pathlib import Path

import pytest
from airflow.models import DagBag


@pytest.fixture(scope="module")
def dagbag() -> DagBag:
    dags_dir = str(Path(__file__).resolve().parents[1] / "dags")
    return DagBag(dag_folder=dags_dir, include_examples=False)


def test_dagbag_import_errors(dagbag: DagBag) -> None:
    """Assert that all DAGs in pipelines/airflow/dags import cleanly with 0 errors."""
    assert len(dagbag.import_errors) == 0, (
        f"Airflow DAG import errors detected: {dagbag.import_errors}"
    )


def test_expected_dags_present(dagbag: DagBag) -> None:
    """Verify expected DAG IDs are discovered."""
    expected_dags = {
        "kenya_open_data_automated_weekly",
        "kenya_open_data_knbs_manual",
    }
    assert expected_dags.issubset(set(dagbag.dags.keys()))


def test_dags_catchup_is_false(dagbag: DagBag) -> None:
    """Guardrail: Ensure catchup=False on all DAGs to avoid backfill stampedes."""
    for dag_id, dag in dagbag.dags.items():
        assert dag.catchup is False, f"DAG '{dag_id}' must have catchup=False"


def test_dags_have_retries_and_timeouts(dagbag: DagBag) -> None:
    """Ensure all tasks have retry counts and execution timeouts configured."""
    for dag_id, dag in dagbag.dags.items():
        for task in dag.tasks:
            assert task.retries is not None and task.retries >= 1, (
                f"Task '{task.task_id}' in DAG '{dag_id}' must have retries >= 1"
            )
            assert task.execution_timeout is not None, (
                f"Task '{task.task_id}' in DAG '{dag_id}' must define execution_timeout"
            )


def test_no_hardcoded_secrets_or_credentials(dagbag: DagBag) -> None:
    """Verify no hardcoded passwords, tokens, or cloud keys in task commands."""
    forbidden_terms = [
        "password",
        "secret",
        "aws_secret_access_key",
        "minioadmin",
        "postgres:postgres",
        "lakehouse_loader:loader_secure_password",
    ]
    for dag_id, dag in dagbag.dags.items():
        for task in dag.tasks:
            bash_cmd = getattr(task, "bash_command", "")
            for term in forbidden_terms:
                assert term not in bash_cmd.lower(), (
                    f"Forbidden secret '{term}' in task '{task.task_id}' (DAG '{dag_id}')"
                )


def test_automated_weekly_task_dependencies(dagbag: DagBag) -> None:
    """Verify topological execution order for weekly automated DAG."""
    dag = dagbag.dags["kenya_open_data_automated_weekly"]

    ingest_wbp = dag.get_task("ingest_worldbank_population")
    bronze_wbp = dag.get_task("bronze_worldbank_population")
    crosswalk = dag.get_task("build_county_crosswalk")
    dbt = dag.get_task("dbt_build_and_test")
    migrate = dag.get_task("serving_db_migrate")
    load = dag.get_task("serving_atomic_load")
    notify = dag.get_task("notify_pipeline_complete")

    assert bronze_wbp in ingest_wbp.downstream_list
    assert crosswalk in bronze_wbp.downstream_list
    assert dbt in crosswalk.downstream_list
    assert migrate in dbt.downstream_list
    assert load in migrate.downstream_list
    assert notify in load.downstream_list


def test_knbs_manual_task_dependencies(dagbag: DagBag) -> None:
    """Verify topological execution order for manual KNBS DAG."""
    dag = dagbag.dags["kenya_open_data_knbs_manual"]

    # Manual DAG must not have an automatic cron schedule
    assert dag.schedule_interval is None

    ingest = dag.get_task("ingest_knbs_pdf")
    bronze = dag.get_task("build_bronze_knbs")
    crosswalk = dag.get_task("rebuild_county_crosswalk")
    dbt = dag.get_task("dbt_build_and_test")
    load = dag.get_task("serving_atomic_load")

    assert bronze in ingest.downstream_list
    assert crosswalk in bronze.downstream_list
    assert dbt in crosswalk.downstream_list
    assert load in dbt.downstream_list
