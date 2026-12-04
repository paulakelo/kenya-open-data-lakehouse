-- Fails if any county-year in fact_county_gcp has non-positive macro cube metrics
SELECT
    county_iso,
    year
FROM {{ ref('fact_county_gcp') }}
WHERE real_gcp_2016_ksh_million <= 0
   OR projected_population <= 0
   OR gcp_per_capita_ksh <= 0
   OR real_gcp_per_capita_2016_ksh <= 0
