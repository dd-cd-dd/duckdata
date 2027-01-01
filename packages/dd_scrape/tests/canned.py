"""An adapter in place of the socket: every request is answered with one response."""

import http
import io
from collections.abc import Mapping
from typing import override

import niquests
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

type Sent = list[tuple[str, str, dict[str, str]]]
"""Every attempt the adapter saw: ``(method, url, request headers)``."""


class Canned(HTTPAdapter):
    """Answers every request with the same status, headers and body, served afresh for every
    attempt.
    """

    def __init__(self, status: int, headers: Mapping[str, str], body: bytes, sent: Sent) -> None:
        super().__init__()
        self.status: int = status
        self.headers: dict[str, str] = dict(headers)
        self.body: bytes = body
        self.sent: Sent = sent

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.method, str)
        assert isinstance(request.url, str)
        assert request.headers is not None
        headers: dict[str, str] = {
            k: v for k, v in request.headers.items() if isinstance(k, str) and isinstance(v, str)
        }
        self.sent.append((request.method, request.url, headers))
        raw = HTTPResponse(
            body=io.BytesIO(self.body),
            headers=self.headers,
            status=self.status,
            reason=http.HTTPStatus(self.status).phrase,
            preload_content=False,
            decode_content=False,
            enforce_content_length=True,
            request_method="GET",
        )
        return self.build_response(request, raw)
