# Data Dictionary: Gold Fact `fact_national_indicator`

## Model Overview

- **Table Name:** `fact_national_indicator`
- **Layer:** Gold
- **Format:** Parquet (`$LAKE_ROOT/gold/fact_national_indicator.parquet`)
- **Grain:** One row per country, indicator, and year
- **Primary Key:** `(country_iso3, indicator_id, year)`

## Schema

| Column Name | DuckDB Type | Nullable | Primary Key | Description |
| :--- | :--- | :--- | :--- | :--- |
| `country_iso3` | `VARCHAR` | No | Yes | Country ISO 3166-1 alpha-3 code (`KEN`). |
| `country_name` | `VARCHAR` | No | No | Country name (`Kenya`). |
| `indicator_id` | `VARCHAR` | No | Yes | World Bank indicator series ID (e.g. `SP.POP.TOTL`, `SP.POP.GROW`). |
| `indicator_name` | `VARCHAR` | No | No | Official series name. |
| `year` | `INTEGER` | No | Yes | Observation calendar year. |
| `indicator_value` | `DOUBLE` | No | No | Non-null numeric value of the metric. |
| `_source` | `VARCHAR` | No | No | Source authority (`worldbank`). |
| `_raw_run` | `VARCHAR` | No | No | Raw run identifier timestamp. |
