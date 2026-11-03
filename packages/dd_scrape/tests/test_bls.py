"""Offline tests for the engine's download path: real ``http.client.HTTPResponse`` objects parsed from a socketpair."""

import gzip
import http.client
import json
import socket
from collections.abc import Callable, Generator, Mapping
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Final

import pytest
from tenacity import RetryCallState

from dd_scrape import bls
from dd_scrape.bls import Download, PermanentError, TransientError, download
from dd_scrape.ces import CE

BODY: Final = b"footnote_code\tfootnote_text\r\nA\tData unavailable due to the 2025 lapse in appropriations.\r\n" * 40
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
type Get = Callable[[str, Mapping[str, str]], AbstractContextManager[http.client.HTTPResponse]]


def response(status: str, headers: Mapping[str, str], body: bytes) -> bytes:
    return f"HTTP/1.1 {status}\r\n{''.join(f'{k}: {v}\r\n' for k, v in headers.items())}\r\n".encode() + body


def chunked(body: bytes, size: int = 500) -> bytes:
    return b"".join(
        f"{len(c):x}\r\n".encode() + c + b"\r\n" for c in (body[i : i + size] for i in range(0, len(body), size))
    )


def server(raw: bytes, sent: list[dict[str, str]]) -> Get:
    """A stand-in for ``bls._get`` that parses ``raw`` with the real ``HTTPResponse`` (so chunking, lengths and
    ``IncompleteRead`` behave exactly as on the wire) and records the request headers of every attempt."""

    @contextmanager
    def get(path: str, headers: Mapping[str, str]) -> Generator[http.client.HTTPResponse]:
        sent.append({"path": path, **headers})
        ours, theirs = socket.socketpair()
        with ours, theirs:
            theirs.sendall(raw)
            theirs.shutdown(socket.SHUT_WR)  # EOF after the canned bytes, like a server dropping the connection
            resp: http.client.HTTPResponse = http.client.HTTPResponse(ours, method="GET")
            resp.begin()
            try:
                yield resp
            finally:
                resp.close()

    return get


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    def zero(state: RetryCallState) -> float:
        return 0.0

    monkeypatch.setattr(bls, "_BACKOFF", zero)


def fetch_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, raw: bytes) -> tuple[Download, list[dict[str, str]]]:
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(bls, "_get", server(raw, sent))
    return download(CE, "ce.footnote", tmp_path), sent


def test_download_gzip_with_length(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    wire: bytes = gzip.compress(BODY)
    headers: dict[str, str] = {
        "Content-Encoding": "gzip",
        "Content-Length": str(len(wire)),
        "Last-Modified": LAST_MODIFIED,
    }
    dl, sent = fetch_once(monkeypatch, tmp_path, response("200 OK", headers, wire))
    assert sent == [{"path": "/pub/time.series/ce/ce.footnote"}]
    assert dl.status == "downloaded"
    assert (tmp_path / "ce.footnote").read_bytes() == BODY  # the cache holds the decompressed file
    assert dl.meta["content_length"] == len(BODY) > len(wire)
    assert dl.meta["url"] == "https://download.bls.gov/pub/time.series/ce/ce.footnote"
    assert json.loads((tmp_path / "ce.footnote.meta.json").read_text())["last_modified"] == LAST_MODIFIED


def test_download_chunked_gzip(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    headers: dict[str, str] = {
        "Content-Encoding": "gzip",
        "Transfer-Encoding": "chunked",
        "Last-Modified": LAST_MODIFIED,
    }
    dl, _ = fetch_once(monkeypatch, tmp_path, response("200 OK", headers, chunked(gzip.compress(BODY)) + b"0\r\n\r\n"))
    assert (tmp_path / "ce.footnote").read_bytes() == BODY
    assert dl.meta["content_length"] == len(BODY)


def test_download_chunked_identity_without_length(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    headers: dict[str, str] = {"Transfer-Encoding": "chunked", "Last-Modified": LAST_MODIFIED}
    dl, _ = fetch_once(monkeypatch, tmp_path, response("200 OK", headers, chunked(BODY) + b"0\r\n\r\n"))
    assert (tmp_path / "ce.footnote").read_bytes() == BODY
    assert dl.meta["content_length"] == len(BODY)


@pytest.mark.parametrize(
    ("headers", "body", "error", "match"),
    [
        # gzip trailer (CRC32 + ISIZE) cut off: the declared length matches what was sent, only gzip can tell.
        (
            {"Content-Encoding": "gzip", "Content-Length": str(len(gzip.compress(BODY)) - 8)},
            gzip.compress(BODY)[:-8],
            TransientError,
            "truncated gzip",
        ),
        # Chunked gzip whose stream ends early but whose chunk framing is complete.
        (
            {"Content-Encoding": "gzip", "Transfer-Encoding": "chunked"},
            chunked(gzip.compress(BODY)[:-20]) + b"0\r\n\r\n",
            TransientError,
            "truncated gzip",
        ),
        ({"Content-Encoding": "gzip"}, b"not gzip at all", TransientError, "corrupt gzip"),
        # The connection drops mid-chunk: http.client raises IncompleteRead, also retried.
        ({"Transfer-Encoding": "chunked"}, chunked(BODY)[:1000], http.client.IncompleteRead, None),
        ({"Content-Length": str(len(BODY) + 10)}, BODY, (TransientError, http.client.IncompleteRead), None),
    ],
)
def test_download_truncated_is_retried_and_leaves_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    headers: dict[str, str],
    body: bytes,
    error: type[Exception] | tuple[type[Exception], ...],
    match: str | None,
) -> None:
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(bls, "_get", server(response("200 OK", headers | {"Last-Modified": LAST_MODIFIED}, body), sent))
    with pytest.raises(error, match=match):
        download(CE, "ce.footnote", tmp_path)
    assert len(sent) == 5  # retried until the attempts ran out
    assert list(tmp_path.iterdir()) == []  # no .part, no cache file, no sidecar


def test_download_rejects_unknown_encoding(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    headers: dict[str, str] = {"Content-Encoding": "br", "Content-Length": "3", "Last-Modified": LAST_MODIFIED}
    with pytest.raises(PermanentError, match="'br'"):
        fetch_once(monkeypatch, tmp_path, response("200 OK", headers, b"xyz"))


def test_download_not_modified(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "ce.footnote").write_bytes(BODY)
    (tmp_path / "ce.footnote.meta.json").write_text(
        json.dumps(
            {
                "url": "https://download.bls.gov/pub/time.series/ce/ce.footnote",
                "last_modified": LAST_MODIFIED,
                "content_length": len(BODY),
                "fetched_at": "2026-11-03T00:00:00+00:00",
            }
        )
    )
    dl, sent = fetch_once(monkeypatch, tmp_path, response("304 Not Modified", {"Last-Modified": LAST_MODIFIED}, b""))
    assert sent == [{"path": "/pub/time.series/ce/ce.footnote", "If-Modified-Since": LAST_MODIFIED}]
    assert dl.status == "not_modified"
    assert dl.meta["content_length"] == len(BODY)


def test_convert_removes_part_on_interrupt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ctrl-C during the long invariant collect (a ``BaseException``) must not leave ``.parquet.part`` behind."""

    def interrupt(*args: object) -> int:
        raise KeyboardInterrupt

    src: Path = tmp_path / "ce.footnote"
    src.write_bytes(BODY)
    monkeypatch.setattr(bls, "check_invariants", interrupt)
    meta = bls.CacheMeta(url="u", last_modified=LAST_MODIFIED, content_length=len(BODY), fetched_at="t")
    with pytest.raises(KeyboardInterrupt):
        bls.convert(CE, "ce.footnote", src, tmp_path / "raw", meta)
    assert not list((tmp_path / "raw").iterdir())
