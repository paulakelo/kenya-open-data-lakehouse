CREATE OR REPLACE VIEW serving.v_county_profile AS
SELECT
    d.county_iso,
    d.county_name,
    p.census_year AS population_census_year,
    p.total_population AS population_2019,
    p.male_population,
    p.female_population,
    p.intersex_population,
    g20.gcp_amount_ksh_million AS gcp_2020_ksh_million,
    g21.gcp_amount_ksh_million AS gcp_2021_ksh_million,
    g22.gcp_amount_ksh_million AS gcp_2022_ksh_million,
    g23.gcp_amount_ksh_million AS gcp_2023_ksh_million,
    g24.gcp_amount_ksh_million AS gcp_2024_ksh_million
FROM serving.dim_county d
LEFT JOIN serving.fact_county_population p ON d.county_iso = p.county_iso
LEFT JOIN serving.fact_county_gcp g20 ON d.county_iso = g20.county_iso AND g20.year = 2020
LEFT JOIN serving.fact_county_gcp g21 ON d.county_iso = g21.county_iso AND g21.year = 2021
LEFT JOIN serving.fact_county_gcp g22 ON d.county_iso = g22.county_iso AND g22.year = 2022
LEFT JOIN serving.fact_county_gcp g23 ON d.county_iso = g23.county_iso AND g23.year = 2023
LEFT JOIN serving.fact_county_gcp g24 ON d.county_iso = g24.county_iso AND g24.year = 2024;

GRANT SELECT ON serving.v_county_profile TO lakehouse_reader;
GRANT SELECT ON serving.v_county_profile TO lakehouse_loader;
