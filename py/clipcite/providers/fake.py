"""Deterministic embedder for tests and for a local stack without GPU or keys
(docs/testing-strategy.md, dependency realism). The vector comes from a digest of the text alone,
so a query and a document with the same text get the same vector, and nothing leaves the machine.
"""

import hashlib
import math
from typing import Literal

from clipcite.providers.base import model_config


class FakeEmbedder:
    hosted = False

    def __init__(self) -> None:
        config = model_config("embedders", "fake")
        self.model = f"fake:{config['model']}"
        self._dimensions: int = config["dimensions"]

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def _vector(self, text: str) -> list[float]:
        digest = hashlib.shake_256(text.encode("utf-8")).digest(2 * self._dimensions)
        raw = [
            int.from_bytes(digest[i : i + 2], "big") / 32767.5 - 1.0
            for i in range(0, len(digest), 2)
        ]
        norm = math.sqrt(math.fsum(x * x for x in raw))
        return [x / norm for x in raw]


EMBEDDER = FakeEmbedder
