"""The lake IO every build rests on: ``scan``, ``collect``, ``read`` and ``replace``. That the
migrations declare each data table as its build writes it is ``incubate``'s test, on the repo's
migrations."""

import re
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Final

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean._polars import read, replace, snapshot
from dd_clean.bls import (
    OEWS_FILES,
    collect,
    scan,
)
from duckdata import AS_AT_DATE, open_lake

type Execute = Callable[[str], None]

INDUSTRY: Final = ("lake.raw.bls.oews.industry", OEWS_FILES["oe.industry"].schema.to_polars())
"""A raw table ``read`` is tested on, as it takes it."""
SCRATCH: Final = "lake.data.bls.oews.dd_scratch"
"""A table ``replace`` is tested on, made by ``scratch``."""
DRIFTED: Final = "lake.raw.bls.oews.dd_drifted"
"""A drifted copy of ``INDUSTRY``'s table, made by each drift test."""
SCRATCH_SCHEMA: Final = pl.Schema(
    {
        "year": pl.Int16(),
        "label": pl.String(),
        "value": pl.Float64(),
        AS_AT_DATE: pl.Datetime("us", "UTC"),
    }
)


@pytest.mark.usefixtures("read_lake")
def test_collect_reads_without_pyarrow_and_keeps_the_promised_dtypes_in_any_time_zone(
    raw: Mapping[str, pl.DataFrame], monkeypatch: pytest.MonkeyPatch
) -> None:
    try:
        with monkeypatch.context() as m:  # a machine in UTC would prove nothing
            m.setenv("TZ", "America/New_York")
            time.tzset()
            with duckdb.connect() as plain:  # a plain session takes the machine's zone...
                assert plain.sql("select current_setting('TimeZone')").fetchall() == [
                    ("America/New_York",)
                ]
            with open_lake() as con:  # ...open_lake's lineage still reads as UTC, as raw holds it
                assert_frame_equal(
                    collect(scan(con, *OEWS_FILES["oe.industry"])), raw["oe.industry"]
                )
                # HUGEINT (any integer sum) crosses Arrow as decimal128(38, 0): collect casts back
                summed = scan(con, *OEWS_FILES["oe.industry"]).select(nw.col("display_level").sum())
                assert collect(summed).schema == pl.Schema({"display_level": pl.Int128()})
    finally:  # TZ is restored by now, but the C library keeps its zone until told to reread it
        time.tzset()


@pytest.mark.parametrize(
    ("select", "drift"),
    [
        pytest.param(
            "* replace (display_level::integer as display_level)",
            "{'display_level': Int32}",
            id="dtype",
        ),
        pytest.param(
            "industry_name, * exclude (industry_name)",
            "columns in order ['industry_name'",
            id="column-order",
        ),
    ],
)
def test_scan_read_and_replace_refuse_a_drifted_table(
    shared_lake: Execute, raw: Mapping[str, pl.DataFrame], select: str, drift: str
) -> None:
    # a drifted copy of the industry table, for scan, read and replace to take as it
    shared_lake(
        f"create or replace table {DRIFTED} as "  # noqa: S608
        f"select {select} from lake.raw.bls.oews.industry"
    )
    drifted: str = rf"^{re.escape(DRIFTED)} has drifted"
    with open_lake() as con:
        with pytest.raises(ValueError, match=drifted) as e:
            scan(con, DRIFTED, OEWS_FILES["oe.industry"].schema)
        assert drift in str(e.value)
        with pytest.raises(ValueError, match=drifted):  # at a snapshot as well
            scan(con, DRIFTED, OEWS_FILES["oe.industry"].schema, version=snapshot(con))
        with pytest.raises(ValueError, match=drifted):
            read(con, DRIFTED, INDUSTRY[1], columns=["industry_code"])
        with pytest.raises(ValueError, match=drifted):  # refused before any write
            replace(con, DRIFTED, INDUSTRY[1], raw["oe.industry"])


@pytest.mark.usefixtures("read_lake")
def test_read_returns_the_columns_asked_of_the_rows_passing_where(
    raw: Mapping[str, pl.DataFrame],
) -> None:
    with open_lake() as con:
        got: pl.LazyFrame = read(
            con, *INDUSTRY, columns=["industry_name", "industry_code"], where="display_level > 0"
        )
        with pytest.raises(ValueError, match=r"has no column \['naics'\]$"):
            read(con, *INDUSTRY, columns=["industry_code", "naics"])
    # read whole while the connection was open: the frame outlives it
    assert_frame_equal(
        got.collect(),
        raw["oe.industry"]
        .filter(pl.col("display_level") > 0)
        .select("industry_name", "industry_code"),
    )


@pytest.fixture
def scratch(shared_lake: Execute) -> Callable[[], pl.DataFrame]:
    """``SCRATCH`` made anew in the module's lake, holding a 2011 and a 2012 row; returns a reader
    of it."""
    shared_lake(
        f"create or replace table {SCRATCH} (year smallint not null, label varchar not null, "
        f"value double, {AS_AT_DATE} timestamptz not null)"
    )
    shared_lake(
        f"insert into {SCRATCH} values (2011, 'a', 1.0, '2026-05-15 14:00:00+00'), "  # noqa: S608
        "(2012, 'b', null, '2026-05-15 14:00:00+00')"
    )

    def held() -> pl.DataFrame:
        with open_lake() as con:
            return pl.DataFrame(con.sql(f"from {SCRATCH} order by all"))

    return held


def test_scan_at_a_version_reads_the_table_as_of_that_snapshot(
    scratch: Callable[[], pl.DataFrame],
) -> None:
    before: pl.DataFrame = scratch()
    schema: nw.Schema = nw.Schema.from_polars(SCRATCH_SCHEMA)
    with open_lake("write") as con:
        version: int = snapshot(con)
        replace(con, SCRATCH, SCRATCH_SCHEMA, _rows((2013, "e", 3.0)))
        assert_frame_equal(collect(scan(con, SCRATCH, schema, version=version)), before)
        for latest in (scan(con, SCRATCH, schema), scan(con, SCRATCH, schema, version="latest")):
            assert_frame_equal(collect(latest), _rows((2013, "e", 3.0)))
        assert_frame_equal(  # the earlier snapshot is read by a relation chained from it too
            collect(scan(con, SCRATCH, schema, version=version).filter(nw.col("year") == 2012)),
            before.filter(year=2012),
        )


def _rows(*rows: tuple[int, str | None, float | None]) -> pl.DataFrame:
    return pl.DataFrame(
        [(*r, datetime(2026, 11, 7, tzinfo=UTC)) for r in rows], schema=SCRATCH_SCHEMA, orient="row"
    )


def test_replace_swaps_the_rows_passing_where_and_keeps_the_rest(
    scratch: Callable[[], pl.DataFrame],
) -> None:
    before: pl.DataFrame = scratch()
    with open_lake("write") as con:
        wrote: int = replace(
            con, SCRATCH, SCRATCH_SCHEMA, _rows((2011, "c", 2.0), (2011, "d", None)),
            where="year = ?", parameters=[2011],
        )  # fmt: skip
    assert wrote == 2
    assert_frame_equal(
        scratch(), pl.concat([_rows((2011, "c", 2.0), (2011, "d", None)), before.filter(year=2012)])
    )
    with open_lake("write") as con:  # without where, the whole table
        assert replace(con, SCRATCH, SCRATCH_SCHEMA, _rows((2013, "e", 3.0))) == 1
    assert_frame_equal(scratch(), _rows((2013, "e", 3.0)))


@pytest.mark.parametrize(
    ("rows", "where", "message"),
    [
        pytest.param(  # an aborted fetch must not empty a table
            _rows(), "true", r"nothing to write$", id="no-rows"
        ),
        pytest.param(  # another year's row would land beside the rows it never deleted
            _rows((2011, "c", 2.0), (2012, "d", 3.0)),
            "year = 2011",
            r"after the write, \[\(1,\)\] rows pass `year = 2011` with \[\], the build holds 2",
            id="row-outside-where",
        ),
        pytest.param(
            _rows((2011, "c", 2.0)).with_columns(pl.col("value").cast(pl.Float32)),
            "true",
            r"drifted from its schema: they have \{'value': Float32\}",
            id="drifted-rows",
        ),
    ],
)
def test_replace_refuses_and_keeps_the_previous_rows(
    scratch: Callable[[], pl.DataFrame], rows: pl.DataFrame, where: str, message: str
) -> None:
    before: pl.DataFrame = scratch()
    with open_lake("write") as con:
        with pytest.raises(ValueError, match=message):
            replace(con, SCRATCH, SCRATCH_SCHEMA, rows, where=where)
        # the connection is still usable: no transaction left open, the rows unregistered
        assert replace(con, SCRATCH, SCRATCH_SCHEMA, before) == len(before)
        with pytest.raises(ValueError, match=message):
            replace(con, SCRATCH, SCRATCH_SCHEMA, rows, where=where)
    assert_frame_equal(scratch(), before)
