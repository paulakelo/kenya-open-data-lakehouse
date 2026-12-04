"""Atomic, idempotent loader from Gold Parquet to PostgreSQL serving layer."""

import logging
import os
from pathlib import Path
from typing import Any

import psycopg
import pyarrow.parquet as pq
from psycopg import sql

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
        "real_gcp_2016_ksh_million",
        "projected_population",
        "gcp_per_capita_ksh",
        "real_gcp_per_capita_2016_ksh",
        "price_basis",
        "units",
    ],
    "fact_national_indicator": [
        "indicator_id",
        "year",
        "indicator_name",
        "indicator_value",
    ],
    "mart_county_benchmarks": [
        "county_iso",
        "county_name",
        "population_2024",
        "gcp_2024_ksh_million",
        "real_gcp_2024_2016_ksh_million",
        "gcp_per_capita_2024_ksh",
        "real_gcp_per_capita_2024_ksh",
        "real_gcp_cagr_2020_2024_pct",
        "nominal_gcp_yoy_2023_2024_pct",
        "nominal_gcp_cagr_2020_2024_pct",
        "national_gcp_2024_share_pct",
        "national_pop_2024_share_pct",
        "national_median_gcp_2024_ksh_million",
        "national_median_gcp_per_capita_2024_ksh",
        "national_median_real_gcp_cagr_pct",
        "pct_vs_national_median_gcp_per_capita",
        "pp_vs_national_median_real_cagr",
        "rank_gcp_2024",
        "rank_gcp_per_capita_2024",
        "rank_real_gcp_cagr",
        "rank_population_2024",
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
            cur.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(sql.Identifier(temp_table)))
            cur.execute(
                sql.SQL("CREATE TEMP TABLE {} (LIKE {} INCLUDING DEFAULTS) ON COMMIT DROP;").format(
                    sql.Identifier(temp_table),
                    sql.Identifier("serving", table_name),
                )
            )

            cols_identifiers = sql.SQL(", ").join(sql.Identifier(c) for c in cols)
            selected_tbl = tbl.select(cols)
            pydict: dict[str, list[Any]] = selected_tbl.to_pydict()

            copy_query = sql.SQL("COPY {} ({}) FROM STDIN").format(
                sql.Identifier(temp_table), cols_identifiers
            )
            with cur.copy(copy_query) as copy:
                for row_idx in range(expected_count):
                    row = [pydict[col][row_idx] for col in cols]
                    copy.write_row(row)

            # Validate staging count
            cur.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(temp_table)))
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
        target_tables = sql.SQL(", ").join(sql.Identifier("serving", t) for t in TABLE_COLUMNS)
        logger.info(
            "Truncating serving tables: %s",
            ", ".join(f"serving.{t}" for t in TABLE_COLUMNS),
        )
        cur.execute(sql.SQL("TRUNCATE {} CASCADE;").format(target_tables))

        for table_name, cols in TABLE_COLUMNS.items():
            temp_table = f"_staging_{table_name}"
            cols_identifiers = sql.SQL(", ").join(sql.Identifier(c) for c in cols)
            cur.execute(
                sql.SQL("INSERT INTO {} ({}) SELECT {} FROM {};").format(
                    sql.Identifier("serving", table_name),
                    cols_identifiers,
                    cols_identifiers,
                    sql.Identifier(temp_table),
                )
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
