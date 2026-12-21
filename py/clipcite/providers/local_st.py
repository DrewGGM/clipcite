"""Qwen3-Embedding-0.6B on this machine through sentence-transformers, the adapter a private
corpus can use. The library and torch come from the optional extra `local-embeddings`, which the
continuous integration does not install; they are imported when the adapter is created."""

from typing import Any, Literal

from clipcite.providers.base import ProviderUnavailableError, model_config

# The packages of the extra itself; any other missing module is a broken install, not a missing
# extra, and is raised as it is.
_EXTRA = frozenset({"sentence_transformers", "torch"})


class LocalSentenceTransformer:
    hosted = False

    def __init__(self) -> None:
        config = model_config("embedders", "local_st")
        try:
            from sentence_transformers import SentenceTransformer
        except ModuleNotFoundError as error:
            if (error.name or "").split(".")[0] not in _EXTRA:
                raise
            raise ProviderUnavailableError(
                "local_st needs the optional extra: uv sync --extra local-embeddings"
            ) from error
        self.model = f"local_st:{config['model']}@{config['revision']}"
        # The model's own prompts: an instruction before queries, nothing before documents.
        # Weights load only from safetensors (CONTRIBUTING.md, dependencies).
        self._model: Any = SentenceTransformer(
            config["model"],
            revision=config["revision"],
            model_kwargs={"use_safetensors": True},
        )

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        encode = self._model.encode_query if kind == "query" else self._model.encode_document
        vectors = encode(texts, normalize_embeddings=True)
        return [[float(x) for x in vector] for vector in vectors]


EMBEDDER = LocalSentenceTransformer
