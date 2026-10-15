"""End-to-end idempotency test proving pipeline reruns are safe, idempotent no-ops."""

from datetime import UTC, datetime
from pathlib import Path

import httpx
import respx

from kenya_lakehouse.ingestion.config import WorldBankConfig
from kenya_lakehouse.ingestion.runner import run_ingestion
from kenya_lakehouse.storage.local import LocalStore
from kenya_lakehouse.transformation.bronze_runner import build_bronze

from .helpers import make_contract, wb_page, wb_row


@respx.mock
def test_pipeline_rerun_is_idempotent_noop(tmp_path: Path) -> None:
    """Proves that re-running ingestion and bronze on unchanged sources is a safe no-op."""
    store = LocalStore(tmp_path)

    cfg = WorldBankConfig(
        name="worldbank_population",
        kind="http_json_paginated",
        source="worldbank",
        license="CC BY 4.0",
        attribution="World Bank WDI",
        url="https://api.worldbank.org/v2/country/KEN/indicator/{indicator}",
        indicators=["SP.POP.TOTL"],
        params={"format": "json"},
    )

    contract = make_contract()

    mock_wb_data = wb_page(
        [
            wb_row(indicator="SP.POP.TOTL", year=2023, value=55100000.0),
            wb_row(indicator="SP.POP.TOTL", year=2022, value=54000000.0),
        ]
    )

    respx.get("https://api.worldbank.org/v2/country/KEN/indicator/SP.POP.TOTL").respond(
        status_code=200, json=mock_wb_data
    )

    client = httpx.Client()

    # --- Run 1: Initial Ingest and Bronze Build ---
    t1 = datetime(2026, 10, 15, 10, 0, tzinfo=UTC)
    result_ingest_1 = run_ingestion(cfg, tmp_path, now=t1, client=client, store=store)
    assert result_ingest_1.status == "ingested"

    result_bronze_1 = build_bronze(cfg, contract, tmp_path, now=t1, store=store)
    assert result_bronze_1.status == "built"
    assert result_bronze_1.rows == 2

    # Verify initial partitions created
    raw_runs_after_run1 = store.list_runs("raw/worldbank/worldbank_population")
    assert len(raw_runs_after_run1) == 1

    # --- Run 2: Exact Rerun with Unchanged Source Data ---
    t2 = datetime(2026, 10, 15, 11, 0, tzinfo=UTC)
    result_ingest_2 = run_ingestion(cfg, tmp_path, now=t2, client=client, store=store)

    # Ingest step must detect identical content fingerprint and NO-OP
    assert result_ingest_2.status == "unchanged"
    assert result_ingest_2.run_dir == result_ingest_1.run_dir
    assert result_ingest_2.fingerprint == result_ingest_1.fingerprint

    # No duplicate raw partitions created
    raw_runs_after_run2 = store.list_runs("raw/worldbank/worldbank_population")
    assert len(raw_runs_after_run2) == 1

    # Bronze step must detect existing bronze partition and NO-OP
    result_bronze_2 = build_bronze(cfg, contract, tmp_path, now=t2, store=store)
    assert result_bronze_2.status == "exists"
    assert result_bronze_2.bronze_dir == result_bronze_1.bronze_dir
    assert result_bronze_2.rows == 2
