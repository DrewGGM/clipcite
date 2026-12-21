"""The hosted adapter with no network: the HTTP call is replaced and every socket refuses."""

import io
import json
import socket
import urllib.error
import urllib.request
from email.message import Message
from typing import Any

import pytest

from clipcite.providers import workers_ai
from clipcite.providers.base import ProviderUnavailableError
from clipcite.providers.registry import get_embedder

ACCOUNT = "0123456789abcdef0123456789abcdef"
URL = (
    f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/@cf/qwen/qwen3-embedding-0.6b"
)


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object) -> None:
        raise AssertionError("the network was reached")

    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.fixture
def keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token-de-prueba")


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, dict[str, Any]]]:
    calls: list[tuple[str, str, dict[str, Any]]] = []

    def answer(url: str, token: str, body: dict[str, Any]) -> dict[str, Any]:
        calls.append((url, token, body))
        texts = body.get("queries") or body.get("documents") or []
        data = [[float(i)] * 1024 for i in range(len(texts))]
        return {"success": True, "result": {"shape": [len(texts), 1024], "data": data}}

    monkeypatch.setattr(workers_ai, "post_json", answer)
    return calls


@pytest.mark.parametrize("missing", ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"])
@pytest.mark.usefixtures("keys")
def test_without_its_keys_the_adapter_does_not_start(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.delenv(missing)
    with pytest.raises(ProviderUnavailableError, match=missing):
        get_embedder("workers_ai", "public")


@pytest.mark.usefixtures("keys")
def test_queries_and_documents_go_in_their_own_field(
    sent: list[tuple[str, str, dict[str, Any]]],
) -> None:
    embedder = get_embedder("workers_ai", "public")
    assert embedder.hosted is True
    assert embedder.model == "workers_ai:@cf/qwen/qwen3-embedding-0.6b"
    assert embedder.embed(["¿qué es una clave?"], "query") == [[0.0] * 1024]
    assert embedder.embed(["a", "b"], "document") == [[0.0] * 1024, [1.0] * 1024]
    assert sent == [
        (URL, "token-de-prueba", {"queries": ["¿qué es una clave?"]}),
        (URL, "token-de-prueba", {"documents": ["a", "b"]}),
    ]


@pytest.mark.usefixtures("keys")
def test_an_unsuccessful_answer_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    answer = {"success": False, "errors": [{"code": 7}, "texto"]}
    monkeypatch.setattr(workers_ai, "post_json", lambda *args: answer)
    with pytest.raises(ProviderUnavailableError, match="workers_ai"):
        get_embedder("workers_ai", "public").embed(["a"], "document")


@pytest.mark.usefixtures("keys")
def test_an_answer_without_vectors_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workers_ai, "post_json", lambda *args: {"success": True})
    with pytest.raises(ProviderUnavailableError, match="without vectors"):
        get_embedder("workers_ai", "public").embed(["a"], "document")


def test_an_http_error_status_is_a_refusal_that_names_only_the_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def urlopen(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        body = io.BytesIO(b'{"errors": [{"message": "texto enviado"}]}')
        raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", Message(), body)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(ProviderUnavailableError, match="HTTP 401") as refused:
        workers_ai.post_json(URL, "secreto", {"documents": ["texto enviado"]})
    assert "texto" not in str(refused.value)


def test_a_reply_that_is_not_json_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", lambda request, timeout: Reply(b"<html>"))
    with pytest.raises(ProviderUnavailableError, match="not JSON"):
        workers_ai.post_json(URL, "secreto", {"documents": ["a"]})


class Reply(io.BytesIO):
    def __enter__(self) -> "Reply":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def test_post_json_sends_an_authorized_json_post_with_a_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[urllib.request.Request, float]] = []

    def urlopen(request: urllib.request.Request, timeout: float) -> Reply:
        seen.append((request, timeout))
        return Reply(b'{"success": true}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert workers_ai.post_json(URL, "secreto", {"documents": ["a"]}) == {"success": True}
    [(request, timeout)] = seen
    assert (request.full_url, request.get_method(), timeout) == (URL, "POST", 60)
    assert request.get_header("Authorization") == "Bearer secreto"
    assert request.get_header("Content-type") == "application/json"
    assert json.loads(request.data) == {"documents": ["a"]}  # type: ignore[arg-type]
