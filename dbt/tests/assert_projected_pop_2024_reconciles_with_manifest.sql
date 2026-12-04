-- Fails if sum of 2024 projected county population differs from Table 1 KENYA total (52,428,273) beyond rounding tolerance (+/-3)
SELECT sum(projected_population) AS computed_projected_pop_2024
FROM {{ ref('fact_county_gcp') }}
WHERE year = 2024
HAVING abs(sum(projected_population) - 52428273) > 3
