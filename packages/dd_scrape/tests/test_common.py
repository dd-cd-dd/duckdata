"""Offline tests for the engine's HTTP path: a canned adapter mounted on a throwaway niquests session.

The canned body goes through a real urllib3 ``HTTPResponse`` (undecoded, ``Content-Length`` enforced), so a short body
raises exactly as it would on the wire, and ``_get`` runs for real: request headers, status classification,
``Retry-After``, the polite delay and tenacity's retries are all exercised. Only the socket is missing.
"""

import gzip
import http
import io
import json
import ssl
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Final, override

import niquests
import pytest
import urllib3
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from tenacity import RetryCallState
from urllib3.response import HTTPResponse

from dd_scrape.bls import CE, Download, PermanentError, TransientError, _common, download

BODY: Final = b"footnote_code\tfootnote_text\r\nA\tData unavailable due to the 2025 lapse in appropriations.\r\n" * 40
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
URL: Final = "https://download.bls.gov/pub/time.series/ce/ce.footnote"
RECORDED: Final = frozenset({"User-Agent", "Accept-Encoding", "If-Modified-Since"})
"""The request headers each attempt records (niquests adds Accept, Connection and the like)."""
type Body = bytes | tuple[bytes, int]
"""A complete body, or ``(body, n)``: the connection drops after ``n`` of its bytes."""


class Dropped(io.BytesIO):
    """A body whose connection drops after ``after`` bytes: urllib3 raises ``IncompleteRead`` as on the wire."""

    def __init__(self, data: bytes, after: int) -> None:
        super().__init__(data)
        self.after: int = after

    @override
    def read(self, size: int | None = -1, /) -> bytes:
        left: int = self.after - self.tell()
        if left <= 0:
            raise urllib3.exceptions.IncompleteRead(self.tell(), 1)
        return super().read(left if size is None or size < 0 else min(size, left))


def record(request: PreparedRequest, sent: list[dict[str, str]]) -> None:
    """Append one attempt: its URL and the request headers in ``RECORDED``."""
    assert isinstance(request.url, str)
    attempt: dict[str, str] = {"url": request.url}
    for k, v in request.headers.items() if request.headers else ():
        match k, v:
            case str(key), str(value) if key in RECORDED:
                attempt[key] = value
    sent.append(attempt)


class Canned(HTTPAdapter):
    """Answers every request with the same status, headers and body, served afresh for every attempt."""

    def __init__(self, status: int, headers: Mapping[str, str], body: Body, sent: list[dict[str, str]]) -> None:
        super().__init__()
        self.status: int = status
        self.headers: dict[str, str] = dict(headers)
        self.body: Body = body
        self.sent: list[dict[str, str]] = sent

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        record(request, self.sent)
        match self.body:
            case bytes(data):
                fp: io.BytesIO = io.BytesIO(data)
            case (data, after):
                fp = Dropped(data, after)
        raw = HTTPResponse(
            body=fp,
            headers=self.headers,
            status=self.status,
            reason=http.HTTPStatus(self.status).phrase,
            preload_content=False,
            decode_content=False,
            enforce_content_length=True,
            request_method="GET",
        )
        return self.build_response(request, raw)


class Failing(HTTPAdapter):
    """Fails every request the way niquests does when the connection itself fails (DNS, refused, timeout, TLS)."""

    def __init__(self, error: Exception, sent: list[dict[str, str]]) -> None:
        super().__init__()
        self.error: Exception = error
        self.sent: list[dict[str, str]] = sent

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        record(request, self.sent)
        raise self.error


def mount(monkeypatch: pytest.MonkeyPatch, adapter: HTTPAdapter) -> None:
    session = niquests.Session()
    session.mount("https://", adapter)
    monkeypatch.setattr(_common, "_SESSION", session)


def serve(
    monkeypatch: pytest.MonkeyPatch, status: int, headers: Mapping[str, str], body: Body = b""
) -> list[dict[str, str]]:
    """Serve one canned response to every attempt; returns the list the attempts are recorded in."""
    sent: list[dict[str, str]] = []
    mount(monkeypatch, Canned(status, headers, body, sent))
    return sent


def cert_failure() -> niquests.exceptions.SSLError:
    """What a bad certificate looks like from niquests: its ``SSLError`` wraps urllib3's, which wraps ``ssl``'s."""
    cert = ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")
    wrapped = urllib3.exceptions.SSLError(cert)
    wrapped.__context__ = cert
    outer = niquests.exceptions.SSLError(wrapped)
    outer.__cause__ = wrapped
    return outer


@pytest.fixture(autouse=True)
def naps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """No real waiting: tenacity's backoff is zero and every ``time.sleep`` (polite delay, Retry-After) is recorded."""

    def zero(state: RetryCallState) -> float:
        return 0.0

    slept: list[float] = []
    monkeypatch.setattr(_common, "_BACKOFF", zero)
    monkeypatch.setattr(time, "sleep", slept.append)
    return slept


def fetch_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, headers: Mapping[str, str], body: bytes
) -> tuple[Download, list[dict[str, str]]]:
    sent: list[dict[str, str]] = serve(monkeypatch, 200, headers, body)
    return download(CE, "ce.footnote", tmp_path), sent


def test_download_gzip_with_length(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, naps: list[float]) -> None:
    wire: bytes = gzip.compress(BODY)
    headers: dict[str, str] = {
        "Content-Encoding": "gzip",
        "Content-Length": str(len(wire)),
        "Last-Modified": LAST_MODIFIED,
    }
    dl, sent = fetch_once(monkeypatch, tmp_path, headers, wire)
    assert sent == [{"url": URL, "User-Agent": _common.USER_AGENT, "Accept-Encoding": "gzip"}]
    assert naps == [_common.POLITE_DELAY_S]  # one request, one polite delay, no backoff
    assert dl.status == "downloaded"
    assert (tmp_path / "ce.footnote").read_bytes() == BODY  # the cache holds the decompressed file
    assert dl.meta["content_length"] == len(BODY) > len(wire)
    assert dl.meta["url"] == URL
    assert json.loads((tmp_path / "ce.footnote.meta.json").read_text())["last_modified"] == LAST_MODIFIED


def test_download_chunked_gzip(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # urllib3 strips the chunk framing; what reaches us is the gzip stream with no Content-Length.
    headers: dict[str, str] = {
        "Content-Encoding": "gzip",
        "Transfer-Encoding": "chunked",
        "Last-Modified": LAST_MODIFIED,
    }
    dl, _ = fetch_once(monkeypatch, tmp_path, headers, gzip.compress(BODY))
    assert (tmp_path / "ce.footnote").read_bytes() == BODY
    assert dl.meta["content_length"] == len(BODY)


def test_download_chunked_identity_without_length(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    headers: dict[str, str] = {"Transfer-Encoding": "chunked", "Last-Modified": LAST_MODIFIED}
    dl, _ = fetch_once(monkeypatch, tmp_path, headers, BODY)
    assert (tmp_path / "ce.footnote").read_bytes() == BODY
    assert dl.meta["content_length"] == len(BODY)


@pytest.mark.parametrize(
    ("headers", "body", "match"),
    [
        # gzip trailer (CRC32 + ISIZE) cut off: the declared length matches what was sent, only gzip can tell.
        (
            {"Content-Encoding": "gzip", "Content-Length": str(len(gzip.compress(BODY)) - 8)},
            gzip.compress(BODY)[:-8],
            "truncated gzip",
        ),
        # Chunked gzip whose stream ends early but whose chunk framing is complete.
        ({"Content-Encoding": "gzip", "Transfer-Encoding": "chunked"}, gzip.compress(BODY)[:-20], "truncated gzip"),
        ({"Content-Encoding": "gzip"}, b"not gzip at all", "corrupt gzip"),
        # The connection drops mid-body: urllib3 raises IncompleteRead, niquests ChunkedEncodingError, we retry.
        ({"Transfer-Encoding": "chunked"}, (BODY, 1000), "body failed after 1,000 bytes"),
        # Fewer bytes than Content-Length: urllib3 enforces the length before our own check does.
        ({"Content-Length": str(len(BODY) + 10)}, BODY, "body failed"),
    ],
    ids=["gzip-trailer-cut", "chunked-gzip-short", "not-gzip", "dropped-mid-body", "short-identity"],
)
def test_download_truncated_is_retried_and_leaves_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    headers: dict[str, str],
    body: Body,
    match: str,
) -> None:
    sent: list[dict[str, str]] = serve(monkeypatch, 200, headers | {"Last-Modified": LAST_MODIFIED}, body)
    with pytest.raises(TransientError, match=match):
        download(CE, "ce.footnote", tmp_path)
    assert len(sent) == 5  # retried until the attempts ran out, then the original error is reraised
    assert list(tmp_path.iterdir()) == []  # no .part, no cache file, no sidecar


def test_download_rejects_unknown_encoding(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    headers: dict[str, str] = {"Content-Encoding": "br", "Content-Length": "3", "Last-Modified": LAST_MODIFIED}
    with pytest.raises(PermanentError, match="'br'"):
        fetch_once(monkeypatch, tmp_path, headers, b"xyz")


def test_download_not_modified(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "ce.footnote").write_bytes(BODY)
    (tmp_path / "ce.footnote.meta.json").write_text(
        json.dumps(
            {
                "url": URL,
                "last_modified": LAST_MODIFIED,
                "content_length": len(BODY),
                "fetched_at": "2026-11-03T00:00:00+00:00",
            }
        )
    )
    sent: list[dict[str, str]] = serve(monkeypatch, 304, {"Last-Modified": LAST_MODIFIED})
    dl: Download = download(CE, "ce.footnote", tmp_path)
    assert sent == [
        {"url": URL, "User-Agent": _common.USER_AGENT, "Accept-Encoding": "gzip", "If-Modified-Since": LAST_MODIFIED}
    ]
    assert dl.status == "not_modified"
    assert dl.meta["content_length"] == len(BODY)
    assert (tmp_path / "ce.footnote").read_bytes() == BODY  # the cache is kept


def test_download_forbidden_is_not_retried(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, naps: list[float]) -> None:
    sent: list[dict[str, str]] = serve(monkeypatch, 403, {"Content-Length": "0"})
    with pytest.raises(PermanentError, match="HTTP 403 Forbidden") as e:
        download(CE, "ce.footnote", tmp_path)
    assert e.value.status == 403
    assert len(sent) == 1 and naps == [_common.POLITE_DELAY_S]  # a 403 risks a ban: never repeated
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("status", "headers", "retry_after"),
    [
        (429, {"Retry-After": "7"}, 7.0),
        (503, {"Retry-After": "7"}, 7.0),
        (503, {}, 0.0),
        (503, {"Retry-After": LAST_MODIFIED}, 0.0),  # an HTTP-date Retry-After gets plain backoff
        (500, {"Retry-After": "7"}, 0.0),  # only 429/503 carry a meaningful Retry-After
    ],
    ids=["429", "503", "503-no-header", "503-http-date", "500"],
)
def test_download_throttled_waits_retry_after(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    naps: list[float],
    *,
    status: int,
    headers: dict[str, str],
    retry_after: float,
) -> None:
    sent: list[dict[str, str]] = serve(monkeypatch, status, headers | {"Content-Length": "0"})
    with pytest.raises(TransientError, match=f"HTTP {status}") as e:
        download(CE, "ce.footnote", tmp_path)
    assert (e.value.status, e.value.retry_after) == (status, retry_after)  # the original error, reraised
    assert len(sent) == 5
    # Five polite delays and, between attempts, four waits of at least Retry-After (the backoff itself is zeroed).
    assert sorted(naps) == sorted([_common.POLITE_DELAY_S] * 5 + [retry_after] * 4)


@pytest.mark.parametrize(
    ("error", "expected", "attempts"),
    [
        (niquests.exceptions.ConnectionError("refused"), TransientError, 5),
        (niquests.exceptions.ConnectTimeout("connect"), TransientError, 5),
        (niquests.exceptions.ReadTimeout("read"), TransientError, 5),
        (niquests.exceptions.SSLError("EOF during handshake"), TransientError, 5),  # no certificate error in the chain
        (cert_failure(), PermanentError, 1),
    ],
    ids=["refused", "connect-timeout", "read-timeout", "tls-eof", "bad-certificate"],
)
def test_get_classifies_connection_failures(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    error: Exception,
    expected: type[Exception],
    attempts: int,
) -> None:
    sent: list[dict[str, str]] = []
    mount(monkeypatch, Failing(error, sent))
    with pytest.raises(expected, match=URL):
        download(CE, "ce.footnote", tmp_path)
    assert len(sent) == attempts
    assert list(tmp_path.iterdir()) == []


def test_discover_lists_directory_with_trailing_slash(monkeypatch: pytest.MonkeyPatch) -> None:
    html: bytes = b'<pre>10/14/2026  8:30 AM        12345 <A HREF="/pub/time.series/ce/ce.footnote">ce.footnote</A>'
    sent: list[dict[str, str]] = serve(monkeypatch, 200, {"Content-Encoding": "gzip"}, gzip.compress(html))
    entries: list[_common.ListingEntry] = _common.discover(CE)
    # pathlib drops the trailing slash; the IIS index needs it (the server would otherwise redirect, which we refuse)
    assert [s["url"] for s in sent] == ["https://download.bls.gov/pub/time.series/ce/"]
    assert [(e.name, e.size, e.kind) for e in entries] == [("ce.footnote", 12345, "table")]


def test_convert_removes_part_on_interrupt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ctrl-C during the long invariant collect (a ``BaseException``) must not leave ``.parquet.part`` behind."""

    def interrupt(*args: object) -> int:
        raise KeyboardInterrupt

    src: Path = tmp_path / "ce.footnote"
    src.write_bytes(BODY)
    monkeypatch.setattr(_common, "check_invariants", interrupt)
    meta = _common.CacheMeta(url="u", last_modified=LAST_MODIFIED, content_length=len(BODY), fetched_at="t")
    with pytest.raises(KeyboardInterrupt):
        _common.convert(CE, "ce.footnote", src, tmp_path / "raw", meta)
    assert not list((tmp_path / "raw").iterdir())
