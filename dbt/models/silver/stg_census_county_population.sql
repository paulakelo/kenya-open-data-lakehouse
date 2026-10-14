{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/silver/stg_census_county_population.parquet'
) }}

WITH census_source AS (
    {{ latest_bronze('bronze', 'knbs_census2019_vol1') }}
),
crosswalk AS (
    SELECT * FROM {{ source('silver', 'county_crosswalk') }}
),
joined AS (
    SELECT
        cw.county_iso,
        cw.canonical_name AS canonical_county_name,
        c.county_name AS census_county_name,
        2019 AS census_year,
        c.male::BIGINT AS male_population,
        c.female::BIGINT AS female_population,
        c.intersex::BIGINT AS intersex_population,
        c.total::BIGINT AS total_population,
        c._source,
        c._raw_run,
        ROW_NUMBER() OVER (PARTITION BY cw.county_iso ORDER BY c._raw_run DESC) AS row_num
    FROM census_source c
    INNER JOIN crosswalk cw
        ON c.county_name = cw.census_county_name
)
SELECT
    county_iso,
    canonical_county_name,
    census_county_name,
    census_year,
    male_population,
    female_population,
    intersex_population,
    total_population,
    _source,
    _raw_run
FROM joined
WHERE row_num = 1
