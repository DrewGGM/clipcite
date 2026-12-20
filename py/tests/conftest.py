import os
import uuid
from collections.abc import Iterator

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from clipcite.db.migrate import apply_migrations


@pytest.fixture
def empty_dsn() -> Iterator[str]:
    """A throwaway database on the compose service, dropped after the test."""
    admin_dsn = os.environ["CLIPCITE_DSN"]
    name = f"test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        yield make_conninfo(admin_dsn, dbname=name)
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture
def index_dsn(empty_dsn: str) -> str:
    """A throwaway database with every migration applied."""
    apply_migrations(empty_dsn)
    return empty_dsn
