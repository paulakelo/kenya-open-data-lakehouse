-- Fails if sum of 2024 constant-2016 county GCP differs from Table 10 total (9,990,769) beyond rounding tolerance (+/-3)
SELECT sum(real_gcp_2016_ksh_million) AS computed_real_gcp_2024
FROM {{ ref('fact_county_gcp') }}
WHERE year = 2024
HAVING abs(sum(real_gcp_2016_ksh_million) - 9990769) > 3
