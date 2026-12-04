# Data Dictionary: Gold Analytical Mart `mart_county_profile`

## Model Overview

- **Table Name:** `mart_county_profile`
- **Layer:** Gold
- **Format:** Parquet (`$LAKE_ROOT/gold/mart_county_profile.parquet`)
- **Grain:** One row per county (exactly 47 counties)
- **Primary Key:** `county_iso`

## Schema

| Column Name | DuckDB Type | Nullable | Primary Key | Description |
| :--- | :--- | :--- | :--- | :--- |
| `county_iso` | `VARCHAR` | No | Yes | Standard ISO 3166-2:KE county code (`KE-01` to `KE-47`). |
| `county_name` | `VARCHAR` | No | No | Canonical county name matching geoBoundaries ADM1. |
| `shape_id` | `VARCHAR` | No | No | geoBoundaries internal unique identifier. |
| `population_2019` | `BIGINT` | No | No | Enumerated county population from 2019 Census. |
| `population_2024` | `BIGINT` | No | No | Projected 2024 county population from KNBS GCP 2025 Table 1. |
| `gcp_2020_ksh_million` | `BIGINT` | No | No | 2020 nominal GCP in KSh Million. |
| `gcp_2021_ksh_million` | `BIGINT` | No | No | 2021 nominal GCP in KSh Million. |
| `gcp_2022_ksh_million` | `BIGINT` | No | No | 2022 nominal GCP in KSh Million. |
| `gcp_2023_ksh_million` | `BIGINT` | No | No | 2023 nominal GCP in KSh Million. |
| `gcp_2024_ksh_million` | `BIGINT` | No | No | 2024 nominal GCP in KSh Million. |
| `real_gcp_2020_2016_ksh_million` | `BIGINT` | No | No | 2020 real GCP in KSh Million at constant 2016 prices. |
| `real_gcp_2024_2016_ksh_million` | `BIGINT` | No | No | 2024 real GCP in KSh Million at constant 2016 prices. |
| `real_gcp_cagr_2020_2024_pct` | `DOUBLE` | No | No | Compound annual real GCP growth rate (2020–2024, %). |
| `gcp_per_capita_2024_ksh` | `BIGINT` | No | No | Same-year 2024 nominal GCP per capita in KSh. |
| `real_gcp_per_capita_2024_ksh` | `BIGINT` | No | No | Same-year 2024 real GCP per capita in constant 2016 KSh. |
| `geometry` | `BLOB` (WKB) | No | No | Full-resolution MultiPolygon geometry in WKB format. |

## Important Design Note on Temporal Modeling

Columns explicitly carry their year of measurement (e.g. `population_2019`, `population_2024`, `gcp_2024_ksh_million`). Per project standards, per-capita metrics (`gcp_per_capita_2024_ksh`, `real_gcp_per_capita_2024_ksh`) are computed strictly using same-year projected population rather than blending 2024 output with 2019 census population.
