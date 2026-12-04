# Data Dictionary: Gold Analytical Mart `mart_county_benchmarks`

## Model Overview

- **Table Name:** `mart_county_benchmarks`
- **Layer:** Gold
- **Format:** Parquet (`$LAKE_ROOT/gold/mart_county_benchmarks.parquet`)
- **Grain:** One row per county (47 counties)
- **Primary Key:** `county_iso`

## Schema

| Column Name | DuckDB Type | Nullable | Primary Key | Description |
| :--- | :--- | :--- | :--- | :--- |
| `county_iso` | `VARCHAR` | No | Yes (FK) | ISO 3166-2:KE county code (`KE-01` to `KE-47`). |
| `county_name` | `VARCHAR` | No | No | Canonical county name matching `dim_county`. |
| `population_2024` | `BIGINT` | No | No | Projected 2024 county population. |
| `gcp_2024_ksh_million` | `BIGINT` | No | No | 2024 nominal GCP in KSh Million. |
| `real_gcp_2024_2016_ksh_million` | `BIGINT` | No | No | 2024 real GCP at constant 2016 prices in KSh Million. |
| `gcp_per_capita_2024_ksh` | `BIGINT` | No | No | Same-year 2024 nominal GCP per capita in KSh. |
| `real_gcp_per_capita_2024_ksh` | `BIGINT` | No | No | Same-year 2024 real GCP per capita in constant 2016 KSh. |
| `real_gcp_cagr_2020_2024_pct` | `DOUBLE` | No | No | Real GCP compound annual growth rate (2020–2024, %). |
| `nominal_gcp_yoy_2023_2024_pct` | `DOUBLE` | No | No | Nominal GCP year-over-year growth from 2023 to 2024 (%). |
| `nominal_gcp_cagr_2020_2024_pct` | `DOUBLE` | No | No | Nominal GCP compound annual growth rate (2020–2024, %). |
| `national_gcp_2024_share_pct` | `DOUBLE` | No | No | County percentage share of 2024 national nominal GCP. |
| `national_pop_2024_share_pct` | `DOUBLE` | No | No | County percentage share of 2024 national projected population. |
| `national_median_gcp_2024_ksh_million` | `BIGINT` | No | No | 47-county national median of 2024 nominal GCP. |
| `national_median_gcp_per_capita_2024_ksh` | `BIGINT` | No | No | 47-county national median of 2024 nominal GCP per capita. |
| `national_median_real_gcp_cagr_pct` | `DOUBLE` | No | No | 47-county national median of 2020–2024 real GCP CAGR (%). |
| `pct_vs_national_median_gcp_per_capita` | `DOUBLE` | No | No | Percentage delta of county 2024 GCP per capita vs. national median. |
| `pp_vs_national_median_real_cagr` | `DOUBLE` | No | No | Percentage-point delta of county real CAGR vs. national median. |
| `rank_gcp_2024` | `INTEGER` | No | No | National rank (`1` = highest) by 2024 nominal GCP. |
| `rank_gcp_per_capita_2024` | `INTEGER` | No | No | National rank (`1` = highest) by 2024 GCP per capita. |
| `rank_real_gcp_cagr` | `INTEGER` | No | No | National rank (`1` = highest) by 2020–2024 real GCP CAGR. |
| `rank_population_2024` | `INTEGER` | No | No | National rank (`1` = highest) by 2024 projected population. |
