"""FRED's catalog into ``lake.raw.fred.catalog``: six sweeps of ``api.stlouisfed.org/fred``.

``docs/sourcing/fred/requests.md`` measured the request plan (``SWEEPS``), the pacing and the
retry rules used here. ``crawl`` holds every response as one file in the run directory, ``land``
turns those files into the six tables in one transaction, and ``dd-scrape fred catalog fetch``
(``app``) runs one after the other.

A held response is one gzipped line: FRED's JSON object plus ``id`` (the id asked for, 0 where
the endpoint takes none) and ``last_modified`` (the response's ``Last-Modified``), so the files
are all ``land`` reads. A file that exists is complete (written aside, fsynced, renamed), so a
run that died is resumed by crawling into its directory again.
"""

import gzip
import json
import os
import sys
import time
from collections import deque
from collections.abc import Mapping
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from datetime import UTC, datetime
from pathlib import Path
from threading import Event, Lock
from typing import Final, Literal, NamedTuple

import niquests
import polars as pl
from cyclopts import App
from loguru import logger

from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import CACHE_ROOT, RUN_STAMP, Run
from duckdata import open_lake, table, transaction

type Table = Literal[
    "releases",
    "sources",
    "source_releases",
    "release_series",
    "category_children",
    "category_series",
]

BASE: Final = "https://api.stlouisfed.org/fred"
SESSION: Final = niquests.Session(timeout=60)
WORKERS: Final = 8
PER_WINDOW: Final = 118
WINDOW_S: Final = 60.0
"""At most ``PER_WINDOW`` requests start in any ``WINDOW_S``, retries included: FRED allows 120 a
UTC minute and blocks a client that keeps going over."""
LIMIT: Final = 1000
"""FRED's largest page."""
ATTEMPTS: Final = 6
BACKOFF_S: Final = 2.0
"""A transient failure waits ``BACKOFF_S`` before its retry, doubling each time: 62 s in all."""


class Sweep(NamedTuple):
    """One endpoint of the request plan, which fills the table of the same name."""

    path: str
    """The request without its key: a template over ``id``, ``limit`` and ``offset``."""
    key: str | None
    """The parameter ``id`` fills, the table's first column; None where the endpoint takes none."""
    items: str
    """The list in the response: one row per element."""
    item: pl.Struct
    """An element's fields in response order, as JSON types them; a key FRED omits reads null."""
    seeds: tuple[Table, ...] = ()
    """The sweeps asked about each item's ``id``."""


class Request(NamedTuple):
    """One request of the plan; ``id`` is 0 for the root category and where there is none."""

    table: Table
    id: int = 0
    offset: int = 0


RELEASE: Final = pl.Struct(
    {
        "id": pl.Int64,
        "realtime_start": pl.String,
        "realtime_end": pl.String,
        "name": pl.String,
        "press_release": pl.Boolean,
        "link": pl.String,
        "notes": pl.String,
    }
)
SOURCE: Final = pl.Struct(
    {
        "id": pl.Int64,
        "realtime_start": pl.String,
        "realtime_end": pl.String,
        "name": pl.String,
        "link": pl.String,
        "notes": pl.String,
    }
)
CATEGORY: Final = pl.Struct(
    {"id": pl.Int64, "name": pl.String, "parent_id": pl.Int64, "notes": pl.String}
)
SERIES: Final = pl.Struct(
    {
        "id": pl.String,
        "realtime_start": pl.String,
        "realtime_end": pl.String,
        "title": pl.String,
        "observation_start": pl.String,
        "observation_end": pl.String,
        "frequency": pl.String,
        "frequency_short": pl.String,
        "units": pl.String,
        "units_short": pl.String,
        "seasonal_adjustment": pl.String,
        "seasonal_adjustment_short": pl.String,
        "last_updated": pl.String,
        "popularity": pl.Int64,
        "group_popularity": pl.Int64,
        "notes": pl.String,
    }
)
PAGED: Final = "limit={limit}&offset={offset}"
SWEEPS: Final[Mapping[Table, Sweep]] = {
    "releases": Sweep("releases?" + PAGED, None, "releases", RELEASE, ("release_series",)),
    "sources": Sweep("sources?" + PAGED, None, "sources", SOURCE, ("source_releases",)),
    "source_releases": Sweep(
        "source/releases?source_id={id}&" + PAGED, "source_id", "releases", RELEASE
    ),
    "release_series": Sweep(
        "release/series?release_id={id}&" + PAGED, "release_id", "seriess", SERIES
    ),
    "category_children": Sweep(
        "category/children?category_id={id}",
        "category_id",
        "categories",
        CATEGORY,
        ("category_children", "category_series"),
    ),
    "category_series": Sweep(
        "category/series?category_id={id}&" + PAGED, "category_id", "seriess", SERIES
    ),
}
SCHEMAS: Final[Mapping[Table, pl.Schema]] = {
    name: pl.Schema(
        {**({s.key: pl.Int64} if s.key else {}), **s.item.to_schema(), **LINEAGE_SCHEMA}
    )
    for name, s in SWEEPS.items()
}
"""Each table as it lands and as ``incubator/V15__raw_fred_catalog.sql`` declares it."""


class Crawl(NamedTuple):
    """What the workers of one crawl share."""

    key: str
    dir: Path
    """Where responses are held: ``<table>/<id>_<offset>.json.gz``."""
    starts: deque[float]
    """When the last ``PER_WINDOW`` requests started: the limiter's window."""
    lock: Lock
    stop: Event
    """Set when the crawl ends: every wait is cut short and no further request starts."""

    def get(self, what: str) -> tuple[str, dict[str, object]]:
        """``Last-Modified`` and body of a 200 for ``what``, retried as requests.md's status table.

        Raises an ``OSError`` that never carries the key once ``what`` has failed for good.
        """
        delay, problem = 0.0, ""
        for attempt in range(ATTEMPTS):
            self.stop.wait(delay)
            with self.lock:  # the limiter: wait until the PER_WINDOW-th last start is WINDOW_S old
                full = len(self.starts) == PER_WINDOW
                if self.stop.wait(self.starts[0] + WINDOW_S - time.monotonic() if full else 0):
                    raise RuntimeError("the crawl has stopped")
                self.starts.append(time.monotonic())
            try:
                resp = SESSION.get(
                    f"{BASE}/{what}", params={"api_key": self.key, "file_type": "json"}
                )
                if resp.status_code == 200:
                    return resp.headers["Last-Modified"], json.loads(resp.content or b"")
                status, problem = resp.status_code, f"HTTP {resp.status_code} {resp.text}"
            except (niquests.RequestException, ValueError) as e:  # timeout, reset, invalid JSON
                status, problem = 0, repr(e)
            problem = f"{what}: {problem}".replace(self.key, "***")
            logger.warning(problem)
            if status == 429:  # the minute's budget is spent: it is whole again at the next :00
                delay = 60 - time.time() % 60
            elif status in (0, 502) or (
                status == 500 and '"error_message":"Internal Server Error"' in problem
            ):
                delay = BACKOFF_S * 2**attempt
            else:  # 400, 404, a 500 with a message of its own, the edge's 403
                break
        raise OSError(problem)

    def fetch(self, r: Request) -> list[Request]:
        """Hold ``r``'s response, fetching it unless already held; the requests it leads to."""
        sweep = SWEEPS[r.table]
        path = self.dir / r.table / f"{r.id}_{r.offset}.json.gz"
        page: dict[str, object]
        if path.exists():
            page = json.loads(gzip.decompress(path.read_bytes()))
        else:
            modified, body = self.get(sweep.path.format(id=r.id, limit=LIMIT, offset=r.offset))
            page = {**body, "id": r.id, "last_modified": modified}
            tmp = path.with_suffix(".tmp")
            with tmp.open("wb") as f:
                f.write(gzip.compress(json.dumps(page).encode()))
                f.flush()
                os.fsync(f.fileno())  # or a power loss could leave the renamed file empty
            tmp.replace(path)
        then: list[Request] = []
        match page:
            case {"count": int(count)} if r.offset == 0:
                then += [r._replace(offset=o) for o in range(LIMIT, count, LIMIT)]
        match page:
            case {sweep.items: list(items)}:
                then += [
                    Request(seed, i)
                    for item in items
                    if isinstance(i := item.get("id"), int)
                    for seed in sweep.seeds
                ]
        return then


def crawl(key: str, run_dir: Path) -> None:
    """Hold the response to every request of the plan in ``run_dir``, fetching those not yet held.

    From the three requests that need no parent, ``WORKERS`` threads at a time: what a response
    discovers joins the back of the queue (breadth-first), the further pages of its listing the
    front, so a listing is paged before its ``count`` can drift. The first request to fail for
    good stops the crawl at once and is raised; what is held stays, so crawling ``run_dir`` again
    fetches only the rest.
    """
    for name in SWEEPS:
        (run_dir / name).mkdir(parents=True, exist_ok=True)
    workers = Crawl(key, run_dir, deque(maxlen=PER_WINDOW), Lock(), Event())
    todo = deque([Request("releases"), Request("sources"), Request("category_children", id=0)])
    running: set[Future[list[Request]]] = set()
    held = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        try:
            while todo or running:
                while todo and len(running) < WORKERS:
                    running.add(pool.submit(workers.fetch, todo.popleft()))
                # the timeout lets Ctrl-C in while every worker waits on the limiter
                done, running = wait(running, timeout=1, return_when=FIRST_COMPLETED)
                for then in [f.result() for f in done]:
                    todo.extendleft(r for r in then if r.offset)
                    todo.extend(r for r in then if not r.offset)
                if (held := held + len(done)) % 500 < len(done):
                    logger.info(f"{held:,} responses held, {len(todo):,} more requests known")
        finally:
            workers.stop.set()


def land(run: Run) -> dict[Table, int]:
    """Replace the six tables with ``run``'s held responses in one transaction; rows per table.

    A ``ValueError``, nothing landed, if the pages of a listing do not hold the ``count`` FRED
    stated on each of them, or the lake wrote another number of rows than the pages hold.
    ``dd_as_at_date`` is the ``Last-Modified`` of the response that carried the row and
    ``dd_effective_date`` its UTC date: the catalog states no period.
    """
    as_at = pl.col("last_modified").str.to_datetime("%a, %d %b %Y %H:%M:%S GMT", time_zone="UTC")
    rows: dict[Table, int] = {}
    with open_lake("write") as con, transaction(con):
        for name, sweep in SWEEPS.items():
            pages = pl.scan_ndjson(
                run.dir("fred.catalog") / name / "*.json.gz",
                schema={
                    "id": pl.Int64,
                    "last_modified": pl.String,
                    "count": pl.Int64,
                    sweep.items: pl.List(sweep.item),
                },
            )
            sizes = pages.select("id", "count", n=pl.col(sweep.items).list.len())
            short = pl.col("id").filter(pl.col("count") != pl.col("n").sum().over("id")).unique()
            match sizes.select(pl.col("n").sum(), short.implode()).collect().row(0):
                case (int(held), []):
                    pass
                case got:
                    raise ValueError(
                        f"{name}: (items held, ids whose pages miss their count) {got}"
                    )
            items = stamp(
                pages.select(
                    *([pl.col("id").alias(sweep.key)] if sweep.key else []),
                    "last_modified",
                    sweep.items,
                )
                .explode(sweep.items)
                .unnest(sweep.items),
                effective_date=as_at.dt.date(),
                as_at=as_at,
                sourced_at=run.sourced_at,
            ).select(SCHEMAS[name].names())
            con.register(name, items.collect_batches(engine="streaming", lazy=True))
            target = table("raw", "fred.catalog", name)
            con.execute(f"delete from {target}")  # noqa: S608
            wrote: list[tuple[object, ...]] = con.execute(
                f"insert into {target} by name from {name}"
            ).fetchall()
            if wrote != [(held,)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, the pages hold {held}")
            rows[name] = held
    return rows


app: Final = App(
    name="catalog",
    help="FRED's catalog (every release, source and category, and the series of each) from "
    "api.stlouisfed.org into lake.raw.fred.catalog: one table per endpoint, one row per item.",
)


@app.command(name="fetch")
def catalog_fetch(*, resume: bool = False, cache: Path = CACHE_ROOT) -> None:
    """Crawl FRED's whole catalog and replace lake.raw.fred.catalog with it.

    About 12,000 requests at the 120 a minute FRED allows: 100 minutes. Each response is kept in
    CACHE/raw/fred/catalog/TIMESTAMP/ as it arrives; the six tables are replaced together, in one
    transaction, only once every response is held and each listing adds up to the count FRED
    stated. A request that fails for good, an edge block (403) or Ctrl-C ends the run with a
    non-zero exit and the lake untouched: run it again with --resume.

    Needs FRED_API_KEY and a lake migrated through V15. Each table is one line on stdout.

    Parameters
    ----------
    resume
        Continue the latest run directory rather than start a new one: only the responses it
        does not hold are fetched, and the rows keep that run's dd_sourced_at.
    cache
        Where run directories go.
    """
    if not (key := os.environ.get("FRED_API_KEY", "")):
        sys.exit("FRED_API_KEY is not set: https://fred.stlouisfed.org/docs/api/api_key.html")
    run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    if resume and (stamps := sorted(p.name for p in run.dir("fred.catalog").parent.glob("*"))):
        run = Run(datetime.strptime(stamps[-1], RUN_STAMP).replace(tzinfo=UTC), cache)
    logger.info(f"run directory {run.dir('fred.catalog')}")
    try:
        crawl(key, run.dir("fred.catalog"))
    except OSError as e:
        sys.exit(f"{e}\nnothing landed: run again with --resume")
    for name, rows in land(run).items():
        print(f"{table('raw', 'fred.catalog', name)} {rows:>10,} rows", flush=True)
