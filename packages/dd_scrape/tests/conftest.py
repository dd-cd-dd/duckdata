"""Shared offline fixtures: a canned niquests adapter in place of the socket, no real sleeping, and
a real lake in ``tmp_path``.

The canned body goes through a real urllib3 ``HTTPResponse`` (``Content-Length`` enforced, gzip
decoded by niquests), so request headers, status handling, ``raise_for_status`` and tenacity's
retries are all exercised; only the socket is missing. No test touches the network.
"""

import http
import io
import time
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Final, override

import adbc_driver_duckdb
import adbc_driver_manager.dbapi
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

type Sent = list[tuple[str, dict[str, str]]]
"""Every attempt the adapter saw: ``(url, request headers)``."""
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
        assert isinstance(request.url, str)
        assert request.headers is not None
        headers: dict[str, str] = {
            k: v for k, v in request.headers.items() if isinstance(k, str) and isinstance(v, str)
        }
        self.sent.append((request.url, headers))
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
    """Hatch the real lake (``egg.sql`` then ``V1__raw_bls_schema.sql``) in ``tmp_path`` and chdir
    there, so ``_common.LAKE`` resolves to it; ``lake(sql)`` reads it back over ADBC in UTC.
    """
    monkeypatch.chdir(tmp_path)
    (tmp_path / "duckdata").mkdir()
    with duckdb.connect() as con:
        for migration in ("egg.sql", "V1__raw_bls_schema.sql"):
            con.execute((INCUBATOR / migration).read_text(encoding="utf-8"))

    def _query(sql: str) -> pl.DataFrame:
        with (
            adbc_driver_manager.dbapi.connect(
                driver=adbc_driver_duckdb.driver_path(), entrypoint="duckdb_adbc_init"
            ) as conn,
            conn.cursor() as cur,
        ):
            cur.execute("set timezone = 'UTC'")
            cur.execute("attach ? as lake", (_common.LAKE,))
            return pl.read_database(sql, conn)

    return _query
