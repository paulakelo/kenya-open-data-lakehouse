# Data Dictionary: Gold Fact `fact_county_gcp`

## Model Overview

- **Table Name:** `fact_county_gcp`
- **Layer:** Gold
- **Format:** Parquet (`$LAKE_ROOT/gold/fact_county_gcp.parquet`)
- **Grain:** One row per county per year (47 counties x 5 years = 235 rows)
- **Primary Key:** `(county_iso, year)`

## Schema

| Column Name | DuckDB Type | Nullable | Primary Key | Description |
| :--- | :--- | :--- | :--- | :--- |
| `county_iso` | `VARCHAR` | No | Yes (FK) | Foreign key referencing `dim_county.county_iso`. |
| `year` | `INTEGER` | No | Yes | Calendar observation year (`2020` to `2024`). |
| `gcp_amount_ksh_million` | `BIGINT` | No | No | Nominal Gross County Product in KSh Million. |
| `real_gcp_2016_ksh_million` | `BIGINT` | No | No | Real Gross County Product in KSh Million at constant 2016 prices (Table 10). |
| `projected_population` | `BIGINT` | No | No | Same-year projected county population from KNBS GCP 2025 Table 1. |
| `gcp_per_capita_ksh` | `BIGINT` | No | No | Same-year nominal GCP per capita in KSh (`gcp_amount_ksh_million * 1e6 / projected_population`). |
| `real_gcp_per_capita_2016_ksh` | `BIGINT` | No | No | Same-year real GCP per capita in 2016 constant KSh. |
| `units` | `VARCHAR` | No | No | Currency and scaling units (`KSh Million`). |
| `price_basis` | `VARCHAR` | No | No | Valuation methodology (`current`). |
| `_source` | `VARCHAR` | No | No | Ingestion source authority (`knbs`). |
| `_raw_run` | `VARCHAR` | No | No | Raw run identifier timestamp. |

## Reconciliation

- The sum of 2024 nominal county values equals `14,968,095` KSh Million, matching the printed Table 8 total `14,968,094` within $\pm 2$ KSh Million.
- The sum of 2024 constant-2016 county values equals `9,990,767` KSh Million, matching the printed Table 10 total `9,990,769` within $\pm 3$ KSh Million.
- The sum of 2024 projected county populations equals `52,428,273`, matching the printed Table 1 `KENYA` total `52,428,273` (`diff = 0`).
