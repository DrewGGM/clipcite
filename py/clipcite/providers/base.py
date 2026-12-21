"""What every provider adapter offers. An adapter is a class in a module of this package that
the registry (`registry.py`) hands out; it must declare `hosted` itself (ADR-0004)."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

MODELS = Path(__file__).with_name("models.toml")


class ProviderUnavailableError(RuntimeError):
    """The adapter cannot start or its provider refused a call: a missing extra, key or answer."""


def model_config(kind: str, name: str) -> dict[str, Any]:
    """The models.toml entry of one adapter, such as `model_config("embedders", "fake")`."""
    entry: dict[str, Any] = tomllib.loads(MODELS.read_text(encoding="utf-8"))[kind][name]
    return entry


@dataclass(frozen=True)
class GenResult:
    text: str
    input_tokens: int
    output_tokens: int


class Embedder(Protocol):
    # True when the adapter sends its input off this machine. Declared, never defaulted.
    hosted: bool
    # The vector space: adapter and exact model. An index and its queries must share it.
    model: str

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]: ...


class Reranker(Protocol):
    hosted: bool

    def rerank(self, query: str, docs: list[str]) -> list[float]: ...


class Generator(Protocol):
    hosted: bool

    def generate(self, system: str, user: str, max_tokens: int) -> GenResult: ...
