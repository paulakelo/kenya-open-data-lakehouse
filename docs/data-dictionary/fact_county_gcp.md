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
| `units` | `VARCHAR` | No | No | Currency and scaling units (`KSh Million`). |
| `price_basis` | `VARCHAR` | No | No | Valuation methodology (`current`). |
| `_source` | `VARCHAR` | No | No | Ingestion source authority (`knbs`). |
| `_raw_run` | `VARCHAR` | No | No | Raw run identifier timestamp. |

## Reconciliation

- The sum of 2024 county values equals `14,968,095` KSh Million, matching the printed national total `14,968,094` within the rounding tolerance ($\pm 2$ KSh Million) justified by independent rounding across 47 county summands.
