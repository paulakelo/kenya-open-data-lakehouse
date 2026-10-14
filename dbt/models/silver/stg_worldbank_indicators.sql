{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/silver/stg_worldbank_indicators.parquet'
) }}

WITH wb_source AS (
    {{ latest_bronze('bronze', 'worldbank_population') }}
),
ranked AS (
    SELECT
        country_iso3,
        country_name,
        indicator_id,
        indicator_name,
        CAST(year AS INTEGER) AS year,
        CAST(value AS DOUBLE) AS indicator_value,
        _source,
        _raw_run,
        ROW_NUMBER() OVER (
            PARTITION BY indicator_id, year
            ORDER BY _raw_run DESC
        ) AS row_num
    FROM wb_source
)
SELECT
    country_iso3,
    country_name,
    indicator_id,
    indicator_name,
    year,
    indicator_value,
    _source,
    _raw_run
FROM ranked
WHERE row_num = 1
