from datetime import UTC, datetime, timedelta

import httpx
import pyarrow.parquet as pq
import pytest
import respx

from kenya_lakehouse.ingestion.runner import run_ingestion
from kenya_lakehouse.transformation.bronze_runner import RawIntegrityError, build_bronze
from kenya_lakehouse.validation.contract import ContractViolation

from .helpers import make_contract, wb_page, wb_row

URL = "https://api.worldbank.org/v2/country/KE/indicator/SP.POP.TOTL"
T0 = datetime(2026, 10, 14, 9, 0, 0, tzinfo=UTC)


def _ingest(cfg, lake, rows, now, lastupdated="2026-07-01"):
    respx.get(URL).mock(return_value=httpx.Response(200, json=wb_page(rows, lastupdated)))
    return run_ingestion(cfg, lake, now=now)


@respx.mock
def test_builds_parquet_with_lineage(cfg, tmp_path):
    raw = _ingest(cfg, tmp_path, [wb_row(year=2019), wb_row(year=2020)], T0)
    result = build_bronze(cfg, make_contract(), tmp_path, now=T0)
    assert result.status == "built" and result.rows == 2
    table = pq.read_table(result.bronze_dir / "part-0.parquet")
    row = table.to_pylist()[0]
    assert row["year"] == 2019 and row["_raw_file"] == "SP.POP.TOTL.page001.json"
    assert row["_raw_run"] == raw.run_dir.name.removeprefix("retrieved_at=")
    assert row["_raw_row"] == 0 and len(row["_raw_sha256"]) == 64


@respx.mock
def test_rebuild_is_skipped(cfg, tmp_path):
    _ingest(cfg, tmp_path, [wb_row()], T0)
    first = build_bronze(cfg, make_contract(), tmp_path, now=T0)
    second = build_bronze(cfg, make_contract(), tmp_path, now=T0 + timedelta(hours=1))
    assert second.status == "exists" and second.bronze_dir == first.bronze_dir


@respx.mock
def test_contract_violation_writes_nothing(cfg, tmp_path):
    _ingest(cfg, tmp_path, [wb_row(), wb_row()], T0)  # duplicate primary key
    with pytest.raises(ContractViolation, match="duplicate"):
        build_bronze(cfg, make_contract(), tmp_path, now=T0)
    assert not (tmp_path / "bronze").exists()


@respx.mock
def test_stale_source_fails(cfg, tmp_path):
    _ingest(cfg, tmp_path, [wb_row()], T0, lastupdated="2020-01-01")
    with pytest.raises(ContractViolation, match="stale"):
        build_bronze(cfg, make_contract(), tmp_path, now=T0)


@respx.mock
def test_tampered_raw_file_detected(cfg, tmp_path):
    raw = _ingest(cfg, tmp_path, [wb_row()], T0)
    target = raw.run_dir / "SP.POP.TOTL.page001.json"
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(RawIntegrityError):
        build_bronze(cfg, make_contract(), tmp_path, now=T0)


@respx.mock
def test_new_raw_run_gets_new_bronze_and_old_stays(cfg, tmp_path):
    _ingest(cfg, tmp_path, [wb_row(value=1.0)], T0)
    first = build_bronze(cfg, make_contract(), tmp_path, now=T0)
    _ingest(cfg, tmp_path, [wb_row(value=2.0)], T0 + timedelta(days=1))
    second = build_bronze(cfg, make_contract(), tmp_path, now=T0 + timedelta(days=1))
    assert second.bronze_dir != first.bronze_dir and first.bronze_dir.exists()
