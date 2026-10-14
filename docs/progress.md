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
| **M7: Gross County Product (GCP) 2025 Raw & Bronze** | Pending | KNBS GCP 2025 manual ingestion + bronze transformation | Upcoming |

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

## Open Items / Next Steps

1. **Milestone 7 Prerequisites:**
   - Ingest KNBS Gross County Product (GCP) 2025 report manually via M5 manual ingestion.
   - Probe the GCP report PDF structure for county economic indicators.
   - Implement GCP Bronze layer and data contracts.
