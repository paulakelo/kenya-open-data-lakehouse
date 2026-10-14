-- 1. Dim County
CREATE TABLE IF NOT EXISTS serving.dim_county (
    county_iso VARCHAR(10) PRIMARY KEY,
    county_name VARCHAR(100) NOT NULL UNIQUE,
    census_county_name VARCHAR(100) NOT NULL,
    gcp_county_name VARCHAR(100) NOT NULL,
    shape_id VARCHAR(50) NOT NULL,
    geometry BYTEA NOT NULL,
    CONSTRAINT chk_dim_county_iso CHECK (county_iso ~ '^KE-[0-9]{2}$')
);
CREATE INDEX IF NOT EXISTS idx_dim_county_name ON serving.dim_county(county_name);

-- 2. Fact County Population
CREATE TABLE IF NOT EXISTS serving.fact_county_population (
    county_iso VARCHAR(10) PRIMARY KEY REFERENCES serving.dim_county(county_iso) ON DELETE CASCADE,
    census_year SMALLINT NOT NULL CHECK (census_year >= 2019),
    male_population BIGINT NOT NULL CHECK (male_population >= 0),
    female_population BIGINT NOT NULL CHECK (female_population >= 0),
    intersex_population BIGINT NOT NULL CHECK (intersex_population >= 0),
    total_population BIGINT NOT NULL,
    CONSTRAINT chk_population_sum CHECK (total_population = male_population + female_population + intersex_population)
);

-- 3. Fact County GCP
CREATE TABLE IF NOT EXISTS serving.fact_county_gcp (
    county_iso VARCHAR(10) NOT NULL REFERENCES serving.dim_county(county_iso) ON DELETE CASCADE,
    year SMALLINT NOT NULL CHECK (year BETWEEN 2020 AND 2030),
    gcp_amount_ksh_million BIGINT NOT NULL CHECK (gcp_amount_ksh_million >= 0),
    price_basis VARCHAR(20) NOT NULL DEFAULT 'current',
    units VARCHAR(20) NOT NULL DEFAULT 'KSh Million',
    PRIMARY KEY (county_iso, year)
);
CREATE INDEX IF NOT EXISTS idx_fact_gcp_year ON serving.fact_county_gcp(year);

-- 4. Fact National Indicators
CREATE TABLE IF NOT EXISTS serving.fact_national_indicator (
    indicator_id VARCHAR(50) NOT NULL,
    year SMALLINT NOT NULL CHECK (year BETWEEN 1960 AND 2030),
    indicator_name VARCHAR(255) NOT NULL,
    indicator_value DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (indicator_id, year)
);
CREATE INDEX IF NOT EXISTS idx_fact_indicator_id_year ON serving.fact_national_indicator(indicator_id, year);

-- Ensure permissions
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA serving TO lakehouse_loader;
GRANT SELECT ON ALL TABLES IN SCHEMA serving TO lakehouse_reader;
