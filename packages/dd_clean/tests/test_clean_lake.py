"""Reading and writing the lake: lazy DuckDB frames with verified schemas, the UTC session,
``collect``; polars frames in and out (``read``, ``replace``); the tables V10 declares."""

import time
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from typing import Final

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean._polars import read, replace
from dd_clean.bls import OEWS_FILES, OEWS_MEASURES, OEWS_SERIES, OEWS_TABLES, collect, scan
from dd_scrape.bls import CE, OE, bls_table
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, open_lake, tables

type Execute = Callable[[str], None]


def test_scan_reads_every_default_file_lazily(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    assert list(OEWS_FILES) == list(OE.defaults)
    with open_lake() as con:
        for name, table in OEWS_FILES.items():
            lf = scan(con, *table)
            assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
            assert_frame_equal(collect(lf), raw[name])
        with pytest.raises(ModuleNotFoundError, match="pyarrow"):  # why collect exists
            scan(con, *OEWS_FILES["oe.area"]).collect()


def test_every_seeded_raw_table_ends_with_the_lineage_the_sink_stamps(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    with open_lake() as con:
        for name, df in raw.items():
            held: pl.DataFrame = pl.DataFrame(con.table(bls_table(name)))
            assert tuple(held.columns[-3:]) == LINEAGE, name
            assert held.select(LINEAGE).null_count().row(0) == (0, 0, 0), name
            assert_frame_equal(held.select(LINEAGE), df.select(LINEAGE))
            assert df.select(AS_AT_DATE, SOURCED_AT).unique().rows() in (
                [],  # a file nothing fills
                [
                    (
                        datetime(2026, 5, 15, 14, tzinfo=UTC),
                        datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC),
                    )
                ],
            ), name
    # the effective date is the production rule of each file name: per row where it has a period...
    assert set(
        raw["ce.data.0.AllCESSeries"].select("year", "period", EFFECTIVE_DATE).unique().rows()
    ) == {
        (2025, "M10", date(2025, 11, 1)),
        (2025, "M13", date(2026, 1, 1)),
        (2026, "M08", date(2026, 9, 1)),
        (2026, "M09", date(2026, 10, 1)),
        (2026, "M10", date(2026, 11, 1)),
    }
    assert raw["oe.data.1.AllData"][EFFECTIVE_DATE].unique().to_list() == [date(2026, 4, 1)]
    # ...a constant from the name for a workbook, the as-at date for a file with no period
    assert {
        name: raw[name][EFFECTIVE_DATE].unique().to_list()
        for name in ("oe.oesm11all", "oe.oesm25all", "oe.series", "ce.industry")
    } == {
        "oe.oesm11all": [date(2012, 4, 1)],
        "oe.oesm25all": [date(2026, 4, 1)],
        "oe.series": [date(2026, 5, 15)],
        "ce.industry": [date(2026, 5, 15)],
    }
    assert set(raw) >= {*OE.defaults, *CE.defaults}


def test_lineage_reads_as_utc_whatever_the_machine_time_zone(
    lake: Execute, monkeypatch: pytest.MonkeyPatch
) -> None:
    try:
        with monkeypatch.context() as m:
            m.setenv("TZ", "America/New_York")
            time.tzset()
            with duckdb.connect() as con:  # a plain session reports the machine's zone...
                match con.sql("select current_setting('TimeZone')").fetchall():
                    case [(zone,)]:
                        assert zone == "America/New_York"
                    case other:
                        pytest.fail(f"no time zone setting: {other}")
            with open_lake() as con:  # ...open_lake's is pinned to UTC, so the schema still matches
                assert (
                    scan(con, *OEWS_FILES["oe.series"]).collect_schema()
                    == OEWS_FILES["oe.series"].schema
                )
    finally:  # TZ is restored by now, but the C library keeps its zone until told to reread it
        time.tzset()


def test_collect_keeps_the_promised_dtype_of_an_integer_sum(lake: Execute) -> None:
    with open_lake() as con:  # HUGEINT crosses Arrow as decimal128(38, 0); collect casts it back
        summed = scan(con, *OEWS_FILES["oe.industry"]).select(nw.col("display_level").sum())
        assert summed.collect_schema() == nw.Schema({"display_level": nw.Int128()})
        assert collect(summed).schema == pl.Schema({"display_level": pl.Int128()})


@pytest.mark.parametrize(
    ("select", "drift"),
    [
        ("* replace (display_level::integer as display_level)", "{'display_level': Int32}"),
        ("* exclude (sort_sequence)", "should have {'sort_sequence': Int16}"),
        ("*, 1 as extra", "it has {'extra': Int32}"),
        ("industry_name, * exclude (industry_name)", "columns in order ['industry_name'"),
    ],
)
def test_scan_refuses_a_drifted_table(lake: Execute, select: str, drift: str) -> None:
    lake(
        "create or replace table lake.raw.bls.oews.industry as "  # noqa: S608
        f"select {select} from lake.raw.bls.oews.industry"
    )
    with (
        open_lake() as con,
        pytest.raises(ValueError, match=r"^lake\.raw\.bls\.oews\.industry has drifted") as e,
    ):
        scan(con, *OEWS_FILES["oe.industry"])
    assert drift in str(e.value)


def test_every_oews_table_is_declared_as_its_build_writes_it(lake: Execute) -> None:
    """V10 declares each table with its build's schema, order included, NOT NULL on all but the
    measures (and series.value); V7's national and geo are gone."""
    built: list[tuple[str, pl.Schema]] = [
        *((t.name, t.schema) for t in OEWS_TABLES.values()),
        (OEWS_SERIES.name, OEWS_SERIES.schema),
    ]
    with open_lake() as con:
        assert tables(con, "data", "bls.oews") == sorted(n.rpartition(".")[2] for n, _ in built)
        for name, schema in built:
            assert pl.DataFrame(con.table(name).limit(0)).schema == schema, name
            nullable: list[str] = [  # the table's own oid: raw.bls.oews has a `series` too
                c
                for (c,) in con.execute(
                    "select column_name from duckdb_columns() where table_oid = ? and is_nullable "
                    "order by column_index",
                    [_oid(con, name)],
                ).fetchall()
            ]
            assert nullable == [
                c
                for c in schema
                if c in OEWS_MEASURES or (name == OEWS_SERIES.name and c == "value")
            ], name


def _oid(con: duckdb.DuckDBPyConnection, name: str) -> int:
    """The ``table_oid`` of ``lake.<a>.<b>.<c>.<table>``, found by walking the schema tree."""
    *path, leaf = name.split(".")[1:]
    match con.execute(
        """
        with recursive s(oid, path) as (
            select oid, schema_name from duckdb_schemas()
            where database_name = 'lake' and parent_schema_oid is null
            union all
            select c.oid, s.path || '.' || c.schema_name
            from duckdb_schemas() c join s on c.parent_schema_oid = s.oid
            where c.database_name = 'lake'
        )
        select t.table_oid from s join duckdb_tables() t on t.schema_oid = s.oid
        where t.database_name = 'lake' and s.path = ? and t.table_name = ?
        """,
        [".".join(path), leaf],
    ).fetchall():
        case [(int() as oid,)]:
            return oid
        case other:
            pytest.fail(f"{name}: {other}")


INDUSTRY: Final = ("lake.raw.bls.oews.industry", OEWS_FILES["oe.industry"].schema.to_polars())
"""A raw table ``read`` is tested on, as it takes it."""
SCRATCH: Final = "lake.data.bls.oews.dd_scratch"
"""A table ``replace`` is tested on, made by ``scratch``."""
SCRATCH_SCHEMA: Final = pl.Schema(
    {
        "year": pl.Int16(),
        "label": pl.String(),
        "value": pl.Float64(),
        AS_AT_DATE: pl.Datetime("us", "UTC"),
    }
)


def test_read_returns_the_columns_asked_of_the_rows_passing_where(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    with open_lake() as con:
        got: pl.LazyFrame = read(
            con, *INDUSTRY, columns=["industry_name", "industry_code"], where="display_level > 0"
        )
    # read whole while the connection was open: the frame outlives it
    assert_frame_equal(
        got.collect(),
        raw["oe.industry"]
        .filter(pl.col("display_level") > 0)
        .select("industry_name", "industry_code"),
    )


def test_read_refuses_a_column_the_table_does_not_have(lake: Execute) -> None:
    with open_lake() as con, pytest.raises(ValueError, match=r"has no column \['naics'\]$"):
        read(con, *INDUSTRY, columns=["industry_code", "naics"])


def test_read_refuses_a_drifted_table(lake: Execute) -> None:
    lake("alter table lake.raw.bls.oews.industry add column extra integer")
    with (
        open_lake() as con,
        pytest.raises(ValueError, match=r"^lake\.raw\.bls\.oews\.industry has drifted"),
    ):
        read(con, *INDUSTRY, columns=["industry_code"])


@pytest.fixture
def scratch(lake: Execute) -> Callable[[], pl.DataFrame]:
    """``SCRATCH`` created in the lake, holding a 2011 and a 2012 row; returns a reader of it."""
    lake(
        f"create table {SCRATCH} (year smallint not null, label varchar not null, value double, "
        f"{AS_AT_DATE} timestamptz not null)"
    )
    lake(
        f"insert into {SCRATCH} values (2011, 'a', 1.0, '2026-05-15 14:00:00+00'), "  # noqa: S608
        "(2012, 'b', null, '2026-05-15 14:00:00+00')"
    )

    def held() -> pl.DataFrame:
        with open_lake() as con:
            return pl.DataFrame(con.sql(f"from {SCRATCH} order by all"))

    return held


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
    ("rows", "where", "error", "message"),
    [
        (_rows(), "true", ValueError, r"nothing to write$"),
        (  # another year's row would land beside the rows it never deleted
            _rows((2011, "c", 2.0), (2012, "d", 3.0)),
            "year = 2011",
            ValueError,
            r"after the write, \[\(1,\)\] rows pass `year = 2011` with \[\], the build holds 2",
        ),
        (
            _rows((2011, "c", 2.0)).with_columns(pl.col("value").cast(pl.Float32)),
            "true",
            ValueError,
            r"drifted from its schema: they have \{'value': Float32\}",
        ),
        (_rows((2011, None, 2.0)), "true", duckdb.ConstraintException, r"NOT NULL"),
    ],
)
def test_replace_refuses_and_keeps_the_previous_rows(
    scratch: Callable[[], pl.DataFrame],
    rows: pl.DataFrame,
    where: str,
    error: type[Exception],
    message: str,
) -> None:
    before: pl.DataFrame = scratch()
    with open_lake("write") as con:
        with pytest.raises(error, match=message):
            replace(con, SCRATCH, SCRATCH_SCHEMA, rows, where=where)
        # the connection is still usable: no transaction left open, the rows unregistered
        assert replace(con, SCRATCH, SCRATCH_SCHEMA, before) == len(before)
        with pytest.raises(error, match=message):
            replace(con, SCRATCH, SCRATCH_SCHEMA, rows, where=where)
    assert_frame_equal(scratch(), before)


def test_replace_refuses_a_drifted_table(scratch: Callable[[], pl.DataFrame]) -> None:
    before: pl.DataFrame = scratch()
    with (
        open_lake("write") as con,
        pytest.raises(ValueError, match=r"dd_scratch has drifted from its expected schema"),
    ):
        replace(con, SCRATCH, pl.Schema({**SCRATCH_SCHEMA, "x": pl.Int8()}), before)
    assert_frame_equal(scratch(), before)
