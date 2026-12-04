"""FRED's catalog into ``lake.raw.fred.catalog``: six sweeps of ``api.stlouisfed.org/fred``.

``docs/sourcing/fred/requests.md`` measured the request plan (``SWEEPS``), the pacing and the
retry rules used here. ``crawl`` holds every response as one file in the run directory, ``land``
turns those files into the six tables in one transaction, and ``dd-scrape fred catalog fetch``
(``app``) runs one after the other.

A held response is one gzipped line: FRED's JSON object as sent, behind two keys of ours, ``id``
(the id asked for, 0 where the endpoint takes none) and ``last_modified`` (the response's
``Last-Modified``), so the files are all ``land`` reads. A file that exists is complete (it read
as its ``Sweep.page``, was written aside, fsynced and renamed), so a run that died is resumed by
crawling into its directory again.
"""

import gzip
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

import duckdb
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
RETRIES: Final = 5
BACKOFF_S: Final = 1.0
"""A transient failure is retried ``RETRIES`` times, ``BACKOFF_S`` doubling before each: 62 s in
all."""
SKEW_S: Final = 1.0
"""A 429 is pacing, not a failure: it spends no retry and waits until ``SKEW_S`` into the next UTC
minute, since FRED counts a request 0.1-0.2 s after it is sent and our clock may run ahead."""


class Sweep(NamedTuple):
    """One endpoint of the request plan, which fills the table of the same name."""

    path: str
    """The request without its key: a template over ``id``, ``limit`` and ``offset``."""
    by: tuple[()] | tuple[str]
    """The parameter ``id`` fills, the table's first column; empty where the endpoint takes none."""
    items: str
    """The list in the response: one row per element."""
    item: pl.Struct
    """An element's fields in response order, as JSON types them; a key FRED omits reads null, a key
    it adds is not read (it stays in the held file)."""
    seeds: tuple[Table, ...] = ()
    """The sweeps asked about each item's ``id``."""

    @property
    def page(self) -> pl.Schema:
        """What is read of a held response; ``count`` is null where the endpoint does not page."""
        return pl.Schema(
            {
                "id": pl.Int64,
                "last_modified": pl.String,
                "count": pl.Int64,
                self.items: pl.List(self.item),
            }
        )

    @property
    def columns(self) -> pl.Schema:
        """The table as it lands and as ``incubator/V15__raw_fred_catalog.sql`` declares it."""
        return pl.Schema(
            {**dict.fromkeys(self.by, pl.Int64), **self.item.to_schema(), **LINEAGE_SCHEMA}
        )


class Request(NamedTuple):
    """One request of the plan; ``id`` is 0 for the root category and where there is none."""

    table: Table
    id: int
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
    "releases": Sweep("releases?" + PAGED, (), "releases", RELEASE, ("release_series",)),
    "sources": Sweep("sources?" + PAGED, (), "sources", SOURCE, ("source_releases",)),
    "source_releases": Sweep(
        "source/releases?source_id={id}&" + PAGED, ("source_id",), "releases", RELEASE
    ),
    "release_series": Sweep(
        "release/series?release_id={id}&" + PAGED, ("release_id",), "seriess", SERIES
    ),
    "category_children": Sweep(
        "category/children?category_id={id}",
        ("category_id",),
        "categories",
        CATEGORY,
        ("category_children", "category_series"),
    ),
    "category_series": Sweep(
        "category/series?category_id={id}&" + PAGED, ("category_id",), "seriess", SERIES
    ),
}
ROOTS: Final = (Request("releases", 0), Request("sources", 0), Request("category_children", 0))
"""The requests no response leads to."""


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

    def fetch(self, r: Request) -> list[Request]:
        """Hold ``r``'s response unless it is held; the requests it leads to, none once stopped.

        A timeout, a reset, a 502, the generic 500 and a 200 that is not ``Sweep.page`` are
        retried; anything else (400, 404, a 500 with a message of its own, the edge's 403) is
        final, an ``OSError`` that never carries the key.
        """
        sweep = SWEEPS[r.table]
        what = sweep.path.format(id=r.id, limit=LIMIT, offset=r.offset)
        path = self.dir / r.table / f"{r.id}_{r.offset}.json.gz"
        retries = 0
        while not path.exists():
            with self.lock:  # the limiter: wait until the PER_WINDOW-th last start is WINDOW_S old
                full = len(self.starts) == PER_WINDOW
                if self.stop.wait(self.starts[0] + WINDOW_S - time.monotonic() if full else 0):
                    return []
                self.starts.append(time.monotonic())
            try:
                resp = SESSION.get(
                    f"{BASE}/{what}", params={"api_key": self.key, "file_type": "json"}
                )
                status, body = resp.status_code, resp.content or b""
                if status == 200:
                    modified = resp.headers["Last-Modified"].encode()
                    line = b'{"id":%d,"last_modified":"%b",%b' % (r.id, modified, body[1:])
                    page = pl.read_ndjson(line, schema=sweep.page).select(sweep.items, "count")
                    if page.count().row(0) == (1, PAGED in sweep.path):
                        tmp = path.with_suffix(".tmp")
                        with tmp.open("wb") as f:
                            f.write(gzip.compress(line))
                            f.flush()
                            os.fsync(f.fileno())  # or a power loss could leave the file empty
                        tmp.replace(path)
                        continue
                problem = f"HTTP {status} {body.decode(errors='replace')}"
            except (OSError, KeyError, pl.exceptions.PolarsError) as e:
                # timeout or reset; no Last-Modified; not JSON or not the types of sweep.page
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
        page = pl.read_ndjson(path, schema=sweep.page)
        count, ids = page["count"].item(), page[sweep.items].explode().struct.field("id")
        pages = range(LIMIT, count if isinstance(count, int) and not r.offset else 0, LIMIT)
        seeded = (Request(s, i) for i in ids.to_list() if isinstance(i, int) for s in sweep.seeds)
        return [*(r._replace(offset=offset) for offset in pages), *seeded]


def crawl(key: str, run_dir: Path) -> None:
    """Hold the response to every request of the plan in ``run_dir``, fetching those not yet held.

    ``WORKERS`` threads at a time, from ``ROOTS``: what a response discovers joins the back of
    the queue (breadth-first), the further pages of its listing the front, so a listing is paged
    before its ``count`` can drift. The first request to fail for good stops the crawl before
    another starts and is raised; what is held stays, so crawling ``run_dir`` again fetches only
    the rest.
    """
    for name in SWEEPS:
        (run_dir / name).mkdir(exist_ok=True)
    workers = Crawl(key, run_dir, deque(maxlen=PER_WINDOW), Lock(), Event())
    todo, running, held = deque(ROOTS), set[Future[list[Request]]](), 0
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
            held = run.dir("fred.catalog") / name
            pages = pl.scan_ndjson(held / "*.json.gz", schema=sweep.page)
            sizes = pages.select("id", "count", n=pl.col(sweep.items).list.len()).collect()
            short = pl.col("id").filter(pl.col("count") != pl.col("n").sum().over("id"))
            match sizes.select(pl.col("n").sum(), short.unique().sort().implode()).row(0):
                case (int(total), []):
                    rows[name] = total
                case (_, ids):
                    raise ValueError(
                        f"{name}: the pages of ids {ids} do not hold the count FRED stated: "
                        f"delete {held}/<id>_*.json.gz for each, then run again with --resume"
                    )
            items = stamp(
                pages.select(
                    *(pl.col("id").alias(by) for by in sweep.by), "last_modified", sweep.items
                )
                .explode(sweep.items)
                .unnest(sweep.items),
                effective_date=as_at.dt.date(),
                as_at=as_at,
                sourced_at=run.sourced_at,
            ).select(sweep.columns.names())
            con.register(name, items.collect_batches(engine="streaming", lazy=True))
            target = table("raw", "fred.catalog", name)
            con.execute(f"delete from {target}")  # noqa: S608
            wrote: list[tuple[object, ...]] = con.execute(
                f"insert into {target} by name from {name}"
            ).fetchall()
            if wrote != [(rows[name],)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, the pages hold {rows[name]}")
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
        Continue the latest run (never one still running) rather than start a new one: only the
        responses it does not hold are fetched, and the rows keep that run's dd_sourced_at.
    cache
        Where run directories go.
    """
    if not (key := os.environ.get("FRED_API_KEY", "")):
        sys.exit("FRED_API_KEY is not set: https://fred.stlouisfed.org/docs/api/api_key.html")
    run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    if resume:
        runs = run.dir("fred.catalog").parent
        if not (latest := max((p.parent.name for p in runs.glob("*/releases")), default="")):
            sys.exit(f"--resume: no run under {runs}")
        run = Run(datetime.strptime(latest, RUN_STAMP).replace(tzinfo=UTC), cache)
    run_dir = run.dir("fred.catalog")
    run_dir.mkdir(parents=True, exist_ok=resume)  # two new runs in one second must not share one
    logger.info(f"run directory {run_dir}")
    try:
        crawl(key, run_dir)
        rows = land(run)
    except (OSError, ValueError, duckdb.Error, pl.exceptions.PolarsError, KeyboardInterrupt) as e:
        sys.exit(f"{type(e).__name__}: {e}\nnothing landed: run again with --resume ({run_dir})")
    print("\n".join(f"{table('raw', 'fred.catalog', t):<40}{n:>10,} rows" for t, n in rows.items()))
