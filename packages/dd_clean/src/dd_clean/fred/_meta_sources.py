"""``lake.data.fred.series._sources``: who publishes the release each FRED series is on today.

One row per series of ``lake.data.fred.series.observations`` and source of its current release:
the agency, firm or person ``lake.raw.fred.catalog.source_releases`` lists for it (``source_id``),
with the source's name and link as the catalog's ``sources`` states them. Most series have one
source; a release can have several, and FRED does not say which one made a series, so count series
with ``count(distinct series_id)``. FRED keeps no history of a release's sources: the rows are the
latest catalog crawl's, joined to the release each series is on today (the ``current`` row of
``_releases``).

The build joins two fact rows, the series' current release row (series to release, a per-series
pull) and the catalog's ``source_releases`` row (release to source), so each lineage column is the
later of the two: ``dd_as_at_date`` is when FRED last stated either half, ``dd_effective_date``
its UTC day (a source states no period), ``dd_sourced_at`` the later of the two pulls' runs. The
``sources`` row only names the source and contributes none. The columns:
``incubator/V19__data_fred_series_metadata.sql``.

DuckDB runs the build (``dd_clean._lake``): a lazy narwhals expression over relations pinned to one
lake snapshot, collected once. The checks restate it in DuckDB SQL over the same snapshot.
"""

from typing import Final

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, scan
from dd_clean._polars import DataTable, read, refuse, verified
from dd_clean.fred._series import CATALOG, OBSERVATIONS, RAW, write_built
from dd_scrape.fred import catalog, series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, table

SOURCES: Final = DataTable(
    table("data", "fred.series", "_sources"),
    pl.Schema(
        {
            "series_id": pl.String(),
            "source_id": pl.Int64(),
            "source_name": pl.String(),
            "source_link": pl.String(),
            **{c: series.COLUMNS["observations"][c] for c in LINEAGE},
        }
    ),
    ("series_id", "source_id"),
)
SOURCES_NULLABLE: Final[frozenset[str]] = frozenset({"source_link"})
"""The column where null is FRED's silence: no link for the source (FRED's empty text is read as
null)."""


def build_sources(con: duckdb.DuckDBPyConnection, version: int) -> LakeFrame:
    """One row per source of the current release of each series of ``OBSERVATIONS`` at ``version``.

    Sorted by ``SOURCES.key``.

    The current release row of each series (``realtime_end`` ``series.LAST`` or null) of
    ``raw.fred.series.release`` whose series ``observations`` holds is joined to the
    ``source_releases`` rows of its release (inner: a release without a source has no row, which
    ``sources_checks`` refuses) and these to ``sources`` (left: a source the catalog does not name
    has a null ``source_name``, refused too) for the name and the link, ``''`` read as null. Each
    lineage column is the later of the release row's and the ``source_releases`` row's. Every read
    is pinned to ``version``; nothing runs until the frame is collected.
    """
    return (
        scan(
            con,
            RAW["release"],
            nw.Schema.from_polars(series.COLUMNS["release"]),
            version=version,
        )
        .filter(nw.col("realtime_end").fill_null(nw.lit(series.LAST)) == series.LAST)
        .join(
            scan(
                con, OBSERVATIONS.name, nw.Schema.from_polars(OBSERVATIONS.schema), version=version
            )
            .select("series_id")
            .unique(),
            on="series_id",
            how="semi",
        )
        .select("series_id", "id", *LINEAGE)
        .join(
            scan(
                con,
                CATALOG["source_releases"],
                nw.Schema.from_polars(catalog.SWEEPS["source_releases"].columns),
                version=version,
            ).select("source_id", "id", *LINEAGE),
            on="id",
            suffix="_listed",
        )
        .join(
            scan(
                con,
                CATALOG["sources"],
                nw.Schema.from_polars(catalog.SWEEPS["sources"].columns),
                version=version,
            ).select(
                "link",
                source_id="id",
                source_name="name",
            ),
            on="source_id",
            how="left",
        )
        .select(
            "series_id",
            "source_id",
            "source_name",
            source_link=nw.when(nw.col("link") != "").then(nw.col("link")),
            **{c: nw.max_horizontal(c, f"{c}_listed") for c in LINEAGE},
        )
        .select(*SOURCES.schema.names())
        .sort(*SOURCES.key)
    )


def sources_checks(con: duckdb.DuckDBPyConnection, built: pl.DataFrame, version: int) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    First what the build relies on: ``series_found`` (each series of ``observations`` has a row:
    its current release has a source in ``source_releases``; crawl the catalog) and
    ``one_current`` (a series has one current release row in raw: the sources of two would pass
    for co-sources). Then the build: ``unique_key``, ``nulls_where_documented`` (no null but in
    ``SOURCES_NULLABLE``, so every source the catalog lists for a release is named in ``sources``;
    no text is ``''``) and ``effective_matches_period`` (``dd_effective_date`` is the UTC day of
    ``dd_as_at_date``). Last, against DuckDB SQL restating the build, ``rows_reconcile``. Being
    ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, _, key = SOURCES
    lf: pl.LazyFrame = built.lazy()
    observed: pl.LazyFrame = read(
        con, OBSERVATIONS.name, OBSERVATIONS.schema, columns=["series_id"], version=version
    ).unique()
    refuse(
        target,
        "series_found",
        "the current release of each series of lake.data.fred.series.observations has a source in "
        "lake.raw.fred.catalog.source_releases. Crawl it: uv run --env-file .env dd-scrape fred "
        "catalog fetch.",
        observed.join(lf.select("series_id").unique(), on="series_id", how="anti").sort(
            "series_id"
        ),
    )
    refuse(
        target,
        "one_current",
        "each series of observations has one current row in lake.raw.fred.series.release "
        f"(realtime_end {series.LAST} or null): with two, the sources of both releases would pass "
        "for co-sources (series._releases fails it too).",
        read(
            con,
            RAW["release"],
            series.COLUMNS["release"],
            columns=["series_id", "id", "realtime_end"],
            version=version,
        )
        .filter(pl.col("realtime_end").fill_null(pl.lit(series.LAST)) == series.LAST)
        .join(observed, on="series_id", how="semi")
        .group_by("series_id")
        .agg(releases=pl.col("id").sort())
        .filter(pl.col("releases").list.len() > 1)
        .sort("series_id"),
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
            pl.any_horizontal(pl.exclude(*SOURCES_NULLABLE).is_null(), pl.col(pl.String) == "")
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
    verified(con, RAW["release"], series.COLUMNS["release"], version=version)
    for name, columns in (
        (CATALOG["source_releases"], catalog.SWEEPS["source_releases"].columns),
        (CATALOG["sources"], catalog.SWEEPS["sources"].columns),
    ):
        verified(con, name, columns, version=version)
    restated: pl.LazyFrame = pl.DataFrame(
        con.sql(
            "select r.series_id, l.source_id, s.name as source_name, nullif(s.link, '') as "  # noqa: S608
            "source_link, greatest(r.dd_effective_date, l.dd_effective_date) as "
            "dd_effective_date, greatest(r.dd_as_at_date, l.dd_as_at_date) as dd_as_at_date, "
            "greatest(r.dd_sourced_at, l.dd_sourced_at) as dd_sourced_at "
            f"from {RAW['release']} as r {at} "
            f"join {CATALOG['source_releases']} as l {at} on l.id = r.id "
            f"left join {CATALOG['sources']} as s {at} on s.id = l.source_id "
            f"where coalesce(r.realtime_end, '{series.LAST}') = '{series.LAST}' "
            f"and r.series_id in (select series_id from {OBSERVATIONS.name} {at})"
        )
    ).lazy()
    compared: list[str] = restated.collect_schema().names()
    refuse(
        target,
        "rows_reconcile",
        "the rows are the sources of the current release of each series of observations "
        "(lake.raw.fred.series.release joined to lake.raw.fred.catalog.source_releases and "
        f"sources), one for one, joined on {key} (side: where the row is).",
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
