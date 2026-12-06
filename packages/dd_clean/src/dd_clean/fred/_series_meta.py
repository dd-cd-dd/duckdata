"""``lake.data.fred.series.meta``: one row of everything the lake knows about each cleaned series.

One row per ``series_id`` of ``lake.data.fred.series.observations`` (the series downloaded and
cleaned). What FRED states about a series comes from ``lake.raw.fred.series`` (the same items the
catalog crawl lists, pulled per series and fresher): its current labels, every metadata version and
every note as intervals of ALFRED's realtime, its release history and its tags. What only the
catalog crawl holds comes from ``lake.raw.fred.catalog``, which is required: the series' release's
``group_popularity``, its categories with their path from the root, and its release's sources. What
the lake measured comes from the cleaned observations: the period its latest values cover and the
dates and periodicity of its recent releases.

The lineage is aggregated, as every aggregating clean build's: the max of each lineage column over
the series' rows in ``observations``, so ``dd_as_at_date`` is its latest publication and
``dd_effective_date`` the last period FRED dates. Metadata, tags and catalog are labels: they move
no lineage column. The design: ``docs/knowledge-base/fred/series/clean_tables.md``; the columns:
``incubator/V19__data_fred_series_meta.sql``.

DuckDB is only the lake's IO (``dd_clean._polars``): the build is a polars expression over
``pl.LazyFrame``s. The checks' reconciles restate it in DuckDB SQL over the same snapshot.
"""

from collections.abc import Mapping
from datetime import date
from typing import Final, Literal

import duckdb
import polars as pl

from dd_clean._polars import DataTable, read, refuse, replace, snapshot, verified
from dd_clean.fred._series import AS_AT_BASES, OBSERVATIONS, RAW, VINTAGE_ZONE
from dd_scrape.fred import catalog, series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, table

type ReleasePeriodicity = Literal[
    "none",
    "daily",
    "weekly",
    "biweekly",
    "monthly",
    "quarterly",
    "semiannual",
    "annual",
    "multiyear",
]
"""How often a series was released lately: the band of the lower median of the gaps, in days,
between its recent releases (``_PERIODICITY_DAYS``); ``none`` for fewer than two releases."""
RELEASE_PERIODICITIES: Final[tuple[ReleasePeriodicity, ...]] = (
    "none", "daily", "weekly", "biweekly", "monthly", "quarterly", "semiannual", "annual",
    "multiyear",
)  # fmt: skip
_RECENT_RELEASES: Final = 13
"""What "recent" means: a series' own last 13 releases, so 12 gaps: a year of a monthly series,
three of a quarterly, twelve of an annual. Relative to its own last release, so a discontinued
series is measured over its final releases; a definition, not a cap: every release stays in
``observations``. A 365-day window would leave an annual series one gap or none."""
_PERIODICITY_DAYS: Final[tuple[tuple[int, ReleasePeriodicity], ...]] = (
    (3, "daily"),
    (10, "weekly"),
    (20, "biweekly"),
    (45, "monthly"),
    (135, "quarterly"),
    (250, "semiannual"),
    (450, "annual"),
)
"""The first band whose bound, in days, the lower median gap is no more than; ``multiyear`` past
the last. A business-day series (gaps of 1 and 3, median 1) and a 7-day one are both ``daily``."""
_CATALOG: Final[Mapping[catalog.Table, str]] = {
    n: table("raw", "fred.catalog", n) for n in catalog.SWEEPS
}
_LAST: Final = date.fromisoformat(series.LAST)
"""FRED's ``realtime_end`` of what is still current, kept as FRED gives it."""

_VERSION: Final = pl.Struct(
    {
        "realtime_start": pl.Date(),
        "realtime_end": pl.Date(),
        "title": pl.String(),
        "units": pl.String(),
        "units_short": pl.String(),
        "frequency": pl.String(),
        "seasonal_adjustment": pl.String(),
        "seasonal_adjustment_short": pl.String(),
    }
)
"""An interval over which a series' labels held: consecutive metadata versions with equal labels
merged. ``realtime_*`` null only where ALFRED holds no interval (``as_at_basis`` is
``last_modified``)."""
_NOTE: Final = pl.Struct(
    {"realtime_start": pl.Date(), "realtime_end": pl.Date(), "text": pl.String()}
)
"""An interval over which a series' notes read ``text``: consecutive versions with equal notes
merged, the intervals without notes left out."""
_RELEASE: Final = pl.Struct(
    {
        "realtime_start": pl.Date(),
        "realtime_end": pl.Date(),
        "id": pl.Int64(),
        "name": pl.String(),
        "press_release": pl.Boolean(),
        "link": pl.String(),
        "notes": pl.String(),
    }
)
"""A release the series was in, over an interval; ``link`` and ``notes`` null where FRED omits
them."""
_SOURCE: Final = pl.Struct(
    {"id": pl.Int64(), "name": pl.String(), "link": pl.String(), "notes": pl.String()}
)
"""A source of the series' current release; ``link`` and ``notes`` null where FRED omits them."""
_CATEGORY: Final = pl.Struct({"id": pl.Int64(), "path": pl.List(pl.String())})
"""A category FRED files the series in, with its names from the root's child down to it."""
_TAG: Final = pl.Struct({"group_id": pl.String(), "name": pl.String()})
"""One of FRED's own tags of the series (``group_id`` ``cc`` is its licence, if FRED states one)."""
_LABELS: Final = tuple(n for n in _VERSION.to_schema() if not n.startswith("realtime_"))
"""The fields of ``_VERSION`` whose change starts a new interval."""

META: Final = DataTable(
    table("data", "fred.series", "meta"),
    pl.Schema(
        {
            "series_id": pl.String(),
            "title": pl.String(),
            "units": pl.String(),
            "units_short": pl.String(),
            "frequency": pl.String(),
            "frequency_short": pl.String(),
            "seasonal_adjustment": pl.String(),
            "seasonal_adjustment_short": pl.String(),
            "last_updated": pl.Datetime("us", "UTC"),
            "popularity": pl.Int64(),
            "group_popularity": pl.Int64(),
            "licence": pl.String(),
            "release_id": pl.Int64(),
            "release_name": pl.String(),
            "first_date": pl.Date(),
            "last_date": pl.Date(),
            "latest_values": pl.Int64(),
            "observation_start": pl.Date(),
            "observation_end": pl.Date(),
            "releases": pl.Int64(),
            "recent_releases": pl.List(pl.Date()),
            "release_periodicity": pl.String(),
            "versions": pl.List(_VERSION),
            "notes": pl.List(_NOTE),
            "release_history": pl.List(_RELEASE),
            "sources": pl.List(_SOURCE),
            "categories": pl.List(_CATEGORY),
            "fred_tags": pl.List(_TAG),
            "tags": pl.List(pl.String()),
            "as_at_basis": pl.String(),
            **{c: series.COLUMNS["observations"][c] for c in LINEAGE},
        }
    ),
    ("series_id",),
)


def build_meta(con: duckdb.DuckDBPyConnection, version: int) -> pl.LazyFrame:
    """One row per series of ``OBSERVATIONS`` at lake snapshot ``version``, sorted by it.

    Facts from its observations: ``first_date``, ``last_date`` and ``latest_values`` over its
    ``latest`` non-null values; its releases, the distinct America/Chicago dates of its
    ``vintage`` rows, of which ``recent_releases`` are the last ``_RECENT_RELEASES`` and
    ``release_periodicity`` the band of their lower median gap; the max of each lineage column and
    the ``as_at_basis`` of the rows at the max ``dd_as_at_date``. Labels from raw: the current
    (``realtime_end`` ``series.LAST``, or null where ALFRED holds none) metadata version and
    release, ``versions`` and ``notes`` merged into intervals, every ``release_history`` row, the
    tags; from the catalog: ``group_popularity``, ``sources``, ``categories``. A label raw or the
    catalog lacks is null (an empty list for ``notes`` and ``fred_tags``), for the checks.
    ``tags`` is ``[]``: a placeholder for tags of our own, which need a source the build joins.
    The raw rows and the category tree are read and walked now (``ValueError`` on a cycle); the
    rest runs when the frame is collected.
    """
    start, end = pl.col("realtime_start").str.to_date(), pl.col("realtime_end").str.to_date()
    current: pl.Expr = pl.col("realtime_end").fill_null(pl.lit(series.LAST)) == series.LAST
    observations: pl.LazyFrame = read(
        con,
        OBSERVATIONS.name,
        OBSERVATIONS.schema,
        columns=["series_id", "date", "value", "latest", "as_at_basis", *LINEAGE],
        version=version,
    )
    versions: pl.LazyFrame = read(
        con,
        RAW["series"],
        series.COLUMNS["series"],
        columns=[c for c in series.COLUMNS["series"] if c not in LINEAGE],
        version=version,
    )
    releases: pl.LazyFrame = read(
        con,
        RAW["release"],
        series.COLUMNS["release"],
        columns=[c for c in series.COLUMNS["release"] if c not in LINEAGE],
        version=version,
    ).with_columns(*(pl.when(pl.col(c) != "").then(pl.col(c)).alias(c) for c in ("link", "notes")))
    current_release: pl.LazyFrame = releases.filter(current).select(
        "series_id", release_id="id", release_name="name"
    )
    ids: pl.LazyFrame = observations.select("series_id").unique()
    nodes: pl.DataFrame = read(
        con,
        _CATALOG["category_children"],
        catalog.SWEEPS["category_children"].columns,
        columns=["id", "name", "parent_id"],
        version=version,
    ).collect()
    # each category's path, walked up a parent a pass, until every walk is at a root (0) or at a
    # parent the catalog lacks (a null name, which catalog_found reports); a walk longer than the
    # tree has categories is a cycle
    walked: pl.DataFrame = nodes.select(
        category_id="id", path=pl.concat_list("name"), parent="parent_id"
    )
    climbing: pl.Expr = pl.col("parent").is_not_null() & (pl.col("parent") != 0)
    for _ in range(nodes.height + 1):
        if walked.filter(climbing).is_empty():
            break
        walked = walked.join(nodes, left_on="parent", right_on="id", how="left").select(
            "category_id",
            path=pl.when(climbing).then(pl.concat_list("name", "path")).otherwise(pl.col("path")),
            parent=pl.when(climbing).then(pl.col("parent_id")).otherwise(pl.col("parent")),
        )
    else:
        raise ValueError(
            f"{_CATALOG['category_children']}: category cycle, these never reach the root: "
            f"{walked.filter(climbing).head(5).write_ndjson()}"
        )
    kept: pl.Expr = pl.col("latest") & pl.col("value").is_not_null()
    gaps: pl.Expr = pl.col("recent_releases").list.eval(
        pl.element().diff().dt.total_days().drop_nulls().sort()
    )
    median: pl.Expr = gaps.list.get((gaps.list.len().cast(pl.Int64) - 1) // 2, null_on_oob=True)
    labels: tuple[pl.Expr, ...] = tuple(pl.col(c) for c in _LABELS)
    return (
        observations.group_by("series_id")
        .agg(
            first_date=pl.col("date").filter(kept).min(),
            last_date=pl.col("date").filter(kept).max(),
            latest_values=kept.sum().cast(pl.Int64),
            release_dates=pl.col(AS_AT_DATE)
            .filter(pl.col("as_at_basis") == "vintage")
            .dt.convert_time_zone(VINTAGE_ZONE)
            .dt.date()
            .unique()
            .sort(),
            as_at_basis=pl.col("as_at_basis").sort_by(AS_AT_DATE).last(),
            **{c: pl.col(c).max() for c in LINEAGE},
        )
        .with_columns(
            releases=pl.col("release_dates").list.len().cast(pl.Int64),
            recent_releases=pl.col("release_dates").list.tail(_RECENT_RELEASES),
        )
        .with_columns(
            release_periodicity=pl.coalesce(
                pl.when(median.is_null()).then(pl.lit("none")),
                *(pl.when(median <= days).then(pl.lit(band)) for days, band in _PERIODICITY_DAYS),
                pl.lit("multiyear"),
            )
        )
        .join(
            versions.filter(current).select(
                pl.col("id").alias("series_id"),
                *labels,
                "frequency_short",
                last_updated=pl.col("last_updated")
                .str.to_datetime("%Y-%m-%d %H:%M:%S%#z", time_unit="us")
                .dt.convert_time_zone("UTC"),
                popularity="popularity",
                observation_start=pl.col("observation_start").str.to_date(),
                observation_end=pl.col("observation_end").str.to_date(),
            ),
            on="series_id",
            how="left",
        )
        .join(current_release, on="series_id", how="left")
        .join(
            read(
                con,
                _CATALOG["release_series"],
                catalog.SWEEPS["release_series"].columns,
                columns=["id", "group_popularity"],
                version=version,
            ).rename({"id": "series_id"}),
            on="series_id",
            how="left",
        )
        .join(
            versions.select("id", *labels, realtime_start=start, realtime_end=end)
            .with_columns(run=pl.struct(*labels).rle_id().over("id", order_by="realtime_start"))
            .group_by("id", "run")
            .agg(
                pl.col("realtime_start").min(),
                pl.col("realtime_end").max(),
                *(c.first() for c in labels),
            )
            .group_by(series_id="id")
            .agg(versions=pl.struct(*_VERSION.to_schema()).sort_by("realtime_start")),
            on="series_id",
            how="left",
        )
        .join(
            versions.select(series_id="id", realtime_start=start, realtime_end=end, text="notes")
            .with_columns(run=pl.col("text").rle_id().over("series_id", order_by="realtime_start"))
            .group_by("series_id", "run")
            .agg(
                pl.col("realtime_start").min(), pl.col("realtime_end").max(), pl.col("text").first()
            )
            .filter(pl.col("text").is_not_null())
            .group_by("series_id")
            .agg(notes=pl.struct(*_NOTE.to_schema()).sort_by("realtime_start")),
            on="series_id",
            how="left",
        )
        .join(
            releases.with_columns(realtime_start=start, realtime_end=end)
            .group_by("series_id")
            .agg(release_history=pl.struct(*_RELEASE.to_schema()).sort_by("realtime_start")),
            on="series_id",
            how="left",
        )
        .join(
            current_release.join(
                read(
                    con,
                    _CATALOG["source_releases"],
                    catalog.SWEEPS["source_releases"].columns,
                    columns=["source_id", "id"],
                    version=version,
                ),
                left_on="release_id",
                right_on="id",
            )
            .join(
                read(
                    con,
                    _CATALOG["sources"],
                    catalog.SWEEPS["sources"].columns,
                    columns=["id", "name", "link", "notes"],
                    version=version,
                ),
                left_on="source_id",
                right_on="id",
            )
            .group_by("series_id")
            .agg(
                sources=pl.struct(
                    id=pl.col("source_id"),
                    name=pl.col("name"),
                    link=pl.when(pl.col("link") != "").then(pl.col("link")),
                    notes=pl.when(pl.col("notes") != "").then(pl.col("notes")),
                ).sort_by("source_id")
            ),
            on="series_id",
            how="left",
        )
        .join(
            read(
                con,
                _CATALOG["category_series"],
                catalog.SWEEPS["category_series"].columns,
                columns=["category_id", "id"],
                version=version,
            )
            .join(ids, left_on="id", right_on="series_id", how="semi")
            .join(walked.lazy(), on="category_id", how="left")
            .group_by(series_id="id")
            .agg(
                categories=pl.struct(id=pl.col("category_id"), path=pl.col("path")).sort_by(
                    "category_id"
                )
            ),
            on="series_id",
            how="left",
        )
        .join(
            read(
                con,
                RAW["tags"],
                series.COLUMNS["tags"],
                columns=["series_id", "group_id", "name"],
                version=version,
            )
            .group_by("series_id")
            .agg(
                fred_tags=pl.struct(*_TAG.to_schema()).sort_by("group_id", "name"),
                licence=pl.col("name").filter(pl.col("group_id") == "cc").sort().first(),
            ),
            on="series_id",
            how="left",
        )
        .with_columns(
            notes=pl.col("notes").fill_null(pl.lit([], dtype=pl.List(_NOTE))),
            fred_tags=pl.col("fred_tags").fill_null(pl.lit([], dtype=pl.List(_TAG))),
            # FRED gives some series no cc (24 Z.1, BOGZ1F[ALRU]4630636*): say so, not null
            licence=pl.col("licence").fill_null(pl.lit("unstated")),
            tags=pl.lit([], dtype=pl.List(pl.String())),
        )
        .select(META.schema.names())
        .sort(META.key)
    )


def meta_checks(con: duckdb.DuckDBPyConnection, built: pl.DataFrame, version: int) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    First what the build relies on: ``catalog_found`` (each series has one ``release_series``
    row, a category, every category a path to the root, and its current release a source the
    catalog lists: fetch the catalog first) and ``one_licence`` (at most one ``cc`` tag per
    series; with none its licence is ``unstated``). Then the build: ``unique_key``,
    ``nulls_where_documented`` (no top-level null; inside the lists a null only where FRED states
    nothing: ``realtime_*`` exactly where ``as_at_basis`` is ``last_modified``, a release's or
    source's ``link`` and ``notes``; the lists a series always has are non-empty;
    ``recent_releases`` strictly ascending, at most ``_RECENT_RELEASES``), ``intervals_contiguous``
    (``versions`` and ``release_history`` tile realtime to ``series.LAST``; ``notes`` do not
    overlap) and ``effective_matches_period``
    (``dd_effective_date``, the last period FRED dates, is no earlier than ``last_date``). Last,
    against DuckDB SQL restating the build: ``lineage_reconcile`` (each series' lineage and
    ``as_at_basis`` from raw observations, and exactly raw's series: a stale ``observations``
    fails), ``coverage_reconcile``, ``releases_reconcile`` and ``labels_reconcile``. Being
    ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, _, key = META
    lf: pl.LazyFrame = built.lazy()
    field = pl.element().struct.field
    dangling: pl.Expr = field("path").list.drop_nulls().list.len() != field("path").list.len()
    refuse(
        target,
        "catalog_found",
        "each series is in lake.raw.fred.catalog: one release_series row, a category_series row, "
        "every category a path to the root (0) in category_children, and a source of its current "
        "release in source_releases, each in sources. Fetch it: uv run --env-file .env dd-scrape "
        "fred catalog fetch.",
        lf.select(
            "series_id",
            "release_id",
            dangling_categories=pl.col("categories").list.eval(
                field("id").filter(dangling.fill_null(value=True))
            ),
        )
        .join(
            read(
                con,
                _CATALOG["release_series"],
                catalog.SWEEPS["release_series"].columns,
                columns=["id"],
                version=version,
            )
            .group_by(series_id="id")
            .agg(release_series=pl.len()),
            on="series_id",
            how="left",
        )
        .join(
            read(
                con,
                _CATALOG["category_series"],
                catalog.SWEEPS["category_series"].columns,
                columns=["id"],
                version=version,
            )
            .group_by(series_id="id")
            .agg(category_series=pl.len()),
            on="series_id",
            how="left",
        )
        .join(
            read(
                con,
                _CATALOG["source_releases"],
                catalog.SWEEPS["source_releases"].columns,
                columns=["source_id", "id"],
                version=version,
            )
            .join(
                read(
                    con,
                    _CATALOG["sources"],
                    catalog.SWEEPS["sources"].columns,
                    columns=["id"],
                    version=version,
                ).with_columns(listed=pl.lit(value=True)),
                left_on="source_id",
                right_on="id",
                how="left",
            )
            .group_by(release_id="id")
            .agg(
                sources=pl.len(),
                unlisted_sources=pl.col("source_id").filter(pl.col("listed").is_null()).sort(),
            ),
            on="release_id",
            how="left",
        )
        .filter(
            (pl.col("release_series").fill_null(0) != 1)
            | (pl.col("category_series").fill_null(0) == 0)
            | (pl.col("dangling_categories").list.len().fill_null(0) > 0)
            | (
                pl.col("release_id").is_not_null()  # a missing release is nulls_where_documented's
                & (
                    (pl.col("sources").fill_null(0) == 0)
                    | (pl.col("unlisted_sources").list.len().fill_null(0) > 0)
                )
            )
        )
        .sort(key),
    )
    refuse(
        target,
        "one_licence",
        "raw.fred.series.tags holds at most one group_id 'cc' tag (the licence) per series.",
        lf.select(key)
        .join(
            read(
                con,
                RAW["tags"],
                series.COLUMNS["tags"],
                columns=["series_id"],
                where="group_id = 'cc'",
                version=version,
            )
            .group_by("series_id")
            .agg(licences=pl.len()),
            on="series_id",
            how="left",
        )
        .filter(pl.col("licences") > 1)
        .sort(key),
    )
    refuse(
        target,
        "unique_key",
        f"one row per {key} (two current metadata versions or releases, or two release_series "
        "rows, would make two).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    required: Mapping[str, tuple[str, ...]] = {
        "versions": _LABELS,
        "notes": ("text",),
        "release_history": ("id", "name", "press_release"),
        "sources": ("id", "name"),
        "categories": ("id", "path"),
        "fred_tags": tuple(_TAG.to_schema()),
    }
    refuse(
        target,
        "nulls_where_documented",
        f"no column is null; as_at_basis is one of {AS_AT_BASES}, release_periodicity one of "
        f"{RELEASE_PERIODICITIES}; in versions, notes and release_history realtime_start and "
        "realtime_end are null exactly where as_at_basis is last_modified; no other field is "
        f"null but a release's or source's link and notes ({dict(required)} never), and none "
        "is ''; a category's path is non-empty with no null name; versions, release_history, "
        "sources and categories are non-empty; recent_releases is strictly ascending, at most "
        f"{_RECENT_RELEASES} dates.",
        lf.filter(
            pl.any_horizontal(
                pl.all().is_null(),
                ~pl.col("as_at_basis").is_in(AS_AT_BASES),
                ~pl.col("release_periodicity").is_in(RELEASE_PERIODICITIES),
                *(
                    pl.when(pl.col("as_at_basis") == "last_modified")
                    .then(
                        ~pl.col(c)
                        .list.eval(
                            field("realtime_start").is_null() & field("realtime_end").is_null()
                        )
                        .list.all()
                    )
                    .otherwise(
                        pl.col(c)
                        .list.eval(
                            field("realtime_start").is_null() | field("realtime_end").is_null()
                        )
                        .list.any()
                    )
                    for c in ("versions", "notes", "release_history")
                ),
                *(
                    pl.col(c)
                    .list.eval(pl.any_horizontal(*(field(f).is_null() for f in fields)))
                    .list.any()
                    for c, fields in required.items()
                ),
                *(
                    pl.col(c)
                    .list.eval(pl.any_horizontal(*(field(f) == "" for f in fields)))
                    .list.any()
                    for c, fields in (
                        ("versions", _LABELS),
                        ("notes", ("text",)),
                        ("release_history", ("name", "link", "notes")),
                        ("sources", ("name", "link", "notes")),
                    )
                ),
                pl.col("categories")
                .list.eval((field("path").list.len() == 0) | dangling)
                .list.any(),
                *(
                    pl.col(c).list.len() == 0
                    for c in ("versions", "release_history", "sources", "categories")
                ),
                pl.col("recent_releases").list.len() > _RECENT_RELEASES,
                pl.col("recent_releases").list.drop_nulls().list.len()
                != pl.col("recent_releases").list.len(),
                pl.col("recent_releases")
                .list.eval(pl.element().diff().dt.total_days() <= 0)
                .list.any(),
            )
        ),
    )
    following: pl.Expr = pl.col("realtime_start").shift(-1).over("series_id")
    refuse(
        target,
        "intervals_contiguous",
        f"in versions and release_history each interval starts the day after the previous one "
        f"ends and the last ends {series.LAST}; in notes each starts after the previous one ends "
        "(intervals without notes are left out). Over the elements with a realtime, in list "
        "order.",
        pl.concat(
            [
                lf.select("series_id", c)
                .explode(c)
                .select(
                    "series_id",
                    pl.col(c).struct.field("realtime_start", "realtime_end"),
                    list=pl.lit(c),
                )
                .filter(pl.col("realtime_start").is_not_null())
                .filter(
                    following.is_not_null() & (following <= pl.col("realtime_end"))
                    if c == "notes"
                    else pl.when(following.is_null())
                    .then(pl.col("realtime_end").ne_missing(pl.lit(_LAST)))
                    .otherwise(following.ne_missing(pl.col("realtime_end").dt.offset_by("1d")))
                )
                for c in ("versions", "release_history", "notes")
            ]
        ).sort("list", "series_id"),
    )
    refuse(
        target,
        "effective_matches_period",
        "dd_effective_date, the last period FRED dates for the series, is no earlier than "
        "last_date, the last it holds a value for.",
        lf.filter(pl.col(EFFECTIVE_DATE) < pl.col("last_date")).select(
            "series_id", "last_date", EFFECTIVE_DATE
        ),
    )
    lineage: tuple[str, ...] = ("as_at_basis", *LINEAGE)
    refuse(
        target,
        "lineage_reconcile",
        "each series' lineage is the max of its raw observations' (the vintage at 00:00 "
        f"{VINTAGE_ZONE} or Last-Modified as dd_as_at_date, date as dd_effective_date) and its "
        "as_at_basis that of its vintages (none, one, more), and the series are exactly raw's: "
        "a stale observations table fails (side: where the series is).",
        lf.select(*key, *lineage)
        .join(
            pl.DataFrame(
                verified(
                    con, RAW["observations"], series.COLUMNS["observations"], version=version
                ).query(
                    "o",
                    "select series_id, case when count(realtime_start) = 0 then "  # noqa: S608
                    "'last_modified' when max(realtime_start) = min(realtime_start) then "
                    f"'first_vintage' else 'vintage' end as as_at_basis, max(date::date) as "
                    f"{EFFECTIVE_DATE}, max(coalesce((realtime_start::date)::timestamp at time "
                    f"zone '{VINTAGE_ZONE}', {AS_AT_DATE})) as {AS_AT_DATE}, max({SOURCED_AT}) "
                    f"as {SOURCED_AT} from o group by series_id",
                )
            ).lazy(),
            on=key,
            how="full",
            suffix="_raw",
        )
        .filter(
            pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_raw")) for c in (*key, *lineage))
        )
        .with_columns(
            side=pl.when(pl.col("series_id").is_null())
            .then(pl.lit("raw"))
            .when(pl.col("series_id_raw").is_null())
            .then(pl.lit("build"))
            .otherwise(pl.lit("both"))
        )
        .sort("series_id", "series_id_raw"),
    )
    clean: duckdb.DuckDBPyRelation = verified(
        con, OBSERVATIONS.name, OBSERVATIONS.schema, version=version
    )
    for check, invariant, sql in (
        (
            "coverage_reconcile",
            (
                "first_date, last_date and latest_values are the min, max and count of date over "
                "the series' latest non-null values."
            ),
            (
                "select series_id, min(date) filter (where latest and value is not null) as "
                "first_date, max(date) filter (where latest and value is not null) as last_date, "
                "count(*) filter (where latest and value is not null) as latest_values from o "
                "group by series_id"
            ),
        ),
        (
            "releases_reconcile",
            (
                f"releases counts the distinct {VINTAGE_ZONE} dates of a series' vintage rows, "
                f"recent_releases are the last {_RECENT_RELEASES} ascending and "
                "release_periodicity bands their lower median gap, the first band of "
                f"{dict(_PERIODICITY_DAYS)} days it is no more than (none under two releases, "
                "multiyear past the last band)."
            ),
            f"with r as (select distinct series_id, ({AS_AT_DATE} at time zone "  # noqa: S608
            f"'{VINTAGE_ZONE}')::date as d from o where as_at_basis = 'vintage'), n as (select "
            "series_id, d, row_number() over (partition by series_id order by d desc) as k, "
            "count(*) over (partition by series_id) as releases from r), g as (select series_id, "
            "d, releases, d - lag(d) over (partition by series_id order by d) as gap from n "
            f"where k <= {_RECENT_RELEASES}), m as (select series_id, any_value(releases) as "
            "releases, list(d order by d) as recent_releases, quantile_disc(gap, 0.5) as gap from "
            "g group by series_id) select s.series_id, coalesce(m.releases, 0) as releases, "
            "coalesce(m.recent_releases, []::date[]) as recent_releases, case when m.gap is null "
            "then 'none' "
            + " ".join(f"when m.gap <= {d} then '{b}'" for d, b in _PERIODICITY_DAYS)
            + " else 'multiyear' end as release_periodicity from (select distinct series_id "
            "from o) s left join m using (series_id)",
        ),
    ):
        restated: pl.LazyFrame = pl.DataFrame(clean.query("o", sql)).lazy()
        compared: list[str] = restated.collect_schema().names()
        refuse(
            target,
            check,
            invariant,
            lf.select(compared)
            .join(restated, on=key, how="full", suffix="_restated")
            .filter(
                pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_restated")) for c in compared)
            )
            .sort("series_id", "series_id_restated"),
        )
    at: str = f"at (version => {version:d})"
    for name, schema in (
        (RAW["series"], series.COLUMNS["series"]),
        (RAW["release"], series.COLUMNS["release"]),
        (RAW["tags"], series.COLUMNS["tags"]),
        (_CATALOG["release_series"], catalog.SWEEPS["release_series"].columns),
    ):
        verified(con, name, schema, version=version)
    restated = pl.DataFrame(
        con.sql(
            "select s.id as series_id, s.title, s.units, s.units_short, s.frequency, "  # noqa: S608
            "s.frequency_short, s.seasonal_adjustment, s.seasonal_adjustment_short, "
            "strptime(s.last_updated, '%Y-%m-%d %H:%M:%S%z') as last_updated, s.popularity, "
            "c.group_popularity, coalesce(t.name, 'unstated') as licence, r.id as release_id, "
            "r.name as release_name, "
            "s.observation_start::date as observation_start, s.observation_end::date as "
            f"observation_end from {RAW['series']} as s {at} left join {RAW['release']} as r "
            f"{at} on r.series_id = s.id and coalesce(r.realtime_end, '{series.LAST}') = "
            f"'{series.LAST}' left join {_CATALOG['release_series']} as c {at} on c.id = s.id "
            f"left join {RAW['tags']} as t {at} on t.series_id = s.id and t.group_id = 'cc' "
            f"where coalesce(s.realtime_end, '{series.LAST}') = '{series.LAST}'"
        )
    ).lazy()
    compared = restated.collect_schema().names()
    refuse(
        target,
        "labels_reconcile",
        "the labels are those of the series' current raw metadata version and release, its "
        "catalog release_series row and its cc tag.",
        lf.select(compared)
        .join(restated, on=key, how="left", suffix="_restated")
        .filter(
            pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_restated")) for c in compared[1:])
        )
        .sort(key),
    )


def write_meta(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``META``; return the rows written.

    As ``write_observations``: one transaction, from one lake snapshot every read is pinned to; a
    failure keeps the previous rows. ``AssertionError`` is a failed ``meta_checks`` invariant,
    ``ValueError`` a drifted schema, a category cycle or an empty build (build
    ``series.observations`` first).
    """
    target, schema, _ = META
    version: int = snapshot(con)
    built: pl.LazyFrame = build_meta(con, version)
    verified(con, target, schema)  # the migration is applied and agrees with schema: before work
    if (got := built.collect_schema()) != schema:
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = built.collect()
    if staged.is_empty():
        raise ValueError(
            f"{target}: nothing to write, {OBSERVATIONS.name} holds no rows: build "
            "series.observations first"
        )
    meta_checks(con, staged, version)
    return replace(con, target, schema, staged)
