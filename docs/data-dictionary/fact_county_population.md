# Data Dictionary: Gold Fact `fact_county_population`

## Model Overview

- **Table Name:** `fact_county_population`
- **Layer:** Gold
- **Format:** Parquet (`$LAKE_ROOT/gold/fact_county_population.parquet`)
- **Grain:** One row per county (47 rows)
- **Primary Key:** `county_iso` (Foreign Key referencing `dim_county.county_iso`)

## Schema

| Column Name | DuckDB Type | Nullable | Primary Key | Description |
| :--- | :--- | :--- | :--- | :--- |
| `county_iso` | `VARCHAR` | No | Yes (FK) | Foreign key referencing `dim_county.county_iso`. |
| `census_year` | `INTEGER` | No | No | Census enumeration year (`2019`). |
| `male_population` | `BIGINT` | No | No | Total enumerated male population. |
| `female_population` | `BIGINT` | No | No | Total enumerated female population. |
| `intersex_population` | `BIGINT` | No | No | Total enumerated intersex population. |
| `total_population` | `BIGINT` | No | No | Total enumerated population (`male + female + intersex`). |
| `_source` | `VARCHAR` | No | No | Ingestion source authority (`knbs`). |
| `_raw_run` | `VARCHAR` | No | No | Raw run identifier timestamp. |

## Reconciliation

- The national population sum across all 47 counties exactly matches the KNBS printed total: `47,564,296`.
