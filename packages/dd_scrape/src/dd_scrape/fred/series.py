"""FRED series into ``lake.raw.fred.series``: all FRED holds about each series id it is given.

``docs/sourcing/fred/series.md`` has the request plan; the pacing, the retry rules, the held
responses and the run are ``dd_scrape.fred._api``'s. ``fetch`` holds one response as one file in
the run directory and says what it leads to, ``land`` turns those files into the four tables in
one transaction, and ``dd-scrape fred series fetch`` (``app``) crawls from each series' vintage
dates and lands.

A series' revisions are read over a realtime range, ``FIRST`` to ``LAST``, cut on its vintage
dates wherever it has more than one request may span. A series ALFRED does not hold has none: it
is asked without a range, for FRED's answer of today.
"""

from collections.abc import Mapping
from datetime import date, timedelta
from pathlib import Path
from typing import Final, Literal, NamedTuple

import polars as pl
import polars.selectors as cs

from dd_flock.staging import transaction
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import CACHE_ROOT, Run
from dd_scrape.fred import _api
from dd_scrape.fred.catalog import RELEASE, SERIES
from dd_scrape.fred.included import INCLUDED
from duckdata import AS_AT_DATE, SOURCED_AT, exclusive, open_lake, table
from duckify import App

type Table = Literal["observations", "series", "release", "tags"]
type Name = Table | Literal["vintagedates"]

FIRST: Final = "1776-07-04"
LAST: Final = "9999-12-31"
"""The whole realtime range: FRED's earliest vintage date and its "still current"."""
VINTAGES: Final = 1999
"""The vintage dates one ``observations`` request may span: FRED allows 2,000 and counts one more
where a bound of the range is a date that is not a vintage."""


class Endpoint(NamedTuple):
    """One ``series`` endpoint; each but ``vintagedates`` fills the table of the same name."""

    path: str
    items: str
    """The list in the response: one row per element."""
    item: pl.Struct | pl.String
    """An element as JSON types it: of a struct, the fields landed, in response order; a key FRED
    omits reads null, any other is not read (it stays in the held file)."""
    limit: int = 0
    """FRED's largest page; 0 where the endpoint does not page."""
    answer: bytes = b""
    """What the message of a 400 holds when it is FRED's answer, held as a response whose list
    reads null: ALFRED does not hold the series."""

    @property
    def page(self) -> pl.Schema:
        """What is read of a held response; ``count`` is null where the endpoint does not page."""
        return pl.Schema(
            {
                "id": pl.String,
                "last_modified": pl.String,
                "realtime_start": pl.String,
                "realtime_end": pl.String,
                "count": pl.Int64,
                self.items: pl.List(self.item),
            }
        )


class Request(NamedTuple):
    """One request of the plan about one series."""

    endpoint: Name
    id: str
    start: str = ""
    """The realtime range asked for, both ends inclusive; both empty for FRED's default."""
    end: str = ""
    offset: int = 0


ITEMS: Final[Mapping[Table, pl.Struct]] = {
    "observations": pl.Struct({"realtime_start": pl.String, "date": pl.String, "value": pl.String}),
    "series": pl.Struct([f for f in SERIES.fields if f.name != "group_popularity"]),
    "release": RELEASE,
    "tags": pl.Struct(
        {
            "name": pl.String,
            "group_id": pl.String,
            "notes": pl.String,
            "created": pl.String,
            "popularity": pl.Int64,
        }
    ),
}
"""The fields landed of each endpoint's item. ``series`` is the catalog's item without the field
this endpoint does not send; an observation's ``realtime_end`` says only what the next row says
and a tag's ``series_count`` is not about the series."""
ENDPOINTS: Final[Mapping[Name, Endpoint]] = {
    "vintagedates": Endpoint(
        "series/vintagedates", "vintage_dates", pl.String(), 10000, b"does not exist in ALFRED"
    ),
    "observations": Endpoint("series/observations", "observations", ITEMS["observations"], 100000),
    "series": Endpoint("series", "seriess", ITEMS["series"]),
    "release": Endpoint("series/release", "releases", ITEMS["release"]),
    "tags": Endpoint("series/tags", "tags", ITEMS["tags"], 1000),
}
COLUMNS: Final[Mapping[Table, pl.Schema]] = {
    name: pl.Schema(
        {
            **({} if name == "series" else {"series_id": pl.String}),
            **item.to_schema(),
            **LINEAGE_SCHEMA,
        }
    )
    for name, item in ITEMS.items()
}
"""Each table as it lands and as ``incubator/V16__raw_fred_series.sql`` declares it: the series is
its first column, the id asked for where the item does not carry it."""


def fetch(api: _api.Api, r: Request) -> list[Request]:
    """Hold ``r``'s response unless it is held; the requests it leads to.

    A page leads to the next of its listing. A series' vintage dates lead to the rest of the plan:
    its observations over the whole realtime range, one request per ``VINTAGES`` of them, its
    metadata and release over that range, and its tags; all four without a range where ALFRED
    does not hold the series.
    """
    e = ENDPOINTS[r.endpoint]
    what = (
        f"{e.path}?series_id={r.id}"
        + f"&realtime_start={r.start}&realtime_end={r.end}" * bool(r.start)
        + f"&limit={e.limit}&offset={r.offset}" * bool(e.limit)
    )
    held = f"{r.endpoint}/{r.id}_{r.start}_{r.end}_{r.offset}.json.gz"
    needs = (e.items, "count")[: 1 + bool(e.limit)]
    page = api.hold(what, held, r.id, e.page, needs=needs, answer=e.answer)
    if page[e.items].has_nulls():  # FRED's answer: ALFRED does not hold the series
        return [Request(t, r.id) for t in COLUMNS]
    if r.offset + e.limit < page["count"].sum():  # null, so 0, where the endpoint does not page
        return [r._replace(offset=r.offset + e.limit)]
    if r.endpoint != "vintagedates":
        return []
    cuts: list[str] = (
        pl.scan_ndjson(api.dir / r.endpoint / f"{r.id}___*.json.gz", schema=e.page)
        .select(pl.col(e.items).explode().sort().gather_every(VINTAGES, VINTAGES))
        .collect()
        .to_series()
        .to_list()
    )
    ends = [*((date.fromisoformat(cut) - timedelta(1)).isoformat() for cut in cuts), LAST]
    return [
        *(Request("observations", r.id, *w) for w in zip([FIRST, *cuts], ends, strict=True)),
        Request("series", r.id, FIRST, LAST),
        Request("release", r.id, FIRST, LAST),
        Request("tags", r.id),
    ]


def land(run: Run, ids: list[str], *, force: bool = False) -> dict[Table, int]:
    """Land what ``run`` holds about ``ids`` in one transaction; the rows written per table.

    ``observations`` only gains rows: a held row is written unless the row most recently sourced
    for its (``series_id``, ``date``, ``realtime_start``) has its ``value``, so landing a run
    twice adds nothing and a value FRED stops serving stays. The rows FRED sent for one date over
    several ranges, each clipped to its range, are one row per change of value, under the start
    of the earliest. The other three tables are vintaged by series (``duckdata.file_key``: ``id``
    or ``series_id``): a series' fetched rows land beside the pulls the table holds of it, nothing
    is deleted, and readers take the current pull (``duckdata.current``: the latest
    ``dd_as_at_date``, then the latest ``dd_sourced_at``). A series' rows of a table land unless
    the table holds a pull of the series stamped with the fetched rows' latest ``dd_as_at_date``
    (``force`` lands them anyway, a second copy readers then take), and never twice from one run:
    a series the table holds rows of this run (``dd_sourced_at``) of is left out, so landing a run
    twice adds nothing. Each table's part of the transaction is exclusive (``duckdata.exclusive``)
    and comes before its reads, so two landings at once, of one run (two ``--resume`` of it, or one
    beside the run it continues) or of two, cannot both commit: the other fails, nothing landed,
    and its rerun finds what this one landed.

    A response to a request over one realtime day states no vintage (FRED echoes a request or
    cache date), so its realtime fields land null. ``dd_as_at_date`` is the ``Last-Modified`` of
    the response that carried the row; ``dd_effective_date`` is an observation's ``date`` and,
    in the other three tables, whose rows state no period, the UTC date of ``dd_as_at_date``.
    """
    rows: dict[Table, int] = {}
    with open_lake("write") as con, transaction(con):
        for name, columns in COLUMNS.items():
            e, target = ENDPOINTS[name], table("raw", "fred.series", name)
            exclusive(con, target)  # before the reads below: a landing beside it fails a commit
            items = (
                pl.scan_ndjson(run.dir("fred.series") / name / "*.json.gz", schema=e.page)
                .filter(pl.col("id").is_in(ids))
                .select(
                    pl.col("id").alias("series_id"),
                    "last_modified",
                    e.items,
                    ranged=pl.col("realtime_start") != pl.col("realtime_end"),
                )
                .explode(e.items)
                .unnest(e.items)
                .with_columns(pl.when(pl.col("ranged")).then(cs.starts_with("realtime_")))
            )
            effective_date = _api.AS_AT.dt.date()
            if name == "observations":
                effective_date, value = pl.col("date").str.to_date(), pl.col("value")
                key = ["series_id", "date", "realtime_start"]
                latest = pl.DataFrame(
                    con.sql(
                        f"from {target} select {', '.join(key)}, "
                        f"arg_max(value, {SOURCED_AT}) as held "
                        "where list_contains(?, series_id) group by all",
                        params=[ids],
                    )
                )
                items = (
                    items.filter(value.ne_missing(value.shift().over(key[:2], order_by=key[2])))
                    .join(latest.lazy(), on=key, how="left", nulls_equal=True)
                    .filter(value.ne_missing(pl.col("held")))
                )
            fetched = (
                stamp(
                    items,
                    effective_date=effective_date,
                    as_at=_api.AS_AT,
                    sourced_at=run.sourced_at,
                )
                .select(columns.names())
                .collect()
            )
            if name != "observations":
                by: str = columns.names()[0]  # the series: id in series, series_id in the others
                # each pull the table holds of a series: its latest stamp, and whether this run's
                pulls = pl.DataFrame(
                    con.sql(
                        f"select {by}, max({AS_AT_DATE}) as {AS_AT_DATE}, "  # noqa: S608
                        f"{SOURCED_AT} = $run as ran from {target} "
                        f"where list_contains($ids, {by}) group by {by}, {SOURCED_AT}",
                        params={"run": run.sourced_at, "ids": ids},
                    )
                )
                held = pulls.filter("ran").select(by)
                if not force:
                    held = pl.concat(
                        [
                            held,
                            fetched.group_by(by)
                            .agg(pl.col(AS_AT_DATE).max())
                            .join(pulls, on=[by, AS_AT_DATE])
                            .select(by),
                        ]
                    )
                fetched = fetched.join(held, on=by, how="anti")
            # registered as batches, not as the frame: DuckDB reads a polars frame through pyarrow
            con.register(name, fetched.lazy().collect_batches(lazy=True))
            con.execute(f"insert into {target} by name from {name}")
            rows[name] = fetched.height
    return rows


app: Final = App(
    name="series",
    help="All FRED holds about the series ids given, or about those of dd_scrape.fred.included "
    "(every observation with every revision, the versions of its metadata, its release over time "
    "and its tags) from api.stlouisfed.org into lake.raw.fred.series.",
)


@app.command(name="fetch")
def series_fetch(
    *ids: str, resume: bool = False, force: bool = False, cache: Path = CACHE_ROOT
) -> None:
    """Pull everything FRED holds about each series id into lake.raw.fred.series.

    Per series: its vintage dates, then its observations over the whole realtime range (every
    value each date has held, in as many requests as the vintage dates need), every version of
    its metadata, the release that carried it over time and its tags; today's answers alone for
    a series ALFRED does not hold (SP500). Four requests and one per 1,999 vintage dates, 8 at a
    time at the 120 a minute FRED allows. Each response is kept in CACHE/raw/fred/series/TIMESTAMP/
    as it arrives and all four tables are written in one transaction once every response is held:
    observations gains the rows it lacks and each of the other three a series' pull unless it
    holds one with the same Last-Modified (--force lands it anyway); nothing is ever deleted, and
    readers take a series' latest pull. An unknown id, a request that fails for good, an edge block
    (403) or Ctrl-C ends the run with a non-zero exit and the lake untouched: run it again with
    --resume.

    Needs FRED_API_KEY and a lake migrated through V16. Each table is one line on stdout.

    Parameters
    ----------
    ids
        FRED series ids, in any case: SP500 DFF PAYEMS. Default: the series of
        dd_scrape.fred.included (S&P 500 prices, Fed interest rates, job postings,
        every mortgage series).
    resume
        Continue the latest run (never one still running) rather than start a new one: only the
        responses it does not hold are fetched, for the ids given now, and the rows keep that
        run's dd_sourced_at.
    force
        Land a series' series, release and tags rows even when the table holds a pull of the
        series with the same Last-Modified: a second copy, with this run's dd_sourced_at, that
        readers then take. observations keeps its own rule. Never twice from one run.
    cache
        Where run directories go.
    """
    asked = list(dict.fromkeys(i.upper() for i in ids or INCLUDED))
    _api.pull(
        "fred.series",
        "vintagedates",
        [Request("vintagedates", i) for i in asked],
        fetch,
        lambda run: land(run, asked, force=force),
        resume=resume,
        cache=cache,
    )
