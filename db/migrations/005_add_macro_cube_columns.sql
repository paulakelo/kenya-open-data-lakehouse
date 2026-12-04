-- Milestone 15: Macroeconomic Cube (Real Constant-2016 GCP, Projected Population, Same-Year Per Capita)

-- 1. Extend serving.fact_county_gcp with macro cube columns
ALTER TABLE serving.fact_county_gcp
    ADD COLUMN IF NOT EXISTS real_gcp_2016_ksh_million BIGINT CHECK (real_gcp_2016_ksh_million > 0),
    ADD COLUMN IF NOT EXISTS projected_population BIGINT CHECK (projected_population > 0),
    ADD COLUMN IF NOT EXISTS gcp_per_capita_ksh BIGINT CHECK (gcp_per_capita_ksh > 0),
    ADD COLUMN IF NOT EXISTS real_gcp_per_capita_2016_ksh BIGINT CHECK (real_gcp_per_capita_2016_ksh > 0);

-- 2. Update serving.v_county_profile with macro cube columns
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
    g24.gcp_amount_ksh_million AS gcp_2024_ksh_million,
    g24.projected_population AS population_2024,
    g20.real_gcp_2016_ksh_million AS real_gcp_2020_2016_ksh_million,
    g24.real_gcp_2016_ksh_million AS real_gcp_2024_2016_ksh_million,
    ROUND(
        ((POWER(
            g24.real_gcp_2016_ksh_million::DOUBLE PRECISION / NULLIF(g20.real_gcp_2016_ksh_million::DOUBLE PRECISION, 0),
            0.25
        ) - 1.0) * 100.0)::numeric,
        2
    ) AS real_gcp_cagr_2020_2024_pct,
    g24.gcp_per_capita_ksh AS gcp_per_capita_2024_ksh,
    g24.real_gcp_per_capita_2016_ksh AS real_gcp_per_capita_2024_ksh
FROM serving.dim_county d
LEFT JOIN serving.fact_county_population p ON d.county_iso = p.county_iso
LEFT JOIN serving.fact_county_gcp g20 ON d.county_iso = g20.county_iso AND g20.year = 2020
LEFT JOIN serving.fact_county_gcp g21 ON d.county_iso = g21.county_iso AND g21.year = 2021
LEFT JOIN serving.fact_county_gcp g22 ON d.county_iso = g22.county_iso AND g22.year = 2022
LEFT JOIN serving.fact_county_gcp g23 ON d.county_iso = g23.county_iso AND g23.year = 2023
LEFT JOIN serving.fact_county_gcp g24 ON d.county_iso = g24.county_iso AND g24.year = 2024;

-- 3. Update serving.v_county_spatial (append new columns at end to preserve CREATE OR REPLACE VIEW compatibility)
CREATE OR REPLACE VIEW serving.v_county_spatial AS
SELECT
    d.county_iso,
    d.county_name,
    d.shape_id,
    p.census_year AS population_census_year,
    p.total_population AS population_2019,
    g24.gcp_amount_ksh_million AS gcp_2024_ksh_million,
    ROUND((ST_Area(d.geom::geography) / 1000000.0)::numeric, 2) AS area_sq_km,
    ROUND((p.total_population / NULLIF((ST_Area(d.geom::geography) / 1000000.0), 0))::numeric, 2) AS population_density_per_sq_km,
    ROUND(ST_X(ST_Centroid(d.geom))::numeric, 6) AS centroid_longitude,
    ROUND(ST_Y(ST_Centroid(d.geom))::numeric, 6) AS centroid_latitude,
    ST_XMin(d.geom) AS bbox_xmin,
    ST_YMin(d.geom) AS bbox_ymin,
    ST_XMax(d.geom) AS bbox_xmax,
    ST_YMax(d.geom) AS bbox_ymax,
    d.geom,
    ST_AsGeoJSON(d.geom)::jsonb AS geojson,
    g24.projected_population AS population_2024,
    g24.real_gcp_2016_ksh_million AS real_gcp_2024_2016_ksh_million,
    ROUND(
        ((POWER(
            g24.real_gcp_2016_ksh_million::DOUBLE PRECISION / NULLIF(g20.real_gcp_2016_ksh_million::DOUBLE PRECISION, 0),
            0.25
        ) - 1.0) * 100.0)::numeric,
        2
    ) AS real_gcp_cagr_2020_2024_pct,
    g24.gcp_per_capita_ksh AS gcp_per_capita_2024_ksh,
    g24.real_gcp_per_capita_2016_ksh AS real_gcp_per_capita_2024_ksh
FROM serving.dim_county d
LEFT JOIN serving.fact_county_population p ON d.county_iso = p.county_iso
LEFT JOIN serving.fact_county_gcp g20 ON d.county_iso = g20.county_iso AND g20.year = 2020
LEFT JOIN serving.fact_county_gcp g24 ON d.county_iso = g24.county_iso AND g24.year = 2024;

-- 4. Update RFC 7946 GeoJSON Feature & FeatureCollection views
CREATE OR REPLACE VIEW serving.v_county_geojson_feature AS
SELECT
    d.county_iso,
    d.county_name,
    jsonb_build_object(
        'type', 'Feature',
        'id', d.county_iso,
        'geometry', ST_AsGeoJSON(d.geom)::jsonb,
        'properties', jsonb_build_object(
            'county_iso', d.county_iso,
            'county_name', d.county_name,
            'census_county_name', d.census_county_name,
            'gcp_county_name', d.gcp_county_name,
            'population_2019', p.total_population,
            'population_2024', g24.projected_population,
            'gcp_2024_ksh_million', g24.gcp_amount_ksh_million,
            'real_gcp_2024_2016_ksh_million', g24.real_gcp_2016_ksh_million,
            'real_gcp_cagr_2020_2024_pct', ROUND(
                ((POWER(
                    g24.real_gcp_2016_ksh_million::DOUBLE PRECISION / NULLIF(g20.real_gcp_2016_ksh_million::DOUBLE PRECISION, 0),
                    0.25
                ) - 1.0) * 100.0)::numeric,
                2
            ),
            'gcp_per_capita_2024_ksh', g24.gcp_per_capita_ksh,
            'real_gcp_per_capita_2024_ksh', g24.real_gcp_per_capita_2016_ksh,
            'area_sq_km', ROUND((ST_Area(d.geom::geography) / 1000000.0)::numeric, 2),
            'population_density_per_sq_km', ROUND((p.total_population / NULLIF((ST_Area(d.geom::geography) / 1000000.0), 0))::numeric, 2),
            'centroid', jsonb_build_object(
                'longitude', ROUND(ST_X(ST_Centroid(d.geom))::numeric, 6),
                'latitude', ROUND(ST_Y(ST_Centroid(d.geom))::numeric, 6)
            ),
            'bbox', jsonb_build_array(ST_XMin(d.geom), ST_YMin(d.geom), ST_XMax(d.geom), ST_YMax(d.geom))
        )
    ) AS feature
FROM serving.dim_county d
LEFT JOIN serving.fact_county_population p ON d.county_iso = p.county_iso
LEFT JOIN serving.fact_county_gcp g20 ON d.county_iso = g20.county_iso AND g20.year = 2020
LEFT JOIN serving.fact_county_gcp g24 ON d.county_iso = g24.county_iso AND g24.year = 2024;

CREATE OR REPLACE VIEW serving.v_county_geojson_collection AS
SELECT jsonb_build_object(
    'type', 'FeatureCollection',
    'features', COALESCE(jsonb_agg(feature ORDER BY county_name), '[]'::jsonb)
) AS feature_collection
FROM serving.v_county_geojson_feature;

GRANT SELECT ON serving.v_county_profile TO lakehouse_reader, lakehouse_loader;
GRANT SELECT ON serving.v_county_spatial TO lakehouse_reader, lakehouse_loader;
GRANT SELECT ON serving.v_county_geojson_feature TO lakehouse_reader, lakehouse_loader;
GRANT SELECT ON serving.v_county_geojson_collection TO lakehouse_reader, lakehouse_loader;
