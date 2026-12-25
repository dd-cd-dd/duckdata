"""``lake.data.fred.series._catalog``: every series FRED lists, and which ones the lake holds.

One row per ``lake.raw.fred.catalog.release_series`` row: every series FRED lists, each on the one
release that carries it today, with the catalog's labels typed as ``series``'s are and the release's
name from ``lake.raw.fred.catalog.releases``. ``scraped`` is true exactly where
``lake.data.fred.series.observations`` holds the series at the build's snapshot: those rows join
``series`` and ``observations``, whose labels come from the fresher series scrape; the rest carry
the catalog's labels only. The crawl's ``realtime_start`` and ``realtime_end`` (always its own day)
are dropped. FRED keeps no catalog history: the rows are the latest crawl's.

The build is row-preserving, so each row keeps the lineage of the ``release_series`` row it
states, scraped or not: ``dd_as_at_date`` is when FRED generated the release page listing the
series, ``dd_effective_date`` its UTC day (a catalog states no period), ``dd_sourced_at`` the crawl.
The release's name is a joined label and contributes none. The columns:
``incubator/V26__data_fred_series_catalog.sql``.

DuckDB runs the build (``dd_clean._lake``): a lazy narwhals expression over relations pinned to one
lake snapshot, collected once. The checks restate it in DuckDB SQL over the same snapshot.
"""

from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, Table, columns, scan, verified
from dd_clean._polars import read, refuse
from dd_clean.fred._raw import CATALOG, RAW, current_rows
from dd_clean.fred._series import OBSERVATIONS, carried_checks
from dd_scrape.fred import series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT
from duckdata.registry import table


class SeriesCatalog(TypedDict, closed=True):
    """The columns of ``lake.data.fred.series._catalog``."""

    series_id: nw.String
    scraped: nw.Boolean
    title: nw.String
    units: nw.String
    units_short: nw.String
    frequency: nw.String
    frequency_short: nw.String
    seasonal_adjustment: nw.String
    seasonal_adjustment_short: nw.String
    observation_start: nw.Date
    observation_end: nw.Date
    last_updated: nw.Datetime
    popularity: nw.Int64
    group_popularity: nw.Int64
    notes: nw.String
    release_id: nw.Int64
    release_name: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type SeriesCatalogRows = Annotated[pl.DataFrame, SeriesCatalog]

SERIES_CATALOG: Final = Table[Annotated[LakeFrame, SeriesCatalog], SeriesCatalogRows](
    table("data", "fred.series", "_catalog"),
    columns(SeriesCatalog, last_updated=nw.Datetime("us", "UTC")),
    ("series_id",),
    nullable=frozenset({"notes"}),
)


def build_series_catalog(con: duckdb.DuckDBPyConnection, version: int) -> LakeFrame:
    """One row per series of ``raw.fred.catalog.release_series`` at lake snapshot ``version``, lazy.

    Sorted by ``SERIES_CATALOG.key``. Each ``release_series`` row becomes one row: ``id`` as
    ``series_id``, ``scraped`` where ``OBSERVATIONS`` holds the series (a left join on its distinct
    series, never null), the labels typed as ``series`` types them (``notes`` ``''`` read as null),
    the release's ``name`` from ``releases`` (left: a release the catalog does not name has a null
    ``release_name``, which ``series_catalog_checks`` refuses) and the row's lineage unchanged.
    Every read is pinned to ``version``; nothing runs until the frame is collected.
    """
    return (
        scan(con, CATALOG.release_series, version=version)
        .join(
            scan(con, OBSERVATIONS, version=version)
            .select("series_id")
            .unique()
            .with_columns(scraped=nw.lit(value=True)),
            left_on="id",
            right_on="series_id",
            how="left",
        )
        .join(
            scan(con, CATALOG.releases, version=version).select(
                release_id="id", release_name="name"
            ),
            on="release_id",
            how="left",
        )
        .select(
            "scraped",
            "title",
            "units",
            "units_short",
            "frequency",
            "frequency_short",
            "seasonal_adjustment",
            "seasonal_adjustment_short",
            "popularity",
            "group_popularity",
            "release_id",
            "release_name",
            *LINEAGE,
            series_id="id",
            observation_start=nw.col("observation_start").str.to_date("%Y-%m-%d"),
            observation_end=nw.col("observation_end").str.to_date("%Y-%m-%d"),
            last_updated=nw.col("last_updated").str.to_datetime("%Y-%m-%d %H:%M:%S%z"),
            notes=nw.when(nw.col("notes") != "").then(nw.col("notes")),
        )
        .with_columns(scraped=nw.col("scraped").fill_null(value=False))
        .select(*SERIES_CATALOG.schema)
        .sort(*SERIES_CATALOG.key)
    )


def release_agrees(
    con: duckdb.DuckDBPyConnection, target: str, stated: pl.LazyFrame, version: int
) -> None:
    """``refuse`` a scraped series whose ``release_id`` the series scrape no longer has it on."""
    refuse(
        target,
        "release_agrees",
        "each scraped series' release in lake.raw.fred.catalog.release_series is the id of its "
        f"current row in lake.raw.fred.series.release (realtime_end {series.LAST} or null): the "
        "catalog crawl and the series scrape disagree on today's release, as FRED moved the series "
        "between them. Crawl the catalog again (just scrape --from-scratch fred catalog), then "
        "rebuild: just build fred series._catalog series._sources.",
        stated.join(
            read(con, RAW.release, columns=["series_id", "id", "realtime_end"], version=version)
            .filter(pl.col("realtime_end").fill_null(pl.lit(series.LAST)) == series.LAST)
            .select("series_id", scraped_release_id="id"),
            on="series_id",
        )
        .filter(pl.col("release_id") != pl.col("scraped_release_id"))
        .sort("series_id"),
    )


def series_catalog_checks(
    con: duckdb.DuckDBPyConnection, built: SeriesCatalogRows, version: int
) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    Its own: ``series_found`` and ``release_agrees``, for both of which crawl the catalog again.
    """
    lf: Annotated[pl.LazyFrame, SeriesCatalog] = built.lazy()
    observed: pl.LazyFrame = read(
        con, OBSERVATIONS, columns=["series_id"], version=version
    ).unique()
    refuse(
        SERIES_CATALOG.name,
        "series_found",
        "each series of lake.data.fred.series.observations is listed in "
        "lake.raw.fred.catalog.release_series. Crawl it: just scrape --from-scratch fred catalog.",
        observed.join(lf.select("series_id"), on="series_id", how="anti").sort("series_id"),
    )
    release_agrees(
        con, SERIES_CATALOG.name, lf.filter("scraped").select("series_id", "release_id"), version
    )
    at: str = f"at (version => {version:d})"
    for raw in (CATALOG.release_series, CATALOG.releases):
        verified(con, raw, version=version)
    carried_checks(
        con,
        SERIES_CATALOG,
        built,
        version,
        "select r.id as series_id, r.id in (select series_id from "  # noqa: S608
        f"{OBSERVATIONS.name} {at}) as scraped, r.title, r.units, r.units_short, r.frequency, "
        "r.frequency_short, r.seasonal_adjustment, r.seasonal_adjustment_short, "
        "r.observation_start::date as observation_start, r.observation_end::date as "
        "observation_end, strptime(r.last_updated, '%Y-%m-%d %H:%M:%S%z') as last_updated, "
        "r.popularity, r.group_popularity, nullif(r.notes, '') as notes, r.release_id, "
        f"c.name as release_name, r.{EFFECTIVE_DATE}, r.{AS_AT_DATE}, r.{SOURCED_AT} "
        f"from {current_rows(CATALOG.release_series, version)} as r "
        f"left join {current_rows(CATALOG.releases, version)} as c on c.id = r.release_id",
    )
