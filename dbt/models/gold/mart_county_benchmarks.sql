{{ config(
    location=env_var('LAKE_ROOT', 'data') ~ '/gold/mart_county_benchmarks.parquet'
) }}

WITH base AS (
    SELECT
        p.county_iso,
        p.county_name,
        p.population_2019,
        p.population_2024,
        p.gcp_2020_ksh_million,
        p.gcp_2023_ksh_million,
        p.gcp_2024_ksh_million,
        p.real_gcp_2020_2016_ksh_million,
        p.real_gcp_2024_2016_ksh_million,
        p.real_gcp_cagr_2020_2024_pct,
        p.gcp_per_capita_2024_ksh,
        p.real_gcp_per_capita_2024_ksh
    FROM {{ ref('mart_county_profile') }} p
),
national_stats AS (
    SELECT
        SUM(gcp_2024_ksh_million) AS national_gcp_2024_ksh_million,
        SUM(population_2024) AS national_population_2024,
        CAST(ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY gcp_2024_ksh_million)) AS BIGINT)
            AS national_median_gcp_2024_ksh_million,
        CAST(ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY gcp_per_capita_2024_ksh)) AS BIGINT)
            AS national_median_gcp_per_capita_2024_ksh,
        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY real_gcp_cagr_2020_2024_pct), 2)
            AS national_median_real_gcp_cagr_pct
    FROM base
)
SELECT
    b.county_iso,
    b.county_name,
    b.population_2024,
    b.gcp_2024_ksh_million,
    b.real_gcp_2024_2016_ksh_million,
    b.gcp_per_capita_2024_ksh,
    b.real_gcp_per_capita_2024_ksh,
    b.real_gcp_cagr_2020_2024_pct,
    ROUND(
        (b.gcp_2024_ksh_million::DOUBLE / NULLIF(b.gcp_2023_ksh_million::DOUBLE, 0) - 1.0) * 100.0,
        2
    ) AS nominal_gcp_yoy_2023_2024_pct,
    ROUND(
        (POWER(b.gcp_2024_ksh_million::DOUBLE / NULLIF(b.gcp_2020_ksh_million::DOUBLE, 0), 0.25) - 1.0) * 100.0,
        2
    ) AS nominal_gcp_cagr_2020_2024_pct,
    ROUND(
        b.gcp_2024_ksh_million * 100.0 / NULLIF(n.national_gcp_2024_ksh_million, 0),
        2
    ) AS national_gcp_2024_share_pct,
    ROUND(
        b.population_2024 * 100.0 / NULLIF(n.national_population_2024, 0),
        2
    ) AS national_pop_2024_share_pct,
    n.national_median_gcp_2024_ksh_million,
    n.national_median_gcp_per_capita_2024_ksh,
    n.national_median_real_gcp_cagr_pct,
    ROUND(
        (b.gcp_per_capita_2024_ksh::DOUBLE / NULLIF(n.national_median_gcp_per_capita_2024_ksh::DOUBLE, 0) - 1.0) * 100.0,
        2
    ) AS pct_vs_national_median_gcp_per_capita,
    ROUND(
        b.real_gcp_cagr_2020_2024_pct - n.national_median_real_gcp_cagr_pct,
        2
    ) AS pp_vs_national_median_real_cagr,
    CAST(ROW_NUMBER() OVER (ORDER BY b.gcp_2024_ksh_million DESC, b.county_iso ASC) AS INTEGER) AS rank_gcp_2024,
    CAST(ROW_NUMBER() OVER (ORDER BY b.gcp_per_capita_2024_ksh DESC, b.county_iso ASC) AS INTEGER) AS rank_gcp_per_capita_2024,
    CAST(ROW_NUMBER() OVER (ORDER BY b.real_gcp_cagr_2020_2024_pct DESC, b.county_iso ASC) AS INTEGER) AS rank_real_gcp_cagr,
    CAST(ROW_NUMBER() OVER (ORDER BY b.population_2024 DESC, b.county_iso ASC) AS INTEGER) AS rank_population_2024
FROM base b
CROSS JOIN national_stats n
