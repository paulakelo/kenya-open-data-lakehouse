{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/gold/fact_county_gcp.parquet'
) }}

WITH nom AS (
    SELECT * FROM {{ ref('stg_gcp_county') }}
),
const AS (
    SELECT
        county_iso,
        year,
        real_gcp_2016_ksh_million
    FROM {{ ref('stg_gcp_county_constant') }}
),
pop AS (
    SELECT
        county_iso,
        year,
        projected_population
    FROM {{ ref('stg_gcp_county_population') }}
)
SELECT
    nom.county_iso,
    nom.year,
    nom.gcp_amount_ksh_million,
    const.real_gcp_2016_ksh_million,
    pop.projected_population,
    CAST(
        ROUND(nom.gcp_amount_ksh_million * 1000000.0 / NULLIF(pop.projected_population, 0))
        AS BIGINT
    ) AS gcp_per_capita_ksh,
    CAST(
        ROUND(const.real_gcp_2016_ksh_million * 1000000.0 / NULLIF(pop.projected_population, 0))
        AS BIGINT
    ) AS real_gcp_per_capita_2016_ksh,
    nom.units,
    nom.price_basis,
    nom._source,
    nom._raw_run
FROM nom
INNER JOIN const
    ON nom.county_iso = const.county_iso
   AND nom.year = const.year
INNER JOIN pop
    ON nom.county_iso = pop.county_iso
   AND nom.year = pop.year
