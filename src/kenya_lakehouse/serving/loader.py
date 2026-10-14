"""Atomic, idempotent loader from Gold Parquet to PostgreSQL serving layer."""

import logging
import os
from pathlib import Path
from typing import Any

import psycopg
import pyarrow.parquet as pq

logger = logging.getLogger(__name__)

# Target tables and their column projections in topological order for insertion
TABLE_COLUMNS: dict[str, list[str]] = {
    "dim_county": [
        "county_iso",
        "county_name",
        "census_county_name",
        "gcp_county_name",
        "shape_id",
        "geometry",
    ],
    "fact_county_population": [
        "county_iso",
        "census_year",
        "male_population",
        "female_population",
        "intersex_population",
        "total_population",
    ],
    "fact_county_gcp": [
        "county_iso",
        "year",
        "gcp_amount_ksh_million",
        "price_basis",
        "units",
    ],
    "fact_national_indicator": [
        "indicator_id",
        "year",
        "indicator_name",
        "indicator_value",
    ],
}


def load_gold_to_postgres(
    db_url: str,
    gold_dir: Path | None = None,
    lake_root: Path | None = None,
) -> dict[str, int]:
    """Load gold tables into PostgreSQL serving schema atomically via staging tables."""
    if gold_dir is None:
        if lake_root is None:
            lake_root = Path(os.getenv("LAKE_ROOT", "data"))
        gold_dir = lake_root / "gold"

    results: dict[str, int] = {}

    with psycopg.connect(db_url) as conn, conn.transaction(), conn.cursor() as cur:
        # 1. Populate temporary staging tables
        for table_name, cols in TABLE_COLUMNS.items():
            parquet_file = gold_dir / f"{table_name}.parquet"
            if not parquet_file.exists():
                raise FileNotFoundError(f"Missing gold parquet file: {parquet_file}")

            tbl = pq.read_table(parquet_file)
            expected_count = tbl.num_rows

            temp_table = f"_staging_{table_name}"
            cur.execute(f"DROP TABLE IF EXISTS {temp_table};")
            cur.execute(
                f"CREATE TEMP TABLE {temp_table} "
                f"(LIKE serving.{table_name} INCLUDING DEFAULTS) ON COMMIT DROP;"
            )

            cols_csv = ", ".join(cols)
            selected_tbl = tbl.select(cols)
            pydict: dict[str, list[Any]] = selected_tbl.to_pydict()

            with cur.copy(f"COPY {temp_table} ({cols_csv}) FROM STDIN") as copy:
                for row_idx in range(expected_count):
                    row = [pydict[col][row_idx] for col in cols]
                    copy.write_row(row)

            # Validate staging count
            cur.execute(f"SELECT count(*) FROM {temp_table};")
            row_res = cur.fetchone()
            staged_count = int(row_res[0]) if row_res else 0
            if staged_count != expected_count:
                raise ValueError(
                    f"Staging row count mismatch for {table_name}: "
                    f"expected {expected_count}, got {staged_count}"
                )
            results[table_name] = staged_count
            logger.info("Staged %d rows for %s", staged_count, table_name)

        # 2. Swap staging tables into serving schema atomically
        target_tables_csv = ", ".join(f"serving.{t}" for t in TABLE_COLUMNS)
        logger.info("Truncating serving tables: %s", target_tables_csv)
        cur.execute(f"TRUNCATE {target_tables_csv} CASCADE;")

        for table_name, cols in TABLE_COLUMNS.items():
            temp_table = f"_staging_{table_name}"
            cols_csv = ", ".join(cols)
            cur.execute(
                f"INSERT INTO serving.{table_name} ({cols_csv}) "
                f"SELECT {cols_csv} FROM {temp_table};"
            )
            logger.info("Inserted %d rows into serving.%s", results[table_name], table_name)

        # 3. Post-swap integrity validation
        cur.execute("SELECT count(*) FROM serving.dim_county;")
        dim_count_row = cur.fetchone()
        dim_count = int(dim_count_row[0]) if dim_count_row else 0
        if dim_count != 47:
            raise ValueError(
                f"Post-load integrity violation: dim_county has {dim_count} rows, expected 47"
            )

    logger.info("Successfully loaded and swapped all gold tables into PostgreSQL serving schema.")
    return results
