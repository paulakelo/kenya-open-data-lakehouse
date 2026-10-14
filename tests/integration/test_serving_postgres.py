"""Integration tests for PostgreSQL migrations, serving loader, and role permissions."""

from pathlib import Path
from typing import Any

import psycopg
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from psycopg.errors import InsufficientPrivilege

from kenya_lakehouse.common.settings import get_settings
from kenya_lakehouse.serving.loader import load_gold_to_postgres
from kenya_lakehouse.serving.migrate import apply_migrations

pytestmark = pytest.mark.integration


def get_db_urls() -> tuple[str, str, str] | None:
    settings = get_settings()
    db_url = settings.database_url
    loader_url = settings.loader_database_url or db_url
    reader_url = settings.reader_database_url or db_url

    if not db_url:
        return None

    try:
        with psycopg.connect(db_url, connect_timeout=3) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1;")
    except Exception:
        return None

    return db_url, loader_url, reader_url


def test_postgres_migrations_and_idempotency() -> None:
    urls = get_db_urls()
    if urls is None:
        pytest.skip("PostgreSQL test database not available")

    db_url, _, _ = urls
    # 1. Apply migrations
    applied_first = apply_migrations(db_url)
    assert len(applied_first) >= 0

    # 2. Re-apply: should be idempotent (return [])
    applied_second = apply_migrations(db_url)
    assert applied_second == []


def test_postgres_loader_idempotent_and_views() -> None:
    urls = get_db_urls()
    if urls is None:
        pytest.skip("PostgreSQL test database not available")

    db_url, loader_url, reader_url = urls
    apply_migrations(db_url)

    # 1. Load gold tables
    results = load_gold_to_postgres(loader_url)
    assert results["dim_county"] == 47
    assert results["fact_county_population"] == 47
    assert results["fact_county_gcp"] == 235

    # 2. Verify view v_county_profile queryable as reader
    with psycopg.connect(reader_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM serving.v_county_profile;")
        cnt_row: Any = cur.fetchone()
        assert int(cnt_row[0]) == 47

        cur.execute("SELECT sum(total_population) FROM serving.fact_county_population;")
        pop_row: Any = cur.fetchone()
        assert int(pop_row[0]) == 47564296

    # 3. Reload: must be strictly idempotent
    reload_results = load_gold_to_postgres(loader_url)
    assert reload_results == results

    with psycopg.connect(reader_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM serving.dim_county;")
        dim_row: Any = cur.fetchone()
        assert int(dim_row[0]) == 47


def test_postgres_loader_rollback_on_failure(tmp_path: Path) -> None:
    urls = get_db_urls()
    if urls is None:
        pytest.skip("PostgreSQL test database not available")

    db_url, loader_url, _ = urls
    apply_migrations(db_url)
    load_gold_to_postgres(loader_url)

    # Create a corrupted gold dir with an invalid parquet file
    fake_gold = tmp_path / "gold"
    fake_gold.mkdir(parents=True)
    real_gold = Path("data/gold")

    for tbl_name in ["dim_county", "fact_county_population", "fact_national_indicator"]:
        tbl = pq.read_table(real_gold / f"{tbl_name}.parquet")
        pq.write_table(tbl, fake_gold / f"{tbl_name}.parquet")

    # Corrupt fact_county_gcp
    (fake_gold / "fact_county_gcp.parquet").write_bytes(b"corrupted parquet bytes")

    with pytest.raises((ValueError, OSError, pa.ArrowInvalid)):
        load_gold_to_postgres(loader_url, gold_dir=fake_gold)

    # Check previous data remains intact in serving.dim_county
    with psycopg.connect(loader_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM serving.dim_county;")
        dim_row: Any = cur.fetchone()
        assert int(dim_row[0]) == 47


def test_reader_role_cannot_insert() -> None:
    urls = get_db_urls()
    if urls is None:
        pytest.skip("PostgreSQL test database not available")

    db_url, loader_url, reader_url = urls
    apply_migrations(db_url)
    load_gold_to_postgres(loader_url)

    if reader_url == db_url:
        pytest.skip("READER_DATABASE_URL not distinct from admin DATABASE_URL")

    # Reader can SELECT
    with psycopg.connect(reader_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM serving.dim_county;")
            dim_row: Any = cur.fetchone()
            assert int(dim_row[0]) == 47

        # Reader cannot INSERT
        with pytest.raises(InsufficientPrivilege), conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO serving.dim_county
                (county_iso, county_name, census_county_name,
                 gcp_county_name, shape_id, geometry)
                VALUES (%s, %s, %s, %s, %s, %s);
                """,
                ("KE-99", "Fake", "Fake", "FAKE", "FAKE-99", b"fake"),
            )
