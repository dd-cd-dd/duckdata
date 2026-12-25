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

from dd_clean._lake import LakeFrame, Table, columns, scan, verified
from dd_clean._polars import read, refuse
from dd_clean.fred._raw import CATALOG, current_rows
from dd_clean.fred._series import OBSERVATIONS, carried_checks
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT
from duckdata.registry import table

_LEVELS: Final = ("major", "minor", *(f"detail_{n}" for n in range(1, 8)))
"""Nine, as FRED's tree is no deeper: a deeper one needs a migration adding a column."""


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


type CategoriesRows = Annotated[pl.DataFrame, Categories]

CATEGORIES: Final = Table[Annotated[LakeFrame, Categories], CategoriesRows](
    table("data", "fred.series", "_categories"),
    columns(Categories),
    ("series_id", "id"),
    # a level is null below the leaf
    nullable=frozenset(_LEVELS[1:]),
)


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
    nodes = scan(con, CATALOG.category_children, version=version).select("id", "parent_id", "name")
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
        scan(con, CATALOG.category_series, version=version)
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

    Its own: ``series_found`` and ``catalog_complete``, for both of which crawl the catalog again,
    and ``path_found``.
    """
    lf: Annotated[pl.LazyFrame, Categories] = built.lazy()
    observed: pl.LazyFrame = read(
        con, OBSERVATIONS, columns=["series_id"], version=version
    ).unique()
    filed: pl.LazyFrame = lf.select("series_id").unique()
    refuse(
        CATEGORIES.name,
        "series_found",
        "each series of lake.data.fred.series.observations is filed in a category of "
        "lake.raw.fred.catalog.category_series. Crawl it: just scrape --from-scratch fred catalog.",
        observed.join(filed, on="series_id", how="anti").sort("series_id"),
    )
    listed: pl.LazyFrame = (
        read(con, CATALOG.release_series, columns=["id"], version=version)
        .select(series_id="id")
        .unique()
    )
    refuse(
        CATEGORIES.name,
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
        CATEGORIES.name,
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
        .select(*CATEGORIES.key, *_LEVELS)
        .sort(CATEGORIES.key),
    )
    at: str = f"at (version => {version:d})"
    for raw in (CATALOG.category_children, CATALOG.category_series):
        verified(con, raw, version=version)
    children: str = current_rows(CATALOG.category_children, version)
    carried_checks(
        con,
        CATEGORIES,
        built,
        version,
        "with recursive walk(id, path) as (select id, [name] from "  # noqa: S608
        f"{children} where parent_id = 0 union all select c.id, "
        f"list_append(w.path, c.name) from {children} as c join "
        f"walk as w on c.parent_id = w.id where len(w.path) < {len(_LEVELS)}) select f.id as "
        "series_id, f.category_id as id, f.id in (select series_id from "
        f"{OBSERVATIONS.name} {at}) as scraped, "
        + ", ".join(f"w.path[{n}] as {c}" for n, c in enumerate(_LEVELS, start=1))
        + f", f.{EFFECTIVE_DATE}, f.{AS_AT_DATE}, f.{SOURCED_AT} from "
        f"{current_rows(CATALOG.category_series, version)} as f left join walk as w "
        "on w.id = f.category_id",
    )
