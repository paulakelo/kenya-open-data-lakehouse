{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/silver/stg_geoboundaries_county.parquet'
) }}

WITH source AS (
    {{ latest_bronze('bronze', 'geoboundaries_kenya_adm1') }}
),
ranked AS (
    SELECT
        shape_iso AS county_iso,
        shape_name AS canonical_county_name,
        shape_id,
        geometry,
        2020 AS boundary_year,
        shape_type AS boundary_type,
        _source,
        _raw_run,
        ROW_NUMBER() OVER (PARTITION BY shape_iso ORDER BY _raw_run DESC) AS row_num
    FROM source
)
SELECT
    county_iso,
    canonical_county_name,
    shape_id,
    geometry,
    boundary_year,
    boundary_type,
    _source,
    _raw_run
FROM ranked
WHERE row_num = 1
