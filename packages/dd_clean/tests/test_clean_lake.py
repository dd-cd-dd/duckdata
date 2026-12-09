"""The lake IO every build rests on (``scan``, ``collect``, ``read``, ``replace``) and the data
tables the migrations declare."""

import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Final

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import fred
from dd_clean._polars import read, replace, verified
from dd_clean.bls import (
    CES_NULLABLE,
    CES_TABLES,
    OEWS_FILES,
    OEWS_MEASURES,
    OEWS_SERIES,
    OEWS_TABLES,
    QCEW_MEASURES,
    QCEW_TABLES,
    SAE_NULLABLE,
    SAE_TABLES,
    collect,
    scan,
)
from dd_clean.ffiec import hmda
from duckdata import AS_AT_DATE, open_lake, tables

type Execute = Callable[[str], None]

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


@pytest.mark.usefixtures("read_lake")
def test_the_migrations_declare_every_data_table_as_its_build_writes_it() -> None:
    """Each table with its build's schema, order included, NOT NULL on all but the columns where
    null means "the source published no number"; no table a build does not write (V7's are
    gone)."""
    built: list[tuple[str, pl.Schema, frozenset[str]]] = [
        *((t.name, t.schema, frozenset(OEWS_MEASURES)) for t in OEWS_TABLES.values()),
        (OEWS_SERIES.name, OEWS_SERIES.schema, frozenset({"value"})),
        *((t.name, t.schema, CES_NULLABLE[name]) for name, t in CES_TABLES.items()),
        *((t.name, t.schema, SAE_NULLABLE) for t in SAE_TABLES.values()),
        *(
            (t.name, t.schema, frozenset(() if t.geography == "csa" else QCEW_MEASURES[t.grain]))
            for t in QCEW_TABLES.values()
        ),
        (fred.OBSERVATIONS.name, fred.OBSERVATIONS.schema, frozenset({"value"})),
        (fred.META.name, fred.META.schema, frozenset()),
        *((t.name, t.schema, t.nullable) for t in hmda.TABLES.values()),
    ]
    with open_lake() as con:
        for dataset in (
            "bls.oews",
            "bls.ces",
            "bls.sae",
            "bls.qcew",
            "ffiec.hmda",
            "fred.series",
        ):
            assert tables(con, "data", dataset) == sorted(
                leaf
                for name, _, _ in built
                for parent, _, leaf in [name.rpartition(".")]
                if parent == f"lake.data.{dataset}"
            )
        for name, schema, nullable in built:
            verified(con, name, schema)
            # describe of the full path: raw.bls.oews has a `series` too
            assert con.sql(
                f"select column_name, \"null\" = 'YES' from (describe {name})"  # noqa: S608
            ).fetchall() == [(c, c in nullable) for c in schema], name


@pytest.mark.usefixtures("read_lake")
def test_every_data_table_and_column_says_why_it_is_there() -> None:
    """``comment on table`` (V21's layout: a summary of at most 60 characters, a blank line, then
    one to five lines) and ``comment on column`` (1 to 80 characters) on every table of
    ``lake.data``, so each says why it exists. The schema path is walked by oid, as
    ``duckdata.tables`` does: ``raw.fred.series`` and ``data.fred.series`` share a leaf name."""
    with open_lake() as con:
        found: list[tuple[object, ...]] = con.sql(
            """
            with recursive s(oid, path) as (
                select oid, schema_name from duckdb_schemas()
                where database_name = 'lake' and parent_schema_oid is null
                union all
                select c.oid, s.path || '.' || c.schema_name
                from duckdb_schemas() c join s on c.parent_schema_oid = s.oid
                where c.database_name = 'lake'
            )
            select s.path || '.' || t.table_name, t.comment, c.column_name, c.comment
            from s
            join duckdb_tables() t on t.schema_oid = s.oid and t.database_name = 'lake'
            join duckdb_columns() c on c.table_oid = t.table_oid
            where s.path like 'data.%'
            order by all
            """
        ).fetchall()
    assert {name for name, *_ in found} >= {
        t.name.removeprefix("lake.") for t in hmda.TABLES.values()
    }
    for name, about, column, why in found:
        match about:
            case str():
                summary, blank, *body = about.split("\n")
                assert 0 < len(summary) <= 60, (name, summary)
                assert blank == "", name
                assert 0 < len(body) <= 5, (name, body)
            case _:
                raise AssertionError(f"{name} has no comment on table")
        assert isinstance(why, str), (name, column)
        assert 0 < len(why) <= 80, (name, column, why)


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
    lake: Execute, raw: Mapping[str, pl.DataFrame], select: str, drift: str
) -> None:
    lake(
        "create or replace table lake.raw.bls.oews.industry as "  # noqa: S608
        f"select {select} from lake.raw.bls.oews.industry"
    )
    drifted: str = r"^lake\.raw\.bls\.oews\.industry has drifted"
    with open_lake() as con:
        with pytest.raises(ValueError, match=drifted) as e:
            scan(con, *OEWS_FILES["oe.industry"])
        assert drift in str(e.value)
        with pytest.raises(ValueError, match=drifted):
            read(con, *INDUSTRY, columns=["industry_code"])
        with pytest.raises(ValueError, match=drifted):  # refused before any write
            replace(con, *INDUSTRY, raw["oe.industry"])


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
