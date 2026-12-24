"""``replace``, the write every build rests on: it swaps exactly the rows its ``where`` selects, or
refuses and leaves the table as it was."""

from datetime import UTC, datetime
from typing import Final

import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean._polars import replace
from dd_clean.bls import Table
from duckdata import AS_AT_DATE, open_lake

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
"""A table ``replace`` is tested on."""


def _rows(*rows: tuple[int, str | None, float | None]) -> pl.DataFrame:
    return pl.DataFrame(
        [(*r, datetime(2026, 11, 7, tzinfo=UTC)) for r in rows],
        schema=SCRATCH.schema.to_polars(),
        orient="row",
    )


@pytest.mark.usefixtures("lake")
def test_replace_swaps_the_rows_passing_where_or_refuses_and_keeps_them_all() -> None:
    seeded: pl.DataFrame = _rows((2011, "a", 1.0), (2012, "b", None))
    swap: pl.DataFrame = _rows((2011, "c", 2.0), (2011, "d", None))
    with open_lake("write") as con:

        def held() -> pl.DataFrame:
            return pl.DataFrame(con.sql(f"from {SCRATCH.name} order by all"))

        con.execute(
            f"create table {SCRATCH.name} (year smallint not null, label varchar not null, "
            f"value double, {AS_AT_DATE} timestamptz not null)"
        )
        assert replace(con, SCRATCH, seeded) == 2
        for rows, where, message in (
            (_rows(), "true", r"nothing to write$"),  # an aborted scrape must not empty a table
            (  # another year's row would land beside the rows it never deleted
                _rows((2011, "c", 2.0), (2012, "d", 3.0)),
                "year = 2011",
                r"after the write, \[\(1,\)\] rows pass `year = 2011` with \[\], the build holds 2",
            ),
            (
                swap.with_columns(pl.col("value").cast(pl.Float32)),
                "true",
                r"drifted from its schema: they have \{'value': Float32\}",
            ),
        ):
            with pytest.raises(ValueError, match=message):
                replace(con, SCRATCH, rows, where=where)
            assert_frame_equal(held(), seeded)
        # the connection is still usable: no transaction left open, the rows unregistered
        assert replace(con, SCRATCH, swap, where="year = ?", parameters=[2011]) == 2
        assert_frame_equal(held(), pl.concat([swap, seeded.filter(year=2012)]))
        assert replace(con, SCRATCH, _rows((2013, "e", 3.0))) == 1  # without where, every row
        assert_frame_equal(held(), _rows((2013, "e", 3.0)))
