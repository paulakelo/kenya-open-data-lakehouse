-- Fails if total population in fact_county_population does not equal printed national total
SELECT sum(total_population) AS computed_total
FROM {{ ref('fact_county_population') }}
HAVING sum(total_population) != 47564296
