# Project Progress & Status Tracker

This document is the repository's single source of truth for completed milestones, operational evidence, architectural decisions, and open items.

---

## Milestone Summary

| Milestone | Status | Key Deliverable | Evidence / Verification |
| :--- | :--- | :--- | :--- |
| **M1: Foundation** | Done | Repo setup, tooling, settings, CLI skeleton | `make check` (ruff, mypy strict, pytest) |
| **M2: World Bank Raw** | Done | HTTP ingestion with retry/backoff, manifest, raw storage | `lakehouse ingest worldbank_kenya_indicators` |
| **M3: World Bank Bronze** | Done | Data contract engine, Parquet conversion, lineage tracking | `lakehouse bronze worldbank_kenya_indicators` |
| **M4: geoBoundaries Raw & Bronze** | Done | GeoBoundaries API client, GeoParquet spatial contract validation | `lakehouse ingest/bronze geoboundaries_kenya_adm1` |
| **M5: Manual File Ingestion** | Done | Generic `ManualFileConfig`, `--file` flag, magic bytes, SHA-256 fingerprint | `lakehouse ingest knbs_census2019_vol1 --file <path>` |
| **M6: Census Bronze & County Crosswalk** | Done | Table 2.2 extraction, `sum_equals` contract, national reconciliation, crosswalk CLI | `lakehouse bronze knbs_census2019_vol1`, `lakehouse crosswalk` |
| **M7: Gross County Product (GCP) 2025 Raw & Bronze** | Done | Table 8 extraction (wide), reconciliation tolerance, manifest metadata | `lakehouse ingest/bronze knbs_gcp2025` |
| **M7.5: GitHub Actions CI** | Done | Multi-version matrix CI, setup-uv caching, Dependabot, zero-network tests, ADR | GitHub Actions workflow runs, `make check` |
| **M8: dbt Silver & Gold in DuckDB** | Done | dbt models (Silver/Gold), 60 data tests, CI synthetic lake, Parquet exports | `make check` (PASS=60), `make dbt-build`, DuckDB queries |
| **M9: PostgreSQL Serving Layer** | Done | Podman/Docker Compose, SQL migrations, atomic swap loader, role security | `make check`, `lakehouse db-migrate`, `lakehouse serve-load`, integration tests |
| **M10: S3 and Terraform** | Pending | Remote object storage on S3, local equivalent, least-privilege Terraform | Upcoming |

---

## Milestone Details

### Milestone 1: Project Foundation

- **Done:**
  - Configured Python 3.11+ environment with `uv`, `ruff`, `mypy --strict`, and `pytest`.
  - Implemented `pydantic-settings` based configuration (`LAKE_ROOT` dynamic root).
  - Built CLI dispatch framework.
- **Evidence:**
  - Automated CI test runner (`make check`).
- **Decisions:**
  - Strict type checking (`mypy --strict`) enforced across all source modules and tests.

---

### Milestone 2: World Bank API Ingestion (Raw Layer)

- **Done:**
  - Implemented shared HTTP retry/backoff client (`tenacity` + `httpx`) handling 429/5xx status codes and transport faults.
  - Implemented raw run manifest writer (`manifest.json` recording URL, SHA-256, UTC timestamp, HTTP metadata).
  - Ingested World Bank national indicators for Kenya.
- **Evidence:**
  - `data/raw/worldbank/worldbank_kenya_indicators/` runs.
- **Decisions:**
  - Immutability: raw runs are partitioned by `retrieved_at=<UTC>` timestamp and never modified.

---

### Milestone 3: World Bank Bronze Layer & Contract Engine

- **Done:**
  - Implemented data contract parser and validator (`validate_table` checking types, nullability, primary key uniqueness, row bounds, int ranges).
  - Implemented atomic directory writes (`staged_dir`) to prevent partial artifacts on failure.
  - Attached standardized lakehouse lineage columns (`_source`, `_dataset`, `_raw_run`, `_raw_file`, `_raw_sha256`, `_retrieved_at`, `_pipeline_version`, `_git_sha`).
- **Evidence:**
  - `data/bronze/worldbank/worldbank_kenya_indicators/` typed Parquet.
  - Negative tests proving execution aborts without writing files when contracts are violated.
- **Decisions:**
  - Validation is non-short-circuiting: reports all contract failures simultaneously before failing loudly.

---

### Milestone 4: geoBoundaries Raw & Spatial Bronze Layer

- **Done:**
  - Implemented geoBoundaries API ingestion for Kenya ADM1 (47 counties).
  - Extended contract engine with `SpatialSpec` (geometry types, CRS EPSG:4326, coordinate bounds, zero-tolerance polygon validity, topological boundary overlap checks using STRtree).
  - Wrote GeoParquet with geometry metadata.
- **Evidence:**
  - `data/bronze/geoboundaries/geoboundaries_kenya_adm1/` GeoParquet with valid geometries for all 47 counties.
- **Decisions:**
  - Strict spatial validity: polygon holes, self-intersections, and overlapping interior boundaries trigger immediate contract failures.

---

### Milestone 5: Manual File Ingestion Framework

- **Done:**
  - Implemented `ManualFileConfig` discriminated union member in dataset configuration.
  - Added `--file <path>` CLI option to `lakehouse ingest`.
  - Added magic byte validation (e.g. `%PDF-` for PDFs) and SHA-256 hash pinning.
  - Ingested KNBS 2019 Census Volume I report (`2019-census-volume-1.pdf`) into `data/raw/knbs/knbs_census2019_vol1/retrieved_at=20261014T091041Z/`.
- **Evidence:**
  - Pinned SHA-256 `740093a7e0d3a2f34bc85bebfe343c3b45e6b8401a394470f191d281b280ae4e` in `configs/datasets/knbs_census2019_vol1.yaml`.
- **Decisions:**
  - KNBS compliance: Strictly manual ingestion; no automated HTTP requests against `knbs.or.ke`. Synthetic offline tests only.

---

### Milestone 6: Census County-Population Bronze + First County Crosswalk

- **Done:**
  - Probed real KNBS Census 2019 Vol. I PDF to identify Table 2.2 (`Distribution of Population by Sex and County`) anchored on page 17.
  - Handled PDF typography quirks (embedded dot-leaders, intra-number whitespace, coordinate-based word segmentation by `x1` boundaries).
  - Preserved raw county names in Bronze without cleaning.
  - Added `sum_equals` contract rule (`male + female + intersex == total` per county).
  - Verified exact reconciliation of county sums against the PDF national total row (`47,564,296`) with zero diff, and recorded `national_total` in `BronzeManifest`.
  - Implemented county crosswalk (`src/kenya_lakehouse/transformation/county_crosswalk.py`) mapping 47 KNBS names to geoBoundaries canonical names via 4 explicit aliases in `configs/crosswalks/county_aliases.yaml`:
    1. `Elgeyo/Marakwet` -> `Elgeyo-Marakwet`
    2. `Nairobi City` -> `Nairobi`
    3. `Taita/Taveta` -> `Taita Taveta`
    4. `Tharaka-Nithi` -> `Tharaka`
  - Added CLI command `lakehouse crosswalk` verifying and displaying 1-to-1 matching for all 47 counties.
  - Added data source documentation (`docs/data-sources/knbs.md`) and data dictionary (`docs/data-dictionary/census_county_population.md`).
- **Evidence:**
  - `make check`: 87 unit tests passing, ruff formatted, mypy strict clean.
  - `uv run lakehouse crosswalk`: 47/47 counties matched 1-to-1.
  - Deliberate negative test (`row_count: {min: 48, max: 48}`) proved loud failure with atomic rollback (no files written).
- **Decisions:**
  - Rejection of fuzzy string matching: County crosswalk relies exclusively on exact matching and explicit, documented aliases.
  - Bronze preservation: Original spellings (e.g. `Elgeyo/Marakwet`, `Nairobi City`) remain intact in Bronze; alignment happens in Silver crosswalk.

---

### Milestone 7: Gross County Product (GCP) 2025 Raw & Bronze

- **Done:**
  - Ingested KNBS Gross County Product 2025 PDF (`2025-Gross-County-Product.pdf`) via `manual_file` ingestion with pinned SHA-256 `412af7c153b065b0e94cd74124274b12fade03554ccccad6ee50789b23661c2c`.
  - Probed document structure across 72 pages and selected primary table: Table 8 (`Gross County Product at Current Prices+, 2020–2024`) in KSh Million across PDF pages 32–33.
  - Handled multi-page continuation, repeated headers, two-line wrapped county name (`ELGEYO/ MARAKWET`), and uppercase county naming.
  - Formulated wide bronze schema preserving printed shape (`gcp_2020` to `gcp_2024`) with explicit year suffixes.
  - Verified national reconciliation against printed total row with max $\pm 2$ KSh Million discrepancy, justified by independent rounding of 47 county summands (tolerance: 3).
  - Extended `BronzeManifest` to record `edition: "2025"`, `units: "KSh Million"`, `price_basis: "current"`, and `national_totals`.
  - Verified all 47 county names resolve through existing crosswalk using normalized alias mapping.
  - Added 8 synthetic unit tests in `tests/unit/test_gcp_bronze.py` and documentation in `docs/data-dictionary/gcp_county.md` and `docs/data-sources/knbs.md`.
- **Evidence:**
  - `make check`: 96 unit tests passing, ruff formatted, mypy strict clean.
  - Bronze run: `built: 47 rows -> data/bronze/knbs/knbs_gcp2025/raw_run=20261014T100805Z` and second run `exists: 47 rows`.
  - DuckDB query: 47 rows with county sums matching printed totals within rounding tolerance.
  - Manifest: `_bronze_manifest.json` with edition, units, price basis, and national totals.
  - Deliberate negative test (`row_count: {min: 48, max: 48}`): loud `ContractViolation` with atomic rollback (writes nothing).
- **Decisions:**
  - Selected Table 8 (nominal GCP) as canonical baseline economic dataset; rejected per capita as a separate Bronze table since it is derived and can be modeled analytically in Gold/Silver.
  - Normalized alias lookup in crosswalk allows case-insensitive matching across datasets without duplicating uppercase entries in `county_aliases.yaml`.

### Milestone 7.5: GitHub Actions CI Quality Gate

- **Done:**
  - Implemented GitHub Actions CI workflow (`.github/workflows/ci.yml`) triggered on push and pull request.
  - Configured Python matrix (`3.11` and `3.13`) using `astral-sh/setup-uv` with caching and `uv sync --frozen`.
  - Action pins: pinned by immutable commit SHAs with semantic version comments (`actions/checkout` at `v7.0.1`, `astral-sh/setup-uv` at `v10.3.0`).
  - Strict network isolation: verified `make check` runs `pytest -m "not integration"` so no live network hits happen in CI.
  - Added `.github/dependabot.yml` configured for weekly dependency updates across both `uv` (Python lockfile) and `github-actions` ecosystems.
  - Added CI status badge to `README.md`.
  - Documented ADR in `docs/decisions/ci-synthetic-fixtures.md` explaining why CI exclusively uses synthetic test fixtures and zero real/copyrighted KNBS PDFs.
- **Evidence:**
  - `make check` passes locally (96 tests, ruff, mypy strict).
  - GitHub Actions green run on `main` and verified failure on throwaway branch.
- **Decisions:**
  - SHA pinning for third-party actions to prevent supply-chain tag mutation; Dependabot tracks weekly SHA bumps to mitigate maintenance overhead.
  - Complete zero-network isolation: CI runs hermetically in seconds with synthetic fixtures.

---

### Milestone 8: dbt Silver & Gold Modeling in DuckDB

- **Done:**
  - **Single Source of Truth Crosswalk**: Extended `lakehouse crosswalk --write` to atomically write `$LAKE_ROOT/silver/crosswalk/county_crosswalk.parquet` and `_crosswalk_manifest.json`. Python owns parsing and crosswalk resolution; dbt purely reads conformed mappings.
  - **dbt-duckdb Setup**: Added `dbt-core>=1.12.0` and `dbt-duckdb>=1.11.0` in dev dependency group. Configured `dbt/dbt_project.yml` and `dbt/profiles.yml` with external Parquet materializations into `$LAKE_ROOT/silver/` and `$LAKE_ROOT/gold/`.
  - **Dynamic Bronze Macro**: Built `latest_bronze.sql` to select `max(raw_run)` partition per bronze dataset dynamically.
  - **Silver Staging Models (4)**:
    - `stg_geoboundaries_county`: ADM1 county administrative boundaries, preserving WKB binary BLOB (zero DuckDB spatial extension dependency required at runtime).
    - `stg_census_county_population`: 2019 Census Table 2.2 joined to crosswalk, deduped on `county_iso`.
    - `stg_gcp_county`: Unpivots 2020–2024 wide GCP into long format (`county_iso`, `year`, `gcp_amount_ksh_million`, `price_basis='current'`, `units='KSh Million'`).
    - `stg_worldbank_indicators`: Kenya national macro-demographic indicators from World Bank.
  - **Gold Dimensional Models & Mart (5)**:
    - `dim_county`: 47 counties with primary key `county_iso`, canonical name, source spellings, and WKB boundary geometry.
    - `fact_county_population`: 47 rows of 2019 census population by sex (male, female, intersex, total).
    - `fact_county_gcp`: 235 rows (47 counties $\times$ 5 years: 2020–2024) of nominal GCP in KSh Million.
    - `fact_national_indicator`: National macro indicators from World Bank.
    - `mart_county_profile`: Wide county profile joining `dim_county`, `fact_county_population` (`population_2019`), and pivoted GCP (`gcp_2020_ksh_million` ... `gcp_2024_ksh_million`). Never computes silent cross-year ratios.
  - **Comprehensive Data Tests (51 data tests, 9 models = 60 total)**:
    - Generic tests: `unique`, `not_null`, `accepted_values`, foreign key `relationships` referencing `dim_county(county_iso)`.
    - Singular tests:
      - `assert_dim_county_has_47_rows.sql`: Verifies exactly 47 counties.
      - `assert_all_counties_in_facts.sql`: Verifies all 47 counties exist in both population and GCP fact tables.
      - `assert_census_reconciles_with_manifest.sql`: Asserts `sum(total_population) == 47564296`.
      - `assert_gcp_2024_reconciles_with_manifest.sql`: Asserts `abs(sum(gcp_amount_ksh_million) - 14968094) <= 2`.
  - **Data Dictionaries**: Created complete column-level documentation in `docs/data-dictionary/` for `dim_county`, `fact_county_population`, `fact_county_gcp`, `fact_national_indicator`, and `mart_county_profile`.
  - **CI-Safe Synthetic Lakehouse**:
    - Created `scripts/create_synthetic_fixtures.py` to generate a hermetic synthetic bronze lake with zero proprietary or real KNBS PDFs.
    - Added `make dbt-ci` target, integrated into `make check`, running full dbt build and tests in CI.
- **Evidence:**
  - `make check`: PASS=60 in dbt, 96 unit tests passing, ruff formatted/linted, strict mypy green.
  - `make dbt-build`: PASS=60 on real data lakehouse.
  - DuckDB spot queries verified:
    - `dim_county`: exactly 47 counties.
    - `fact_county_population`: total population = 47,564,296.
    - `fact_county_gcp`: 235 rows (47 counties $\times$ 5 years), 2024 total = 14,968,095 KSh Million.
    - Top 5 counties by 2024 GCP: Nairobi (4,105,576 M), Kiambu (819,834 M), Nakuru (771,775 M), Mombasa (711,088 M), Meru (525,775 M).
  - Lineage graph: Generated and verified DAG screenshot saved to `docs/assets/lineage_graph.png`.
  - Deliberate negative test demonstrated: Slicing 1 row off synthetic census bronze caused loud failures in `assert_census_reconciles_with_manifest` and `assert_all_counties_in_facts`, automatically skipping downstream marts. Restoring via `make dbt-ci` returned to PASS=60.
- **Decisions:**
  - Python owns parsing and crosswalk; dbt owns SQL modeling.
  - Geometry as WKB BLOB: zero external runtime extension dependencies (`INSTALL spatial` / `LOAD spatial` avoided in pipelines). DuckDB natively reads GeoParquet binary geometry and preserves it as standard WKB.
  - Strict temporal column naming: `population_2019`, `gcp_2020_ksh_million` ... `gcp_2024_ksh_million` to prevent silent cross-year per-capita miscomputations.
  - External Parquet files in `$LAKE_ROOT/silver` and `$LAKE_ROOT/gold`: dbt models write directly to Parquet files, allowing lakehouse engines to query them.

---

### Milestone 9: PostgreSQL Serving Layer

- **Done:**
  - **Container Setup**: Built `compose.yaml` running `docker.io/library/postgres:17-alpine` on `127.0.0.1:5433` (avoiding local 5432 conflict) with persistent named volume and healthcheck. Verified non-interactive execution with Podman and Docker Compose on Fedora.
  - **Versioned SQL Migrations**:
    - `001_create_schema_and_roles.sql`: Schema `serving`, roles `lakehouse_loader` (DML/truncate) and `lakehouse_reader` (SELECT only).
    - `002_create_serving_tables.sql`: `dim_county` (WKB geometry BLOB, regex ISO check), `fact_county_population` (sex sum check), `fact_county_gcp` (composite PK, range check), `fact_national_indicator` with relational constraints and indexes.
    - `003_create_serving_views.sql`: Wide analytical serving view `v_county_profile`.
  - **Lightweight Migration Runner**: Created `src/kenya_lakehouse/serving/migrate.py` tracking applied migrations in `serving.schema_migrations` with zero third-party ORM dependencies.
  - **Atomic Swap-in-Transaction Loader**: Created `src/kenya_lakehouse/serving/loader.py`:
    - Reads Gold Parquet models via PyArrow.
    - Streams rows into temporary staging tables `_staging_*` via `psycopg 3` COPY.
    - Verifies row count equality before swapping.
    - Atomically truncates and repopulates `serving.*` tables inside a single transaction, ensuring readers under MVCC observe zero downtime and zero partial reads.
    - Verifies post-swap invariants (47 counties) before committing.
  - **CLI Commands**: Added `lakehouse db-migrate` and `lakehouse serve-load` subcommands.
  - **Tests**:
    - Unit tests (`tests/unit/test_serving.py`): Migration file ordering, schema alignment, and runner mock verification (6 unit tests).
    - Integration tests (`tests/integration/test_serving_postgres.py`): Live migration idempotency, loader idempotency, fail-safe rollback upon corrupted data, and reader role write rejection (`InsufficientPrivilege`).
  - **Documentation & Operations**: Added operational guide `docs/serving.md` (start, stop, reset, load, query) and ADR `docs/decisions/swap-in-transaction-serving.md`.
- **Evidence:**
  - `make check`: 102 unit tests passing, ruff lint/format clean, mypy strict clean, dbt-ci (PASS=60).
  - `make test-integration`: 5/5 integration tests passing against live PostgreSQL container.
  - Live query spot checks:
    - `serving.dim_county`: 47 rows.
    - `serving.fact_county_population`: 47 rows, sum = 47,564,296.
    - `serving.fact_county_gcp`: 235 rows.
    - `serving.fact_national_indicator`: 131 rows.
    - `serving.v_county_profile`: queryable by `lakehouse_reader` showing Top 5 counties by 2024 GCP.
    - Reader write rejection verified: `permission denied for table dim_county`.
- **Decisions:**
  - In-transaction staging and swap: Prevents phantom rows from upstream deletions and eliminates transient empty states during refreshes via PostgreSQL MVCC.
  - Plain SQL migrations with a minimal Python runner: Avoids heavy ORMs (Alembic/Flyway) for simple, deterministic, transparent schema evolutions.
  - Port 5433 on 127.0.0.1: Avoids port collision with local PostgreSQL on 5432 and prevents unintended network exposure.

---

## Open Items / Next Steps

1. **Milestone 10: S3 and Terraform:**
   - Live AWS cost check and verification.
   - Design Terraform infrastructure for remote object storage on S3 with least-privilege IAM and local equivalent (MinIO/LocalStack).
   - Maintain full local-first lakehouse compatibility.

