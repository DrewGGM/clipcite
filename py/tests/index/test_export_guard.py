from pathlib import Path

import psycopg
import pytest

from clipcite.cli import main
from clipcite.corpus.visibility import CorpusNotFoundError, PrivateCorpusError, corpus_visibility
from clipcite.index.export import export_corpus

pytestmark = pytest.mark.integration


@pytest.fixture
def two_corpora(index_dsn: str) -> str:
    with psycopg.connect(index_dsn) as conn:
        conn.execute(
            "INSERT INTO corpus (slug, visibility, title) VALUES "
            "('privado', 'private', 'privado'), ('public', 'public', 'public')"
        )
    return index_dsn


def test_visibility_is_read_from_the_corpus_row(two_corpora: str) -> None:
    assert corpus_visibility(two_corpora, "privado") == "private"
    assert corpus_visibility(two_corpora, "public") == "public"
    with pytest.raises(CorpusNotFoundError, match="nadie"):
        corpus_visibility(two_corpora, "nadie")


def test_exporting_a_private_corpus_raises_and_writes_nothing(
    two_corpora: str, tmp_path: Path
) -> None:
    out = tmp_path / "seed" / "privado.sql.gz"
    with pytest.raises(PrivateCorpusError, match="privado"):
        export_corpus(two_corpora, "privado", out)
    assert not out.exists()
    assert not out.parent.exists()


def test_clipcite_export_of_a_private_corpus_exits_non_zero_without_a_file(
    two_corpora: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("CLIPCITE_DSN", two_corpora)
    out = tmp_path / "privado.sql.gz"
    assert main(["export", "--corpus", "privado", "--out", str(out)]) == 1
    assert not out.exists()
    assert "private" in capsys.readouterr().err


def test_clipcite_export_of_an_unknown_corpus_exits_non_zero(
    two_corpora: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLIPCITE_DSN", two_corpora)
    out = tmp_path / "nadie.sql.gz"
    assert main(["export", "--corpus", "nadie", "--out", str(out)]) == 1
    assert not out.exists()


def test_a_public_corpus_is_refused_until_the_dump_exists(two_corpora: str, tmp_path: Path) -> None:
    out = tmp_path / "public.sql.gz"
    with pytest.raises(NotImplementedError, match="T-026"):
        export_corpus(two_corpora, "public", out)
    assert not out.exists()
