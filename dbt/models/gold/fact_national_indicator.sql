{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/gold/fact_national_indicator.parquet'
) }}

SELECT
    country_iso3,
    country_name,
    indicator_id,
    indicator_name,
    year,
    indicator_value,
    _source,
    _raw_run
FROM {{ ref('stg_worldbank_indicators') }}
WHERE indicator_value IS NOT NULL
