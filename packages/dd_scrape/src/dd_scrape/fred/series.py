"""FRED series into ``lake.raw.fred.series``: all FRED holds about each series id it is given.

``docs/sourcing/fred/series.md`` has the request plan; the pacing, the retry rules and the held
responses are ``dd_scrape.fred._api``'s. ``crawl`` holds every response as one file in the run
directory, ``land`` turns those files into the four tables in one transaction, and ``dd-scrape
fred series fetch`` (``app``) runs one after the other.

A series' revisions are read over a realtime range, ``FIRST`` to ``LAST``, cut on its vintage
dates wherever it has more than one request may span. A series ALFRED does not hold has none: it
is asked without a range, for FRED's answer of today.
"""

import sys
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Final, Literal, NamedTuple

import polars as pl
import polars.selectors as cs
from cyclopts import App

from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import CACHE_ROOT, Run
from dd_scrape.fred import _api
from dd_scrape.fred.catalog import RELEASE, SERIES
from dd_scrape.fred.included import INCLUDED
from duckdata import SOURCED_AT, open_lake, table, transaction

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
    reads null: the series has no vintage, or more than the range asked may span."""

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
    "observations": Endpoint(
        "series/observations",
        "observations",
        ITEMS["observations"],
        100000,
        b"exceeds the maximum number of vintage dates",
    ),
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


def fetch(api: _api.Api, run_dir: Path, r: Request) -> list[Request]:
    """Hold ``r``'s response in ``run_dir`` unless it is held; the requests it leads to.

    None once the crawl stopped. A page leads to the next of its listing. A series' vintage dates
    lead to the rest of the plan: its observations over the range they were asked for, one request
    per ``VINTAGES`` of them, and, where that range is FRED's default, its metadata and release
    over the whole range and its tags; all four without a range where ALFRED does not hold the
    series. Observations whose range has outgrown ``VINTAGES`` since it was cut (a run resumed
    days later) lead to the vintage dates of that range, to cut it again.
    """
    e = ENDPOINTS[r.endpoint]
    what = (
        f"{e.path}?series_id={r.id}"
        + f"&realtime_start={r.start}&realtime_end={r.end}" * bool(r.start)
        + f"&limit={e.limit}&offset={r.offset}" * bool(e.limit)
    )
    held = run_dir / r.endpoint / f"{r.id}_{r.start}_{r.end}_{r.offset}.json.gz"
    needs = (e.items, "count")[: 1 + bool(e.limit)]
    asked = b'"%b"' % r.id.encode()
    if not api.hold(what, held, asked, e.page, needs=needs, answer=e.answer):
        return []
    page = pl.read_ndjson(held, schema=e.page)
    count: int | None = page["count"].item()
    if page[e.items].has_nulls():  # FRED's answer: more vintages than the range may span, or none
        again = r.endpoint == "observations"
        return (
            [r._replace(endpoint="vintagedates")] if again else [Request(t, r.id) for t in COLUMNS]
        )
    if count is not None and r.offset + e.limit < count:
        return [r._replace(offset=r.offset + e.limit)]
    if r.endpoint != "vintagedates":
        return []
    cuts: list[str] = (
        pl.scan_ndjson(held.with_name(f"{r.id}_{r.start}_{r.end}_*.json.gz"), schema=e.page)
        .select(pl.col(e.items).explode().sort().gather_every(VINTAGES, VINTAGES))
        .collect()
        .to_series()
        .to_list()
    )
    starts = [r.start or FIRST, *cuts]
    ends = [*((date.fromisoformat(cut) - timedelta(1)).isoformat() for cut in cuts), r.end or LAST]
    windows = [Request("observations", r.id, *window) for window in zip(starts, ends, strict=True)]
    whole = [Request("series", r.id, FIRST, LAST), Request("release", r.id, FIRST, LAST)]
    return windows if r.start else [*windows, *whole, Request("tags", r.id)]


def crawl(key: str, run_dir: Path, ids: Sequence[str]) -> None:
    """Hold every response of the plan about ``ids`` in ``run_dir``, fetching those not yet held.

    From each series' vintage dates, as ``dd_scrape.fred._api.crawl`` schedules them. A request
    that fails for good (an id FRED does not know is one) is raised; what is held stays, so
    crawling ``run_dir`` again fetches only the rest.
    """
    for name in ENDPOINTS:
        (run_dir / name).mkdir(exist_ok=True)
    roots = [Request("vintagedates", i) for i in ids]
    _api.crawl(key, roots, lambda api, r: fetch(api, run_dir, r))


def land(run: Run, ids: Sequence[str]) -> dict[Table, int]:
    """Land what ``run`` holds about ``ids`` in one transaction; the rows written per table.

    ``observations`` only gains rows: a held row is written unless the row most recently sourced
    for its (``series_id``, ``date``, ``realtime_start``) has its ``value``, so landing a run
    twice adds nothing and a value FRED stops serving stays. The rows FRED sent for one date over
    several ranges, each clipped to its range, are one row per change of value, under the start
    of the earliest. In the other three tables the rows of ``ids`` are replaced.

    A response to a request over one realtime day states no vintage (FRED echoes a request or
    cache date), so its realtime fields land null. ``dd_as_at_date`` is the ``Last-Modified`` of
    the response that carried the row; ``dd_effective_date`` is an observation's ``date`` and,
    in the other three tables, whose rows state no period, the UTC date of ``dd_as_at_date``.
    """
    rows: dict[Table, int] = {}
    with open_lake("write") as con, transaction(con):
        for name, columns in COLUMNS.items():
            e, target = ENDPOINTS[name], table("raw", "fred.series", name)
            items = (
                pl.scan_ndjson(run.dir("fred.series") / name / "*.json.gz", schema=e.page)
                .filter(pl.col("id").is_in(ids))
                .select(
                    pl.col("id").alias("series_id"),
                    "last_modified",
                    e.items,
                    ranged=pl.col("realtime_start") != pl.col("realtime_end"),
                )
                .explode(e.items, keep_nulls=False)
                .unnest(e.items)
                .with_columns(pl.when(pl.col("ranged")).then(cs.starts_with("realtime_")))
            )
            effective_date, params = _api.AS_AT.dt.date(), [list(ids)]
            if name == "observations":
                effective_date, params = pl.col("date").str.to_date(), list[list[str]]()
                key = ["series_id", "date", "realtime_start"]
                latest = pl.DataFrame(
                    con.sql(
                        f"from {target} select {', '.join(key)}, "
                        f"arg_max(value, {SOURCED_AT}) as held "
                        "where list_contains(?, series_id) group by all",
                        params=[list(ids)],
                    )
                )
                items = (
                    items.sort(key)
                    .filter(
                        pl.col("value").ne_missing(
                            pl.col("value").shift().over("series_id", "date")
                        )
                    )
                    .join(latest.lazy(), on=key, how="left", nulls_equal=True)
                    .filter(pl.col("value").ne_missing(pl.col("held")))
                )
                write = f"insert into {target} by name from {name}"
            else:
                # the series' rows the lake holds give way to the ones fetched
                write = (
                    f"merge into {target} as held using {name} on false "
                    f"when not matched by source and list_contains(?, held.{columns.names()[0]}) "
                    "then delete when not matched then insert by name"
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
            # registered as batches, not as the frame: DuckDB reads a polars frame through pyarrow
            con.register(name, fetched.lazy().collect_batches(lazy=True))
            con.execute(write, params)
            rows[name] = fetched.height
    return rows


app: Final = App(
    name="series",
    help="All FRED holds about the series ids given, or about those of dd_scrape.fred.included "
    "(every observation with every revision, the versions of its metadata, its release over time "
    "and its tags) from api.stlouisfed.org into lake.raw.fred.series.",
)


@app.command(name="fetch")
def series_fetch(*ids: str, resume: bool = False, cache: Path = CACHE_ROOT) -> None:
    """Pull everything FRED holds about each series id into lake.raw.fred.series.

    Per series: its vintage dates, then its observations over the whole realtime range (every
    value each date has held, in as many requests as the vintage dates need), every version of
    its metadata, the release that carried it over time and its tags; today's answers alone for
    a series ALFRED does not hold (SP500). Four requests and one per 1,999 vintage dates, 8 at a
    time at the 120 a minute FRED allows. Each response is kept in CACHE/raw/fred/series/TIMESTAMP/
    as it arrives and all four tables are written in one transaction once every response is held:
    observations gains the rows it lacks (nothing is ever deleted from it) and the series' rows in
    the other three are replaced. An unknown id, a request that fails for good, an edge block
    (403) or Ctrl-C ends the run with a non-zero exit and the lake untouched: run it again with
    --resume.

    Needs FRED_API_KEY and a lake migrated through V16. Each table is one line on stdout.

    Parameters
    ----------
    ids
        FRED series ids, in any case: SP500 DFF PAYEMS. Default: the series of
        dd_scrape.fred.included (S&P 500 prices, Fed interest rates, job postings).
    resume
        Continue the latest run (never one still running) rather than start a new one: only the
        responses it does not hold are fetched, for the ids given now, and the rows keep that
        run's dd_sourced_at.
    cache
        Where run directories go.
    """
    key, run = _api.begin("fred.series", "vintagedates", resume=resume, cache=cache)
    asked = list(dict.fromkeys(i.upper() for i in ids or INCLUDED))
    try:
        crawl(key, run.dir("fred.series"), asked)
        rows = land(run, asked)
    except _api.FAILURES as e:
        sys.exit(
            f"{type(e).__name__}: {e}\n"
            f"nothing landed: run again with --resume ({run.dir('fred.series')})"
        )
    print("\n".join(f"{table('raw', 'fred.series', t):<40}{n:>10,} rows" for t, n in rows.items()))
