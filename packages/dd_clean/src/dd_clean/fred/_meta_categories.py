"""``lake.data.fred.series._categories``: where FRED files each series in its category tree.

One row per ``lake.raw.fred.catalog.category_series`` row, so for every series of FRED's catalog:
the series and a category FRED files it in directly (``id``, a series can have several),
``scraped`` where ``lake.data.fred.series.observations`` holds the series (as in ``_catalog``),
and that category's path from the root spread over nine level columns: ``major`` the root's
child, ``minor`` its child, then ``detail_1`` to ``detail_7``, the deepest FRED's tree goes. The
names are FRED's, as sent; a path shorter than nine leaves the deeper levels null, so the leaf is
the last non-null one and ``id`` is the leaf only. FRED keeps no filing history: the rows are the
latest catalog crawl's.

The build is row-preserving, so each row keeps the lineage of the ``category_series`` row it
states: ``dd_as_at_date`` is when FRED generated that catalog page, ``dd_effective_date`` its UTC
day (a catalog states no period), ``dd_sourced_at`` the crawl. The names of the path are joined
labels and contribute none. The columns: ``incubator/V26__data_fred_series_catalog.sql``.

DuckDB runs the build (``dd_clean._lake``): a lazy narwhals expression over relations pinned to one
lake snapshot, collected once. The checks restate it in DuckDB SQL over the same snapshot.
"""

from itertools import pairwise
from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table, scan
from dd_clean._polars import read, refuse, verified
from dd_clean.fred._raw import CATALOG
from dd_clean.fred._series import OBSERVATIONS, write_built
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, table

_LEVELS: Final = ("major", "minor", *(f"detail_{n}" for n in range(1, 8)))
"""The level columns, root's child first: FRED's tree is nine levels deep at most (5,201
categories); a deeper tree needs a migration adding a column."""


class Categories(TypedDict, closed=True):
    """The columns of ``lake.data.fred.series._categories``."""

    series_id: nw.String
    id: nw.Int64
    scraped: nw.Boolean
    major: nw.String
    minor: nw.String
    detail_1: nw.String
    detail_2: nw.String
    detail_3: nw.String
    detail_4: nw.String
    detail_5: nw.String
    detail_6: nw.String
    detail_7: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type CategoriesLake = Annotated[LakeFrame, Categories]
type CategoriesLazy = Annotated[pl.LazyFrame, Categories]
type CategoriesRows = Annotated[pl.DataFrame, Categories]

CATEGORIES: Final = Table[Categories, CategoriesLake, CategoriesRows](
    table("data", "fred.series", "_categories"),
    {
        "series_id": nw.String(),
        "id": nw.Int64(),
        "scraped": nw.Boolean(),
        "major": nw.String(),
        "minor": nw.String(),
        "detail_1": nw.String(),
        "detail_2": nw.String(),
        "detail_3": nw.String(),
        "detail_4": nw.String(),
        "detail_5": nw.String(),
        "detail_6": nw.String(),
        "detail_7": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("series_id", "id"),
)
CATEGORIES_NULLABLE: Final[frozenset[str]] = frozenset(_LEVELS[1:])
"""The columns where null is the end of the path: ``major`` is always there, a level is null
below the leaf."""


def build_categories(con: duckdb.DuckDBPyConnection, version: int) -> LakeFrame:
    """One row per filing of a catalog series at lake snapshot ``version``, lazy.

    Sorted by ``CATEGORIES.key``. Each ``raw.fred.catalog.category_series`` row becomes one row:
    the series, the category, ``scraped`` where ``OBSERVATIONS`` holds the series (a left join on
    its distinct series, never null), the names on the category's path from the root over
    ``_LEVELS`` and the filing row's lineage unchanged. The tree of
    ``category_children`` is walked top-down in ``len(_LEVELS) - 1`` bounded joins (the children of
    ``parent_id`` 0, then theirs, to the ninth level) whose levels are stacked, one row per category
    reached; a category the walk never reaches (below the ninth level, under a parent the catalog
    lacks, in a cycle) has null levels, which ``categories_checks`` refuses. Every read is pinned to
    ``version``; nothing runs until the frame is collected.
    """
    nodes = scan(con, CATALOG["category_children"], version=version).select(
        "id", "parent_id", "name"
    )
    level: LakeFrame = nodes.filter(nw.col("parent_id") == 0).select("id", major="name")
    levels: list[LakeFrame] = [level]
    for depth, name in enumerate(_LEVELS[1:], start=1):
        level = level.join(
            nodes.select(child="id", parent_id="parent_id", **{name: nw.col("name")}),
            left_on="id",
            right_on="parent_id",
        ).select(nw.col("child").alias("id"), *_LEVELS[: depth + 1])
        levels.append(level)
    tree: LakeFrame = nw.concat(
        [
            lf.select(
                "id",
                *(
                    nw.col(c) if c in _LEVELS[: depth + 1] else nw.lit(None, nw.String()).alias(c)
                    for c in _LEVELS
                ),
            )
            for depth, lf in enumerate(levels)
        ],
        how="vertical",
    )
    return (
        scan(con, CATALOG["category_series"], version=version)
        .select(*LINEAGE, series_id="id", id="category_id")
        .join(
            scan(con, OBSERVATIONS, version=version)
            .select("series_id")
            .unique()
            .with_columns(scraped=nw.lit(value=True)),
            on="series_id",
            how="left",
        )
        .join(tree, on="id", how="left")
        .with_columns(scraped=nw.col("scraped").fill_null(value=False))
        .select(*CATEGORIES.schema)
        .sort(*CATEGORIES.key)
    )


def categories_checks(con: duckdb.DuckDBPyConnection, built: CategoriesRows, version: int) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    First what the build relies on: ``series_found`` (each series of ``observations`` has a
    ``category_series`` row: crawl the catalog), ``catalog_complete`` (the series filed are
    exactly those ``release_series`` lists) and ``path_found`` (every category has a path:
    ``major`` is never null and a level is null only below a non-null one). Then the build:
    ``scraped_exact`` (``scraped`` is true exactly on the series of ``observations``),
    ``unique_key``, ``nulls_where_documented`` (no null but in ``CATEGORIES_NULLABLE``, no text is
    ``''``) and ``effective_matches_period`` (``dd_effective_date`` is the UTC day of
    ``dd_as_at_date``). Last, against DuckDB SQL restating the build, ``rows_reconcile``.
    Being ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, _, key = CATEGORIES
    lf: CategoriesLazy = built.lazy()
    observed: pl.LazyFrame = read(
        con, OBSERVATIONS, columns=["series_id"], version=version
    ).unique()
    filed: pl.LazyFrame = lf.select("series_id").unique()
    refuse(
        target,
        "series_found",
        "each series of lake.data.fred.series.observations is filed in a category of "
        "lake.raw.fred.catalog.category_series. Crawl it: uv run --env-file .env dd-scrape fred "
        "catalog fetch.",
        observed.join(filed, on="series_id", how="anti").sort("series_id"),
    )
    listed: pl.LazyFrame = (
        read(con, CATALOG["release_series"], columns=["id"], version=version)
        .select(series_id="id")
        .unique()
    )
    refuse(
        target,
        "catalog_complete",
        "the series filed are exactly those lake.raw.fred.catalog.release_series lists: every "
        "catalog series is filed in a category and no filing names an unlisted series (a crawl "
        "cut short; crawl the catalog again) (side: where the series is).",
        pl.concat(
            [
                listed.join(filed, on="series_id", how="anti").with_columns(
                    side=pl.lit("release_series")
                ),
                filed.join(listed, on="series_id", how="anti").with_columns(
                    side=pl.lit("category_series")
                ),
            ]
        ).sort("series_id"),
    )
    refuse(
        target,
        "path_found",
        f"every category has a path from the root: {_LEVELS[0]} is never null and a level is null "
        "only below a non-null one. A null names a category the walk of "
        "lake.raw.fred.catalog.category_children never reached: one below the "
        f"{len(_LEVELS)}th level (a migration adding a level column), one whose parent the "
        "catalog lacks, or one in a cycle.",
        lf.filter(
            pl.any_horizontal(
                pl.col(_LEVELS[0]).is_null(),
                *(
                    pl.col(above).is_null() & pl.col(below).is_not_null()
                    for above, below in pairwise(_LEVELS)
                ),
            )
        )
        .select(*key, *_LEVELS)
        .sort(key),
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
        f"one row per {key} (a category has one row in category_children).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        target,
        "nulls_where_documented",
        f"no column is null but {sorted(CATEGORIES_NULLABLE)}; no text is ''.",
        lf.filter(
            pl.any_horizontal(pl.exclude(CATEGORIES_NULLABLE).is_null(), pl.col(pl.String) == "")
        ).select(*key, *_LEVELS),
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
    for raw in (CATALOG["category_children"], CATALOG["category_series"]):
        verified(con, raw, version=version)
    restated: pl.LazyFrame = pl.DataFrame(
        con.sql(
            "with recursive walk(id, path) as (select id, [name] from "  # noqa: S608
            f"{CATALOG['category_children'].name} {at} where parent_id = 0 union all select c.id, "
            f"list_append(w.path, c.name) from {CATALOG['category_children'].name} as c {at} join "
            f"walk as w on c.parent_id = w.id where len(w.path) < {len(_LEVELS)}) select f.id as "
            "series_id, f.category_id as id, f.id in (select series_id from "
            f"{OBSERVATIONS.name} {at}) as scraped, "
            + ", ".join(f"w.path[{n}] as {c}" for n, c in enumerate(_LEVELS, start=1))
            + f", f.{EFFECTIVE_DATE}, f.{AS_AT_DATE}, f.{SOURCED_AT} from "
            f"{CATALOG['category_series'].name} as f {at} left join walk as w "
            "on w.id = f.category_id"
        )
    ).lazy()
    compared: list[str] = restated.collect_schema().names()
    refuse(
        target,
        "rows_reconcile",
        "the rows are those of lake.raw.fred.catalog.category_series, one for one, each with "
        "scraped where observations holds the series and the names of its category's path "
        f"through category_children, joined on {key} (side: where the row is).",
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


def write_categories(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``CATEGORIES``; return the rows written.

    ``write_built`` of ``build_categories`` and ``categories_checks``: one transaction, from one
    lake snapshot every read is pinned to; a failure keeps the previous rows. ``AssertionError`` is
    a failed ``categories_checks`` invariant, ``ValueError`` a drifted schema or an empty build
    (build ``series.observations`` first).
    """
    return write_built(con, CATEGORIES, build_categories, categories_checks)
