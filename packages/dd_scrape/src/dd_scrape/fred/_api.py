"""``api.stlouisfed.org/fred`` as every FRED dataset asks it: one limiter, held responses, a crawl.

``docs/sourcing/fred/requests.md`` measured the pacing and the retry rules used here. ``Api.hold``
keeps one response as one file, ``crawl`` schedules the requests each held response leads to and
``pull`` is a ``fetch`` command: a run, its crawl, its landing and its report.

A held response is one gzipped line: FRED's JSON object as sent, behind two keys of ours, ``id``
(the id asked for) and ``last_modified`` (the response's ``Last-Modified``), so the files are all a
dataset's ``land`` reads. A file that exists is complete (it read as the page expected, was written
aside, fsynced and renamed), so a run that died is resumed by crawling into its directory again.
"""

import gzip
import json
import os
import sys
import time
from collections import deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from datetime import UTC, datetime
from pathlib import Path
from threading import Event, Lock
from typing import Final, NamedTuple

import duckdb
import niquests
import polars as pl
from loguru import logger

from dd_scrape._run import RUN_STAMP, Run
from duckdata import DataSet, table

BASE: Final = "https://api.stlouisfed.org/fred"
SESSION: Final = niquests.Session(timeout=60)
WORKERS: Final = 8
PER_WINDOW: Final = 118
WINDOW_S: Final = 60.0
"""At most ``PER_WINDOW`` requests start in any ``WINDOW_S``, retries included: FRED allows 120 a
UTC minute and blocks a client that keeps going over."""
RETRIES: Final = 5
BACKOFF_S: Final = 1.0
"""A transient failure is retried ``RETRIES`` times, ``BACKOFF_S`` doubling before each: 62 s in
all."""
SKEW_S: Final = 1.0
"""A 429 is pacing, not a failure: it spends no retry and waits until ``SKEW_S`` into the next UTC
minute, since FRED counts a request 0.1-0.2 s after it is sent and our clock may run ahead."""
AS_AT: Final = pl.col("last_modified").str.to_datetime("%a, %d %b %Y %H:%M:%S GMT", time_zone="UTC")
"""A held response's ``Last-Modified``: the ``dd_as_at_date`` of the rows it carried."""


class Api(NamedTuple):
    """What the workers of one crawl share."""

    key: str
    dir: Path
    """The run directory: where responses are held."""
    starts: deque[float]
    """When the last ``PER_WINDOW`` requests started: the limiter's window."""
    lock: Lock
    stop: Event
    """Set when the crawl ends: every wait is cut short and no further request starts."""

    def hold(
        self,
        what: str,
        held: str,
        asked: str | int,
        page: pl.Schema,
        *,
        needs: Sequence[str],
        answer: bytes = b"",
    ) -> pl.DataFrame:
        """Hold the response to ``what`` at ``held`` unless it is held; the page it holds.

        A timeout, a reset, a 502, the generic 500 and a 200 that is not ``page`` are retried;
        anything else (400, 404, a 500 with a message of its own, the edge's 403) is final, an
        ``OSError`` that never carries the key, as is a request the crawl stopped before it
        started.

        Parameters
        ----------
        what
            The request without its key: the endpoint and its parameters.
        held
            ``<endpoint>/<request>.json.gz`` in the run directory.
        asked
            The id asked for: the held line's ``id``.
        page
            What is read of the response.
        needs
            The columns of ``page`` a response must state to be one: its list, and ``count``
            where the endpoint pages.
        answer
            What the message of a 400 holds when it is FRED's answer rather than a failure: that
            response is held too, and reads as nulls but for ``id``.
        """
        path, ident, retries = self.dir / held, json.dumps(asked).encode(), 0
        while not path.exists():
            with self.lock:  # the limiter: wait until the PER_WINDOW-th last start is WINDOW_S old
                full = len(self.starts) == PER_WINDOW
                if self.stop.wait(self.starts[0] + WINDOW_S - time.monotonic() if full else 0):
                    raise OSError(f"{what}: the crawl stopped")
                self.starts.append(time.monotonic())
            try:
                resp = SESSION.get(
                    f"{BASE}/{what}", params={"api_key": self.key, "file_type": "json"}
                )
                status, body, line = resp.status_code, resp.content or b"", b""
                if status == 200:
                    modified = resp.headers["Last-Modified"].encode()
                    sent = b'{"id":%b,"last_modified":"%b",%b' % (ident, modified, body[1:])
                    if not any(pl.read_ndjson(sent, schema=page).select(needs).null_count().row(0)):
                        line = sent
                elif status == 400 and answer and answer in body:
                    line = b'{"id":%b,%b' % (ident, body[1:])
                if line:
                    path.parent.mkdir(exist_ok=True)
                    tmp = path.with_suffix(".tmp")
                    with tmp.open("wb") as f:
                        f.write(gzip.compress(line))
                        f.flush()
                        os.fsync(f.fileno())  # or a power loss could leave the file empty
                    tmp.replace(path)
                    continue
                problem = f"HTTP {status} {body.decode(errors='replace')}"
            except (OSError, KeyError, pl.exceptions.PolarsError) as e:
                # timeout or reset; no Last-Modified; not JSON or not the types of page
                status, body, problem = 0, b"", repr(e)
            problem = f"{what}: {problem}".replace(self.key, "***")
            if status == 429:
                delay = 60 + SKEW_S - time.time() % 60
            elif retries < RETRIES and (
                status in (0, 200, 502) or (status == 500 and b'"Internal Server Error"' in body)
            ):
                retries += 1
                delay = BACKOFF_S * 2**retries
            else:
                raise OSError(problem)
            logger.warning(f"{problem}; again in {delay:.0f} s")
            self.stop.wait(delay)
        return pl.read_ndjson(path, schema=page)


def crawl[R](
    key: str, run_dir: Path, roots: Iterable[R], fetch: Callable[[Api, R], list[R]]
) -> None:
    """``fetch`` every request from ``roots`` on, ``WORKERS`` threads at a time behind one limiter.

    What a response leads to goes to the front of the queue, in the order ``fetch`` gave it
    (depth-first): the next page of its listing first, so a listing is paged before its ``count``
    can drift. The first request to fail for good stops the crawl before another starts and is
    raised; what is held in ``run_dir`` stays, so crawling it again fetches only the rest.

    Parameters
    ----------
    key
        ``FRED_API_KEY``.
    run_dir
        Where the responses are held.
    roots
        The requests no response leads to.
    fetch
        Holds one request's response through ``Api.hold`` and returns the requests it leads to.
    """
    api = Api(key, run_dir, deque(maxlen=PER_WINDOW), Lock(), Event())
    todo, running, held = deque(roots), set[Future[list[R]]](), 0
    with ThreadPoolExecutor(WORKERS) as pool:
        try:
            while todo or running:
                while todo and len(running) < WORKERS:
                    running.add(pool.submit(fetch, api, todo.popleft()))
                # the timeout lets Ctrl-C in while every worker waits on the limiter
                done, running = wait(running, timeout=1, return_when=FIRST_COMPLETED)
                for then in [f.result() for f in done]:
                    todo.extendleft(reversed(then))
                if (held := held + len(done)) % 500 < len(done):
                    logger.info(f"{held:,} responses held, {len(todo):,} more requests known")
        finally:
            api.stop.set()


def pull[R, T: str](
    dataset: DataSet,
    layout: str,
    roots: Iterable[R],
    fetch: Callable[[Api, R], list[R]],
    land: Callable[[Run], Mapping[T, int]],
    *,
    resume: bool,
    cache: Path,
) -> None:
    """A ``fetch`` command: ``crawl`` from ``roots`` into a run of ``dataset``, then ``land`` it.

    The key is ``FRED_API_KEY``. The run is new, or with ``resume`` the latest under ``cache``
    whose directory holds ``layout``, a directory of the dataset's held responses: the path
    outlives a crawler, so the latest name alone could be another's. Each table ``land`` wrote is
    one line on stdout. Exits with a message where there is no run to resume, and where the crawl
    or the landing fails or is interrupted: nothing landed, and the run is there to resume.
    """
    key = os.environ["FRED_API_KEY"]
    run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    if resume:
        runs = run.dir(dataset).parent
        if not (latest := max((p.parent.name for p in runs.glob(f"*/{layout}")), default="")):
            sys.exit(f"--resume: no run under {runs}")
        run = Run(datetime.strptime(latest, RUN_STAMP).replace(tzinfo=UTC), cache)
    run_dir = run.dir(dataset)
    (run_dir / layout).mkdir(parents=True, exist_ok=resume)  # two new runs must not share a second
    logger.info(f"run directory {run_dir}")
    try:
        crawl(key, run_dir, roots, fetch)
        rows = land(run)
    except (OSError, ValueError, duckdb.Error, pl.exceptions.PolarsError, KeyboardInterrupt) as e:
        sys.exit(f"{type(e).__name__}: {e}\nnothing landed: run again with --resume ({run_dir})")
    print("\n".join(f"{table('raw', dataset, t):<40}{n:>10,} rows" for t, n in rows.items()))
