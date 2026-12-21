import json
import shutil
import socket
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, ClassVar, Literal

import psycopg
import pytest

from clipcite.cli import main
from clipcite.corpus.visibility import CorpusNotFoundError, PrivateCorpusError
from clipcite.index import embed
from clipcite.index.embed import embed_corpus
from clipcite.index.load import load_video
from clipcite.providers import workers_ai
from clipcite.providers.base import ProviderUnavailableError
from clipcite.providers.registry import get_embedder

pytestmark = pytest.mark.integration

MINI = Path(__file__).resolve().parents[1] / "fixtures" / "mini"
BUNDLES = ["clase-01", "clase-02"]
FAKE = "fake:shake256-v1"


@pytest.fixture
def mini_dsn(index_dsn: str, tmp_path: Path) -> str:
    """The public corpus `mini`, and a private corpus `secreto` with a copy of one lecture."""
    for name in BUNDLES:
        load_video(index_dsn, MINI / name)
    private = Path(shutil.copytree(MINI / "clase-01", tmp_path / "clase-01"))
    meta = json.loads((private / "video.json").read_text(encoding="utf-8"))
    meta.update(corpus="secreto", visibility="private")
    (private / "video.json").write_text(json.dumps(meta), encoding="utf-8")
    load_video(index_dsn, private)
    return index_dsn


def _moments(dsn: str, corpus: str = "mini") -> list[tuple[Any, ...]]:
    with psycopg.connect(dsn) as conn:
        return conn.execute(
            "SELECT m.id, vector_dims(m.embedding), m.embedding::text, m.embedding_model"
            " FROM moment m JOIN video v ON v.id = m.video_id JOIN corpus c ON c.id = v.corpus_id"
            " WHERE c.slug = %s ORDER BY m.id",
            (corpus,),
        ).fetchall()


def _register(monkeypatch: pytest.MonkeyPatch, name: str, cls: type) -> None:
    module = ModuleType(f"clipcite.providers.{name}")
    module.EMBEDDER = cls  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, module.__name__, module)


def test_every_moment_of_the_corpus_gets_a_1024_dimension_vector_and_its_model(
    mini_dsn: str,
) -> None:
    embedded = embed_corpus(mini_dsn, "mini", "fake")
    moments = _moments(mini_dsn)
    assert embedded == len(moments) > 0
    assert {(dims, model) for _, dims, _, model in moments} == {(1024, FAKE)}
    # What is embedded is the context header, a line break and the text.
    texts = [
        f"{moment['context_header']}\n{moment['text']}"
        for name in BUNDLES
        for moment in json.loads((MINI / name / "moments.json").read_text(encoding="utf-8"))
    ]
    expected = get_embedder("fake", "public").embed(texts, "document")
    for (_, _, stored, _), vector in zip(moments, expected, strict=True):
        assert [float(x) for x in stored.strip("[]").split(",")] == pytest.approx(vector, abs=1e-3)


def test_running_again_embeds_only_moments_whose_model_differs(mini_dsn: str) -> None:
    embed_corpus(mini_dsn, "mini", "fake", batch=3)
    before = _moments(mini_dsn)
    assert embed_corpus(mini_dsn, "mini", "fake") == 0
    assert _moments(mini_dsn) == before
    with psycopg.connect(mini_dsn) as conn:
        conn.execute(
            "UPDATE moment SET embedding_model = 'otro:modelo' WHERE id = %s", (before[0][0],)
        )
    assert embed_corpus(mini_dsn, "mini", "fake") == 1
    assert _moments(mini_dsn) == before


class FailsOnSecondCall:
    hosted = False
    model = "flaky:1"
    calls: ClassVar[int] = 0

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        FailsOnSecondCall.calls += 1
        if FailsOnSecondCall.calls == 2:
            raise OSError("provider unreachable")
        return [[1.0] + [0.0] * 1023 for _ in texts]


def test_an_interrupted_run_keeps_its_finished_batches_and_the_next_run_does_the_rest(
    mini_dsn: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    FailsOnSecondCall.calls = 0
    _register(monkeypatch, "flaky", FailsOnSecondCall)
    with pytest.raises(OSError, match="unreachable"):
        embed_corpus(mini_dsn, "mini", "flaky", batch=3)
    stored = [model for *_, model in _moments(mini_dsn)]
    assert stored == ["flaky:1"] * 3 + [None] * (len(stored) - 3)
    assert embed_corpus(mini_dsn, "mini", "flaky", batch=3) == len(stored) - 3


def test_a_vector_without_its_model_is_refused_by_the_schema(mini_dsn: str) -> None:
    with psycopg.connect(mini_dsn) as conn, pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("UPDATE moment SET embedding = array_fill(0.5, ARRAY[1024])::halfvec")


def test_a_private_corpus_never_reaches_the_hosted_embedder(
    mini_dsn: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "0123456789abcdef0123456789abcdef")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token-de-prueba")
    monkeypatch.setattr(workers_ai, "post_json", lambda *args: calls.append(args))
    monkeypatch.setattr(socket.socket, "connect", lambda *args: calls.append(args))
    with pytest.raises(PrivateCorpusError, match="workers_ai"):
        embed_corpus(mini_dsn, "secreto", "workers_ai")
    assert calls == []


class CountingHosted:
    hosted = True
    model = "hosted:1"
    texts: ClassVar[list[str]] = []

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        CountingHosted.texts += texts
        return [[1.0] + [0.0] * 1023 for _ in texts]


def test_texts_are_read_only_from_a_corpus_still_of_the_visibility_checked(
    mini_dsn: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the corpus row changes between the check and the read, the read finds nothing."""
    CountingHosted.texts = []
    _register(monkeypatch, "cloud", CountingHosted)
    monkeypatch.setattr(embed, "corpus_visibility", lambda dsn, slug: "public")
    assert embed_corpus(mini_dsn, "secreto", "cloud") == 0
    assert CountingHosted.texts == []


class ShortEmbedder:
    hosted = False
    model = "short:3"

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        return [[1.0, 0.0, 0.0] for _ in texts]


def test_vectors_of_the_wrong_size_store_nothing(
    mini_dsn: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(monkeypatch, "short", ShortEmbedder)
    with pytest.raises(ProviderUnavailableError, match="1024"):
        embed_corpus(mini_dsn, "mini", "short")
    assert {model for *_, model in _moments(mini_dsn)} == {None}


def test_a_batch_below_one_is_refused(mini_dsn: str) -> None:
    with pytest.raises(ValueError, match="batch"):
        embed_corpus(mini_dsn, "mini", "fake", batch=0)


def test_an_unknown_corpus_is_refused(mini_dsn: str) -> None:
    with pytest.raises(CorpusNotFoundError, match="nadie"):
        embed_corpus(mini_dsn, "nadie", "fake")


def _embed_cli(corpus: str, embedder: str, *extra: str) -> int:
    return main(["index", "embed", "--corpus", corpus, "--embedder", embedder, *extra])


def test_clipcite_index_embed_reads_the_visibility_from_the_database(
    mini_dsn: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CLIPCITE_DSN", mini_dsn)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "0123456789abcdef0123456789abcdef")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token-de-prueba")
    count = len(_moments(mini_dsn))
    assert _embed_cli("mini", "fake") == 0
    assert capsys.readouterr().out == f"embedded {count} moments of corpus mini with fake\n"
    assert _embed_cli("secreto", "workers_ai") == 1
    assert "private corpus" in capsys.readouterr().err
    assert _embed_cli("nadie", "fake") == 1
    assert _embed_cli("mini", "nadie") == 1
    # There is no way to claim a visibility on the command line.
    with pytest.raises(SystemExit) as exit_info:
        _embed_cli("secreto", "fake", "--visibility", "public")
    assert exit_info.value.code == 2


class LeakyFailure:
    hosted = False
    model = "leaky:1"

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        raise OSError(f"could not send {texts[0]}")


def test_a_system_failure_is_logged_by_type_without_the_texts(
    mini_dsn: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CLIPCITE_DSN", mini_dsn)
    _register(monkeypatch, "leaky", LeakyFailure)
    assert _embed_cli("secreto", "leaky") == 1
    output = capsys.readouterr()
    record = json.loads(output.err)
    assert (record["stage"], record["error"]) == ("embed", "OSError")
    moments = json.loads((MINI / "clase-01" / "moments.json").read_text(encoding="utf-8"))
    assert moments[0]["text"] not in output.out + output.err
