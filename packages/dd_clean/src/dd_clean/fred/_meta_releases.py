"""``lake.data.fred.series._releases``: which FRED release carried a series, today and before.

One row per row of ``lake.raw.fred.series.release`` of a cleaned series: the series and one
realtime interval over which one FRED release carried it, with the release's name, link and notes
as they read then. A move to another release starts a row, and so does a rename or a change of
link or notes. A series ALFRED does not hold has one row with null realtime dates; ``current``
marks today's row of every series, dated or not (``realtime_end`` ``9999-12-31``, FRED's "still
so", is kept as given). To read the release as of a day D take the row with ``realtime_start <= D
<= realtime_end``, and for a vintage older than the series' first interval its earliest row.

The build is row-preserving, so each row keeps the lineage of the raw row it states:
``dd_as_at_date`` is when FRED generated the release response (never a vintage: the realtime
interval says when a row held), ``dd_effective_date`` its UTC day, ``dd_sourced_at`` the
scrape's run. The columns: ``incubator/V19__data_fred_series_metadata.sql``.

DuckDB runs the build (``dd_clean._lake``): a lazy narwhals expression over relations pinned to one
lake snapshot, collected once. The checks restate it in DuckDB SQL over the same snapshot.
"""

from datetime import date
from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, Table, columns, scan, verified
from dd_clean._polars import read, refuse
from dd_clean.fred._raw import RAW, current_rows
from dd_clean.fred._series import OBSERVATIONS, carried_checks
from dd_scrape.fred import series
from duckdata import LINEAGE
from duckdata.registry import table


class Releases(TypedDict, closed=True):
    """The columns of ``lake.data.fred.series._releases``."""

    series_id: nw.String
    realtime_start: nw.Date
    realtime_end: nw.Date
    current: nw.Boolean
    release_id: nw.Int64
    release_name: nw.String
    release_link: nw.String
    release_notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ReleasesRows = Annotated[pl.DataFrame, Releases]

RELEASES: Final = Table[Annotated[LakeFrame, Releases], ReleasesRows](
    table("data", "fred.series", "_releases"),
    columns(Releases),
    ("series_id", "realtime_start"),
    # no realtime interval for a series ALFRED lacks; no link or notes
    nullable=frozenset({"realtime_start", "realtime_end", "release_link", "release_notes"}),
)


def build_releases(con: duckdb.DuckDBPyConnection, version: int) -> LakeFrame:
    """One row per release row of a series of ``OBSERVATIONS`` at lake snapshot ``version``, lazy.

    Sorted by ``RELEASES.key``. Each raw row of ``raw.fred.series.release`` whose series
    ``observations`` holds becomes one row: the realtime dates as dates (null where ALFRED holds
    none), ``current`` where its ``realtime_end`` is ``series.LAST`` or null (today's release), the
    release's ``id`` and ``name`` as ``release_id`` and ``release_name``, its link and notes with
    ``''`` read as null, and the raw row's lineage unchanged. Every read is pinned to ``version``;
    nothing runs until the frame is collected.
    """
    return (
        scan(con, RAW.release, version=version)
        .join(
            scan(con, OBSERVATIONS, version=version).select("series_id").unique(),
            on="series_id",
            how="semi",
        )
        .select(
            "series_id",
            *LINEAGE,
            realtime_start=nw.col("realtime_start").str.to_date("%Y-%m-%d"),
            realtime_end=nw.col("realtime_end").str.to_date("%Y-%m-%d"),
            current=nw.col("realtime_end").fill_null(nw.lit(series.LAST)) == series.LAST,
            release_id="id",
            release_name="name",
            release_link=nw.when(nw.col("link") != "").then(nw.col("link")),
            release_notes=nw.when(nw.col("notes") != "").then(nw.col("notes")),
        )
        .select(*RELEASES.schema)
        .sort(*RELEASES.key)
    )


def releases_checks(con: duckdb.DuckDBPyConnection, built: ReleasesRows, version: int) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    Its own: ``series_found`` (scrape the series again), ``nulls_where_documented`` on the realtime
    dates, ``intervals_contiguous`` and ``one_current``.
    """
    lf: Annotated[pl.LazyFrame, Releases] = built.lazy()
    observed: pl.LazyFrame = read(
        con, OBSERVATIONS, columns=["series_id", "as_at_basis"], version=version
    )
    refuse(
        RELEASES.name,
        "series_found",
        "each series of lake.data.fred.series.observations has a row in "
        "lake.raw.fred.series.release. Scrape it: just scrape --from-scratch fred series <id>.",
        observed.select("series_id")
        .unique()
        .join(lf.select("series_id").unique(), on="series_id", how="anti")
        .sort("series_id"),
    )
    refuse(
        RELEASES.name,
        "nulls_where_documented",
        "realtime_start and realtime_end are null together, exactly on the series whose "
        "observations all have as_at_basis last_modified (ALFRED holds no vintage), and "
        "realtime_start is no later than realtime_end.",
        lf.join(
            observed.group_by("series_id").agg(
                undated=(pl.col("as_at_basis") == "last_modified").all()
            ),
            on="series_id",
            how="left",
        )
        .filter(
            pl.any_horizontal(
                pl.col("realtime_start").is_null() != pl.col("realtime_end").is_null(),
                pl.col("realtime_start").is_null() != pl.col("undated"),
                pl.col("realtime_start") > pl.col("realtime_end"),
            )
        )
        .select(*RELEASES.key, "realtime_end", "undated")
        .sort(RELEASES.key),
    )
    following: pl.Expr = (
        pl.col("realtime_start").shift(-1).over("series_id", order_by="realtime_start")
    )
    refuse(
        RELEASES.name,
        "intervals_contiguous",
        f"over a series' rows with a realtime, in order, each starts the day after the previous "
        f"one ends and the last ends {series.LAST}.",
        lf.filter(pl.col("realtime_start").is_not_null())
        .filter(
            pl.when(following.is_null())
            .then(pl.col("realtime_end").ne_missing(pl.lit(date.fromisoformat(series.LAST))))
            .otherwise(following.ne_missing(pl.col("realtime_end").dt.offset_by("1d")))
        )
        .select(*RELEASES.key, "realtime_end")
        .sort(RELEASES.key),
    )
    refuse(
        RELEASES.name,
        "one_current",
        "each series has exactly one current row, dated or not.",
        lf.group_by("series_id")
        .agg(current=pl.col("current").sum())
        .filter(pl.col("current") != 1)
        .sort("series_id"),
    )
    at: str = f"at (version => {version:d})"
    verified(con, RAW.release, version=version)
    carried_checks(
        con,
        RELEASES,
        built,
        version,
        "select r.series_id, r.realtime_start::date as realtime_start, r.realtime_end::date "  # noqa: S608
        f"as realtime_end, coalesce(r.realtime_end, '{series.LAST}') = '{series.LAST}' as "
        "current, r.id as release_id, r.name as release_name, nullif(r.link, '') as "
        "release_link, nullif(r.notes, '') as release_notes, "
        f"{', '.join(f'r.{c}' for c in LINEAGE)} from {current_rows(RAW.release, version)} as r "
        f"where r.series_id in (select series_id from {OBSERVATIONS.name} {at})",
    )
