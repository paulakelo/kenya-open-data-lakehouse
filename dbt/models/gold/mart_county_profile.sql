{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/gold/mart_county_profile.parquet'
) }}

WITH dim AS (
    SELECT
        county_iso,
        county_name,
        shape_id,
        geometry
    FROM {{ ref('dim_county') }}
),
pop AS (
    SELECT
        county_iso,
        total_population AS population_2019
    FROM {{ ref('fact_county_population') }}
),
gcp AS (
    SELECT
        county_iso,
        MAX(CASE WHEN year = 2020 THEN gcp_amount_ksh_million END) AS gcp_2020_ksh_million,
        MAX(CASE WHEN year = 2021 THEN gcp_amount_ksh_million END) AS gcp_2021_ksh_million,
        MAX(CASE WHEN year = 2022 THEN gcp_amount_ksh_million END) AS gcp_2022_ksh_million,
        MAX(CASE WHEN year = 2023 THEN gcp_amount_ksh_million END) AS gcp_2023_ksh_million,
        MAX(CASE WHEN year = 2024 THEN gcp_amount_ksh_million END) AS gcp_2024_ksh_million
    FROM {{ ref('fact_county_gcp') }}
    GROUP BY county_iso
)
SELECT
    d.county_iso,
    d.county_name,
    d.shape_id,
    p.population_2019,
    g.gcp_2020_ksh_million,
    g.gcp_2021_ksh_million,
    g.gcp_2022_ksh_million,
    g.gcp_2023_ksh_million,
    g.gcp_2024_ksh_million,
    d.geometry
FROM dim d
LEFT JOIN pop p ON d.county_iso = p.county_iso
LEFT JOIN gcp g ON d.county_iso = g.county_iso
