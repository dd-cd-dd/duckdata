from datetime import UTC, date, datetime, timedelta, timezone

import polars as pl
import pytest

from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT

AS_AT = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
SOURCED = datetime(2026, 11, 11, 18, 0, 0, tzinfo=UTC)
ROWS = pl.LazyFrame(
    {"year": [2025, 2025, 1939], "period": ["M10", "M13", "M01"]},
    schema={"year": pl.Int16, "period": pl.String},
)


def test_schema_is_the_lineage_columns_in_order() -> None:
    assert tuple(LINEAGE_SCHEMA.names()) == LINEAGE
    assert dict(LINEAGE_SCHEMA) == {
        "dd_effective_date": pl.Date,
        "dd_as_at_date": pl.Datetime("us", "UTC"),
        "dd_sourced_at": pl.Datetime("us", "UTC"),
    }


def test_stamp_appends_the_three_last_in_order_typed() -> None:
    stamped = stamp(
        ROWS, effective_date=pl.lit(date(2026, 4, 1), pl.Date), as_at=AS_AT, sourced_at=SOURCED
    )
    assert stamped.collect_schema() == pl.Schema({**ROWS.collect_schema(), **LINEAGE_SCHEMA})
    got = stamped.collect(engine="streaming")
    assert got.schema == stamped.collect_schema()
    assert got.select(LINEAGE).unique().rows() == [(date(2026, 4, 1), AS_AT, SOURCED)]
    assert got.drop(LINEAGE).equals(ROWS.collect())
    assert got.null_count().row(0) == (0, 0, 0, 0, 0)


def test_stamps_are_converted_to_utc() -> None:
    eastern = timezone(timedelta(hours=-4))
    got = stamp(
        ROWS,
        effective_date=pl.lit(date(2026, 4, 1), pl.Date),
        as_at=datetime(2026, 5, 15, 10, 0, 0, tzinfo=eastern),
        sourced_at=datetime(2026, 11, 12, 3, 0, 0, tzinfo=timezone(timedelta(hours=9))),
    ).collect()
    assert got.schema[AS_AT_DATE] == pl.Datetime("us", "UTC")
    assert got.schema[SOURCED_AT] == pl.Datetime("us", "UTC")
    assert got.select(AS_AT_DATE, SOURCED_AT).unique().rows() == [(AS_AT, SOURCED)]


@pytest.mark.parametrize(
    ("as_at", "sourced_at"),
    [
        (AS_AT.replace(tzinfo=None), SOURCED),
        (AS_AT, SOURCED.replace(tzinfo=None)),
        (AS_AT.replace(tzinfo=None), SOURCED.replace(tzinfo=None)),
    ],
)
def test_naive_stamp_is_rejected(as_at: datetime, sourced_at: datetime) -> None:
    with pytest.raises(ValueError, match="naive"):
        stamp(
            ROWS,
            effective_date=pl.lit(date(2026, 4, 1), pl.Date),
            as_at=as_at,
            sourced_at=sourced_at,
        )


def test_per_row_expression_reads_the_frame_and_an_unaliased_date_lands_as_effective_date() -> None:
    # the month after the reference month, M13 with M12: pl.date(...) names its output "date"
    months = {f"M{m:02}": m for m in range(1, 13)} | {"M13": 12}
    k = pl.col("period").replace_strict(months, return_dtype=pl.Int32)
    expr = pl.date(pl.col("year") + k // 12, k % 12 + 1, 1)
    assert expr.meta.output_name() == "date"
    stamped = stamp(ROWS, effective_date=expr, as_at=AS_AT, sourced_at=SOURCED)
    assert stamped.collect_schema().names() == ["year", "period", *LINEAGE]
    got = stamped.collect(engine="streaming")
    assert got.schema[EFFECTIVE_DATE] == pl.Date
    assert got[EFFECTIVE_DATE].to_list() == [date(2025, 11, 1), date(2026, 1, 1), date(1939, 2, 1)]
    assert "date" not in got.columns


def test_an_as_at_expression_stamps_each_row_with_its_own_file() -> None:
    rows = ROWS.with_columns(modified=pl.lit(AS_AT) + pl.duration(days=pl.int_range(pl.len())))
    got = stamp(
        rows,
        effective_date=pl.col("modified").dt.date(),
        as_at=pl.col("modified"),
        sourced_at=SOURCED,
    ).collect()
    assert got.schema[AS_AT_DATE] == LINEAGE_SCHEMA[AS_AT_DATE]
    assert got[AS_AT_DATE].to_list() == [AS_AT + timedelta(days=d) for d in range(3)]
    assert got[EFFECTIVE_DATE].to_list() == [date(2026, 5, 15 + d) for d in range(3)]


def test_a_null_period_column_gives_a_null_effective_date_for_the_sink_to_reject() -> None:
    rows = pl.LazyFrame({"year": [2025, None]}, schema={"year": pl.Int16})
    got = stamp(
        rows, effective_date=pl.date(pl.col("year") + 1, 4, 1), as_at=AS_AT, sourced_at=SOURCED
    )
    assert got.collect()[EFFECTIVE_DATE].to_list() == [date(2026, 4, 1), None]
