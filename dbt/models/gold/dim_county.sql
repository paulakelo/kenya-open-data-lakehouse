{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/gold/dim_county.parquet'
) }}

WITH geo AS (
    SELECT * FROM {{ ref('stg_geoboundaries_county') }}
),
cw AS (
    SELECT * FROM {{ source('silver', 'county_crosswalk') }}
)
SELECT
    g.county_iso,
    g.canonical_county_name AS county_name,
    g.shape_id,
    cw.census_county_name,
    cw.gcp_county_name,
    g.geometry,
    g.boundary_year,
    g.boundary_type
FROM geo g
INNER JOIN cw
    ON g.county_iso = cw.county_iso
