{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/gold/fact_county_gcp.parquet'
) }}

SELECT
    county_iso,
    year,
    gcp_amount_ksh_million,
    units,
    price_basis,
    _source,
    _raw_run
FROM {{ ref('stg_gcp_county') }}
