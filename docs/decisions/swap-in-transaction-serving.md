# Decision: PostgreSQL Serving Layer — Atomic Swap-in-Transaction Loading

## Status

Accepted

## Context

The serving layer loads gold data products into PostgreSQL to serve low-latency queries for APIs, dashboards, and spatial exploration.

When refreshing dimensional models and fact tables from upstream Gold Parquet files, two common loading paradigms are typically considered:

1. **Upserts (`INSERT ... ON CONFLICT DO UPDATE`)**:
   - *Problem with phantom records*: When upstream data removes or splits entities (e.g. decommissioned indicators, corrections to historical figures, revised boundaries), upserts never prune deleted rows, leaving stale records indefinitely.
   - *Problem with multi-table consistency*: Individual row-level upserts executed across related tables (`dim_county`, `fact_county_population`, `fact_county_gcp`) expose intermediate, partially updated states to concurrent readers.
2. **Direct Truncate-and-Insert (`TRUNCATE ...; INSERT ...`)**:
   - *Problem with downtime*: Readers hitting the database during the load window observe empty tables (0 counties) or incomplete rows, breaking user-facing dashboards and queries.

## Decision

We use an **in-transaction staging and swap pattern** leveraging PostgreSQL Multi-Version Concurrency Control (MVCC) and `psycopg 3` binary streaming:

1. **Session-Level Staging**: Read upstream Gold Parquet models and bulk-stream rows into temporary staging tables (`CREATE TEMP TABLE _staging_<table_name> (LIKE serving.<table_name> INCLUDING DEFAULTS) ON COMMIT DROP`) via `COPY ... FROM STDIN`.
2. **Pre-commit Count Verification**: Assert that staging table row counts exactly match the expected Parquet row counts (e.g., exactly 47 rows for `dim_county`, 47 for `fact_county_population`, 235 for `fact_county_gcp`). If a mismatch occurs, raise an exception to abort immediately.
3. **Atomic Swap**: Inside the same transaction, execute:

   ```sql
   TRUNCATE serving.dim_county, serving.fact_county_population, serving.fact_county_gcp, serving.fact_national_indicator CASCADE;
   INSERT INTO serving.dim_county SELECT * FROM _staging_dim_county;
   INSERT INTO serving.fact_county_population SELECT * FROM _staging_fact_county_population;
   INSERT INTO serving.fact_county_gcp SELECT * FROM _staging_fact_county_gcp;
   INSERT INTO serving.fact_national_indicator SELECT * FROM _staging_fact_national_indicator;
   ```

4. **Post-Swap Integrity Assertions**: Validate domain invariants (e.g. `dim_county` has 47 rows) before issuing `COMMIT`.

## Consequences

- **Zero Downtime**: Under PostgreSQL MVCC, all uncommitted changes (`TRUNCATE` and `INSERT`) are completely invisible to concurrent readers. Read transactions continue reading the existing committed snapshot until the loading transaction commits.
- **Zero Phantom Records**: Because tables are refreshed from clean staging tables, obsolete or retracted rows are fully purged.
- **Fail-Safe Rollback**: If a Parquet file is corrupted, a network connection drops, or a row-count check fails, the transaction aborts and rolls back automatically. The previous healthy data remains live and uninterrupted.
- **Strict Role Separation**: The loader runs under `lakehouse_loader` with write/truncate privileges on `serving`, while APIs and readers run under `lakehouse_reader` with read-only `SELECT` grants.
