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

from dd_clean._lake import LakeFrame, Table, columns, scan, verified
from dd_clean._polars import read, refuse
from dd_clean.fred._meta_catalog import release_agrees
from dd_clean.fred._raw import CATALOG, current_rows
from dd_clean.fred._series import OBSERVATIONS, carried_checks
from duckdata import LINEAGE
from duckdata.registry import table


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


type SourcesRows = Annotated[pl.DataFrame, Sources]

SOURCES: Final = Table[Annotated[LakeFrame, Sources], SourcesRows](
    table("data", "fred.series", "_sources"),
    columns(Sources),
    ("series_id", "source_id"),
    nullable=frozenset({"source_link"}),
)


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
        scan(con, CATALOG.release_series, version=version)
        .select(*LINEAGE, series_id="id", id="release_id")
        .join(
            scan(con, CATALOG.source_releases, version=version).select("source_id", "id", *LINEAGE),
            on="id",
            suffix="_listed",
        )
        .join(
            scan(con, CATALOG.sources, version=version).select(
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

    Its own: ``series_found``, ``catalog_complete`` and ``release_agrees``, for each of which crawl
    the catalog again.
    """
    lf: Annotated[pl.LazyFrame, Sources] = built.lazy()
    observed: pl.LazyFrame = read(
        con, OBSERVATIONS, columns=["series_id"], version=version
    ).unique()
    sourced: pl.LazyFrame = lf.select("series_id").unique()
    refuse(
        SOURCES.name,
        "series_found",
        "the catalog release of each series of lake.data.fred.series.observations has a source "
        "in lake.raw.fred.catalog.source_releases. Crawl it: just scrape --from-scratch fred "
        "catalog.",
        observed.join(sourced, on="series_id", how="anti").sort("series_id"),
    )
    listed: pl.LazyFrame = read(
        con, CATALOG.release_series, columns=["id", "release_id"], version=version
    ).select(series_id="id", release_id="release_id")
    refuse(
        SOURCES.name,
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
    release_agrees(con, SOURCES.name, listed.join(observed, on="series_id", how="semi"), version)
    at: str = f"at (version => {version:d})"
    for raw in (CATALOG.source_releases, CATALOG.sources):
        verified(con, raw, version=version)
    carried_checks(
        con,
        SOURCES,
        built,
        version,
        "select r.id as series_id, l.source_id, r.id in (select series_id from "  # noqa: S608
        f"{OBSERVATIONS.name} {at}) as scraped, s.name as source_name, nullif(s.link, '') as "
        f"source_link, {', '.join(f'greatest(r.{c}, l.{c}) as {c}' for c in LINEAGE)} "
        f"from {current_rows(CATALOG.release_series, version)} as r "
        f"join {current_rows(CATALOG.source_releases, version)} as l on l.id = r.release_id "
        f"left join {current_rows(CATALOG.sources, version)} as s on s.id = l.source_id",
    )
