import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from psycopg import errors, sql
from psycopg.conninfo import make_conninfo

from clipcite.cli import main
from clipcite.db import migrate
from clipcite.db.migrate import apply_migrations

CORE_TABLES = {"corpus", "video", "slide", "slide_interval", "moment", "schema_migrations"}


@pytest.fixture
def empty_dsn() -> Iterator[str]:
    """A throwaway database on the compose service, dropped after the test."""
    admin_dsn = os.environ["CLIPCITE_DSN"]
    name = f"test_migrate_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        yield make_conninfo(admin_dsn, dbname=name)
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def _tables(dsn: str) -> set[str]:
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ).fetchall()
    return {row[0] for row in rows}


def _applied(dsn: str) -> list[str]:
    with psycopg.connect(dsn) as conn:
        rows = conn.execute("SELECT name FROM schema_migrations ORDER BY name").fetchall()
    return [row[0] for row in rows]


def _insert_corpus(conn: psycopg.Connection, slug: str, visibility: str = "public") -> int:
    row = conn.execute(
        "INSERT INTO corpus (slug, visibility, title) VALUES (%s, %s, %s) RETURNING id",
        (slug, visibility, slug),
    ).fetchone()
    assert row is not None
    return int(row[0])


def _insert_video(conn: psycopg.Connection, corpus_id: int, slug: str, sha256: str) -> int:
    row = conn.execute(
        "INSERT INTO video (corpus_id, slug, duration_s, content_sha256)"
        " VALUES (%s, %s, %s, %s) RETURNING id",
        (corpus_id, slug, 600, sha256),
    ).fetchone()
    assert row is not None
    return int(row[0])


@pytest.mark.integration
def test_migrate_command_creates_the_core_tables_on_an_empty_database(
    empty_dsn: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CLIPCITE_DSN", empty_dsn)

    assert main(["db", "migrate"]) == 0

    assert _tables(empty_dsn) == CORE_TABLES
    assert _applied(empty_dsn) == ["0001_index_core.sql"]
    assert capsys.readouterr().out == "applied 0001_index_core.sql\n"


@pytest.mark.integration
def test_second_run_applies_nothing(empty_dsn: str) -> None:
    assert apply_migrations(empty_dsn) == ["0001_index_core.sql"]

    assert apply_migrations(empty_dsn) == []
    assert _applied(empty_dsn) == ["0001_index_core.sql"]


@pytest.mark.integration
@pytest.mark.parametrize(
    ("failing_statement", "error"),
    [
        ("SELECT 1 / 0;", errors.DivisionByZero),
        # Lets the file itself succeed and makes recording it in the ledger fail instead.
        (
            "ALTER TABLE schema_migrations ADD CHECK (name <> '0002_broken.sql');",
            errors.CheckViolation,
        ),
    ],
    ids=["file-fails", "ledger-row-fails"],
)
def test_failed_migration_leaves_nothing_behind(
    empty_dsn: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failing_statement: str,
    error: type[Exception],
) -> None:
    (tmp_path / "0001_ok.sql").write_text("CREATE TABLE kept (id int);\n")
    (tmp_path / "0002_broken.sql").write_text(
        f"CREATE TABLE half_done (id int);\n{failing_statement}\n"
    )
    monkeypatch.setattr(migrate, "MIGRATIONS_DIR", tmp_path)

    with pytest.raises(error):
        apply_migrations(empty_dsn)

    assert _tables(empty_dsn) == {"kept", "schema_migrations"}
    assert _applied(empty_dsn) == ["0001_ok.sql"]


@pytest.mark.integration
def test_video_content_hash_is_unique_within_a_corpus(empty_dsn: str) -> None:
    apply_migrations(empty_dsn)
    with psycopg.connect(empty_dsn, autocommit=True) as conn:
        first = _insert_corpus(conn, "first")
        second = _insert_corpus(conn, "second")
        _insert_video(conn, first, "clase-01", "a" * 64)
        _insert_video(conn, second, "clase-01", "a" * 64)

        with pytest.raises(errors.UniqueViolation):
            _insert_video(conn, first, "clase-01-copy", "a" * 64)


@pytest.mark.integration
@pytest.mark.parametrize(("t_start_s", "t_end_s"), [(10, 10), (10, 9.5)])
def test_moment_must_end_after_it_starts(empty_dsn: str, t_start_s: float, t_end_s: float) -> None:
    apply_migrations(empty_dsn)
    with psycopg.connect(empty_dsn, autocommit=True) as conn:
        video = _insert_video(conn, _insert_corpus(conn, "mini"), "clase-01", "b" * 64)
        insert = "INSERT INTO moment (video_id, t_start_s, t_end_s, text) VALUES (%s, %s, %s, %s)"
        conn.execute(insert, (video, 0, 0.5, "hola"))

        with pytest.raises(errors.CheckViolation):
            conn.execute(insert, (video, t_start_s, t_end_s, "hola"))


@pytest.mark.integration
def test_moment_tsv_indexes_header_and_text_in_spanish(empty_dsn: str) -> None:
    apply_migrations(empty_dsn)
    with psycopg.connect(empty_dsn, autocommit=True) as conn:
        video = _insert_video(conn, _insert_corpus(conn, "mini"), "clase-01", "c" * 64)
        conn.execute(
            "INSERT INTO moment (video_id, t_start_s, t_end_s, text, context_header)"
            " VALUES (%s, 0, 30, 'las derivadas parciales', 'Cálculo')",
            (video,),
        )
        row = conn.execute(
            "SELECT tsv @@ to_tsquery('spanish', 'derivada & cálculo') FROM moment"
        ).fetchone()

    assert row == (True,)


@pytest.mark.integration
@pytest.mark.parametrize("visibility", ["public", "private"])
def test_corpus_accepts_public_and_private(empty_dsn: str, visibility: str) -> None:
    apply_migrations(empty_dsn)
    with psycopg.connect(empty_dsn, autocommit=True) as conn:
        _insert_corpus(conn, "mini", visibility)


@pytest.mark.integration
@pytest.mark.parametrize("visibility", ["internal", "Public", ""])
def test_corpus_rejects_any_other_visibility(empty_dsn: str, visibility: str) -> None:
    apply_migrations(empty_dsn)
    with (
        psycopg.connect(empty_dsn, autocommit=True) as conn,
        pytest.raises(errors.CheckViolation),
    ):
        _insert_corpus(conn, "mini", visibility)


def test_migrate_without_dsn_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("CLIPCITE_DSN", raising=False)

    assert main(["db", "migrate"]) == 2
    assert "CLIPCITE_DSN" in capsys.readouterr().err
