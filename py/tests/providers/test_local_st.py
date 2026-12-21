"""The local adapter without its optional extra: a stand-in `sentence_transformers` module records
how the adapter drives it. The real model runs only in the `gpu` test at the end."""

import math
import sys
from types import ModuleType
from typing import Any, ClassVar

import pytest

from clipcite.providers.base import ProviderUnavailableError
from clipcite.providers.registry import get_embedder

REVISION = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"


class StandInModel:
    loaded: ClassVar[list[tuple[str, dict[str, Any]]]] = []
    encoded: ClassVar[list[tuple[str, list[str], dict[str, Any]]]] = []

    def __init__(self, name: str, **kwargs: Any) -> None:
        StandInModel.loaded.append((name, kwargs))

    def encode_query(self, texts: list[str], **kwargs: Any) -> list[list[float]]:
        StandInModel.encoded.append(("query", texts, kwargs))
        return [[1.0] + [0.0] * 1023 for _ in texts]

    def encode_document(self, texts: list[str], **kwargs: Any) -> list[list[float]]:
        StandInModel.encoded.append(("document", texts, kwargs))
        return [[0.0, 1.0] + [0.0] * 1022 for _ in texts]


@pytest.fixture
def stand_in(monkeypatch: pytest.MonkeyPatch) -> None:
    StandInModel.loaded.clear()
    StandInModel.encoded.clear()
    module = ModuleType("sentence_transformers")
    module.SentenceTransformer = StandInModel  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)


def test_without_the_extra_the_adapter_says_how_to_install_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    with pytest.raises(ProviderUnavailableError, match="uv sync --extra local-embeddings"):
        get_embedder("local_st", "private")


@pytest.mark.usefixtures("stand_in")
def test_the_adapter_loads_the_pinned_revision_of_the_model() -> None:
    embedder = get_embedder("local_st", "private")
    assert embedder.hosted is False
    assert StandInModel.loaded == [
        (
            "Qwen/Qwen3-Embedding-0.6B",
            {"revision": REVISION, "model_kwargs": {"use_safetensors": True}},
        )
    ]
    assert embedder.model == f"local_st:Qwen/Qwen3-Embedding-0.6B@{REVISION}"


@pytest.mark.usefixtures("stand_in")
def test_queries_and_documents_use_their_own_prompt_and_come_back_normalized() -> None:
    embedder = get_embedder("local_st", "private")
    assert embedder.embed(["¿qué es una clave?"], "query") == [[1.0] + [0.0] * 1023]
    assert embedder.embed(["a", "b"], "document") == [[0.0, 1.0] + [0.0] * 1022] * 2
    assert [(kind, texts) for kind, texts, _ in StandInModel.encoded] == [
        ("query", ["¿qué es una clave?"]),
        ("document", ["a", "b"]),
    ]
    assert all(kwargs["normalize_embeddings"] is True for _, _, kwargs in StandInModel.encoded)


def test_a_missing_dependency_of_the_extra_itself_is_not_hidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("sentence_transformers")

    def broken_import(name: str) -> None:
        raise ModuleNotFoundError("No module named 'tokenizers'", name="tokenizers")

    module.__getattr__ = broken_import  # type: ignore[method-assign]
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    with pytest.raises(ModuleNotFoundError, match="tokenizers"):
        get_embedder("local_st", "private")


def _cosine(a: list[float], b: list[float]) -> float:
    return math.fsum(x * y for x, y in zip(a, b, strict=True))


@pytest.mark.gpu
def test_the_real_model_places_a_spanish_question_next_to_its_answer() -> None:
    """Needs `uv sync --extra local-embeddings` and downloads the model on first use."""
    embedder = get_embedder("local_st", "private")
    [question] = embedder.embed(["¿Qué identifica de forma única cada fila de una tabla?"], "query")
    answer, unrelated = embedder.embed(
        [
            "La clave primaria identifica de forma única cada fila de la tabla.",
            "La fotosíntesis convierte la luz del sol en energía química.",
        ],
        "document",
    )
    assert [len(question), len(answer)] == [1024, 1024]
    # The weights load in bfloat16, so the norm is 1 to about three decimals.
    assert math.isclose(_cosine(answer, answer), 1.0, rel_tol=1e-3)
    assert _cosine(question, answer) > _cosine(question, unrelated)
