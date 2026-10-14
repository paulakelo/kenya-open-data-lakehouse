# Data Dictionary: Gross County Product (GCP 2025 Edition)

## Dataset Overview

- **Dataset Identifier:** `knbs_gcp2025`
- **Source Authority:** Kenya National Bureau of Statistics (KNBS)
- **Source Document:** Gross County Product 2025 (Table 8)
- **Edition:** `2025`
- **Units:** `KSh Million`
- **Price Basis:** `Current prices` (Nominal Gross County Product)
- **Temporal Coverage:** 2020 to 2024 (5 calendar years; 2024 marked provisional)
- **Grain:** One row per county (47 counties total)

## Columns

| Column Name | Arrow Type | Nullable | Primary Key | Description |
| :--- | :--- | :--- | :--- | :--- |
| `county_name` | `string` | No | Yes | Name of the county as printed by KNBS (exact raw uppercase spelling). |
| `gcp_2020` | `int64` | No | No | Nominal Gross County Product for 2020 in KSh Million. |
| `gcp_2021` | `int64` | No | No | Nominal Gross County Product for 2021 in KSh Million. |
| `gcp_2022` | `int64` | No | No | Nominal Gross County Product for 2022 in KSh Million. |
| `gcp_2023` | `int64` | No | No | Nominal Gross County Product for 2023 in KSh Million. |
| `gcp_2024` | `int64` | No | No | Nominal Gross County Product for 2024 (provisional) in KSh Million. |

## Lineage & Provenance Columns

| Column Name | Arrow Type | Description |
| :--- | :--- | :--- |
| `_source` | `string` | Source authority (`knbs`). |
| `_dataset` | `string` | Dataset name (`knbs_gcp2025`). |
| `_raw_run` | `string` | Raw ingestion run timestamp identifier (`YYYYMMDDTHHMMSSZ`). |
| `_raw_file` | `string` | Source filename within raw directory (`2025-Gross-County-Product.pdf`). |
| `_raw_page` | `int32` | 1-indexed source PDF page number where row was extracted (32 or 33). |
| `_raw_row` | `int32` | 0-indexed line index of county entry within Table 8 (0 to 46). |
| `_raw_sha256` | `string` | SHA-256 integrity hash of source PDF. |
| `_retrieved_at` | `timestamp[us, UTC]` | Timestamp when raw PDF was ingested into lakehouse. |
| `_source_last_updated` | `date32` | null (PDF has no machine-readable update timestamp). |
| `_pipeline_version` | `string` | Package version of `kenya-lakehouse`. |
| `_git_sha` | `string` | Git commit hash at build time. |

## Caveats & Notes

1. **Nominal vs Real Economic Values:**
   This table reflects nominal economic activity at current market prices. For real economic comparisons across time unaffected by inflation, see Table 10 of the source report (constant 2016 prices).
2. **National Reconciliation & Rounding Tolerance:**
   The sum of all 47 counties reconciles against the printed national total row within a tolerance of $\pm 2$ KSh Million:
   - 2020: County Sum = 9,862,147 | Printed Total = 9,862,147 | Diff = 0
   - 2021: County Sum = 11,031,454 | Printed Total = 11,031,456 | Diff = -2
   - 2022: County Sum = 12,417,687 | Printed Total = 12,417,686 | Diff = +1
   - 2023: County Sum = 13,815,155 | Printed Total = 13,815,154 | Diff = +1
   - 2024: County Sum = 14,968,095 | Printed Total = 14,968,094 | Diff = +1
   This minor discrepancy is caused by independent rounding of 47 individual county figures to the nearest integer million from underlying economic models. A validation tolerance of $\pm 3$ KSh Million is enforced.
3. **County Naming in Bronze:**
   Bronze preserves the raw names printed by KNBS without alterations (e.g. `MOMBASA`, `ELGEYO/ MARAKWET`, `NAIROBI CITY`). Canonical alignment to administrative boundaries occurs downstream via the county crosswalk.
