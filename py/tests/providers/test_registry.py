import importlib
import pkgutil
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Iterator
from pathlib import Path
from types import ModuleType
from typing import ClassVar, Literal

import pytest

import clipcite.providers
from clipcite.corpus.visibility import PrivateCorpusError
from clipcite.providers.base import GenResult
from clipcite.providers.registry import (
    ADAPTER_KINDS,
    NOT_ADAPTERS,
    ProviderError,
    get_embedder,
    get_generator,
    get_reranker,
)


class Transport:
    """Stands in for the network: every adapter call goes through it and is counted."""

    calls: ClassVar[list[str]] = []

    @classmethod
    def send(cls, what: str) -> None:
        cls.calls.append(what)


class HostedEmbedder:
    hosted = True

    def __init__(self) -> None:
        Transport.send("connect")

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        Transport.send(f"embed {kind}")
        return [[0.0] for _ in texts]


class LocalEmbedder:
    hosted = False

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        return [[float(len(text))] for text in texts]


class HostedReranker:
    hosted = True

    def __init__(self) -> None:
        Transport.send("connect")

    def rerank(self, query: str, docs: list[str]) -> list[float]:
        Transport.send("rerank")
        return [0.0 for _ in docs]


class HostedGenerator:
    hosted = True

    def __init__(self) -> None:
        Transport.send("connect")

    def generate(self, system: str, user: str, max_tokens: int) -> GenResult:
        Transport.send("generate")
        return GenResult(text="", input_tokens=0, output_tokens=0)


class Undeclared:
    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        return []


class NotABool:
    hosted = "yes"


def _adapter_module(name: str, **adapters: type) -> ModuleType:
    module = ModuleType(f"clipcite.providers.{name}")
    for kind, cls in adapters.items():
        setattr(module, kind, cls)
    return module


@pytest.fixture(autouse=True)
def adapters(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test adapter modules under clipcite.providers, as T-017 adds the real ones."""
    Transport.calls.clear()
    modules = [
        _adapter_module(
            "cloud", EMBEDDER=HostedEmbedder, RERANKER=HostedReranker, GENERATOR=HostedGenerator
        ),
        _adapter_module("onbox", EMBEDDER=LocalEmbedder),
        _adapter_module("undeclared", EMBEDDER=Undeclared),
        _adapter_module("notabool", EMBEDDER=NotABool),
    ]
    for module in modules:
        monkeypatch.setitem(sys.modules, module.__name__, module)


def test_a_private_corpus_never_gets_a_hosted_adapter_and_nothing_reaches_the_network() -> None:
    for get in (get_embedder, get_reranker, get_generator):
        with pytest.raises(PrivateCorpusError, match="cloud"):
            get("cloud", "private")
    assert Transport.calls == []


def test_a_public_corpus_gets_the_hosted_adapter() -> None:
    embedder = get_embedder("cloud", "public")
    assert embedder.embed(["hola"], "query") == [[0.0]]
    assert get_reranker("cloud", "public").rerank("q", ["a", "b"]) == [0.0, 0.0]
    assert get_generator("cloud", "public").generate("s", "u", 10).text == ""
    assert Transport.calls == ["connect", "embed query", "connect", "rerank", "connect", "generate"]


def test_a_private_corpus_gets_a_local_adapter() -> None:
    assert get_embedder("onbox", "private").embed(["abc"], "document") == [[3.0]]


@pytest.mark.parametrize("visibility", ["Private", "secret", ""])
def test_an_unknown_visibility_fails_closed(visibility: str) -> None:
    with pytest.raises(ValueError, match="visibility"):
        get_embedder("onbox", visibility)
    with pytest.raises(ValueError, match="visibility"):
        get_embedder("cloud", visibility)
    assert Transport.calls == []


@pytest.mark.parametrize("name", ["undeclared", "notabool"])
def test_an_adapter_that_does_not_declare_hosted_is_refused(name: str) -> None:
    with pytest.raises(ProviderError, match="hosted"):
        get_embedder(name, "public")


def test_an_adapter_inherits_no_hosted_default() -> None:
    class Child(LocalEmbedder):
        pass

    sys.modules["clipcite.providers.child"] = _adapter_module("child", EMBEDDER=Child)
    try:
        with pytest.raises(ProviderError, match="hosted"):
            get_embedder("child", "public")
    finally:
        del sys.modules["clipcite.providers.child"]


@pytest.mark.parametrize("name", ["missing", "base", "registry", "../os", "Cloud", ""])
def test_an_unknown_provider_name_is_refused(name: str) -> None:
    with pytest.raises(ProviderError):
        get_embedder(name, "public")


def test_a_provider_without_that_kind_of_adapter_is_refused() -> None:
    with pytest.raises(ProviderError, match="onbox"):
        get_reranker("onbox", "public")


def _adapter_module_names() -> list[str]:
    package = clipcite.providers
    return [
        info.name
        for info in pkgutil.iter_modules(package.__path__)
        if info.name not in NOT_ADAPTERS
    ]


def _shipped_adapters() -> Iterator[tuple[str, str, type]]:
    for name in _adapter_module_names():
        module = importlib.import_module(f"clipcite.providers.{name}")
        for kind in ADAPTER_KINDS:
            cls = getattr(module, kind, None)
            if cls is not None:
                yield name, kind, cls


def _without_hosted(adapters: Iterable[tuple[str, str, type]]) -> list[str]:
    return [
        f"{name}.{kind}"
        for name, kind, cls in adapters
        if not isinstance(vars(cls).get("hosted"), bool)
    ]


def test_the_package_ships_the_three_embedders_and_each_declares_hosted() -> None:
    shipped = list(_shipped_adapters())
    assert {(name, kind) for name, kind, _ in shipped} == {
        ("fake", "EMBEDDER"),
        ("local_st", "EMBEDDER"),
        ("workers_ai", "EMBEDDER"),
    }
    assert _without_hosted(shipped) == []


def test_the_walk_over_shipped_adapters_catches_one_without_hosted() -> None:
    class Child(LocalEmbedder):
        pass

    adapters = [("onbox", "EMBEDDER", LocalEmbedder), ("undeclared", "EMBEDDER", Undeclared)]
    adapters += [("notabool", "EMBEDDER", NotABool), ("child", "EMBEDDER", Child)]
    assert _without_hosted(adapters) == [
        "undeclared.EMBEDDER",
        "notabool.EMBEDDER",
        "child.EMBEDDER",
    ]


def test_the_import_contract_protects_every_adapter_module() -> None:
    """Only the registry may import an adapter, so the visibility check cannot be skipped."""
    config = tomllib.loads(
        (Path(__file__).resolve().parents[3] / "pyproject.toml").read_text("utf-8")
    )
    [contract] = [
        contract
        for contract in config["tool"]["importlinter"]["contracts"]
        if contract["type"] == "protected"
    ]
    adapters = {f"clipcite.providers.{name}" for name in _adapter_module_names()}
    assert set(contract["protected_modules"]) == adapters
    assert contract["allowed_importers"] == ["clipcite.providers.registry"]


# Run in a fresh interpreter: report the top-level packages that importing the module loads, and
# fail if it opens a socket.
_IMPORT_PROBE = """
import socket, sys
def refuse(*args):
    raise OSError("network at import time")
socket.socket.connect = refuse
before = set(sys.modules)
__import__(sys.argv[1])
print(" ".join(sorted({name.split(".")[0] for name in set(sys.modules) - before})))
"""


def loaded_on_import(module: str) -> list[str]:
    """Packages beyond the standard library and clipcite that importing `module` loads."""
    result = subprocess.run(  # noqa: S603 -- this interpreter and a fixed script
        [sys.executable, "-I", "-c", _IMPORT_PROBE, module],
        capture_output=True,
        text=True,
        check=True,
    )
    return [
        root for root in result.stdout.split() if root not in sys.stdlib_module_names | {"clipcite"}
    ]


def test_the_import_probe_sees_third_party_packages_and_only_them() -> None:
    assert loaded_on_import("json") == []
    assert loaded_on_import("clipcite.providers.base") == []
    assert "psycopg" in loaded_on_import("clipcite.corpus.visibility")


def test_no_shipped_adapter_module_loads_an_sdk_or_opens_a_socket_on_import() -> None:
    for name in _adapter_module_names():
        assert loaded_on_import(f"clipcite.providers.{name}") == [], name


def test_an_adapter_missing_one_of_its_own_dependencies_is_not_reported_as_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(name: str) -> ModuleType:
        raise ModuleNotFoundError("No module named 'somesdk'", name="somesdk")

    monkeypatch.setattr(importlib, "import_module", broken)
    with pytest.raises(ModuleNotFoundError, match="somesdk"):
        get_embedder("cloud", "public")
