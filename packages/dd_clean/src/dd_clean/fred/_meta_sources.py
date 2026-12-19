"""``lake.data.fred.series._sources``: who publishes the release each FRED series is on today.

One row per series of FRED's catalog and source of its release: the agency, firm or person
``lake.raw.fred.catalog.source_releases`` lists for the release ``release_series`` puts the series
on (``source_id``), ``scraped`` where ``lake.data.fred.series.observations`` holds the series (as
in ``_catalog``), and the source's name and link as the catalog's ``sources`` states them. Most
series have one source; a release can have several, and FRED does not say which one made a series,
so count series with ``count(distinct series_id)``. FRED keeps no history of a release's sources:
the rows are the latest catalog crawl's. For a scraped series the release is the ``current`` row
of ``_releases`` too, which ``release_agrees`` holds.

The build joins two fact rows of the crawl, the ``release_series`` row (series to release) and the
``source_releases`` row (release to source), so each lineage column is the later of the two:
``dd_as_at_date`` is when FRED last generated either page, ``dd_effective_date`` its UTC day (a
source states no period), ``dd_sourced_at`` the crawl. The ``sources`` row only names the source
and contributes none. The columns: ``incubator/V26__data_fred_series_catalog.sql``.

DuckDB runs the build (``dd_clean._lake``): a lazy narwhals expression over relations pinned to one
lake snapshot, collected once. The checks restate it in DuckDB SQL over the same snapshot.
"""

from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table, scan
from dd_clean._polars import read, refuse, verified
from dd_clean.fred._raw import CATALOG, RAW
from dd_clean.fred._series import OBSERVATIONS, write_built
from dd_scrape.fred import series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, table


class Sources(TypedDict, closed=True):
    """The columns of ``lake.data.fred.series._sources``."""

    series_id: nw.String
    source_id: nw.Int64
    scraped: nw.Boolean
    source_name: nw.String
    source_link: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type SourcesLake = Annotated[LakeFrame, Sources]
type SourcesLazy = Annotated[pl.LazyFrame, Sources]
type SourcesRows = Annotated[pl.DataFrame, Sources]

SOURCES: Final = Table[Sources, SourcesLake, SourcesRows](
    table("data", "fred.series", "_sources"),
    {
        "series_id": nw.String(),
        "source_id": nw.Int64(),
        "scraped": nw.Boolean(),
        "source_name": nw.String(),
        "source_link": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("series_id", "source_id"),
)
SOURCES_NULLABLE: Final[frozenset[str]] = frozenset({"source_link"})
"""The column where null is FRED's silence: no link for the source (FRED's empty text is read as
null)."""


def build_sources(con: duckdb.DuckDBPyConnection, version: int) -> LakeFrame:
    """One row per source of the release of each catalog series at lake snapshot ``version``, lazy.

    Sorted by ``SOURCES.key``. Each ``raw.fred.catalog.release_series`` row (its series and the
    release on it today) is joined to the ``source_releases`` rows of its release (inner: a release
    without a source leaves its series out, which ``sources_checks`` refuses) and these to
    ``sources`` (left: a source the catalog does not name has a null ``source_name``, refused too)
    for the name and the link, ``''`` read as null. ``scraped`` is where ``OBSERVATIONS`` holds the
    series (a left join on its distinct series, never null). Each lineage column is the later of
    the ``release_series`` row's and the ``source_releases`` row's. Every read is pinned to
    ``version``; nothing runs until the frame is collected.
    """
    return (
        scan(con, CATALOG["release_series"], version=version)
        .select(*LINEAGE, series_id="id", id="release_id")
        .join(
            scan(con, CATALOG["source_releases"], version=version).select(
                "source_id", "id", *LINEAGE
            ),
            on="id",
            suffix="_listed",
        )
        .join(
            scan(con, CATALOG["sources"], version=version).select(
                "link",
                source_id="id",
                source_name="name",
            ),
            on="source_id",
            how="left",
        )
        .join(
            scan(con, OBSERVATIONS, version=version)
            .select("series_id")
            .unique()
            .with_columns(scraped=nw.lit(value=True)),
            on="series_id",
            how="left",
        )
        .select(
            "series_id",
            "source_id",
            "source_name",
            scraped=nw.col("scraped").fill_null(value=False),
            source_link=nw.when(nw.col("link") != "").then(nw.col("link")),
            **{c: nw.max_horizontal(c, f"{c}_listed") for c in LINEAGE},
        )
        .select(*SOURCES.schema)
        .sort(*SOURCES.key)
    )


def sources_checks(con: duckdb.DuckDBPyConnection, built: SourcesRows, version: int) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    First what the build relies on: ``series_found`` (each series of ``observations`` has a row:
    its catalog release has a source in ``source_releases``; crawl the catalog),
    ``catalog_complete`` (the series are exactly those ``release_series`` lists: every release has
    a source) and ``release_agrees`` (a scraped series' catalog release is the one its current
    ``raw.fred.series.release`` row names, so its sources are those of the ``current`` release of
    ``_releases``: else crawl again). Then the build: ``scraped_exact`` (``scraped`` is true
    exactly on the series of ``observations``), ``unique_key``, ``nulls_where_documented`` (no null
    but in ``SOURCES_NULLABLE``, so every source the catalog lists for a release is named in
    ``sources``; no text is ``''``) and ``effective_matches_period`` (``dd_effective_date`` is the
    UTC day of ``dd_as_at_date``). Last, against DuckDB SQL restating the build,
    ``rows_reconcile``. Being ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, _, key = SOURCES
    lf: SourcesLazy = built.lazy()
    observed: pl.LazyFrame = read(
        con, OBSERVATIONS, columns=["series_id"], version=version
    ).unique()
    sourced: pl.LazyFrame = lf.select("series_id").unique()
    refuse(
        target,
        "series_found",
        "the catalog release of each series of lake.data.fred.series.observations has a source "
        "in lake.raw.fred.catalog.source_releases. Crawl it: uv run --env-file .env dd-scrape "
        "fred catalog fetch.",
        observed.join(sourced, on="series_id", how="anti").sort("series_id"),
    )
    listed: pl.LazyFrame = read(
        con, CATALOG["release_series"], columns=["id", "release_id"], version=version
    ).select(series_id="id", release_id="release_id")
    refuse(
        target,
        "catalog_complete",
        "the series are exactly those lake.raw.fred.catalog.release_series lists: the release of "
        "every catalog series has a source in source_releases (a crawl cut short; crawl the "
        "catalog again) (side: where the series is).",
        pl.concat(
            [
                listed.select("series_id")
                .join(sourced, on="series_id", how="anti")
                .with_columns(side=pl.lit("release_series")),
                sourced.join(listed, on="series_id", how="anti").with_columns(side=pl.lit("build")),
            ]
        ).sort("series_id"),
    )
    refuse(
        target,
        "release_agrees",
        "each scraped series' release in lake.raw.fred.catalog.release_series is the id of its "
        f"current row in lake.raw.fred.series.release (realtime_end {series.LAST} or null): the "
        "catalog crawl and the series pull disagree on today's release, as FRED moved the series "
        "between them. Crawl the catalog again (just refresh fred-catalog), then rebuild: uv run "
        "--env-file .env dd-clean fred build series._catalog series._sources.",
        listed.join(observed, on="series_id", how="semi")
        .join(
            read(con, RAW["release"], columns=["series_id", "id", "realtime_end"], version=version)
            .filter(pl.col("realtime_end").fill_null(pl.lit(series.LAST)) == series.LAST)
            .select("series_id", pulled_release_id="id"),
            on="series_id",
        )
        .filter(pl.col("release_id") != pl.col("pulled_release_id"))
        .sort("series_id"),
    )
    refuse(
        target,
        "scraped_exact",
        "scraped is true exactly where lake.data.fred.series.observations holds the series.",
        pl.concat(
            [
                lf.filter("scraped").join(observed, on="series_id", how="anti"),
                lf.filter(~pl.col("scraped")).join(observed, on="series_id", how="semi"),
            ]
        )
        .select(*key, "scraped")
        .sort(key),
    )
    refuse(
        target,
        "unique_key",
        f"one row per {key} (source_releases lists a source of a release once and sources names "
        "a source once).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        target,
        "nulls_where_documented",
        f"no column is null but {sorted(SOURCES_NULLABLE)}: a null source_name is a source "
        "source_releases lists and sources lacks (crawl the catalog); no text is ''.",
        lf.filter(
            pl.any_horizontal(pl.exclude(SOURCES_NULLABLE).is_null(), pl.col(pl.String) == "")
        ).select(*key, "source_name", "source_link"),
    )
    refuse(
        target,
        "effective_matches_period",
        f"{EFFECTIVE_DATE}, which dates no period, is the UTC day of {AS_AT_DATE}.",
        lf.filter(pl.col(EFFECTIVE_DATE).ne_missing(pl.col(AS_AT_DATE).dt.date())).select(
            *key, EFFECTIVE_DATE, AS_AT_DATE
        ),
    )
    at: str = f"at (version => {version:d})"
    for raw in (CATALOG["source_releases"], CATALOG["sources"]):
        verified(con, raw, version=version)
    restated: pl.LazyFrame = pl.DataFrame(
        con.sql(
            "select r.id as series_id, l.source_id, r.id in (select series_id from "  # noqa: S608
            f"{OBSERVATIONS.name} {at}) as scraped, s.name as source_name, nullif(s.link, '') as "
            f"source_link, {', '.join(f'greatest(r.{c}, l.{c}) as {c}' for c in LINEAGE)} "
            f"from {CATALOG['release_series'].name} as r {at} "
            f"join {CATALOG['source_releases'].name} as l {at} on l.id = r.release_id "
            f"left join {CATALOG['sources'].name} as s {at} on s.id = l.source_id"
        )
    ).lazy()
    compared: list[str] = restated.collect_schema().names()
    refuse(
        target,
        "rows_reconcile",
        "the rows are the sources of the release of each series of "
        "lake.raw.fred.catalog.release_series (joined to source_releases and sources), one for "
        f"one, each with scraped where observations holds the series, joined on {key} (side: "
        "where the row is).",
        lf.select(compared)
        .join(restated, on=key, how="full", nulls_equal=True, suffix="_restated")
        .filter(pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_restated")) for c in compared))
        .with_columns(
            side=pl.when(pl.col("series_id").is_null())
            .then(pl.lit("raw"))
            .when(pl.col("series_id_restated").is_null())
            .then(pl.lit("build"))
            .otherwise(pl.lit("both"))
        )
        .sort("series_id", "series_id_restated"),
    )


def write_sources(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``SOURCES``; return the rows written.

    ``write_built`` of ``build_sources`` and ``sources_checks``: one transaction, from one lake
    snapshot every read is pinned to; a failure keeps the previous rows. ``AssertionError`` is a
    failed ``sources_checks`` invariant, ``ValueError`` a drifted schema or an empty build (build
    ``series.observations`` first).
    """
    return write_built(con, SOURCES, build_sources, sources_checks)
