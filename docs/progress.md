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
| **M10: S3 and Terraform** | Done | Remote object storage on S3, local MinIO equivalent, least-privilege Terraform | `tofu validate/plan`, `test_minio_storage.py`, `LakeStore` abstraction |
| **M11: Airflow Orchestration** | Done | Isolated Airflow venv, idempotent automated/manual DAGs, contract integration | `make check`, `make airflow-test` (7 passed), `test_airflow_idempotency.py` |
| **M12: PostGIS & Spatial Serving** | Done | PostGIS 3.5, stored MultiPolygon geom, GiST index, spatial views, GeoJSON FeatureCollection | `make check`, `make test-integration` (9 passed), spatial views |
| **M13: Go Serving API** | Done | High-performance Go microservice, pgxpool, Go 1.22 stdlib routing, GeoJSON streaming | `make check`, `make api-test` (11 passed with -race), live curl probes |
| **M14: Interactive Frontend Map** | Done | Rich Leaflet choropleth, PostGIS GeoJSON streaming, county inspector drawer, SVG charts | `make check`, HTTP probe tests, browser app |
| **M15: Macroeconomic Cube (P1)** | Done | Real constant-2016 GCP (Table 10), projected pop (Table 1), same-year GCP per capita, real CAGR | `make check`, `make dbt-build` (PASS=81), `make test-integration` (9 passed), `make api-test` (11 passed) |
| **M16: Benchmarking Mart & Comparator (P2)** | Done | `mart_county_benchmarks`, `v_county_benchmarks` neighbor deltas, Go `/compare`, Leaflet comparator | `make check` (PASS=98 dbt), `make test-integration` (9 passed), `make api-test` (13 passed with -race) |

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

---

### Milestone 10: S3 and Terraform (Local-First Object Storage)

- **Done:**
  - **Phase 0 Cost & Sizing Analysis**:
    - Measured the active data lakehouse at 30.4 MB (~0.03 GB) across raw, bronze, silver, and gold tiers.
    - Verified AWS S3 Standard pricing ($0.023/GB-month) and AWS Free Tier (5 GB, 20,000 GETs, 2,000 PUTs). Estimated ongoing AWS costs at < $0.01/month.
    - Established comprehensive cost model, pricing references, and teardown guides in `docs/cost.md`.
  - **Local-First & Zero-Cost Object Storage**:
    - Per user preference to avoid cloud subscription costs, added MinIO container service (`cgr.dev/chainguard/minio:latest`) to `compose.yaml` on `127.0.0.1:9000` (API) and `127.0.0.1:9001` (WebUI Console) with persistent named volume `kenya_lakehouse_miniodata`.
    - Enables 100% local development, testing, and emulation of AWS S3 with $0.00 cloud spend.
  - **Storage Protocol & Multi-Backend Abstraction (`LakeStore`)**:
    - Created `src/kenya_lakehouse/storage/` module with `LakeStore` protocol (`write_run`, `list_runs`, `read_bytes`, `exists`).
    - Implemented `LocalStore` wrapping POSIX atomic directory renames (`.tmp_<run>` -> `<run>`).
    - Implemented `S3Store` wrapping `boto3` client with custom endpoint support (`S3_ENDPOINT_URL`, `AWS_ENDPOINT_URL`).
    - Implemented `get_store` factory dispatching transparently between local filesystem paths and `s3://` URIs.
    - Refactored `ingestion/runner.py`, `transformation/bronze_runner.py`, and `cli.py` to consume `LakeStore`.
  - **Manifest-Last Commit Pattern for S3/MinIO**:
    - Solved object storage atomicity without directory rename by uploading all payload data files first and `_manifest.json` last as the atomic commit marker.
    - `list_runs` inspects `head_object` for `_manifest.json`; uncommitted, failed, or partial uploads remain completely invisible to consumers.
  - **Infrastructure as Code (OpenTofu / Terraform)**:
    - Structured `infra/terraform/` with `versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`, and `terraform.tfvars.example`.
    - Provisioned resources:
      - `aws_s3_bucket.lake`: Root analytical lake bucket.
      - `aws_s3_bucket_public_access_block.lake`: Unconditionally blocks all public ACLs and policies.
      - `aws_s3_bucket_versioning.lake`: Enabled for point-in-time recovery and lineage tracking.
      - `aws_s3_bucket_server_side_encryption_configuration.lake`: Default AES256 server-side encryption.
      - `aws_s3_bucket_lifecycle_configuration.lake`: Aborts incomplete multipart uploads after 7 days and expires non-current versions of silver/gold data after 90 days.
      - `aws_s3_bucket_policy.enforce_tls`: Enforces HTTPS/TLS in transit when targeting live AWS.
      - `aws_iam_user.pipeline` & `aws_iam_policy.pipeline_least_privilege`: Prefix-scoped least-privilege IAM policy allowing `GetObject` and `PutObject` on `raw/*`, `bronze/*`, `silver/*`, `gold/*`, strictly omitting `DeleteObject`.
      - `aws_budgets_budget.lake_budget`: Cost guardrail triggering alerts at 80% and 100% of $5 monthly budget limit when running on AWS.
      - Dynamic local emulation support: Parameterized `s3_endpoint`, allowing standard Terraform AWS provider to target local MinIO with path-style addressing.
  - **Data Compliance & Security**:
    - Updated `docs/data-sources/knbs.md` and `README.md`: KNBS data has no confirmed open license; buckets remain strictly private with Block Public Access permanently enforced.
  - **Architecture Decision Record**:
    - Added `docs/decisions/local-terraform-state.md` explaining why local state is chosen over remote backends for local-first zero-cost reproducibility.
  - **Comprehensive Test Suite**:
    - Unit tests (`tests/unit/test_storage.py`): 5 unit tests verifying `LocalStore`, `S3Store` with `moto[s3]`, manifest-last ordering, failure injection (crash before manifest = invisible run), and factory dispatch.
    - Integration tests (`tests/integration/test_minio_storage.py`): Live end-to-end integration test against local MinIO container verifying real bucket creation, object uploads, atomic manifest check, and cleanup.
- **Evidence:**
  - `tofu fmt -check infra/terraform`: Clean formatting.
  - `tofu init -backend=false && tofu validate infra/terraform`: `Success! The configuration is valid.` with 0 warnings.
  - `tofu plan -var="s3_endpoint=http://127.0.0.1:9000"`: 8 resources planned (`+8 to add, 0 to change, 0 to destroy`).
  - `make check`: 100% green (112 unit tests passing, strict mypy clean, ruff format/lint clean, dbt-ci PASS=60).
  - `tests/integration/test_minio_storage.py`: PASSED against local MinIO container (`http://127.0.0.1:9000`).
  - Cloud spend: Exactly $0.00. No `terraform apply` executed against live AWS.
- **Decisions:**
  - Local MinIO container: Provides complete S3 API and Terraform provider parity for local development without requiring AWS subscriptions or recurring fees.
  - Manifest-last commit pattern: Solves S3/MinIO eventual consistency and lack of directory renames without introducing heavyweight external lock tables.
  - Local Terraform state: Prevents chicken-and-egg bootstrap cycles and keeps local execution independent of external cloud services, while `.gitignore` strictly protects state files from source control.
  - Immutable raw/bronze policy: IAM policy strictly excludes `s3:DeleteObject`, ensuring analytical data cannot be accidentally deleted by pipeline jobs.

---

### Milestone 11: Airflow Orchestration (Local-First & Idempotent)

- **Done:**
  - **Isolated Dependency Architecture**:
    - Addressed Python package dependency conflicts (Airflow 2.11 pins ~150 packages vs. lakehouse core requiring modern `pyarrow>=26`, `duckdb>=1.5`, `psycopg>=3.2`).
    - Established an isolated application environment in `pipelines/airflow/` with `pyproject.toml` (`[tool.uv] package = false`), pinning `apache-airflow==2.11.2` against Python 3.11 with official constraints (`constraints-3.11.txt`).
    - Core lakehouse logic is orchestrated via the CLI (`uv run lakehouse ...`), keeping Airflow as a lightweight, clean orchestrator without dependency pollution.
  - **Automated Weekly Pipeline DAG (`kenya_open_data_automated_weekly`)**:
    - Schedule: Weekly on Monday at 03:00 UTC (`0 3 * * 1`), with `catchup=False`.
    - Retries & Backoff: 2 retries with exponential backoff (`retry_exponential_backoff=True`) and explicit per-task execution timeouts (10–15m).
    - Sequential and parallel DAG structure:
      - Parallel ingestion: `ingest_worldbank` and `ingest_geoboundaries`.
      - Parallel bronze generation: `bronze_worldbank` and `bronze_geoboundaries`.
      - Conformed crosswalk build: `update_county_crosswalk` (`lakehouse crosswalk --write`).
      - Analytical modeling & testing: `dbt_build_and_test` (`make dbt-build`).
      - PostgreSQL serving swap: `load_postgres_serving` (`lakehouse serve-load`).
  - **Manual KNBS Compliance DAG (`kenya_open_data_knbs_manual`)**:
    - Complies with KNBS terms (unconfirmed open license, automated bots prohibited).
    - Configured with `schedule=None` (strictly manual / event-triggered) and `catchup=False`.
    - Parameterized via Airflow DAG params (`dataset_name` and `file_path`), allowing safe, auditable human-initiated ingestion and bronze extraction.
  - **Security & Reliability Standards**:
    - Zero hardcoded secrets, database passwords, or absolute paths in DAG definitions.
    - Database and storage configurations dynamically consumed via environment variables (`POSTGRES_*`, `LAKE_ROOT`, `MINIO_*`).
  - **End-to-End Idempotency Verification**:
    - Created `tests/unit/test_airflow_idempotency.py` testing end-to-end idempotency against synthetic lake data.
    - Proves initial run creates raw and bronze layers, while subsequent pipeline executions detect identical fingerprints and return `unchanged`/`exists` with zero duplicate writes or state drift.
  - **Unit Testing Suite (`pipelines/airflow/tests/test_dags.py`)**:
    - 7 comprehensive unit tests verifying:
      - Zero DagBag import errors (`len(dagbag.import_errors) == 0`).
      - Strict `catchup=False` on all DAGs.
      - Default retry count (`retries >= 2`) and exponential backoff on automated tasks.
      - Explicit task execution timeouts on every task.
      - Strict absence of credentials/passwords in task command lines.
      - Exact upstream/downstream dependency graph structure.
      - Parameter validation on the manual KNBS DAG.
  - **Developer Operations & Makefile Integration**:
    - Added `make airflow-install`, `make airflow-test`, `make airflow-up`, and `make airflow-down`.
    - Integrated `make airflow-test` directly into the project's quality gate (`make check`).
    - Configured `pipelines/airflow/airflow.cfg` with `load_examples = False` for clean workspace visibility.
    - Added operational runbook in `pipelines/airflow/README.md`.
- **Evidence:**
  - `make check`: 100% green:
    - Ruff linting and formatting clean.
    - Mypy strict mode clean across all source and test modules.
    - 113 core unit tests passing (including `test_airflow_idempotency.py`).
    - dbt-ci: 60/60 models and data tests passing.
    - Airflow test: 7/7 DAG tests passing (`test_dags.py`).
  - CLI rerun idempotency: `uv run lakehouse ingest worldbank_population` outputs `no change since retrieved_at=...; nothing written`.
  - Airflow Standalone runtime: `/health` endpoint reports `healthy` across `metadatabase`, `scheduler`, and `triggerer`.
- **Decisions:**
  - Isolated virtualenv (`pipelines/airflow/pyproject.toml`): Eliminates dependency gridlock between Airflow's pinned ecosystem and modern analytical packages.
  - CLI-first BashOperator tasks: Reuses the single-source-of-truth lakehouse CLI, guaranteeing identical contract validation, error reporting, and lineage tracking regardless of whether invoked interactively or by Airflow.
  - No automated KNBS schedule: Fully respects KNBS non-automated access policies through human-initiated DAG parameterization.
  - Standalone local executor: Provides zero-overhead local development and testing without spinning up multiple heavy Celery/Redis containers.

---

### Milestone 12: PostGIS & Spatial Serving Layer

- **Done:**
  - **Container Upgrade to PostGIS 3.5**:
    - Upgraded `compose.yaml` postgres service to official `docker.io/postgis/postgis:17-3.5-alpine` (PostgreSQL 17.4 + PostGIS 3.5.7, GEOS 3.14.1, PROJ 9.8.1).
    - Preserved local zero-conflict port binding on `127.0.0.1:5433` and persistent volume data.
  - **Spatial Migration (`db/migrations/004_enable_postgis_and_spatial_serving.sql`)**:
    - Extension enablement: `CREATE EXTENSION IF NOT EXISTS postgis;`.
    - PostGIS Geometry Column: Added `geom GEOMETRY(MultiPolygon, 4326) GENERATED ALWAYS AS (ST_Multi(ST_GeomFromWKB(geometry, 4326))) STORED` to `serving.dim_county`.
      - Leverages PostgreSQL stored generated column to compute and validate PostGIS spatial objects directly from bronze/gold WKB bytes on disk.
      - Standardizes all geometries (polygons and multipolygons) into `MultiPolygon` via `ST_Multi`, guaranteeing uniform spatial types for downstream GIS clients.
      - Requires zero modifications to the existing PyArrow binary `COPY` streaming loader in `loader.py`.
    - Database Spatial Integrity Constraints:
      - `CONSTRAINT chk_dim_county_geom_valid CHECK (ST_IsValid(geom))` guarantees corrupt or self-intersecting geometries are rejected before commit.
    - Spatial Indexing:
      - `CREATE INDEX IF NOT EXISTS idx_dim_county_geom ON serving.dim_county USING GIST (geom)` enabling fast bounding box, intersection, and nearest-neighbor spatial queries.
  - **Spatial Serving Views**:
    - `serving.v_county_spatial`: Joins dimensional and fact metrics, enriching them with calculated geodesic area in km² (`ST_Area(geom::geography) / 1000000.0`), 2019 population density per km², centroid coordinates (`ST_Centroid`), bounding box limits (`ST_XMin`, `ST_YMin`, `ST_XMax`, `ST_YMax`), PostGIS geometry, and individual GeoJSON geometry (`ST_AsGeoJSON`).
    - `serving.v_county_geojson_feature`: Formats each county as an RFC 7946 compliant GeoJSON Feature with rich properties (ISO, name, 2019 census population, 2024 GCP, area, density, centroid, bbox).
    - `serving.v_county_geojson_collection`: Aggregates all 47 counties into an RFC 7946 FeatureCollection, allowing backend APIs (e.g. Go) and web clients to retrieve the complete thematic map dataset in a single sub-millisecond query.
    - `serving.v_county_neighbors`: Computes topological county border sharing using `ST_Touches(a.geom, b.geom)` and exact shared boundary lengths in km (`ST_Length(ST_Intersection(a.geom, b.geom)::geography) / 1000.0`).
  - **Security & Privileges**:
    - Granted SELECT permissions on all spatial views to read-only role `lakehouse_reader` and ETL role `lakehouse_loader`.
    - Verified `lakehouse_reader` cannot alter or mutate spatial tables or views.
  - **Documentation**:
    - Updated `docs/serving.md` with PostGIS container specifications, migration 004 documentation, and sample SQL queries for spatial metrics, GeoJSON FeatureCollections, and topological neighbors.
  - **Testing Suite**:
    - Unit tests (`tests/unit/test_serving.py`): 7 unit tests verifying discovery, sorting, and execution of all 4 SQL migrations.
    - Integration tests (`tests/integration/test_serving_postgres.py`):
      - `test_postgis_extension_and_gist_index`: Verifies PostGIS 3.5 is active, GiST index is present, and all 47 county geometries are valid `ST_MultiPolygon` in EPSG:4326.
      - `test_spatial_views_and_geojson_collection`: Verifies `v_county_spatial` (positive area, expected bounds, density calculations), `v_county_geojson_collection` (RFC 7946 compliance with 47 features), and `v_county_neighbors` (244 reciprocal border pairs, Nairobi touching Kiambu & Machakos).
      - `test_spatial_safety_checks_negative`: Negative tests proving self-intersecting polygons raise `CheckViolation` on `chk_dim_county_geom_valid` and corrupted WKB bytes raise `InternalError_` in the PostGIS parser.
- **Evidence:**
  - `make check`: 100% green (113 unit tests, 60 dbt tests, 7 Airflow tests, ruff, mypy strict).
  - `make test-integration`: 9/9 integration tests passing (PostGIS, GiST index, spatial views, GeoJSON FeatureCollection, negative checks, MinIO, World Bank live).
  - PostGIS version query: `POSTGIS="3.5.7 0" [EXTENSION] PGSQL="170" GEOS="3.14.1" PROJ="9.8.1"`.
  - Spatial metric spot checks:
    - Densest counties: Nairobi (704.86 km², 6,238.18 people/km²), Mombasa (226.49 km², 5,335.07 people/km²), Vihiga (559.17 km², 1,055.15 people/km²).
    - Largest counties by area: Marsabit (75,924.89 km²), Turkana (69,748.91 km²), Wajir (56,706.81 km²).
    - Neighbor adjacency count: 244 directed boundary pairs (122 mutual borders).
  - Negative tests verified: Bowtie polygon rejected with `CheckViolation`; corrupted WKB rejected with `InternalError_`.
- **Decisions:**
  - Stored Generated Column for PostGIS Geometry: Keeps the Parquet-to-PostgreSQL binary COPY pipeline simple and fast, avoiding Python-side geometry parsing overhead while guaranteeing physical PostGIS geometries with GiST indexing in PostgreSQL.
  - `ST_Multi` Standardization: Elevates all single Polygons to MultiPolygons, avoiding heterogeneous geometry collection handling in GIS web clients.
  - In-Database RFC 7946 GeoJSON Aggregation: Aggregating the FeatureCollection in PostGIS using `jsonb_build_object` and `jsonb_agg` produces pre-serialized GeoJSON directly in PostgreSQL, minimizing serialization latency in the serving API.

---

### Milestone 13: Go Serving API

- **Done:**
  - **Modular Architecture (`services/api/`)**:
    - Built a standalone, lightweight, idiomatic Go HTTP microservice under `services/api/` with its own `go.mod` (`github.com/paulakelo/kenya-open-data-lakehouse/services/api`).
    - Standard library routing: Utilizes enhanced Go 1.22+ `net/http.ServeMux` pattern matching and path wildcard extraction (`r.PathValue("iso")`) with zero heavy third-party routing framework overhead.
  - **Connection Pooling & Least Privilege**:
    - High-concurrency connection pooling via `github.com/jackc/pgx/v5/pgxpool` with health checks, idle timeouts, and lifetime caps.
    - Connects using `lakehouse_reader` (`READER_DATABASE_URL`), ensuring strict read-only execution at the database role level.
  - **REST/JSON & PostGIS GeoJSON Endpoints**:
    - Health probe (`GET /healthz`): Verifies server and database connection pool health with latency logging.
    - Counties listing (`GET /api/v1/counties`): Retrieves all 47 counties with demographic, economic, and spatial summaries. Supports sorting (`?sort=density|area|population|gcp|name` & `?order=asc|desc`) with strict column whitelisting against SQL injection.
    - County detail (`GET /api/v1/counties/{iso}`): Retrieves full profile, sex disaggregation, 2020–2024 GCP time-series history, bounding box, and topological neighbors.
    - Full-country GeoJSON FeatureCollection (`GET /api/v1/spatial/counties.geojson`): Streams pre-serialized RFC 7946 GeoJSON directly from `serving.v_county_geojson_collection` with `Content-Type: application/geo+json`.
    - Single county GeoJSON Feature (`GET /api/v1/spatial/counties/{iso}`): Streams individual GeoJSON feature (supporting optional `.geojson` suffix).
    - Topological county neighbors (`GET /api/v1/spatial/neighbors/{iso}`): Lists bordering counties with exact shared boundary lengths in km (`serving.v_county_neighbors`).
    - National indicators (`GET /api/v1/national/indicators`): Lists World Bank macro demographic time series with optional `?indicator_id=` filtering.
  - **Observability & Middleware**:
    - Structured request logging middleware tracking HTTP method, path, status code, and latency.
    - CORS middleware with configurable `CORS_ALLOWED_ORIGINS` (default `*`) supporting browser mapping clients.
    - Panic recovery middleware ensuring 500 JSON errors on unexpected panics without crashing the server.
    - Graceful shutdown handling `os.Interrupt` and `syscall.SIGTERM` with a 10s context timeout.
  - **Testing & Tooling**:
    - Unit and integration tests (`services/api/internal/config/config_test.go` and `services/api/internal/handler/handler_test.go`): 11 tests covering all endpoints, sorting, 404 error cases, GeoJSON formats, and CORS headers.
    - Hermetic test safety: Automatically skips database integration tests (`t.Skipf`) if PostgreSQL is offline while running unit tests unconditionally.
    - Tested with race detector (`go test -v -race ./...`): Zero data races detected.
    - Added `make api-build`, `make api-test`, and `make api-run` targets to `Makefile`; integrated `api-test` into `make check`.
    - Documented API operations, schema, and sample curl commands in `services/api/README.md`.
- **Evidence:**
  - `make check`: 100% green across all tiers:
    - Ruff linting and formatting clean.
    - Strict mypy clean.
    - Python unit tests: 114 passed.
    - dbt CI: 60/60 passed.
    - Airflow tests: 7/7 passed.
    - Go API test suite: 11 passed with `-race`.
  - Compiled binary size: 15 MB static binary (`services/api/bin/server`) with zero external runtime dependencies.
  - Live API probes:
    - `/healthz`: 200 in 352 µs (`status: healthy`).
    - `/api/v1/counties?sort=density&order=desc`: 200 in 442 ms (Nairobi #1, Mombasa #2, Vihiga #3).
    - `/api/v1/counties/KE-30`: 200 in 38 ms (Nairobi profile + 5-year GCP history + neighbors).
    - `/api/v1/spatial/counties.geojson`: 200 in 937 ms (47 features, RFC 7946 FeatureCollection).
    - `/api/v1/counties/KE-99`: 404 in 1.0 ms (`county with ISO 'KE-99' not found`).
    - Graceful shutdown logged cleanly on SIGTERM.
- **Decisions:**
  - Standard Library Routing (`net/http`): Go 1.22+ pattern matching removes the need for third-party routers (Chi/Gin/Echo), keeping the dependency footprint minimal and maintenance-free.
  - Direct GeoJSON Streaming: The API streams pre-aggregated GeoJSON from PostGIS views without unmarshaling/remarshaling into Go structs, drastically reducing garbage collector pressure and response latency.
  - Read-Only Database Security: Database pool enforces `lakehouse_reader` credentials, preventing accidental or malicious writes from the API tier.

---

### Milestone 14: Interactive Frontend Map

- **Done:**
  - **Modern Vanilla Architecture (`web/`)**:
    - Created clean, semantic HTML5, Vanilla CSS, and modern Vanilla JavaScript spatial application (`web/index.html`, `web/style.css`, `web/app.js`).
    - Zero heavy JS framework build steps or node_modules bloat; integrates directly with the Go Serving API.
  - **Aesthetics & Design System**:
    - Dark-mode glassmorphic interface (`backdrop-filter: blur(16px)`, slate/sapphire palette, typography powered by Google Fonts `Inter` and `Outfit`).
    - Responsive layout with glassmorphic top navigation bar, national KPI metric cards (National Population: 47,564,296; 2024 GCP: KSh 14.97 Trillion; 47 Counties), floating dynamic legend, and slide-in county inspector drawer.
    - Subtle micro-animations: pulsating API connectivity badge, smooth hover elevations, interactive county highlights.
  - **Leaflet Spatial Choropleth Engine**:
    - CartoDB Dark Matter basemap tiles (`dark_all`) providing high contrast for thematic layers.
    - Streams all 47 county boundaries and attributes directly from Go API endpoint `GET /api/v1/spatial/counties.geojson`.
    - Dynamic multi-metric choropleth switcher:
      - **Population Density**: people/km² from 2019 Census Table 2.2 with logarithmic color scaling (distinguishing high-density centers like Nairobi/Mombasa from expansive northern counties).
      - **Gross County Product (2024)**: Nominal GCP in KSh Million from KNBS Gross County Product 2025.
      - **Total Population**: 2019 Census counts.
      - **County Land Area**: km² measured on WGS84 spheroid via PostGIS `ST_Area`.
    - Sticky interactive tooltips on hover displaying County Name, ISO code, selected metric value, and nationwide rank (`#X of 47`).
  - **Deep-Dive County Inspector Drawer**:
    - Slides in from right on county click or search selection with CSS cubic-bezier transition.
    - Metric Cards: Population, 2024 GCP with national share percentage, Land Area, Population Density.
    - Gender Breakdown: Proportional male vs female vs intersex distribution bar with exact counts.
    - **5-Year GCP Trend Chart (2020–2024)**: Dynamically rendered SVG bar chart with gradient fills and tooltips displaying economic progression.
    - **PostGIS Topological Neighbors (`ST_Touches`)**: Interactive tags showing bordering counties and exact shared boundary lengths in km. Clicking any neighbor chip automatically flies to that county and updates the inspector drawer!
    - Spatial Footprint: Centroid coordinates and bounding box coordinates.
  - **County Search & Filter**:
    - Autocomplete search input in header filtering 47 counties by name or ISO code.
    - Instant zoom and selection on search item click.
  - **Unified Static & API Serving**:
    - Integrated static file serving into the Go binary (`services/api/internal/handler/handler.go`), allowing `http://localhost:8000/` to serve both the web frontend and the `/api/v1/...` REST/GeoJSON endpoints from a single 15 MB binary with zero CORS configuration required.
- **Evidence:**
  - `make check`: 100% green across all tiers (Ruff clean, strict Mypy clean, 114 Python unit tests, 60 dbt tests, 7 Airflow tests, 11 Go API tests with `-race`).
  - Live probe test:
    - `GET /`: 200 OK (`text/html`) with all core DOM containers present.
    - `GET /style.css`: 200 OK (`text/css`) in 158 µs.
    - `GET /app.js`: 200 OK (`text/javascript`) in 411 µs.
    - `GET /api/v1/spatial/counties.geojson`: 200 OK (47 counties, valid RFC 7946 FeatureCollection).
    - `GET /api/v1/counties/KE-30`: 200 OK (Nairobi profile + 5-year GCP history + neighbors).
  - Live browser accessibility: Tested and running live on `http://localhost:8000`.
- **Decisions:**
  - Vanilla JS + Leaflet: Eliminates framework churn, build steps, and bundling complexity while delivering immediate rendering performance and complete styling freedom.
  - Embedded / Unified Serving: Hosting static files directly from the Go API binary simplifies operational deployment to a single process.
  - Client-Side Logarithmic Scaling: For heavily skewed metrics (population density and GCP), logarithmic color binning provides visually meaningful contrasts across both dense urban hubs and rural rangeland counties.

---

### Milestone 15: Macroeconomic Cube (P1: Constant-2016 Real GCP & Projected Population)

- **Done:**
  - **Shared Raw Dataset Config (`raw_dataset`)**:
    - Extended `ManualFileConfig` in `src/kenya_lakehouse/ingestion/config.py` with optional `raw_dataset` so multiple Bronze datasets can extract from the single immutable 11 MB `2025-Gross-County-Product.pdf` raw run without duplicating raw bytes, while guarding `lakehouse ingest` against direct ingestion on derived dataset configs.
  - **Table 10 (Real Constant-2016 GCP) & Table 1 (Projected Population) Bronze Builders**:
    - Parameterized `src/kenya_lakehouse/transformation/gcp_bronze.py` to parse both Table 8 (current prices) and Table 10 (constant `2016=100` prices, 2020–2024) with national total reconciliation (`±3` tolerance).
    - Created `src/kenya_lakehouse/transformation/gcp_population_bronze.py` to parse Table 1 (actual 2019 + projected 2020–2024 population, KNBS land area, density) with `KENYA` total row reconciliation (`±3` tolerance).
    - Added dataset configs (`configs/datasets/knbs_gcp2025_constant.yaml`, `knbs_gcp2025_population.yaml`) and strict data contracts (`data_contracts/knbs_gcp2025_constant.yaml`, `knbs_gcp2025_population.yaml`).
    - Built both Bronze tables (`47` rows each) from the existing raw PDF run; verified idempotent reruns (`exists`).
  - **dbt Silver & Gold Macroeconomic Cube**:
    - Added Silver staging models `stg_gcp_county_constant.sql` and `stg_gcp_county_population.sql` with normalized crosswalk joins (`ELGEYO/MARAKWET` / `ELGEYO/ MARAKWET`).
    - Extended Gold `fact_county_gcp` (`235` rows) with `real_gcp_2016_ksh_million`, `projected_population`, same-year `gcp_per_capita_ksh`, and `real_gcp_per_capita_2016_ksh`, and `mart_county_profile` (`47` rows) with `population_2024`, `real_gcp_2020_2016_ksh_million`, `real_gcp_2024_2016_ksh_million`, `real_gcp_cagr_2020_2024_pct`, `gcp_per_capita_2024_ksh`, and `real_gcp_per_capita_2024_ksh`.
    - Added singular dbt reconciliation tests (`assert_constant_gcp_2024_reconciles_with_manifest`, `assert_projected_pop_2024_reconciles_with_manifest`, `assert_same_year_per_capita_positive`) and updated `scripts/create_synthetic_fixtures.py`.
  - **Serving DB, Go API & Leaflet UI**:
    - Added `db/migrations/005_add_macro_cube_columns.sql` extending `serving.fact_county_gcp` and updating `v_county_profile`, `v_county_spatial`, `v_county_geojson_feature`, and `v_county_geojson_collection`.
    - Updated `src/kenya_lakehouse/serving/loader.py`, Go API models/handlers (`?sort=gcp_per_capita|real_gcp|real_growth`), and Leaflet UI (`web/index.html`, `web/app.js`) with choropleth tabs for **GCP/Capita (2024)** and **Real CAGR (%)**.
- **Evidence:**
  - `make check`: 100% green across Ruff, strict Mypy, Python unit tests, synthetic `dbt-ci` (`PASS=81`), `airflow-test` (`7 passed`), and Go `api-test -race`.
  - `make dbt-build` on real data lakehouse: `PASS=81 WARN=0 ERROR=0`.
  - `make test-integration`: `9 passed` against live PostgreSQL/PostGIS (`serving.fact_county_gcp`: 235 rows; Nairobi 2024 `gcp_per_capita_2024_ksh = 850,332`, matching KNBS Annexe IV exactly).
  - `make api-test`: `11 passed` live with `-race`.
- **Decisions:**
  - **Deferred Annexes I–III (Sectoral GVA 2022–2024):** Probing `2025-Gross-County-Product.pdf` with both `pdfplumber` and `pypdfium2` confirmed clipped/missing digits in the published KNBS PDF cells on 4 county rows (`MOMBASA` 2024 `-100,000`, `MACHAKOS` 2024 `-9,999`, `KIAMBU` 2022 `-200,002`, `NAIROBI CITY` 2022 `-1,305,775`). Per repo contract standards, Annexes I–III are deferred rather than loosening reconciliation tolerances or storing corrupted figures.
  - **Same-Year Per Capita Only:** Same-year `gcp_per_capita_ksh` is computed strictly against Table 1 projected annual population (`2020–2024`), eliminating any cross-year mismatch with 2019 census counts.

---

### Milestone 16: Spatial & Statistical Benchmarking Mart + Comparator UI (P2)

- **Done:**
  - **dbt Gold Benchmarking Mart (`mart_county_benchmarks`)**:
    - Added `dbt/models/gold/mart_county_benchmarks.sql` materializing 47-county national GVA/population shares, nominal YoY (`2023–2024`) and CAGR (`2020–2024`), 47-county national medians via `PERCENTILE_CONT(0.5)`, percentage/percentage-point deltas vs. national medians, and deterministic `1..47` national ranks.
    - Added schema tests in `dbt/models/gold/_gold.yml` and singular reconciliation test `dbt/tests/assert_benchmark_shares_sum_to_100.sql`.
    - Added data dictionary `docs/data-dictionary/mart_county_benchmarks.md`.
  - **PostgreSQL Serving & PostGIS Neighbor Benchmarking (`v_county_benchmarks`)**:
    - Added `db/migrations/006_add_county_benchmarking_views.sql` creating `serving.mart_county_benchmarks` and `serving.v_county_benchmarks`, joining Gold benchmarks against PostGIS `serving.v_county_neighbors` (`ST_Touches`) to compute each county's bordering-peer median GCP per capita, real CAGR median, and peer deltas.
    - Updated `src/kenya_lakehouse/serving/loader.py` to atomically load `mart_county_benchmarks` (`47` rows).
  - **Go Serving API (`/api/v1/counties/compare`)**:
    - Extended `CountyDetail` with `benchmarks` and added `GET /api/v1/counties/compare?isos=...` (validating 2–8 unique `KE-XX` ISOs, returning `400` on invalid params, `404` on unknown ISOs, and ordered peer metrics + national medians).
    - Added `TestCompareCounties_Valid` and `TestCompareCounties_InvalidAndNotFound` in `services/api/internal/handler/handler_test.go`.
  - **Leaflet Comparator UI (`web/`)**:
    - Added **Compare** modal/panel (`#compare-panel`) with multi-county selection, Lake Region & Urban Hub presets, and **"Compare Peers"** shortcut from any county's `ST_Touches` neighbor section, plus National/Neighbor median deltas inside the inspector drawer.
- **Evidence:**
  - `make dbt-build` & `make check`: `PASS=98` in dbt (12 external models, 86 data tests), `123` Python unit tests, `7` Airflow tests, Ruff & strict Mypy clean.
  - `make test-integration`: `9 passed` (`serving.mart_county_benchmarks`: 47 rows; Nairobi `27.43%` national share, `3` border neighbors, positive peer delta).
  - `make api-test`: `13 passed` live against PostGIS with `-race` (11 handler tests + 2 config tests).
- **Decisions:**
  - **Medians (`PERCENTILE_CONT(0.5)`) Alongside Shares:** National medians prevent Nairobi (`27.43%` of national GCP, `+301.59%` above median per capita) from skewing peer comparisons.
  - **`ROW_NUMBER()` Tie-Breaker on Ranks:** Deterministic `ORDER BY metric DESC, county_iso ASC` guarantees unique `1..47` ranks across both real data and synthetic CI fixtures.

---

## Open Items / Next Steps

1. **M17 (P3 — Multi-Edition Revision Audit):**
   - Manually ingest `2024-Gross-County-Product.pdf`, key overlapping years by `(county_iso, year, edition_year)` in Silver, and add `fact_gcp_revision_audit` in Gold.
2. **Optional M18 (P4 — Welfare & Socio-Economic Overlay) & Packaging:**
   - Poverty/inclusion overlay (`The-Kenya-Poverty-Report-2022.pdf` or GCP 2025 Tables 3/4/6/7), multi-stage Dockerfile for Go API + web map, and README architecture diagrams.
