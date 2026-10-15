-- Milestone 12: Enable PostGIS and Spatial Serving Layer

-- 1. Enable PostGIS Extension
CREATE EXTENSION IF NOT EXISTS postgis;

-- 2. Add PostGIS geometry column to dim_county
-- PostGIS ST_Multi standardizes all geometries into MultiPolygon EPSG:4326
ALTER TABLE serving.dim_county 
ADD COLUMN IF NOT EXISTS geom GEOMETRY(MultiPolygon, 4326) 
GENERATED ALWAYS AS (ST_Multi(ST_GeomFromWKB(geometry, 4326))) STORED;

-- 3. Spatial Validity & Integrity Constraints
ALTER TABLE serving.dim_county DROP CONSTRAINT IF EXISTS chk_dim_county_geom_valid;
ALTER TABLE serving.dim_county ADD CONSTRAINT chk_dim_county_geom_valid CHECK (ST_IsValid(geom));

-- 4. Spatial GiST Index for Fast Topological & Bounding Box Queries
CREATE INDEX IF NOT EXISTS idx_dim_county_geom ON serving.dim_county USING GIST (geom);

-- 5. Analytical Spatial View: v_county_spatial
-- Extends county profiles with geodesic area (km^2), population density, centroids, bounding boxes, and GeoJSON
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
    ST_AsGeoJSON(d.geom)::jsonb AS geojson
FROM serving.dim_county d
LEFT JOIN serving.fact_county_population p ON d.county_iso = p.county_iso
LEFT JOIN serving.fact_county_gcp g24 ON d.county_iso = g24.county_iso AND g24.year = 2024;

-- 6. RFC 7946 GeoJSON Feature View: v_county_geojson_feature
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
            'gcp_2024_ksh_million', g24.gcp_amount_ksh_million,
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
LEFT JOIN serving.fact_county_gcp g24 ON d.county_iso = g24.county_iso AND g24.year = 2024;

-- 7. RFC 7946 GeoJSON FeatureCollection View: v_county_geojson_collection
CREATE OR REPLACE VIEW serving.v_county_geojson_collection AS
SELECT jsonb_build_object(
    'type', 'FeatureCollection',
    'features', COALESCE(jsonb_agg(feature ORDER BY county_name), '[]'::jsonb)
) AS feature_collection
FROM serving.v_county_geojson_feature;

-- 8. Topological Adjacency View: v_county_neighbors
-- Evaluates polygon border sharing using PostGIS ST_Touches
CREATE OR REPLACE VIEW serving.v_county_neighbors AS
SELECT
    a.county_iso,
    a.county_name,
    b.county_iso AS neighbor_iso,
    b.county_name AS neighbor_name,
    ROUND((ST_Length(ST_Intersection(a.geom, b.geom)::geography) / 1000.0)::numeric, 2) AS shared_boundary_km
FROM serving.dim_county a
JOIN serving.dim_county b
    ON a.county_iso <> b.county_iso
   AND ST_Touches(a.geom, b.geom)
ORDER BY a.county_iso, b.county_iso;

-- 9. Role Permissions
GRANT SELECT ON serving.v_county_spatial TO lakehouse_reader, lakehouse_loader;
GRANT SELECT ON serving.v_county_geojson_feature TO lakehouse_reader, lakehouse_loader;
GRANT SELECT ON serving.v_county_geojson_collection TO lakehouse_reader, lakehouse_loader;
GRANT SELECT ON serving.v_county_neighbors TO lakehouse_reader, lakehouse_loader;
