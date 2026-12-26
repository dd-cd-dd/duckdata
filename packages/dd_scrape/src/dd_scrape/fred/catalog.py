"""FRED's catalog into ``lake.raw.fred.catalog``: six sweeps of ``api.stlouisfed.org/fred``.

``docs/sourcing/fred/requests.md`` measured the request plan (``SWEEPS``); the pacing, the retry
rules, the held responses and the run are ``dd_scrape.fred._api``'s. ``fetch`` holds one response
as one file in the run directory (``id`` is 0 where the endpoint takes none) and says what it
leads to, and ``Catalog.sink`` adds what those files hold to the six tables in one transaction.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple, override

import polars as pl

from dd_flock.staging import transaction
from dd_scrape._dataset import Crawl
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import Landed, Run, insert
from dd_scrape.fred import _api
from duckdata import claim, open_lake
from duckdata.registry import table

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


class Catalog(Crawl):
    """One crawl, of everything."""

    @override
    def fetch(self, subset: tuple[str, ...], run: Run, *, if_changed: bool) -> Run:
        _api.crawl(run.dir, ROOTS, fetch)
        return run

    @override
    def sink(self, held: Run) -> list[Landed]:
        """Add the run's held responses to the six tables in one transaction.

        A ``ValueError``, nothing landed, if the pages of a listing do not hold the ``count`` FRED
        stated on each of them, or if the run has landed already (``duckdata.claim``).

        ``dd_as_at_date`` is the ``Last-Modified`` of the response that carried the row and
        ``dd_effective_date`` its UTC date: the catalog states no period.
        """
        landed: list[Landed] = []
        with open_lake("write") as con, transaction(con):
            for name, sweep in SWEEPS.items():
                target = table("raw", "fred.catalog", name)
                claim(con, target, held.sourced_at)
                files = held.dir / name
                pages = pl.scan_ndjson(files / "*.json.gz", schema=sweep.page)
                sizes = pages.select("id", "count", n=pl.col(sweep.items).list.len()).collect()
                short = sizes.filter(pl.col("count") != pl.col("n").sum().over("id"))
                if bad := short["id"].unique().sort().to_list():
                    raise ValueError(
                        f"{name}: the pages of {bad} do not hold the count FRED stated: delete "
                        f"{files}/<id>_*.json.gz for each, then run again with --resume"
                    )
                items = stamp(
                    pages.select(
                        *(pl.col("id").alias(by) for by in sweep.by), "last_modified", sweep.items
                    )
                    .explode(sweep.items)
                    .unnest(sweep.items),
                    effective_date=_api.AS_AT.dt.date(),
                    as_at=_api.AS_AT,
                    sourced_at=held.sourced_at,
                ).select(sweep.columns.names())
                landed.append(insert(con, target, items, sum(sizes["n"])))
        return landed


DATASET: Final = Catalog(
    key="fred.catalog",
    about="FRED's catalog: every release, source, category and series (~12,000 requests, 100 "
    "minutes)",
    compares=False,
    clean=False,
    env=("FRED_API_KEY",),
)
