"""Client of the service's `POST /v1/ask`, timed from the harness side."""

import json
import time
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from urllib.parse import urlsplit

from clipcite.evals.metrics import Span

TIMEOUT_S = 30.0


class ServiceError(Exception):
    """The service could not be reached or did not answer as `api/openapi.yaml` says."""


@dataclass(frozen=True)
class CitedMoment:
    video_slug: str
    span: Span


@dataclass(frozen=True)
class Answer:
    citations: list[CitedMoment]
    # The whole request and response as the client sees them; `service_ms` is the service's
    # own `usage.ms`, kept to tell network time apart from work in the service.
    client_ms: float
    service_ms: int


class Service:
    """One kept-alive connection to an http(s) target.

    Only the first request pays for connecting, so the median is that of a warm service. On
    Windows that also keeps out the 2 s that `localhost` spends trying IPv6 first when the
    service listens on 127.0.0.1 only, as in docker-compose.yml.
    """

    def __init__(self, target: str) -> None:
        url = urlsplit(target)
        connection = HTTPSConnection if url.scheme == "https" else HTTPConnection
        self._connection = connection(url.netloc, timeout=TIMEOUT_S)
        self._path = f"{url.path.rstrip('/')}/v1/ask"
        self._target = target

    def close(self) -> None:
        self._connection.close()

    def ask(self, corpus: str, question: str, pipeline: str | None) -> Answer:
        """Asks one question; `pipeline` is sent only for a variant other than the served one."""
        body = {"question": question, "corpus": corpus}
        if pipeline is not None:
            body["pipeline"] = pipeline
        started = time.perf_counter()
        try:
            self._connection.request(
                "POST", self._path, json.dumps(body), {"Content-Type": "application/json"}
            )
            response = self._connection.getresponse()
            raw = response.read()
        except (OSError, HTTPException) as error:
            raise ServiceError(f"could not reach {self._target}: {error!r}") from error
        client_ms = (time.perf_counter() - started) * 1000
        if response.status != 200:
            raise ServiceError(f"POST {self._path} answered {response.status}")
        try:
            payload = json.loads(raw)
            citations = [
                CitedMoment(c["video_slug"], (float(c["t_start_s"]), float(c["t_end_s"])))
                for c in payload["citations"]
            ]
            return Answer(citations, client_ms, int(payload["usage"]["ms"]))
        except (KeyError, TypeError, ValueError) as error:
            message = f"POST {self._path} answered an unexpected body: {error!r}"
            raise ServiceError(message) from error
