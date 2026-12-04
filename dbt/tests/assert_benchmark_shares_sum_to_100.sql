-- Fails if county national GCP or population shares do not sum to 100% (+/-0.5 rounding across 47 counties)
SELECT
    sum(national_gcp_2024_share_pct) AS total_gcp_share_pct,
    sum(national_pop_2024_share_pct) AS total_pop_share_pct
FROM {{ ref('mart_county_benchmarks') }}
HAVING abs(sum(national_gcp_2024_share_pct) - 100.0) > 0.5
    OR abs(sum(national_pop_2024_share_pct) - 100.0) > 0.5
