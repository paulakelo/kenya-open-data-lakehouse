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
        MAX(CASE WHEN year = 2024 THEN gcp_amount_ksh_million END) AS gcp_2024_ksh_million,
        MAX(CASE WHEN year = 2020 THEN real_gcp_2016_ksh_million END) AS real_gcp_2020_2016_ksh_million,
        MAX(CASE WHEN year = 2024 THEN real_gcp_2016_ksh_million END) AS real_gcp_2024_2016_ksh_million,
        MAX(CASE WHEN year = 2024 THEN projected_population END) AS population_2024,
        MAX(CASE WHEN year = 2024 THEN gcp_per_capita_ksh END) AS gcp_per_capita_2024_ksh,
        MAX(CASE WHEN year = 2024 THEN real_gcp_per_capita_2016_ksh END) AS real_gcp_per_capita_2024_ksh
    FROM {{ ref('fact_county_gcp') }}
    GROUP BY county_iso
)
SELECT
    d.county_iso,
    d.county_name,
    d.shape_id,
    p.population_2019,
    g.population_2024,
    g.gcp_2020_ksh_million,
    g.gcp_2021_ksh_million,
    g.gcp_2022_ksh_million,
    g.gcp_2023_ksh_million,
    g.gcp_2024_ksh_million,
    g.real_gcp_2020_2016_ksh_million,
    g.real_gcp_2024_2016_ksh_million,
    ROUND(
        (POWER(g.real_gcp_2024_2016_ksh_million::DOUBLE / NULLIF(g.real_gcp_2020_2016_ksh_million::DOUBLE, 0), 0.25) - 1.0) * 100.0,
        2
    ) AS real_gcp_cagr_2020_2024_pct,
    g.gcp_per_capita_2024_ksh,
    g.real_gcp_per_capita_2024_ksh,
    d.geometry
FROM dim d
LEFT JOIN pop p ON d.county_iso = p.county_iso
LEFT JOIN gcp g ON d.county_iso = g.county_iso
