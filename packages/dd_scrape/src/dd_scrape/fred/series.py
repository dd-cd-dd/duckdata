"""FRED series into ``lake.raw.fred.series``: all FRED holds about each series id it is given.

``docs/sourcing/fred/series.md`` has the request plan; the pacing, the retry rules, the held
responses and the run are ``dd_scrape.fred._api``'s. ``fetch`` holds one response as one file in the
run directory and says what it leads to, ``Series.land`` adds what those files say to the four
tables in one transaction, and ``changed`` picks the series FRED has updated since the lake's
landing.

A series' revisions are read over a realtime range, ``FIRST`` to ``LAST``, cut on its vintage
dates wherever it has more than one request may span. A series ALFRED does not hold has none: it
is asked without a range, for FRED's answer of today.
"""

import re
from collections.abc import Mapping
from datetime import date, timedelta
from typing import Final, Literal, NamedTuple, override

import duckdb
import polars as pl
import polars.selectors as cs
from loguru import logger

from dd_flock.staging import transaction
from dd_scrape._dataset import Facts
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import Landed, Run, insert
from dd_scrape.fred import _api, catalog
from dd_scrape.fred.catalog import RELEASE, SERIES
from dd_scrape.fred.included import INCLUDED
from duckdata import SOURCED_AT, claim, current, open_lake
from duckdata.registry import table

type Table = Literal["observations", "series", "release", "tags"]
type Name = Table | Literal["vintagedates"]

FIRST: Final = "1776-07-04"
LAST: Final = "9999-12-31"
"""The whole realtime range: FRED's earliest vintage date and its "still current"."""
VINTAGES: Final = 1999
"""FRED allows a request 2,000 vintage dates, and counts a bound that is not one as one more."""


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
    # not realtime_end: the next row's start says it
    "observations": pl.Struct({"realtime_start": pl.String, "date": pl.String, "value": pl.String}),
    # this endpoint does not send group_popularity
    "series": pl.Struct([f for f in SERIES.fields if f.name != "group_popularity"]),
    "release": RELEASE,
    # not series_count, which is not about the series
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
"""A field left out here is not lost: it stays in the held file."""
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
            # the id asked for, where the item does not carry it
            **({} if name == "series" else {"series_id": pl.String}),
            **item.to_schema(),
            **LINEAGE_SCHEMA,
        }
    )
    for name, item in ITEMS.items()
}
"""To match ``incubator/V16__raw_fred_series.sql``, which creates the tables."""


def fetch(api: _api.Api, r: Request) -> list[Request]:
    """Hold ``r``'s response unless it is held; the requests it leads to.

    A page leads to the next of its listing. A series' vintage dates lead to its metadata over the
    whole realtime range, and that to the rest of the plan: its observations over the range, one
    request per ``VINTAGES`` dates, its release and its tags; all without a range where ALFRED does
    not hold the series. The metadata comes before the observations so that the ``last_updated``
    ``changed`` compares is never later than they are.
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
        return [Request("series", r.id)]
    if r.offset + e.limit < page["count"].sum():  # null, so 0, where the endpoint does not page
        return [r._replace(offset=r.offset + e.limit)]
    if r.endpoint == "vintagedates":
        return [Request("series", r.id, FIRST, LAST)]
    if r.endpoint != "series":
        return []
    if not r.start:
        return [Request("observations", r.id), Request("release", r.id), Request("tags", r.id)]
    dates = ENDPOINTS["vintagedates"]
    cuts: list[str] = (
        pl.scan_ndjson(api.dir / "vintagedates" / f"{r.id}___*.json.gz", schema=dates.page)
        .select(pl.col(dates.items).explode().sort().gather_every(VINTAGES, VINTAGES))
        .collect()
        .to_series()
        .to_list()
    )
    ends = [*((date.fromisoformat(cut) - timedelta(1)).isoformat() for cut in cuts), LAST]
    return [
        *(Request("observations", r.id, *w) for w in zip([FIRST, *cuts], ends, strict=True)),
        Request("release", r.id, FIRST, LAST),
        Request("tags", r.id),
    ]


def changed(run: Run, ids: list[str]) -> list[str]:
    """Those of ``ids`` the lake lacks, or whose ``last_updated`` FRED lists differently.

    One listing of each release the held series are on says it, held in ``run``'s directory: about
    209 requests for every included series. An id its release does not list counts as changed.
    """
    metadata, release = (table("raw", "fred.series", t) for t in ("series", "release"))
    with open_lake() as con:
        held = pl.DataFrame(
            con.sql(
                "select s.id, s.last_updated, r.id as release "  # noqa: S608
                f"from (from {current(metadata)}) as s "
                f"join (from {current(release)}) as r on r.series_id = s.id "
                f"where coalesce(s.realtime_end, '{LAST}') = '{LAST}' "
                f"and coalesce(r.realtime_end, '{LAST}') = '{LAST}' and list_contains(?, s.id)",
                params=[ids],
            )
        )
    if held.is_empty():
        return ids
    releases = [catalog.Request("release_series", r) for r in held["release"].unique().sort()]
    _api.crawl(run.dir, releases, catalog.fetch)
    sweep = catalog.SWEEPS["release_series"]
    listed = (
        pl.scan_ndjson(run.dir / "release_series/*.json.gz", schema=sweep.page)
        .select(pl.col(sweep.items).explode().struct.unnest())
        .select("id", "last_updated")
        .collect()
    )
    same = set(held.join(listed, on=["id", "last_updated"], how="semi")["id"])
    asked = [i for i in ids if i not in same]
    logger.info(f"{len(asked)} of {len(ids)} series changed, by {len(releases)} release listings")
    return asked


class Held(NamedTuple):
    """What a crawl of some series holds."""

    run: Run
    ids: list[str]
    """Those asked about: with ``if_changed`` the ``changed`` alone."""
    if_changed: bool
    """Whether ``observations`` gains only what differs from the lake's."""

    @override
    def __str__(self) -> str:
        return str(self.run)


class Series:
    """One crawl, of the ids named or of ``INCLUDED``."""

    facts: Final = Facts(
        key="fred.series",
        about="Every value, revision and label of the series of dd_scrape.fred.included (~24,600 "
        "requests, 3.5 hours from scratch)",
        grammar="series ids, e.g. SP500 DFF; not only included ones, but only those are scraped by "
        "default",
        env=("FRED_API_KEY",),
        resumes=True,
    )

    def check(self, token: str) -> None:
        """A series id, in any case: it becomes part of a URL and a file name."""
        if re.fullmatch(r"[A-Za-z0-9_]+", token) is None:
            raise ValueError(f"not a FRED series id: {token!r}")

    def parts(self, subset: tuple[str, ...]) -> dict[str, tuple[str, ...]]:
        """The one crawl, of all the ids."""
        return {"": subset}

    def download(self, part: tuple[str, ...], run: Run, /, *, if_changed: bool) -> Held | None:
        """All FRED holds about each id, with ``--if-changed`` about the ``changed``."""
        ids: list[str] = list(dict.fromkeys(i.upper() for i in part or INCLUDED))
        if if_changed and not (ids := changed(run, ids)):
            return None
        _api.crawl(run.dir, [Request("vintagedates", i) for i in ids], fetch)
        return Held(run, ids, if_changed)

    def land(self, held: Held) -> list[Landed]:
        """Add what the run holds about ``held.ids`` to the four tables in one transaction.

        ``series``, ``release`` and ``tags`` gain a landing of every id. ``observations`` gains
        every value, or with ``held.if_changed`` those that differ from the row last sourced for
        their (``series_id``, ``date``, ``realtime_start``); its readers take that row either way.
        The rows FRED sent for one date over several ranges, each clipped to its range, are one row
        per change of value, under the start of the earliest.

        An id that a run started later has landed is left out: with ``--if-changed`` that run added
        no row for a value the lake held already, so an older value landed here would be read over
        it.

        A ``ValueError``, nothing landed, for an id without metadata, a listing whose pages do not
        hold the ``count`` FRED stated, or a run that landed already (``duckdata.claim``).

        A response to a request over one realtime day states no vintage (FRED echoes a request or
        cache date), so its realtime fields land null. ``dd_as_at_date`` is the ``Last-Modified`` of
        the response that carried the row; ``dd_effective_date`` is an observation's ``date`` and,
        in the other three tables, whose rows state no period, the UTC date of ``dd_as_at_date``.
        """
        run, ids, if_changed = held
        targets: dict[Table, str] = {name: table("raw", "fred.series", name) for name in COLUMNS}
        landed: list[Landed] = []
        with open_lake("write") as con, transaction(con):
            for target in targets.values():
                claim(con, target, run.sourced_at)
            try:
                later = pl.DataFrame(
                    con.sql(
                        f"select distinct id from {targets['series']} "  # noqa: S608
                        f"where {SOURCED_AT} > ? and list_contains(?, id)",
                        params=[run.sourced_at, ids],
                    )
                )
            except duckdb.IOException as e:
                raise FileNotFoundError(
                    "a later run has landed whose files are not on this machine: just pull raw "
                    "fred series, then run this again with --resume"
                ) from e
            if not later.is_empty():
                logger.warning(f"left out, as a later run landed them: {later['id'].to_list()}")
                ids = [i for i in ids if i not in set(later["id"])]
            if not ids:
                return []
            for name, columns in COLUMNS.items():
                e = ENDPOINTS[name]
                pages = pl.scan_ndjson(
                    run.dir / name / "*.json.gz",
                    schema=e.page,
                    include_file_paths="path",
                ).filter(pl.col("id").is_in(ids))
                if e.limit:
                    listing = pl.col("path").str.replace(r"_[0-9]+\.json\.gz$", "")
                    n = pl.col(e.items).list.len()
                    short = pages.filter(pl.col("count") != n.sum().over(listing)).select("id")
                    if bad := short.unique().collect()["id"].to_list():
                        raise ValueError(
                            f"{name}: the pages of {bad} do not hold the count FRED stated: delete "
                            f"{run.dir / name}/<id>_*.json.gz for each, then run again "
                            "with --resume"
                        )
                items = (
                    pages.select(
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
                    items = items.filter(
                        value.ne_missing(value.shift().over(key[:2], order_by=key[2]))
                    )
                    if if_changed:
                        last = pl.DataFrame(
                            con.sql(
                                f"from {targets[name]} select {', '.join(key)}, "
                                f"arg_max(value, {SOURCED_AT}) as held "
                                "where list_contains(?, series_id) group by all",
                                params=[ids],
                            )
                        )
                        items = items.join(
                            last.lazy(), on=key, how="left", nulls_equal=True
                        ).filter(value.ne_missing(pl.col("held")))
                rows = (
                    stamp(
                        items,
                        effective_date=effective_date,
                        as_at=_api.AS_AT,
                        sourced_at=run.sourced_at,
                    )
                    .select(columns.names())
                    .collect()
                )
                if name == "series" and (lacking := set(ids) - set(rows["id"])):
                    raise ValueError(f"FRED sent no metadata of {sorted(lacking)}")
                landed.append(insert(con, targets[name], rows.lazy(), rows.height))
        return landed


DATASET: Final = Series()
