# Data Dictionary: Gold Dimension `dim_county`

## Model Overview

- **Table Name:** `dim_county`
- **Layer:** Gold
- **Format:** Parquet (`$LAKE_ROOT/gold/dim_county.parquet`)
- **Grain:** One row per county (exactly 47 counties)
- **Primary Key:** `county_iso` (natural key: ISO 3166-2:KE code)

## Schema

| Column Name | DuckDB Type | Nullable | Primary Key | Description |
| :--- | :--- | :--- | :--- | :--- |
| `county_iso` | `VARCHAR` | No | Yes | Standard ISO 3166-2:KE county code (`KE-01` to `KE-47`). |
| `county_name` | `VARCHAR` | No | No | Canonical county name matching geoBoundaries ADM1. |
| `shape_id` | `VARCHAR` | No | No | geoBoundaries internal unique identifier. |
| `census_county_name` | `VARCHAR` | No | No | Exact source county name printed in KNBS 2019 Census. |
| `gcp_county_name` | `VARCHAR` | No | No | Exact source county name printed in KNBS GCP 2025. |
| `geometry` | `BLOB` (WKB) | No | No | Full-resolution MultiPolygon geometry boundary in WKB format (EPSG:4326). |
| `boundary_year` | `INTEGER` | No | No | Representation year of the boundary polygon (`2020`). |
| `boundary_type` | `VARCHAR` | No | No | Administrative boundary level (`ADM1`). |

## Relationships

- Referenced by `fact_county_population.county_iso`
- Referenced by `fact_county_gcp.county_iso`
- Referenced by `mart_county_profile.county_iso`
