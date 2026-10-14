CREATE SCHEMA IF NOT EXISTS serving;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'lakehouse_loader') THEN
        CREATE ROLE lakehouse_loader WITH LOGIN PASSWORD 'loader_secure_password';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'lakehouse_reader') THEN
        CREATE ROLE lakehouse_reader WITH LOGIN PASSWORD 'reader_secure_password';
    END IF;
END
$$;

-- Schema usage
GRANT USAGE, CREATE ON SCHEMA serving TO lakehouse_loader;
GRANT USAGE ON SCHEMA serving TO lakehouse_reader;

-- Default privileges for future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA serving GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON TABLES TO lakehouse_loader;
ALTER DEFAULT PRIVILEGES IN SCHEMA serving GRANT SELECT ON TABLES TO lakehouse_reader;
