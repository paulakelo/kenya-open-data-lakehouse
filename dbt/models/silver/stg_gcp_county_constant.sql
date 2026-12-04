{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/silver/stg_gcp_county_constant.parquet'
) }}

WITH gcp_source AS (
    {{ latest_bronze('bronze', 'knbs_gcp2025_constant') }}
),
crosswalk AS (
    SELECT * FROM {{ source('silver', 'county_crosswalk') }}
),
joined AS (
    SELECT
        cw.county_iso,
        cw.canonical_name AS canonical_county_name,
        g.county_name AS gcp_county_name,
        g.gcp_2020,
        g.gcp_2021,
        g.gcp_2022,
        g.gcp_2023,
        g.gcp_2024,
        g._source,
        g._raw_run
    FROM gcp_source g
    INNER JOIN crosswalk cw
        ON regexp_replace(lower(g.county_name), '[^a-z0-9]', '', 'g')
         = regexp_replace(lower(cw.gcp_county_name), '[^a-z0-9]', '', 'g')
),
unpivoted AS (
    UNPIVOT joined
    ON gcp_2020, gcp_2021, gcp_2022, gcp_2023, gcp_2024
    INTO
        NAME year_col
        VALUE real_gcp_2016_ksh_million
),
ranked AS (
    SELECT
        county_iso,
        canonical_county_name,
        gcp_county_name,
        CAST(SUBSTRING(year_col, 5) AS INTEGER) AS year,
        CAST(real_gcp_2016_ksh_million AS BIGINT) AS real_gcp_2016_ksh_million,
        'KSh Million' AS units,
        'constant_2016' AS price_basis,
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
    real_gcp_2016_ksh_million,
    units,
    price_basis,
    _source,
    _raw_run
FROM ranked
WHERE row_num = 1
