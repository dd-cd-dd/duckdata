"""Shared offline fixtures: a canned niquests adapter in place of the socket, no real sleeping, and
a real lake in ``tmp_path``.

The canned body goes through a real urllib3 ``HTTPResponse`` (``Content-Length`` enforced, gzip
decoded by niquests), so request headers, status handling, ``raise_for_status`` and tenacity's
retries are all exercised; only the socket is missing. No test touches the network.
"""

import http
import importlib.abc
import io
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType
from typing import Final, override

import duckdb
import niquests
import polars as pl
import pytest
import urllib3
from loguru import logger
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape.bls import _common

type Sent = list[tuple[str, str, dict[str, str]]]
"""Every attempt the adapter saw: ``(method, url, request headers)``."""
type Body = bytes | tuple[bytes, int]
"""A complete body, or ``(body, n)``: the connection drops after ``n`` of its bytes."""
type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` runs one query with the lake attached as ``lake``."""
INCUBATOR: Final = Path(__file__).resolve().parents[3] / "incubator"
"""The repo's real egg and migrations: the test lake is hatched exactly as ``incubate`` would."""


class Dropped(io.BytesIO):
    """A body whose connection drops after ``after`` bytes: urllib3 raises ``IncompleteRead`` as on
    the wire.
    """

    def __init__(self, data: bytes, after: int) -> None:
        super().__init__(data)
        self.after: int = after

    @override
    def read(self, size: int | None = -1, /) -> bytes:
        left: int = self.after - self.tell()
        if left <= 0:
            raise urllib3.exceptions.IncompleteRead(self.tell(), 1)
        return super().read(left if size is None or size < 0 else min(size, left))


class Canned(HTTPAdapter):
    """Answers every request with the same status, headers and body, served afresh for every
    attempt.
    """

    def __init__(self, status: int, headers: Mapping[str, str], body: Body, sent: Sent) -> None:
        super().__init__()
        self.status: int = status
        self.headers: dict[str, str] = dict(headers)
        self.body: Body = body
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


class NoPyarrow(importlib.abc.MetaPathFinder):
    """Makes ``import pyarrow`` fail, as on a production install (dd-scrape doesn't depend on it;
    the dev group drags it in through harlequin).
    """

    @override
    def find_spec(
        self, fullname: str, path: Sequence[str] | None, target: ModuleType | None = None
    ) -> ModuleSpec | None:
        if fullname.partition(".")[0] == "pyarrow":
            raise ModuleNotFoundError(f"No module named {fullname!r} (blocked in tests)")
        return None


@pytest.fixture(autouse=True)
def no_pyarrow(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test runs without pyarrow, so the sink and the lake reader are only ever tested on the
    Arrow C stream path production uses: a fallback to pyarrow fails here, not in production.
    """
    for mod in [m for m in sys.modules if m.partition(".")[0] == "pyarrow"]:
        monkeypatch.delitem(sys.modules, mod)
    monkeypatch.setattr(sys, "meta_path", [NoPyarrow(), *sys.meta_path])


@pytest.fixture
def naps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record every ``time.sleep`` (the polite delay, tenacity's back-off) instead of sleeping."""
    slept: list[float] = []
    monkeypatch.setattr(time, "sleep", slept.append)
    return slept


@pytest.fixture
def serve(
    monkeypatch: pytest.MonkeyPatch, naps: list[float]
) -> Callable[[int, Mapping[str, str], Body], Sent]:
    """``serve(status, headers, body)`` answers every request of the engine's session with that
    response.
    """

    def _serve(status: int, headers: Mapping[str, str], body: Body = b"") -> Sent:
        sent: Sent = []
        session = niquests.Session(
            base_url=f"https://{_common.HOST}", headers={"User-Agent": _common.USER_AGENT}
        )
        session.mount("https://", Canned(status, headers, body, sent))
        monkeypatch.setattr(_common, "SESSION", session)
        return sent

    return _serve


@pytest.fixture
def logs() -> Iterator[list[str]]:
    """Every loguru message emitted during the test (the default sink is invisible to capsys)."""
    lines: list[str] = []
    sink: int = logger.add(lambda m: lines.append(str(m).rstrip("\n")), format="{message}")
    yield lines
    logger.remove(sink)


@pytest.fixture
def lake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Lake:
    """Hatch and migrate the real lake (``egg.sql`` then every ``V<n>__*.sql`` in version order, as
    ``incubate init`` and ``incubate migrate`` would) in ``tmp_path`` and chdir there, so
    ``_common.LAKE`` resolves to it; ``lake(sql)`` reads it back into polars in UTC through
    DuckDB's Arrow C stream (no pyarrow).
    """
    monkeypatch.chdir(tmp_path)
    (tmp_path / "duckdata").mkdir()
    migrations: list[Path] = sorted(
        INCUBATOR.glob("V*__*.sql"), key=lambda p: int(p.name[1:].partition("__")[0])
    )
    with duckdb.connect() as con:
        for migration in [INCUBATOR / "egg.sql", *migrations]:
            con.execute(migration.read_text(encoding="utf-8"))

    def _query(sql: str) -> pl.DataFrame:
        with duckdb.connect() as con:
            con.execute("set timezone = 'UTC'")
            con.execute("attach ? as lake", [_common.LAKE])
            return pl.DataFrame(con.sql(sql))

    return _query
