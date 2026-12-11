"""``lake.data.fred.series._fred_tags`` over a real seeded lake: one row per FRED tag of each
cleaned series, with the lineage of the raw row it states, and each check refusing the input it
guards against."""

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
from dd_clean.fred._raw import RAW
from duckdata import AS_AT_DATE, SOURCED_AT, open_lake

type Execute = Callable[[str], None]

_RUN: Final = datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC)
"""The second seeded run, which landed every seeded tag row."""
_LANDED: Final = datetime(2026, 12, 5, 12, 0, 40, tzinfo=UTC)
"""FRED's ``Last-Modified`` of those responses, so their ``dd_as_at_date``, with its UTC day
(2026-12-05) as ``dd_effective_date``."""


class Row(NamedTuple):
    """One tag of one series in the seeded lake; every row has the lineage ``_RUN`` and
    ``_LANDED``."""

    series_id: str
    group_id: str
    name: str


_PUBLIC: Final = "public domain: citation requested"
EXPECTED: Final[tuple[Row, ...]] = tuple(
    sorted(
        (
            Row(series_id, group, name)
            for series_id, licence, frequency in (
                ("DFEDTARU", _PUBLIC, "daily"),
                ("FYFSD", _PUBLIC, "annual"),
                ("GDP", _PUBLIC, "quarterly"),
                ("ICSA", _PUBLIC, "weekly"),
                ("IORB", _PUBLIC, "daily"),
                ("PAYEMS", _PUBLIC, "monthly"),
                ("REITMIQ027S", _PUBLIC, "quarterly"),
                ("SP500", "copyrighted: pre-approval required", "daily"),
            )
            for group, name in (("cc", licence), ("freq", frequency))
        ),
        key=lambda r: (r.series_id, r.name),
    )
)
"""Every row the seeded lake builds into, in key order: each series' licence (``cc``) and
frequency (``freq``) tag (``conftest.RAW_FRED``)."""


def _expected() -> pl.DataFrame:
    return pl.DataFrame(
        [(*r, _LANDED.date(), _LANDED, _RUN) for r in EXPECTED],
        schema=nw.Schema(fred.FRED_TAGS.schema).to_polars(),
        orient="row",
    )


def _held() -> pl.DataFrame:
    with open_lake() as con:
        return pl.DataFrame(con.sql(f"from {fred.FRED_TAGS.name} order by series_id, name"))


def test_write_holds_each_tag_of_each_series_with_the_lineage_of_its_raw_row(
    read_built: Mapping[str, list[list[str]]],
) -> None:
    assert read_built["fred"][5] == [fred.FRED_TAGS.name, str(len(EXPECTED)), "rows"]
    held: pl.DataFrame = _held()
    assert_frame_equal(held, _expected())
    # carried unchanged: the response's Last-Modified, its UTC day and the series pull's run
    assert set(held[SOURCED_AT]) == {_RUN}
    assert set(held[AS_AT_DATE]) == {_LANDED}


def test_only_the_tags_of_the_cleaned_series_are_held(built_lake: Execute) -> None:
    tags: str = RAW["tags"].name
    built_lake(
        f"insert into {tags} select 'ELSEWHERE', name, group_id, notes, created, popularity, "  # noqa: S608
        f"dd_effective_date, dd_as_at_date, dd_sourced_at from {tags} where series_id = 'ICSA'"
    )
    with open_lake("write") as con:
        assert fred.write_fred_tags(con) == len(EXPECTED)  # no row of a series observations lacks
    assert_frame_equal(_held(), _expected())


def test_a_tag_fred_adds_and_a_series_with_no_licence_are_held_as_sent(
    built_lake: Execute,
) -> None:
    tags: str = RAW["tags"].name
    # a place tag with a space in it, and ICSA's licence gone: FRED states none (24 series today)
    built_lake(
        f"insert into {tags} select series_id, 'new york', 'geo', notes, created, popularity, "  # noqa: S608
        f"dd_effective_date, dd_as_at_date, dd_sourced_at from {tags} "
        "where series_id = 'ICSA' and group_id = 'cc'"
    )
    built_lake(f"delete from {tags} where series_id = 'PAYEMS' and group_id = 'cc'")  # noqa: S608
    with open_lake("write") as con:
        assert fred.write_fred_tags(con) == len(EXPECTED)  # one more, one fewer
    held: pl.DataFrame = _held()
    assert held.filter(series_id="ICSA").select("group_id", "name").rows() == [
        ("geo", "new york"),  # in the order of the key (series_id, name)
        ("cc", _PUBLIC),
        ("freq", "weekly"),
    ]
    assert held.filter(series_id="PAYEMS", group_id="cc").is_empty()


@pytest.mark.parametrize(
    ("check", "broken"),
    [
        pytest.param(
            "series_found",  # a cleaned series FRED returned no tags for
            "delete from {tags} where series_id = 'ICSA'",
            id="tags-missing",
        ),
        pytest.param(
            "series_found",  # no tags fetched at all: not an empty observations
            "delete from {tags}",
            id="tags-never-fetched",
        ),
        pytest.param(
            "unique_key",  # a tag a series has twice
            "insert into {tags} select * from {tags} where series_id = 'ICSA' and name = 'weekly'",
            id="tag-listed-twice",
        ),
        pytest.param(
            "unique_key",  # a name FRED files under two groups: the key is the name
            "insert into {tags} select series_id, name, 'gen', notes, created, popularity, "
            "dd_effective_date, dd_as_at_date, dd_sourced_at from {tags} "
            "where series_id = 'ICSA' and name = 'weekly'",
            id="name-in-two-groups",
        ),
        pytest.param(
            "nulls_where_documented",  # an empty name is no tag
            "update {tags} set name = '' where series_id = 'ICSA' and group_id = 'freq'",
            id="name-empty",
        ),
        pytest.param(
            "nulls_where_documented",
            "update {tags} set group_id = '' where series_id = 'ICSA' and group_id = 'freq'",
            id="group-empty",
        ),
        pytest.param(
            "groups_known",  # a kind FRED adds
            "update {tags} set group_id = 'newkind' where series_id = 'ICSA' and group_id = 'freq'",
            id="group-unknown",
        ),
        pytest.param(
            "groups_known",  # FRED's groups are lowercase
            "update {tags} set group_id = 'FREQ' where series_id = 'ICSA' and group_id = 'freq'",
            id="group-recased",
        ),
        pytest.param(
            "one_licence",  # a second licence class on one series
            "update {tags} set group_id = 'cc' where series_id = 'ICSA' and group_id = 'freq'",
            id="two-licences",
        ),
        pytest.param(
            "one_pull",  # a tag of an earlier pull mixed in
            "update {tags} set dd_sourced_at = '2026-11-07 12:00:00+00' "
            "where series_id = 'ICSA' and group_id = 'freq'",
            id="tag-of-another-run",
        ),
        pytest.param(
            "one_pull",  # a response generated at another time
            "update {tags} set dd_as_at_date = '2026-12-05 12:00:41+00' "
            "where series_id = 'ICSA' and group_id = 'freq'",
            id="tag-of-another-response",
        ),
        pytest.param(
            "effective_matches_period",  # the UTC day of dd_as_at_date, not another
            "update {tags} set dd_effective_date = '2026-12-04' where series_id = 'ICSA'",
            id="effective-not-the-as-at-day",
        ),
    ],
)
def test_a_broken_input_fails_its_tag_check(built_lake: Execute, check: str, broken: str) -> None:
    before: pl.DataFrame = _held()  # observations, series and _fred_tags from the unbroken raw
    built_lake(broken.format(tags=RAW["tags"].name))
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        fred.write_fred_tags(con)
    assert_frame_equal(_held(), before)  # refused before any write


def test_the_series_check_names_the_fetch_that_fills_it(built_lake: Execute) -> None:
    built_lake(f"delete from {RAW['tags'].name} where series_id = 'GDP'")  # noqa: S608
    with (
        open_lake("write") as con,
        pytest.raises(AssertionError, match=r"dd-scrape fred series fetch"),
    ):
        fred.write_fred_tags(con)


@pytest.mark.usefixtures("read_built")
def test_a_tag_build_that_alters_a_value_fails_its_check() -> None:
    def only(series_id: str, name: str, column: str, value: pl.Expr) -> pl.Expr:
        """``column`` as ``value`` on the row of tag ``name`` of ``series_id``, else as built."""
        row: pl.Expr = (pl.col("series_id") == series_id) & (pl.col("name") == name)
        return pl.when(row).then(value).otherwise(pl.col(column)).alias(column)

    with open_lake() as con:
        version: int = snapshot(con)
        built: pl.DataFrame = collect(fred.build_fred_tags(con, version))
        assert fred.FRED_TAGS.staged(built)
        fred.fred_tags_checks(con, built, version)  # as built, it passes
        for check, doctored in (
            ("series_found", built.filter(pl.col("series_id") != "ICSA")),
            ("unique_key", pl.concat([built, built.head(1)])),
            (
                "nulls_where_documented",
                built.with_columns(only("ICSA", "weekly", "group_id", pl.lit(None, pl.String))),
            ),
            (
                "nulls_where_documented",
                built.with_columns(
                    only("ICSA", "weekly", "dd_sourced_at", pl.lit(None, pl.Datetime("us", "UTC")))
                ),
            ),
            (
                "nulls_where_documented",
                built.with_columns(only("ICSA", "weekly", "name", pl.lit(""))),
            ),
            ("groups_known", built.with_columns(only("ICSA", "weekly", "group_id", pl.lit("x")))),
            (
                "one_licence",
                built.with_columns(only("ICSA", "weekly", "group_id", pl.lit("cc"))),
            ),
            (  # a tag of an earlier pull mixed in
                "one_pull",
                built.with_columns(
                    only(
                        "ICSA",
                        "weekly",
                        "dd_sourced_at",
                        pl.col("dd_sourced_at").dt.offset_by("1h"),
                    )
                ),
            ),
            (  # a whole series dated a day late
                "effective_matches_period",
                built.with_columns(
                    pl.when(pl.col("series_id") == "PAYEMS")
                    .then(pl.col("dd_effective_date").dt.offset_by("1d"))
                    .otherwise(pl.col("dd_effective_date"))
                ),
            ),
            (  # a tag raw does not hold
                "rows_reconcile",
                pl.concat(
                    [
                        built,
                        built.filter(series_id="ICSA", name="weekly").with_columns(
                            name=pl.lit("invented")
                        ),
                    ]
                ),
            ),
            ("rows_reconcile", built.filter(pl.col("name") != "weekly")),
            (  # a tag filed under another group, still a known one
                "rows_reconcile",
                built.with_columns(only("SP500", "daily", "group_id", pl.lit("gen"))),
            ),
            (  # a series' response time moved within its UTC day: consistent, but not raw's
                "rows_reconcile",
                built.with_columns(
                    pl.when(pl.col("series_id") == "ICSA")
                    .then(pl.col("dd_as_at_date").dt.offset_by("-1h"))
                    .otherwise(pl.col("dd_as_at_date"))
                ),
            ),
        ):
            assert fred.FRED_TAGS.staged(doctored)
            with pytest.raises(AssertionError, match=f"check {check}:"):
                fred.fred_tags_checks(con, doctored, version)
