"""What every provider adapter offers. An adapter is a class in a module of this package that
the registry (`registry.py`) hands out; it must declare `hosted` itself (ADR-0004)."""

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class GenResult:
    text: str
    input_tokens: int
    output_tokens: int


class Embedder(Protocol):
    # True when the adapter sends its input off this machine. Declared, never defaulted.
    hosted: bool

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]: ...


class Reranker(Protocol):
    hosted: bool

    def rerank(self, query: str, docs: list[str]) -> list[float]: ...


class Generator(Protocol):
    hosted: bool

    def generate(self, system: str, user: str, max_tokens: int) -> GenResult: ...
