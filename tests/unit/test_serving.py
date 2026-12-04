"""Unit tests for PostgreSQL serving layer migrations and loader logic."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from kenya_lakehouse.serving.loader import TABLE_COLUMNS
from kenya_lakehouse.serving.migrate import (
    ensure_schema_migrations_table,
    get_applied_migrations,
    get_migration_files,
)


def test_get_migration_files_ordering(tmp_path: Path) -> None:
    (tmp_path / "004_enable_postgis.sql").write_text("SELECT 4;", encoding="utf-8")
    (tmp_path / "002_create_tables.sql").write_text("SELECT 2;", encoding="utf-8")
    (tmp_path / "001_create_schema.sql").write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "003_create_views.sql").write_text("SELECT 3;", encoding="utf-8")
    (tmp_path / "README.md").write_text("Documentation", encoding="utf-8")

    files = get_migration_files(tmp_path)
    file_names = [f.name for f in files]

    assert file_names == [
        "001_create_schema.sql",
        "002_create_tables.sql",
        "003_create_views.sql",
        "004_enable_postgis.sql",
    ]


def test_repo_migration_files_discoverable() -> None:
    repo_migrations = Path("db/migrations")
    files = get_migration_files(repo_migrations)
    file_names = [f.name for f in files]
    assert file_names == [
        "001_create_schema_and_roles.sql",
        "002_create_serving_tables.sql",
        "003_create_serving_views.sql",
        "004_enable_postgis_and_spatial_serving.sql",
        "005_add_macro_cube_columns.sql",
        "006_add_county_benchmarking_views.sql",
    ]


def test_get_migration_files_nonexistent_dir(tmp_path: Path) -> None:
    non_existent = tmp_path / "does_not_exist"
    assert get_migration_files(non_existent) == []


def test_table_columns_schema_alignment() -> None:
    assert "dim_county" in TABLE_COLUMNS
    assert "fact_county_population" in TABLE_COLUMNS
    assert "fact_county_gcp" in TABLE_COLUMNS
    assert "fact_national_indicator" in TABLE_COLUMNS
    assert "mart_county_benchmarks" in TABLE_COLUMNS

    assert "county_iso" in TABLE_COLUMNS["dim_county"]
    assert "geometry" in TABLE_COLUMNS["dim_county"]
    assert "total_population" in TABLE_COLUMNS["fact_county_population"]
    assert "gcp_amount_ksh_million" in TABLE_COLUMNS["fact_county_gcp"]
    assert "real_gcp_2016_ksh_million" in TABLE_COLUMNS["fact_county_gcp"]
    assert "projected_population" in TABLE_COLUMNS["fact_county_gcp"]
    assert "gcp_per_capita_ksh" in TABLE_COLUMNS["fact_county_gcp"]
    assert "real_gcp_per_capita_2016_ksh" in TABLE_COLUMNS["fact_county_gcp"]
    assert "indicator_id" in TABLE_COLUMNS["fact_national_indicator"]
    assert "national_gcp_2024_share_pct" in TABLE_COLUMNS["mart_county_benchmarks"]
    assert "rank_gcp_per_capita_2024" in TABLE_COLUMNS["mart_county_benchmarks"]


def test_ensure_schema_migrations_table() -> None:
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cur

    ensure_schema_migrations_table(mock_conn)

    assert mock_cur.execute.called
    create_stmt = mock_cur.execute.call_args[0][0]
    assert "CREATE TABLE IF NOT EXISTS serving.schema_migrations" in create_stmt
    assert mock_conn.commit.called


def test_get_applied_migrations() -> None:
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cur
    mock_cur.fetchall.return_value = [("001_init.sql",), ("002_tables.sql",)]

    applied = get_applied_migrations(mock_conn)
    assert applied == {"001_init.sql", "002_tables.sql"}


def test_apply_migrations_logic(tmp_path: Path) -> None:
    (tmp_path / "001_a.sql").write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "002_b.sql").write_text("SELECT 2;", encoding="utf-8")

    with patch("kenya_lakehouse.serving.migrate.psycopg.connect") as mock_connect:
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cur

        # Simulate 001 already applied
        mock_cur.fetchall.return_value = [("001_a.sql",)]

        from kenya_lakehouse.serving.migrate import apply_migrations

        applied = apply_migrations("postgresql://test:test@localhost:5432/test", tmp_path)

        assert applied == ["002_b.sql"]
