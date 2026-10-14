-- Fails if any county in dim_county is missing from either fact table
WITH dim AS (
    SELECT county_iso FROM {{ ref('dim_county') }}
),
pop_counties AS (
    SELECT DISTINCT county_iso FROM {{ ref('fact_county_population') }}
),
gcp_counties AS (
    SELECT DISTINCT county_iso FROM {{ ref('fact_county_gcp') }}
)
SELECT d.county_iso
FROM dim d
LEFT JOIN pop_counties p ON d.county_iso = p.county_iso
LEFT JOIN gcp_counties g ON d.county_iso = g.county_iso
WHERE p.county_iso IS NULL OR g.county_iso IS NULL
