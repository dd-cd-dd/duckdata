"""FRED's catalog into ``lake.raw.fred.catalog``: six sweeps of ``api.stlouisfed.org/fred``.

``docs/sourcing/fred/requests.md`` measured the request plan (``SWEEPS``); the pacing, the retry
rules, the held responses and the run are ``dd_scrape.fred._api``'s. ``fetch`` holds one response
as one file in the run directory (``id`` is 0 where the endpoint takes none) and says what it
leads to, ``land`` turns those files into the six tables in one transaction, and ``dd-scrape fred
catalog fetch`` (``app``) crawls from ``ROOTS`` and lands.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Final, Literal, NamedTuple

import polars as pl

from dd_flock.staging import transaction
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import CACHE_ROOT, Run
from dd_scrape.fred import _api
from duckdata import open_lake, table
from duckify import App

type Table = Literal[
    "releases",
    "sources",
    "source_releases",
    "release_series",
    "category_children",
    "category_series",
]

LIMIT: Final = 1000
"""FRED's largest page."""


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


def fetch(api: _api.Api, r: Request) -> list[Request]:
    """Hold ``r``'s response unless it is held; the requests it leads to.

    The further pages of its listing, then its sweep's ``seeds`` for each item.
    """
    sweep = SWEEPS[r.table]
    what = sweep.path.format(id=r.id, limit=LIMIT, offset=r.offset)
    needs = (sweep.items, "count")[: 1 + (PAGED in sweep.path)]
    page = api.hold(what, f"{r.table}/{r.id}_{r.offset}.json.gz", r.id, sweep.page, needs=needs)
    count, ids = page["count"].item(), page[sweep.items].explode().struct.field("id")
    pages = range(LIMIT, count if isinstance(count, int) and not r.offset else 0, LIMIT)
    seeded = (Request(s, i) for i in ids.to_list() if isinstance(i, int) for s in sweep.seeds)
    return [*(r._replace(offset=offset) for offset in pages), *seeded]


def land(run: Run) -> dict[Table, int]:
    """Replace the six tables with ``run``'s held responses in one transaction; rows per table.

    A ``ValueError``, nothing landed, if the pages of a listing do not hold the ``count`` FRED
    stated on each of them, or the lake wrote another number of rows than the pages hold.
    ``dd_as_at_date`` is the ``Last-Modified`` of the response that carried the row and
    ``dd_effective_date`` its UTC date: the catalog states no period.
    """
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
                effective_date=_api.AS_AT.dt.date(),
                as_at=_api.AS_AT,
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
    _api.pull("fred.catalog", "releases", ROOTS, fetch, land, resume=resume, cache=cache)
