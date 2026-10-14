"""Lightweight SQL migration runner for PostgreSQL serving layer."""

import logging
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql

logger = logging.getLogger(__name__)


def get_migration_files(migrations_dir: Path) -> list[Path]:
    """Return sorted SQL migration files."""
    if not migrations_dir.is_dir():
        return []
    return sorted(migrations_dir.glob("*.sql"))


def ensure_schema_migrations_table(conn: psycopg.Connection[Any]) -> None:
    """Ensure the schema migrations tracking table exists."""
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE SCHEMA IF NOT EXISTS serving;
            CREATE TABLE IF NOT EXISTS serving.schema_migrations (
                version VARCHAR(255) PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
    conn.commit()


def get_applied_migrations(conn: psycopg.Connection[Any]) -> set[str]:
    """Retrieve the set of already applied migration version strings."""
    with conn.cursor() as cur:
        cur.execute("SELECT version FROM serving.schema_migrations;")
        rows = cur.fetchall()
        return {str(r[0]) for r in rows}


def apply_migrations(db_url: str, migrations_dir: Path | None = None) -> list[str]:
    """Apply all pending SQL migrations in ascending order."""
    if migrations_dir is None:
        migrations_dir = Path("db/migrations")

    migration_files = get_migration_files(migrations_dir)
    applied: list[str] = []

    with psycopg.connect(db_url) as conn:
        ensure_schema_migrations_table(conn)
        existing = get_applied_migrations(conn)

        for file_path in migration_files:
            version = file_path.name
            if version in existing:
                logger.debug("Migration %s already applied", version)
                continue

            logger.info("Applying migration %s...", version)
            sql_content = file_path.read_text(encoding="utf-8")

            with conn.transaction(), conn.cursor() as cur:
                cur.execute(sql.SQL(sql_content))
                cur.execute(
                    "INSERT INTO serving.schema_migrations (version) VALUES (%s);",
                    (version,),
                )

            applied.append(version)
            logger.info("Successfully applied migration %s", version)

    return applied
