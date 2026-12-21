"""``replace``, the write every build rests on: it swaps exactly the rows its ``where`` selects, or
refuses and leaves the table as it was."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Final

import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean._polars import replace
from dd_clean.bls import Table
from duckdata import AS_AT_DATE, open_lake

type Execute = Callable[[str], None]

SCRATCH: Final[Table] = Table(
    "lake.data.bls.oews.dd_scratch",
    nw.Schema(
        {
            "year": nw.Int16(),
            "label": nw.String(),
            "value": nw.Float64(),
            AS_AT_DATE: nw.Datetime("us", "UTC"),
        }
    ),
)
"""A table ``replace`` is tested on, made by ``scratch``."""


@pytest.fixture
def scratch(lake: Execute) -> Callable[[], pl.DataFrame]:
    """``SCRATCH`` made in the test's lake, holding a 2011 and a 2012 row; returns a reader
    of it."""
    lake(
        f"create or replace table {SCRATCH.name} (year smallint not null, label varchar not null, "
        f"value double, {AS_AT_DATE} timestamptz not null)"
    )
    lake(
        f"insert into {SCRATCH.name} values (2011, 'a', 1.0, '2026-05-15 14:00:00+00'), "  # noqa: S608
        "(2012, 'b', null, '2026-05-15 14:00:00+00')"
    )

    def held() -> pl.DataFrame:
        with open_lake() as con:
            return pl.DataFrame(con.sql(f"from {SCRATCH.name} order by all"))

    return held


def _rows(*rows: tuple[int, str | None, float | None]) -> pl.DataFrame:
    return pl.DataFrame(
        [(*r, datetime(2026, 11, 7, tzinfo=UTC)) for r in rows],
        schema=SCRATCH.schema.to_polars(),
        orient="row",
    )


def test_replace_swaps_the_rows_passing_where_and_keeps_the_rest(
    scratch: Callable[[], pl.DataFrame],
) -> None:
    before: pl.DataFrame = scratch()
    with open_lake("write") as con:
        wrote: int = replace(
            con, SCRATCH, _rows((2011, "c", 2.0), (2011, "d", None)),
            where="year = ?", parameters=[2011],
        )  # fmt: skip
    assert wrote == 2
    assert_frame_equal(
        scratch(), pl.concat([_rows((2011, "c", 2.0), (2011, "d", None)), before.filter(year=2012)])
    )
    with open_lake("write") as con:  # without where, the whole table
        assert replace(con, SCRATCH, _rows((2013, "e", 3.0))) == 1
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
            replace(con, SCRATCH, rows, where=where)
        # the connection is still usable: no transaction left open, the rows unregistered
        assert replace(con, SCRATCH, before) == len(before)
        with pytest.raises(ValueError, match=message):
            replace(con, SCRATCH, rows, where=where)
    assert_frame_equal(scratch(), before)
