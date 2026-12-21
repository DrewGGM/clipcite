"""Qwen3-Embedding-0.6B on Cloudflare Workers AI through its REST API. Hosted: the registry
refuses it for a private corpus before this class is created. The account and the token come
from CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN."""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Literal

from clipcite.providers.base import ProviderUnavailableError, model_config

_RUN = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
TIMEOUT_S = 60


def post_json(url: str, token: str, body: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(  # noqa: S310 -- the URL is built from the https constant
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:  # noqa: S310 -- as above
            answer: dict[str, Any] = json.load(reply)
    except json.JSONDecodeError as error:
        raise ProviderUnavailableError("workers_ai sent a reply that is not JSON") from error
    # Cloudflare answers a bad token, request or quota with an HTTP error status.
    except urllib.error.HTTPError as error:
        raise ProviderUnavailableError(f"workers_ai refused the call: HTTP {error.code}") from error
    return answer


def _required(variable: str) -> str:
    value = os.environ.get(variable)
    if not value:
        raise ProviderUnavailableError(f"workers_ai needs {variable} in the environment")
    return value


class WorkersAiEmbedder:
    hosted = True

    def __init__(self) -> None:
        config = model_config("embedders", "workers_ai")
        account = urllib.parse.quote(_required("CLOUDFLARE_ACCOUNT_ID"), safe="")
        self._token = _required("CLOUDFLARE_API_TOKEN")
        self._url = _RUN.format(account=account, model=config["model"])
        self.model = f"workers_ai:{config['model']}"

    def embed(self, texts: list[str], kind: Literal["query", "document"]) -> list[list[float]]:
        # The model adds its default query instruction to `queries` and nothing to `documents`.
        field = "queries" if kind == "query" else "documents"
        answer = post_json(self._url, self._token, {field: texts})
        result = answer.get("result")
        vectors = result.get("data") if isinstance(result, dict) else None
        if answer.get("success") is not True:
            # Error codes only: the answer may echo the texts sent.
            codes = [e.get("code") for e in answer.get("errors") or [] if isinstance(e, dict)]
            raise ProviderUnavailableError(f"workers_ai refused the call: error codes {codes}")
        if not isinstance(vectors, list):
            raise ProviderUnavailableError("workers_ai answered without vectors")
        return vectors


EMBEDDER = WorkersAiEmbedder
