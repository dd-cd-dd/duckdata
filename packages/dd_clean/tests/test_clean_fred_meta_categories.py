"""``lake.data.fred.series._categories`` over a real seeded lake: one row per category FRED files a
cleaned series in, the category's path from the root over the level columns and the lineage of the
catalog row it states, and each check refusing the input it guards against."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Final, NamedTuple

import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import fred
from dd_clean._lake import collect
from dd_clean._polars import snapshot
from dd_clean.fred._raw import CATALOG
from duckdata import AS_AT_DATE, SOURCED_AT, open_lake

type Execute = Callable[[str], None]

_CRAWL: Final = datetime(2026, 12, 1, 19, 12, 0, tzinfo=UTC)
"""The seeded catalog crawl, which landed every ``category_series`` row: its lineage, with its UTC
day (2026-12-01) as ``dd_effective_date``."""


class Row(NamedTuple):
    """One filing of the seeded lake: the series, the category and its path from the root."""

    series_id: str
    id: int
    path: tuple[str, ...]


_MONEY: Final = "Money, Banking, & Finance"
_ACCOUNTS: Final = "National Accounts"
_LABOR: Final = "Population, Employment, & Labor Markets"
EXPECTED: Final[tuple[Row, ...]] = (
    Row("DFEDTARU", 22, (_MONEY, "Interest Rates")),
    # filed directly under a root child: no minor
    Row("FYFSD", 32992, (_ACCOUNTS,)),
    # in two categories, one under the other's name
    Row("GDP", 106, (_ACCOUNTS, "GDP/GNP")),
    Row("GDP", 32992, (_ACCOUNTS,)),
    Row("ICSA", 10, (_LABOR,)),
    # three levels deep: the first detail
    Row("IORB", 118, (_MONEY, "Interest Rates", "Policy Rates")),
    Row("PAYEMS", 10, (_LABOR,)),
    Row("REITMIQ027S", 32992, (_ACCOUNTS,)),
    Row("SP500", 32255, (_MONEY, "Stock Market Indexes")),
)  # fmt: skip
"""Every row the seeded lake builds into, in key order (``conftest.RAW_FRED_CATALOG``)."""


def _expected() -> pl.DataFrame:
    return pl.DataFrame(
        [
            (
                r.series_id, r.id, *r.path, *(None,) * (9 - len(r.path)), _CRAWL.date(), _CRAWL,
                _CRAWL,
            )
            for r in EXPECTED
        ],
        schema=nw.Schema(fred.CATEGORIES.schema).to_polars(),
        orient="row",
    )  # fmt: skip


def _deeper(levels: int) -> str:
    """SQL: ``levels`` categories one below the other under Policy Rates (level 3), ICSA filed in
    the deepest (id ``1000 + levels``, at level ``3 + levels``)."""
    children: str = CATALOG["category_children"].name
    filings: str = CATALOG["category_series"].name
    return (
        f"insert into {children} select case when n = 1 then 118 else 1000 + n - 1 end, "  # noqa: S608
        "1000 + n, 'level ' || (n + 3), case when n = 1 then 118 else 1000 + n - 1 end, null, "
        f"dd_effective_date, dd_as_at_date, dd_sourced_at from {children}, range(1, {levels + 1}) "
        f"as r(n) where id = 118; insert into {filings} select * replace ({1000 + levels} as "
        f"category_id) from {filings} where id = 'ICSA'"
    )


def _held() -> pl.DataFrame:
    with open_lake() as con:
        return pl.DataFrame(con.sql(f"from {fred.CATEGORIES.name} order by series_id, id"))


def test_write_holds_each_category_of_each_cleaned_series_with_its_path(
    read_built: Mapping[str, list[list[str]]],
) -> None:
    assert read_built["fred"][3] == [fred.CATEGORIES.name, str(len(EXPECTED)), "rows"]
    held: pl.DataFrame = _held()
    assert_frame_equal(held, _expected())
    # the lineage of the catalog rows: the crawl that listed them, not a series pull
    assert set(held[SOURCED_AT]) == {_CRAWL}
    assert set(held[AS_AT_DATE]) == {_CRAWL}


def test_a_path_nine_levels_deep_fills_every_level(built_lake: Execute) -> None:
    for statement in _deeper(6).split("; "):
        built_lake(statement)
    with open_lake("write") as con:
        fred.write_categories(con)
    deep: pl.DataFrame = _held().filter(series_id="ICSA", id=1006)
    assert deep.select(*list(fred.CATEGORIES.schema)[2:11]).row(0) == (
        _MONEY, "Interest Rates", "Policy Rates", *(f"level {n}" for n in range(4, 10))
    )  # fmt: skip


@pytest.mark.parametrize(
    ("check", "broken"),
    [
        pytest.param(
            "series_found",  # a cleaned series the catalog crawl never filed
            "delete from {filings} where id = 'ICSA'",
            id="filing-missing",
        ),
        pytest.param(
            "series_found",  # a first run, the catalog never crawled: not an empty observations
            "delete from {filings}",
            id="catalog-never-crawled",
        ),
        pytest.param(
            "path_found",  # the parent of Interest Rates is not in the catalog
            "delete from {children} where id = 22",
            id="parent-missing",
        ),
        pytest.param(
            "path_found",  # two categories each the other's parent: no way up to the root
            "update {children} set parent_id = 118 where id = 22",
            id="cycle",
        ),
        pytest.param(
            "path_found",  # filed in a category the catalog does not list
            "update {filings} set category_id = 999 where id = 'ICSA'",
            id="category-unlisted",
        ),
        pytest.param(
            "path_found",  # a tenth level, which the nine columns cannot hold
            _deeper(7),
            id="deeper-than-nine-levels",
        ),
        pytest.param(
            "unique_key",  # a category listed twice fans its filings out
            "insert into {children} select * from {children} where id = 106",
            id="category-listed-twice",
        ),
        pytest.param(
            "unique_key",
            "insert into {filings} select * from {filings} where id = 'GDP' and category_id = 106",
            id="filing-listed-twice",
        ),
        pytest.param(
            "nulls_where_documented",  # an empty name is no name
            "update {children} set name = '' where id = 118",
            id="name-empty",
        ),
        pytest.param(
            "effective_matches_period",  # the UTC day of dd_as_at_date, not another
            "update {filings} set dd_effective_date = '2026-11-30' where id = 'ICSA'",
            id="effective-not-the-as-at-day",
        ),
    ],
)
def test_a_broken_input_fails_its_category_check(  # {filings} is raw.fred.catalog.category_series
    built_lake: Execute, check: str, broken: str
) -> None:
    before: pl.DataFrame = _held()  # observations, series and _categories from the unbroken raw
    for statement in broken.format(
        filings=CATALOG["category_series"].name, children=CATALOG["category_children"].name
    ).split("; "):
        built_lake(statement)
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        fred.write_categories(con)
    assert_frame_equal(_held(), before)  # refused before any write


def test_the_series_check_names_the_crawl_that_fills_it(built_lake: Execute) -> None:
    built_lake(f"delete from {CATALOG['category_series'].name} where id = 'ICSA'")  # noqa: S608
    with (
        open_lake("write") as con,
        pytest.raises(AssertionError, match=r"dd-scrape fred catalog fetch"),
    ):
        fred.write_categories(con)


@pytest.mark.usefixtures("read_built")
def test_a_category_build_that_alters_a_value_fails_its_check() -> None:
    def only(series_id: str, column: str, value: pl.Expr, category: int | None = None) -> pl.Expr:
        """``column`` as ``value`` on the rows of ``series_id`` (in ``category``), else as built."""
        rows: pl.Expr = pl.col("series_id") == series_id
        if category is not None:
            rows &= pl.col("id") == category
        return pl.when(rows).then(value).otherwise(pl.col(column)).alias(column)

    with open_lake() as con:
        version: int = snapshot(con)
        built: pl.DataFrame = collect(fred.build_categories(con, version))
        assert fred.CATEGORIES.staged(built)
        fred.categories_checks(con, built, version)  # as built, it passes
        for check, doctored in (
            ("series_found", built.filter(pl.col("series_id") != "ICSA")),
            (  # no path at all, or a hole in it
                "path_found",
                built.with_columns(only("IORB", "major", pl.lit(None, pl.String))),
            ),
            (
                "path_found",
                built.with_columns(only("IORB", "minor", pl.lit(None, pl.String))),
            ),
            (
                "path_found",
                built.with_columns(only("GDP", "detail_2", pl.lit("below the leaf"), 106)),
            ),
            ("unique_key", pl.concat([built, built.head(1)])),
            (
                "nulls_where_documented",
                built.with_columns(
                    only("ICSA", "dd_sourced_at", pl.lit(None, pl.Datetime("us", "UTC")))
                ),
            ),
            ("nulls_where_documented", built.with_columns(only("ICSA", "major", pl.lit("")))),
            (
                "effective_matches_period",
                built.with_columns(
                    only(
                        "PAYEMS",
                        "dd_effective_date",
                        pl.col("dd_effective_date").dt.offset_by("1d"),
                    )
                ),
            ),
            (  # a filing raw does not hold
                "rows_reconcile",
                built.filter(~((pl.col("series_id") == "GDP") & (pl.col("id") == 106))),
            ),
            (
                "rows_reconcile",
                built.with_columns(only("IORB", "id", pl.lit(106, pl.Int64))),
            ),
            (  # a name raw's tree does not give
                "rows_reconcile",
                built.with_columns(only("SP500", "minor", pl.lit("Stocks"))),
            ),
            (  # a path cut short: the leaf name moved up a level
                "rows_reconcile",
                built.with_columns(only("IORB", "detail_1", pl.lit(None, pl.String))),
            ),
            (
                "rows_reconcile",
                built.with_columns(
                    only("PAYEMS", "dd_sourced_at", pl.col("dd_sourced_at").dt.offset_by("1h"))
                ),
            ),
        ):
            assert fred.CATEGORIES.staged(doctored)
            with pytest.raises(AssertionError, match=f"check {check}:"):
                fred.categories_checks(con, doctored, version)
