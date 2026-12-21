"""Shared offline fixtures: a canned niquests adapter in place of the socket, no real sleeping, and
a real lake in ``tmp_path`` (a clone of the session's migrated repo lake, the root conftest's
``hatched``).

The canned body goes through a real urllib3 ``HTTPResponse`` (``Content-Length`` enforced, gzip
decoded by niquests), so request headers, status handling, ``raise_for_status`` and tenacity's
retries are all exercised; only the socket is missing. No test touches the network.
"""

import http
import importlib.abc
import io
import sys
import threading
import time
from collections.abc import Callable, Generator, Iterator, Mapping, Sequence
from contextlib import contextmanager
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType
from typing import override

import duckdb
import niquests
import polars as pl
import pytest
from loguru import logger
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape.bls import _common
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
def logs() -> Iterator[list[str]]:
    """Every loguru message emitted during the test (the default sink is invisible to capsys)."""
    lines: list[str] = []
    sink: int = logger.add(lambda m: lines.append(str(m).rstrip("\n")), format="{message}")
    yield lines
    logger.remove(sink)


@pytest.fixture
def lake_db(
    tmp_path: Path, clone: Callable[[tuple[Path, str], Path], str], hatched: tuple[Path, str]
) -> tuple[Path, str]:
    """The lake ``lake`` attaches: a clone of the session's migrated lake, the test's own.

    A module whose tests each write only tables no other test of it touches, wholly replaced
    (create or replace, or delete and insert in one transaction), and compare snapshot counts only
    within the test, overrides it with one module-scoped clone they all share.
    """
    return tmp_path, clone(hatched, tmp_path)


@pytest.fixture
def lake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, lake_db: tuple[Path, str]) -> Lake:
    """``lake_db`` attached from ``tmp_path``, chdir'd into so ``duckdata.LAKE`` resolves to it (a
    shared lake's ``duckdata/`` is symlinked in, so cwd-relative caches stay the test's own);
    ``lake(sql)`` runs on a writable ``open_lake`` (UTC session) and reads the result back into
    polars through DuckDB's Arrow C stream (no pyarrow).
    """
    root, name = lake_db
    if root != tmp_path:
        (tmp_path / "duckdata").symlink_to(root / "duckdata", target_is_directory=True)
    monkeypatch.setenv("PGDATABASE", name)
    monkeypatch.chdir(tmp_path)

    def _query(sql: str) -> pl.DataFrame:
        with open_lake("write") as con:
            return pl.DataFrame(con.sql(sql))

    return _query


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
