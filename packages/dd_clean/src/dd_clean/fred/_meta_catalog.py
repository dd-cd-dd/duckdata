"""``lake.data.fred.series._catalog``: every series FRED lists, and which ones the lake holds.

One row per ``lake.raw.fred.catalog.release_series`` row: every series FRED lists, each on the one
release that carries it today, with the catalog's labels typed as ``series``'s are and the release's
name from ``lake.raw.fred.catalog.releases``. ``scraped`` is true exactly where
``lake.data.fred.series.observations`` holds the series at the build's snapshot: those rows join
``series`` and ``observations``, whose labels come from the fresher per-series pull; the rest carry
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

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table, scan
from dd_clean._polars import read, refuse, verified
from dd_clean.fred._raw import CATALOG, RAW
from dd_clean.fred._series import OBSERVATIONS, write_built
from dd_scrape.fred import series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, table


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


type SeriesCatalogLake = Annotated[LakeFrame, SeriesCatalog]
type SeriesCatalogLazy = Annotated[pl.LazyFrame, SeriesCatalog]
type SeriesCatalogRows = Annotated[pl.DataFrame, SeriesCatalog]

SERIES_CATALOG: Final = Table[SeriesCatalog, SeriesCatalogLake, SeriesCatalogRows](
    table("data", "fred.series", "_catalog"),
    {
        "series_id": nw.String(),
        "scraped": nw.Boolean(),
        "title": nw.String(),
        "units": nw.String(),
        "units_short": nw.String(),
        "frequency": nw.String(),
        "frequency_short": nw.String(),
        "seasonal_adjustment": nw.String(),
        "seasonal_adjustment_short": nw.String(),
        "observation_start": nw.Date(),
        "observation_end": nw.Date(),
        "last_updated": nw.Datetime("us", "UTC"),
        "popularity": nw.Int64(),
        "group_popularity": nw.Int64(),
        "notes": nw.String(),
        "release_id": nw.Int64(),
        "release_name": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("series_id",),
)
SERIES_CATALOG_NULLABLE: Final[frozenset[str]] = frozenset({"notes"})
"""The column where null is FRED's silence: no notes (FRED's empty text is read as null)."""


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
        scan(con, CATALOG["release_series"], version=version)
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
            scan(con, CATALOG["releases"], version=version).select(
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


def series_catalog_checks(
    con: duckdb.DuckDBPyConnection, built: SeriesCatalogRows, version: int
) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    First what the build relies on: ``series_found`` (each series of ``observations`` has a
    ``release_series`` row: crawl the catalog). Then the build: ``scraped_exact`` (``scraped`` is
    true exactly on the series of ``observations``), ``release_agrees`` (a scraped series' release
    is the one its current ``raw.fred.series.release`` row names: the crawl and the series pull
    agree on today's release, else crawl again), ``unique_key``, ``nulls_where_documented`` (no null
    but in ``SERIES_CATALOG_NULLABLE``, so every release is named in ``releases``; no text is
    ``''``) and ``effective_matches_period`` (``dd_effective_date`` is the UTC day of
    ``dd_as_at_date``). Last, against DuckDB SQL restating the build, ``rows_reconcile``. Being
    ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, _, key = SERIES_CATALOG
    lf: SeriesCatalogLazy = built.lazy()
    observed: pl.LazyFrame = read(
        con, OBSERVATIONS, columns=["series_id"], version=version
    ).unique()
    refuse(
        target,
        "series_found",
        "each series of lake.data.fred.series.observations is listed in "
        "lake.raw.fred.catalog.release_series. Crawl it: uv run --env-file .env dd-scrape fred "
        "catalog fetch.",
        observed.join(lf.select("series_id"), on="series_id", how="anti").sort("series_id"),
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
        .select("series_id", "scraped")
        .sort("series_id"),
    )
    refuse(
        target,
        "release_agrees",
        "each scraped series' release_id is the id of its current row in "
        f"lake.raw.fred.series.release (realtime_end {series.LAST} or null): the catalog crawl "
        "and the series pull disagree on today's release, as FRED moved the series between them. "
        "Crawl the catalog again (just refresh fred-catalog), then rebuild: uv run --env-file "
        ".env dd-clean fred build series._catalog series._sources.",
        lf.filter("scraped")
        .select("series_id", "release_id")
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
        "unique_key",
        f"one row per {key} (release_series lists a series once and releases names a release "
        "once).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        target,
        "nulls_where_documented",
        f"no column is null but {sorted(SERIES_CATALOG_NULLABLE)}: a null release_name is a "
        "release release_series lists and releases lacks (crawl the catalog); no text is ''.",
        lf.filter(
            pl.any_horizontal(
                pl.exclude(SERIES_CATALOG_NULLABLE).is_null(), pl.col(pl.String) == ""
            )
        ).select(*key, "release_id", "release_name"),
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
    for raw in (CATALOG["release_series"], CATALOG["releases"]):
        verified(con, raw, version=version)
    restated: pl.LazyFrame = pl.DataFrame(
        con.sql(
            "select r.id as series_id, r.id in (select series_id from "  # noqa: S608
            f"{OBSERVATIONS.name} {at}) as scraped, r.title, r.units, r.units_short, r.frequency, "
            "r.frequency_short, r.seasonal_adjustment, r.seasonal_adjustment_short, "
            "r.observation_start::date as observation_start, r.observation_end::date as "
            "observation_end, strptime(r.last_updated, '%Y-%m-%d %H:%M:%S%z') as last_updated, "
            "r.popularity, r.group_popularity, nullif(r.notes, '') as notes, r.release_id, "
            f"c.name as release_name, r.{EFFECTIVE_DATE}, r.{AS_AT_DATE}, r.{SOURCED_AT} "
            f"from {CATALOG['release_series'].name} as r {at} "
            f"left join {CATALOG['releases'].name} as c {at} on c.id = r.release_id"
        )
    ).lazy()
    compared: list[str] = restated.collect_schema().names()
    refuse(
        target,
        "rows_reconcile",
        "the rows are those of lake.raw.fred.catalog.release_series, one for one, each with its "
        "release's name from releases and scraped where observations holds the series, joined on "
        f"{key} (side: where the row is).",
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


def write_series_catalog(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``SERIES_CATALOG``; return the rows written.

    ``write_built`` of ``build_series_catalog`` and ``series_catalog_checks``: one transaction,
    from one lake snapshot every read is pinned to; a failure keeps the previous rows.
    ``AssertionError`` is a failed ``series_catalog_checks`` invariant, ``ValueError`` a drifted
    schema or an empty build (build ``series.observations`` first).
    """
    return write_built(con, SERIES_CATALOG, build_series_catalog, series_catalog_checks)
