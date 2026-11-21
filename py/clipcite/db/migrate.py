"""Applies the numbered SQL files in db/migrations that the database has not recorded yet."""

from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "db" / "migrations"

_CREATE_LEDGER = b"""
CREATE TABLE IF NOT EXISTS schema_migrations (
    name text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""


def apply_migrations(dsn: str) -> list[str]:
    """Apply pending migrations in file-name order and return the names applied by this call.

    Each file runs in its own transaction together with its ledger row, so a failing file
    leaves neither partial schema nor a record behind; earlier files stay applied.
    """
    applied: list[str] = []
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(_CREATE_LEDGER)
        done = {row[0] for row in conn.execute("SELECT name FROM schema_migrations")}
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name in done:
                continue
            with conn.transaction():
                # Without parameters psycopg uses the simple query protocol, which runs a whole
                # file of statements in one call. Bytes because psycopg types a str query as a
                # literal, and file content is not one.
                conn.execute(path.read_bytes())
                conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
            applied.append(path.name)
    return applied
