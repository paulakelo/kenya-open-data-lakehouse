# Data Dictionary: Census County Population (2019 Volume I)

## Dataset Overview

- **Dataset Identifier:** `knbs_census2019_vol1`
- **Source:** Kenya National Bureau of Statistics (KNBS)
- **Source Document:** 2019 Kenya Population and Housing Census Volume I: Population by County and Sub-County (Table 2.2)
- **Grain:** One row per county (47 counties total)

## Columns

| Column Name | Arrow Type | Nullable | Primary Key | Description |
| :--- | :--- | :--- | :--- | :--- |
| `county_name` | `string` | No | Yes | Name of the county as enumerated by KNBS (exact raw spelling). |
| `male` | `int32` | No | No | Number of enumerated male individuals. |
| `female` | `int32` | No | No | Number of enumerated female individuals. |
| `intersex` | `int32` | No | No | Number of enumerated intersex individuals. |
| `total` | `int32` | No | No | Total enumerated population (`male + female + intersex`). |

## Lineage & Provenance Columns

| Column Name | Arrow Type | Description |
| :--- | :--- | :--- |
| `_source` | `string` | Source authority (`knbs`). |
| `_dataset` | `string` | Dataset name (`knbs_census2019_vol1`). |
| `_raw_run` | `string` | Raw ingestion run timestamp identifier (`YYYYMMDDTHHMMSSZ`). |
| `_raw_file` | `string` | Source filename within raw directory (`2019-census-volume-1.pdf`). |
| `_raw_page` | `int32` | 1-indexed source PDF page number where table was extracted (`17`). |
| `_raw_row` | `int32` | 0-indexed line index of county entry within Table 2.2. |
| `_raw_sha256` | `string` | SHA-256 integrity hash of source PDF. |
| `_retrieved_at` | `timestamp[us, UTC]` | Timestamp when raw PDF was ingested into lakehouse. |
| `_source_last_updated` | `date32` | null (PDF has no machine-readable update timestamp). |
| `_pipeline_version` | `string` | Package version of `kenya-lakehouse`. |
| `_git_sha` | `string` | Git commit hash at build time. |

## Caveats & Notes

1. **Enumerated vs Conventional Household Population:**
   This table reflects total enumerated population (all individuals enumerated within county boundaries, including institutional populations such as schools, prisons, hospitals, outdoor sleepers). It differs from Table 2.3 (household population), which totals 47,213,282.
2. **Reconciliation:**
   The sum of all 47 counties equals the national total:
   - Male: 23,548,056
   - Female: 24,014,716
   - Intersex: 1,524
   - Total: 47,564,296
3. **County Naming:**
   Bronze preserves the raw names printed by KNBS without alterations (e.g. `Elgeyo/Marakwet`, `Nairobi City`, `Taita/Taveta`, `Tharaka-Nithi`).
