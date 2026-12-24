"""Shared offline fixtures: a canned niquests adapter in place of the socket, no real sleeping, and
a real lake in ``tmp_path`` (a clone of the session's migrated repo lake, the root conftest's
``hatched``).

The canned body goes through a real urllib3 ``HTTPResponse`` (``Content-Length`` enforced, gzip
decoded by niquests), so request headers, status handling, ``raise_for_status`` and tenacity's
retries are all exercised; only the socket is missing. No test touches the network.
"""

import http
import io
import threading
import time
from collections.abc import Callable, Generator, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType
from typing import override

import duckdb
import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape.bls import _common
from dd_scrape.fred import _api
from duckdata import open_lake, transaction

type Sent = list[tuple[str, str, dict[str, str]]]
"""Every attempt the adapter saw: ``(method, url, request headers)``."""
type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` runs one query with the lake attached as ``lake``."""
type Overlap = Callable[[ModuleType], None]
"""The ``overlapping`` fixture: ``overlapping(module)`` overlaps two transactions of ``module``."""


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


@pytest.fixture
def naps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record every ``time.sleep`` (the polite delay, ``SESSION``'s ``pre_request`` hook; tenacity's
    back-off) instead of sleeping.
    """
    slept: list[float] = []
    monkeypatch.setattr(time, "sleep", slept.append)
    return slept


@pytest.fixture
def serve(
    monkeypatch: pytest.MonkeyPatch, naps: list[float]
) -> Callable[[int, Mapping[str, str], bytes], Sent]:
    """``serve(status, headers, body)`` answers every request of the real ``SESSION`` with that
    response: the canned adapter is mounted on it, so its hooks and User-Agent are tested.
    """

    def _serve(status: int, headers: Mapping[str, str], body: bytes) -> Sent:
        sent: Sent = []
        monkeypatch.setitem(
            _common.SESSION.adapters, "https://", Canned(status, headers, body, sent)
        )
        return sent

    return _serve


@pytest.fixture
def lake(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    hatched: tuple[Path, str],
) -> Iterator[Lake]:
    """A clone of the session's migrated lake, chdir'd into so ``duckdata.LAKE`` resolves to it;
    ``lake(sql)`` runs on one writable ``open_lake`` (UTC session) and reads the result back into
    polars through DuckDB's Arrow C stream (no pyarrow).
    """
    monkeypatch.setenv("PGDATABASE", clone(hatched, tmp_path))
    monkeypatch.chdir(tmp_path)
    with open_lake("write") as con:
        yield lambda sql: pl.DataFrame(con.sql(sql))


@pytest.fixture
def overlapping(monkeypatch: pytest.MonkeyPatch) -> Overlap:
    """``overlapping(module)``: the next two ``transaction`` blocks of ``module`` overlap whole.

    ``module`` is one that calls ``duckdata.transaction`` by that name (a sink's module). Each
    block runs its statements, then waits for the other's to have run theirs too before it
    commits: two writers in two threads (two processes, as far as the lake can tell) that each
    read the lake in their transaction before either commits. A block that raises releases the
    other at once, which then fails too (``threading.BrokenBarrierError``). Later blocks do not
    wait.
    """
    both = threading.Barrier(2, timeout=60)
    opened: list[duckdb.DuckDBPyConnection] = []

    @contextmanager
    def overlapped(con: duckdb.DuckDBPyConnection) -> Generator[duckdb.DuckDBPyConnection]:
        opened.append(con)
        with transaction(con):
            try:
                yield con
            except BaseException:
                both.abort()
                raise
            if len(opened) <= 2:  # later blocks run as they would unpatched
                both.wait()

    def _overlap(module: ModuleType) -> None:
        monkeypatch.setattr(module, "transaction", overlapped)

    return _overlap


@pytest.fixture(autouse=True)
def fresh_limiter() -> None:
    """FRED's limiter is the process's: no test waits for what another asked."""
    _api.STARTS.clear()
