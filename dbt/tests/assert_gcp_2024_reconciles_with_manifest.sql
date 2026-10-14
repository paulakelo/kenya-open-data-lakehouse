-- Fails if sum of 2024 county GCP differs from printed total (14,968,094) beyond rounding tolerance (+/-2)
SELECT sum(gcp_amount_ksh_million) AS computed_gcp_2024
FROM {{ ref('fact_county_gcp') }}
WHERE year = 2024
HAVING abs(sum(gcp_amount_ksh_million) - 14968094) > 2

