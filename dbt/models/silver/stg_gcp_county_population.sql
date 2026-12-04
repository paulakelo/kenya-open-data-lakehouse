{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/silver/stg_gcp_county_population.parquet'
) }}

WITH pop_source AS (
    {{ latest_bronze('bronze', 'knbs_gcp2025_population') }}
),
crosswalk AS (
    SELECT * FROM {{ source('silver', 'county_crosswalk') }}
),
joined AS (
    SELECT
        cw.county_iso,
        cw.canonical_name AS canonical_county_name,
        p.county_name AS gcp_county_name,
        CAST(p.pop_2019 AS BIGINT) AS census_2019_population,
        CAST(p.land_area_sq_km AS DOUBLE) AS knbs_land_area_sq_km,
        p.pop_2020,
        p.pop_2021,
        p.pop_2022,
        p.pop_2023,
        p.pop_2024,
        p._source,
        p._raw_run
    FROM pop_source p
    INNER JOIN crosswalk cw
        ON regexp_replace(lower(p.county_name), '[^a-z0-9]', '', 'g')
         = regexp_replace(lower(cw.gcp_county_name), '[^a-z0-9]', '', 'g')
),
unpivoted AS (
    UNPIVOT joined
    ON pop_2020, pop_2021, pop_2022, pop_2023, pop_2024
    INTO
        NAME year_col
        VALUE projected_population
),
ranked AS (
    SELECT
        county_iso,
        canonical_county_name,
        gcp_county_name,
        CAST(SUBSTRING(year_col, 5) AS INTEGER) AS year,
        CAST(projected_population AS BIGINT) AS projected_population,
        census_2019_population,
        knbs_land_area_sq_km,
        _source,
        _raw_run,
        ROW_NUMBER() OVER (
            PARTITION BY county_iso, CAST(SUBSTRING(year_col, 5) AS INTEGER)
            ORDER BY _raw_run DESC
        ) AS row_num
    FROM unpivoted
)
SELECT
    county_iso,
    canonical_county_name,
    gcp_county_name,
    year,
    projected_population,
    census_2019_population,
    knbs_land_area_sq_km,
    _source,
    _raw_run
FROM ranked
WHERE row_num = 1
