-- Milestone 16 (P2): County Benchmarking Table & PostGIS Border-Neighbor Benchmark View

-- 1. Create serving.mart_county_benchmarks loaded from Gold mart_county_benchmarks.parquet
CREATE TABLE IF NOT EXISTS serving.mart_county_benchmarks (
    county_iso VARCHAR(10) PRIMARY KEY REFERENCES serving.dim_county(county_iso) ON DELETE CASCADE,
    county_name VARCHAR(100) NOT NULL UNIQUE,
    population_2024 BIGINT NOT NULL CHECK (population_2024 > 0),
    gcp_2024_ksh_million BIGINT NOT NULL CHECK (gcp_2024_ksh_million > 0),
    real_gcp_2024_2016_ksh_million BIGINT NOT NULL CHECK (real_gcp_2024_2016_ksh_million > 0),
    gcp_per_capita_2024_ksh BIGINT NOT NULL CHECK (gcp_per_capita_2024_ksh > 0),
    real_gcp_per_capita_2024_ksh BIGINT NOT NULL CHECK (real_gcp_per_capita_2024_ksh > 0),
    real_gcp_cagr_2020_2024_pct DOUBLE PRECISION NOT NULL,
    nominal_gcp_yoy_2023_2024_pct DOUBLE PRECISION NOT NULL,
    nominal_gcp_cagr_2020_2024_pct DOUBLE PRECISION NOT NULL,
    national_gcp_2024_share_pct DOUBLE PRECISION NOT NULL,
    national_pop_2024_share_pct DOUBLE PRECISION NOT NULL,
    national_median_gcp_2024_ksh_million BIGINT NOT NULL,
    national_median_gcp_per_capita_2024_ksh BIGINT NOT NULL,
    national_median_real_gcp_cagr_pct DOUBLE PRECISION NOT NULL,
    pct_vs_national_median_gcp_per_capita DOUBLE PRECISION NOT NULL,
    pp_vs_national_median_real_cagr DOUBLE PRECISION NOT NULL,
    rank_gcp_2024 INTEGER NOT NULL CHECK (rank_gcp_2024 BETWEEN 1 AND 47),
    rank_gcp_per_capita_2024 INTEGER NOT NULL CHECK (rank_gcp_per_capita_2024 BETWEEN 1 AND 47),
    rank_real_gcp_cagr INTEGER NOT NULL CHECK (rank_real_gcp_cagr BETWEEN 1 AND 47),
    rank_population_2024 INTEGER NOT NULL CHECK (rank_population_2024 BETWEEN 1 AND 47)
);

-- 2. Analytical Benchmarking View joining Gold benchmarks with PostGIS ST_Touches neighbor medians
CREATE OR REPLACE VIEW serving.v_county_benchmarks AS
WITH neighbor_agg AS (
    SELECT
        n.county_iso,
        COUNT(*)::INTEGER AS neighbor_count,
        CAST(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY nb.gcp_per_capita_2024_ksh))::numeric) AS BIGINT)
            AS neighbor_median_gcp_per_capita_2024_ksh,
        ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY nb.real_gcp_cagr_2020_2024_pct))::numeric, 2)::DOUBLE PRECISION
            AS neighbor_median_real_cagr_pct
    FROM serving.v_county_neighbors n
    JOIN serving.mart_county_benchmarks nb
        ON n.neighbor_iso = nb.county_iso
    GROUP BY n.county_iso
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
    b.nominal_gcp_yoy_2023_2024_pct,
    b.nominal_gcp_cagr_2020_2024_pct,
    b.national_gcp_2024_share_pct,
    b.national_pop_2024_share_pct,
    b.national_median_gcp_2024_ksh_million,
    b.national_median_gcp_per_capita_2024_ksh,
    b.national_median_real_gcp_cagr_pct,
    b.pct_vs_national_median_gcp_per_capita,
    b.pp_vs_national_median_real_cagr,
    b.rank_gcp_2024,
    b.rank_gcp_per_capita_2024,
    b.rank_real_gcp_cagr,
    b.rank_population_2024,
    s.area_sq_km::DOUBLE PRECISION AS area_sq_km,
    s.population_density_per_sq_km::DOUBLE PRECISION AS population_density_per_sq_km,
    COALESCE(na.neighbor_count, 0) AS neighbor_count,
    na.neighbor_median_gcp_per_capita_2024_ksh,
    (b.gcp_per_capita_2024_ksh - na.neighbor_median_gcp_per_capita_2024_ksh)
        AS delta_vs_neighbors_gcp_per_capita_ksh,
    na.neighbor_median_real_cagr_pct,
    ROUND((b.real_gcp_cagr_2020_2024_pct - na.neighbor_median_real_cagr_pct)::numeric, 2)::DOUBLE PRECISION
        AS delta_vs_neighbors_real_cagr_pp
FROM serving.mart_county_benchmarks b
JOIN serving.v_county_spatial s
    ON b.county_iso = s.county_iso
LEFT JOIN neighbor_agg na
    ON b.county_iso = na.county_iso;

-- 3. Role Permissions
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON serving.mart_county_benchmarks TO lakehouse_loader;
GRANT SELECT ON serving.mart_county_benchmarks TO lakehouse_reader;
GRANT SELECT ON serving.v_county_benchmarks TO lakehouse_reader, lakehouse_loader;
