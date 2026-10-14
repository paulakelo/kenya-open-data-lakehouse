{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/gold/fact_county_population.parquet'
) }}

SELECT
    county_iso,
    census_year,
    male_population,
    female_population,
    intersex_population,
    total_population,
    _source,
    _raw_run
FROM {{ ref('stg_census_county_population') }}
