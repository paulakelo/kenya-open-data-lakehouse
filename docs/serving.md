# PostgreSQL Serving Layer Operations Guide

This guide covers operating the containerized PostgreSQL serving layer for the Kenya Open Data Lakehouse.

---

## 1. Prerequisites & Environment Setup

The serving layer runs on **PostgreSQL 17 + PostGIS 3.5** (`docker.io/postgis/postgis:17-3.5-alpine`) inside a container managed via Podman or Docker. Port **5433** is bound strictly to `127.0.0.1` to avoid conflicting with any local PostgreSQL instance on port 5432.

Copy `.env.example` to `.env` and verify credentials:

```bash
cp .env.example .env
```

Key environment variables in `.env`:

- `DATABASE_URL`: `postgresql://postgres:postgres@127.0.0.1:5433/kenya_lakehouse` (Admin / Migrations)
- `LOADER_DATABASE_URL`: `postgresql://lakehouse_loader:loader_secure_password@127.0.0.1:5433/kenya_lakehouse` (ETL Loader)
- `READER_DATABASE_URL`: `postgresql://lakehouse_reader:reader_secure_password@127.0.0.1:5433/kenya_lakehouse` (Read-only API & Clients)

---

## 2. Container Lifecycle Commands

### Start PostgreSQL

Using `podman-compose` (or `podman compose` / `docker compose`):

```bash
podman-compose up -d
```

Check health:

```bash
podman ps --filter "name=kenya_lakehouse_postgres"
```

### Stop PostgreSQL

Stops the container while preserving the persistent data volume:

```bash
podman-compose stop
```

### Reset / Wipe Serving Layer

Stops the container and **removes the database volume** (`kenya_lakehouse_pgdata`), returning to a clean state:

```bash
podman-compose down -v
```

---

## 3. Database Migrations

Database migrations are defined as plain, numbered SQL files in `db/migrations/`:

- `001_create_schema_and_roles.sql`: Creates schema `serving` and roles `lakehouse_loader` and `lakehouse_reader`.
- `002_create_serving_tables.sql`: Creates dimensional tables (`dim_county`), fact tables (`fact_county_population`, `fact_county_gcp`, `fact_national_indicator`), constraints, and indexes.
- `003_create_serving_views.sql`: Creates the analytical view `serving.v_county_profile`.
- `004_enable_postgis_and_spatial_serving.sql`: Enables `postgis` extension, creates PostGIS `geom GEOMETRY(MultiPolygon, 4326)` stored generated column, GiST spatial index (`idx_dim_county_geom`), spatial validity check constraint (`chk_dim_county_geom_valid`), and spatial views (`v_county_spatial`, `v_county_geojson_feature`, `v_county_geojson_collection`, `v_county_neighbors`).
- `005_add_macro_cube_columns.sql`: Adds constant-2016 real GCP, projected annual population, and same-year per-capita columns to `fact_county_gcp` and spatial views.
- `006_add_county_benchmarking_views.sql`: Creates `serving.mart_county_benchmarks` and `serving.v_county_benchmarks` joining Gold shares/medians/ranks with `ST_Touches` border-neighbor peer medians.

Run pending migrations:

```bash
uv run lakehouse db-migrate
```

*Migrations are idempotent and tracked in `serving.schema_migrations`.*

---

## 4. Loading Gold Data into PostgreSQL

Load and swap upstream Gold Parquet data into the PostgreSQL serving schema:

```bash
uv run lakehouse serve-load
```

### What Happens During Load

1. Opens an atomic transaction using the `lakehouse_loader` role.
2. Streams Gold Parquet rows into temporary staging tables (`_staging_*`) using `psycopg 3` binary COPY.
3. Automatically computes stored PostGIS `geom` geometry (`ST_Multi(ST_GeomFromWKB(geometry, 4326))`) and updates GiST indexes.
4. Asserts exact row counts between source Parquet and staging tables.
5. Atomically truncates and swaps staging data into `serving.*` in topological order.
6. Verifies post-load invariants (e.g., 47 canonical counties).
7. Commits transaction.

Concurrent readers accessing `serving.v_county_profile` and spatial views experience **zero downtime and zero partial reads** thanks to PostgreSQL MVCC.

---

## 5. Querying the Serving Layer

### Connect as Read-Only Consumer

```bash
psql "postgresql://lakehouse_reader:reader_secure_password@127.0.0.1:5433/kenya_lakehouse"
```

### Example Analytical Queries

```sql
-- 1. Top 5 counties by 2024 Gross County Product
SELECT county_iso, county_name, population_2019, gcp_2024_ksh_million
FROM serving.v_county_profile
ORDER BY gcp_2024_ksh_million DESC
LIMIT 5;

-- 2. National population reconciliation
SELECT sum(total_population) FROM serving.fact_county_population;
-- Result: 47564296
```

---

## 6. PostGIS Spatial Serving Queries

The spatial layer exposes high-performance spatial views optimized for backend APIs (e.g. Go REST/GeoJSON endpoints) and web mapping applications (e.g. Leaflet / MapLibre).

### 1. County Spatial Demographics & Area
Queries `serving.v_county_spatial` for calculated geodesic area (km² on WGS84 spheroid) and population density:

```sql
SELECT
    county_iso,
    county_name,
    area_sq_km,
    population_density_per_sq_km,
    centroid_longitude,
    centroid_latitude
FROM serving.v_county_spatial
ORDER BY population_density_per_sq_km DESC
LIMIT 5;
```

### 2. Full-Country GeoJSON FeatureCollection
Retrieves the complete RFC 7946 GeoJSON dataset in a single indexed query:

```sql
SELECT feature_collection
FROM serving.v_county_geojson_collection;
```

### 3. Topological Adjacency & Shared Boundary Length
Queries `serving.v_county_neighbors` to determine topological borders (`ST_Touches`) and exact boundary lengths (km):

```sql
SELECT
    neighbor_name,
    shared_boundary_km
FROM serving.v_county_neighbors
WHERE county_name = 'Nairobi'
ORDER BY shared_boundary_km DESC;
```
