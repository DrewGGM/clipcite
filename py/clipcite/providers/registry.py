"""The only way to obtain a provider adapter (ADR-0004).

An adapter module `clipcite.providers.<name>` exposes its classes as `EMBEDDER`, `RERANKER` or
`GENERATOR`. Each class declares `hosted` itself; the registry checks it, and the corpus
visibility, before creating the adapter. Importing the module must load nothing beyond the
standard library and `clipcite` and open no socket: an SDK is imported inside the adapter, so a
refused adapter never loads a client. test_registry.py imports every module of this package in a
fresh interpreter to check it.
"""

import importlib
import re
from typing import Any, cast

from clipcite.corpus.visibility import PrivateCorpusError
from clipcite.index.bundle import VISIBILITIES
from clipcite.providers.base import Embedder, Generator, Reranker

ADAPTER_KINDS = ("EMBEDDER", "RERANKER", "GENERATOR")
_NAME = re.compile(r"[a-z][a-z0-9_]*")
NOT_ADAPTERS = frozenset({"base", "registry"})


class ProviderError(LookupError):
    """No usable adapter by that name and kind."""


def get_embedder(name: str, visibility: str) -> Embedder:
    return cast("Embedder", _adapter_class("EMBEDDER", name, visibility)())


def get_reranker(name: str, visibility: str) -> Reranker:
    return cast("Reranker", _adapter_class("RERANKER", name, visibility)())


def get_generator(name: str, visibility: str) -> Generator:
    return cast("Generator", _adapter_class("GENERATOR", name, visibility)())


def _adapter_class(kind: str, name: str, visibility: str) -> type[Any]:
    if visibility not in VISIBILITIES:
        raise ValueError(f"unknown corpus visibility {visibility!r}")
    module_name = f"{__package__}.{name}"
    if not _NAME.fullmatch(name) or name in NOT_ADAPTERS:
        raise ProviderError(f"no provider {name!r}")
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as error:
        if error.name != module_name:
            raise  # the adapter exists, but something it imports is missing
        raise ProviderError(f"no provider {name!r}") from error
    cls = getattr(module, kind, None)
    if not isinstance(cls, type):
        raise ProviderError(f"provider {name!r} has no {kind.lower()}")
    hosted = vars(cls).get("hosted")
    if not isinstance(hosted, bool):
        raise ProviderError(f"{name}.{kind} must declare hosted = True or False on its class")
    if hosted and visibility == "private":
        raise PrivateCorpusError(
            f"{name} sends its input off this machine; a private corpus uses local adapters only"
        )
    return cls
