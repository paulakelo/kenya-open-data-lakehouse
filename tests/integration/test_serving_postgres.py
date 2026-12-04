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
    assert results["mart_county_benchmarks"] == 47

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


def test_postgis_extension_and_gist_index() -> None:
    urls = get_db_urls()
    if urls is None:
        pytest.skip("PostgreSQL test database not available")

    db_url, loader_url, _ = urls
    apply_migrations(db_url)
    load_gold_to_postgres(loader_url)

    with psycopg.connect(db_url) as conn, conn.cursor() as cur:
        # 1. PostGIS extension is installed
        cur.execute("SELECT PostGIS_Full_Version();")
        postgis_ver = cur.fetchone()
        assert postgis_ver is not None
        assert "POSTGIS" in str(postgis_ver[0])

        # 2. GiST spatial index exists on dim_county(geom)
        cur.execute(
            """
            SELECT indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'serving'
              AND tablename = 'dim_county'
              AND indexname = 'idx_dim_county_geom';
            """
        )
        idx_row = cur.fetchone()
        assert idx_row is not None
        assert "using gist (geom)" in str(idx_row[1]).lower()

        # 3. Geometry type and SRID invariant: exactly 47 MultiPolygons in EPSG:4326
        cur.execute(
            """
            SELECT count(*)
            FROM serving.dim_county
            WHERE ST_GeometryType(geom) = 'ST_MultiPolygon'
              AND ST_SRID(geom) = 4326
              AND ST_IsValid(geom) = true;
            """
        )
        geom_count = cur.fetchone()
        assert geom_count is not None
        assert int(geom_count[0]) == 47


def test_spatial_views_and_geojson_collection() -> None:
    urls = get_db_urls()
    if urls is None:
        pytest.skip("PostgreSQL test database not available")

    db_url, loader_url, reader_url = urls
    apply_migrations(db_url)
    load_gold_to_postgres(loader_url)

    with psycopg.connect(reader_url) as conn, conn.cursor() as cur:
        # 1. Analytical spatial view: v_county_spatial
        cur.execute(
            """
            SELECT
                count(*),
                min(area_sq_km),
                max(area_sq_km),
                min(population_density_per_sq_km),
                max(population_density_per_sq_km)
            FROM serving.v_county_spatial;
            """
        )
        row = cur.fetchone()
        assert row is not None
        count, min_area, max_area, min_density, max_density = row
        assert count == 47
        assert float(min_area) > 200.0  # Smallest is Mombasa (~226 km2)
        assert float(max_area) > 70000.0  # Largest is Marsabit (~75,925 km2)
        assert float(min_density) > 5.0
        assert float(max_density) > 5000.0  # Nairobi & Mombasa > 5000/km2

        # Verify coordinates inside Kenya bounding box (approx 33.9E to 41.9E, 4.7S to 5.5N)
        cur.execute(
            """
            SELECT count(*)
            FROM serving.v_county_spatial
            WHERE centroid_longitude BETWEEN 33.5 AND 42.0
              AND centroid_latitude BETWEEN -5.0 AND 5.5;
            """
        )
        bbox_count = cur.fetchone()
        assert bbox_count is not None
        assert int(bbox_count[0]) == 47

        # 2. RFC 7946 GeoJSON FeatureCollection: v_county_geojson_collection
        cur.execute("SELECT feature_collection FROM serving.v_county_geojson_collection;")
        fc_row = cur.fetchone()
        assert fc_row is not None
        fc: dict[str, Any] = fc_row[0]
        assert fc["type"] == "FeatureCollection"
        features: list[dict[str, Any]] = fc["features"]
        assert len(features) == 47

        # Sample feature validation
        first_feat = features[0]
        assert first_feat["type"] == "Feature"
        assert first_feat["id"].startswith("KE-")
        assert first_feat["geometry"]["type"] == "MultiPolygon"
        assert "population_2019" in first_feat["properties"]
        assert "population_2024" in first_feat["properties"]
        assert "gcp_2024_ksh_million" in first_feat["properties"]
        assert "real_gcp_2024_2016_ksh_million" in first_feat["properties"]
        assert "real_gcp_cagr_2020_2024_pct" in first_feat["properties"]
        assert "gcp_per_capita_2024_ksh" in first_feat["properties"]
        assert "area_sq_km" in first_feat["properties"]
        assert "centroid" in first_feat["properties"]

        cur.execute(
            """
            SELECT population_2024, gcp_per_capita_2024_ksh, real_gcp_cagr_2020_2024_pct
            FROM serving.v_county_spatial
            WHERE county_iso = 'KE-30';
            """
        )
        nairobi_row = cur.fetchone()
        assert nairobi_row is not None
        assert int(nairobi_row[0]) == 4828205
        assert int(nairobi_row[1]) == 850332
        assert float(nairobi_row[2]) > 5.0

        cur.execute(
            """
            SELECT national_gcp_2024_share_pct, neighbor_count,
                   neighbor_median_gcp_per_capita_2024_ksh,
                   delta_vs_neighbors_gcp_per_capita_ksh
            FROM serving.v_county_benchmarks
            WHERE county_iso = 'KE-30';
            """
        )
        bm_row = cur.fetchone()
        assert bm_row is not None
        assert float(bm_row[0]) > 25.0
        assert int(bm_row[1]) == 3  # Nairobi touches Kiambu, Kajiado, Machakos
        assert int(bm_row[2]) > 0
        assert int(bm_row[3]) > 0

        # 3. Topological County Adjacencies: v_county_neighbors
        cur.execute("SELECT count(*) FROM serving.v_county_neighbors;")
        neighbor_cnt = cur.fetchone()
        assert neighbor_cnt is not None
        assert int(neighbor_cnt[0]) == 244  # Exactly 122 reciprocal county boundary borders

        # Specific known topological borders
        cur.execute(
            """
            SELECT neighbor_name, shared_boundary_km
            FROM serving.v_county_neighbors
            WHERE county_name = 'Nairobi'
            ORDER BY neighbor_name;
            """
        )
        nairobi_neighbors = {r[0]: float(r[1]) for r in cur.fetchall()}
        assert "Kiambu" in nairobi_neighbors
        assert "Machakos" in nairobi_neighbors
        assert nairobi_neighbors["Kiambu"] > 0
        assert nairobi_neighbors["Machakos"] > 0


def test_spatial_safety_checks_negative() -> None:
    """Negative tests: verify PostGIS check constraints and WKB parsers reject invalid data."""
    import shapely
    from psycopg.errors import CheckViolation, InternalError_
    from shapely.wkt import loads

    urls = get_db_urls()
    if urls is None:
        pytest.skip("PostgreSQL test database not available")

    db_url, _, _ = urls

    with psycopg.connect(db_url) as conn:
        # Negative test 1: Self-intersecting bowtie polygon violates chk_dim_county_geom_valid
        bowtie = loads("POLYGON((0 0, 2 2, 2 0, 0 2, 0 0))")
        with pytest.raises(CheckViolation), conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO serving.dim_county
                (county_iso, county_name, census_county_name, gcp_county_name, shape_id, geometry)
                VALUES ('KE-98', 'Bowtie County', 'Bowtie', 'BOWTIE', 'BOWTIE_01', %s);
                """,
                (shapely.to_wkb(bowtie),),
            )

        # Negative test 2: Corrupted binary bytes violate WKB parser in ST_GeomFromWKB
        with pytest.raises(InternalError_), conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO serving.dim_county
                (county_iso, county_name, census_county_name, gcp_county_name, shape_id, geometry)
                VALUES ('KE-99', 'Corrupt WKB County', 'Corrupt', 'CORRUPT', 'CORRUPT_01', %s);
                """,
                (b"\x01\x02\x03\x04\x05",),
            )
