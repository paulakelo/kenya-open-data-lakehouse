-- Fails if dim_county does not contain exactly 47 counties
SELECT count(*) AS county_count
FROM {{ ref('dim_county') }}
HAVING count(*) != 47
