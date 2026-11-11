from pathlib import Path
from typing import Literal

import duckdb
import polars as pl
import pytest

from duckdata import (
    AS_AT_DATE,
    EFFECTIVE_DATE,
    LAKE,
    LINEAGE,
    SOURCED_AT,
    open_lake,
    table,
    tables,
    transaction,
)


def rows(con: duckdb.DuckDBPyConnection) -> list[tuple[object, ...]]:
    return con.execute("select x from lake.main.t order by x").fetchall()


def replace(con: duckdb.DuckDBPyConnection, *sql: str, fail: Exception | None = None) -> None:
    """Run ``sql`` in one ``transaction`` on ``con``, then raise ``fail`` inside it if given."""
    with transaction(con) as tx:
        assert tx is con
        for statement in sql:
            con.execute(statement)
        if fail is not None:
            raise fail


def test_read_only_attach_refuses_writes(lake: Path) -> None:
    with open_lake() as con:
        assert con.execute("select current_setting('TimeZone')").fetchall() == [("UTC",)]
        assert rows(con) == [(1,)]
        with pytest.raises(duckdb.Error, match="read-only"):
            con.execute("insert into lake.main.t values (2)")
    with open_lake() as con:
        assert rows(con) == [(1,)]


@pytest.mark.parametrize("mode", ["read", "write"])
def test_every_connection_retries_commits_100_times(
    lake: Path, mode: Literal["read", "write"]
) -> None:
    with open_lake(mode) as con:
        assert con.execute(
            "select value from duckdb_settings() where name = 'ducklake_max_retry_count'"
        ).fetchall() == [("100",)]


def test_writable_attach_writes(lake: Path) -> None:
    with open_lake("write") as con:
        con.execute("insert into lake.main.t values (2)")
    with open_lake() as con:
        assert rows(con) == [(1,), (2,)]


def test_unhatched_target_fails(lake: Path) -> None:
    with pytest.raises(duckdb.Error), open_lake(target=LAKE.replace("duckdata/", "nowhere/")):
        pass


def test_transaction_commits(lake: Path) -> None:
    with open_lake("write") as con:
        replace(con, "delete from lake.main.t", "insert into lake.main.t values (2), (3)")
    with open_lake() as con:
        assert rows(con) == [(2,), (3,)]


def test_transaction_rolls_back_and_reraises(lake: Path) -> None:
    with open_lake("write") as con:
        with pytest.raises(ValueError, match="counted"):
            replace(
                con,
                "delete from lake.main.t",
                "insert into lake.main.t values (2)",
                fail=ValueError("the lake wrote 1, counted 2"),
            )
        assert rows(con) == [(1,)]  # the connection is still usable after the rollback
        # a cast failing deep in a registered Arrow stream rolls back the delete before it too
        bad: pl.LazyFrame = pl.LazyFrame({"x": ["2", "y"]}).select(pl.col("x").cast(pl.Int32))
        con.register("src", bad.collect_batches(engine="streaming", lazy=True))
        with pytest.raises(duckdb.InvalidInputException):
            replace(con, "delete from lake.main.t", "insert into lake.main.t by name from src")
    with open_lake() as con:
        assert rows(con) == [(1,)]


def test_lineage_names_and_order(lake: Path) -> None:
    assert LINEAGE == (EFFECTIVE_DATE, AS_AT_DATE, SOURCED_AT)
    assert LINEAGE == ("dd_effective_date", "dd_as_at_date", "dd_sourced_at")
    # the names and the types the migrations declare them with hold in the lake, never null
    with open_lake("write") as con:
        con.execute(
            f"create table lake.main.stamped (x integer, {EFFECTIVE_DATE} date not null, "
            f"{AS_AT_DATE} timestamptz not null, {SOURCED_AT} timestamptz not null)"
        )
        described = con.execute("describe lake.main.stamped").fetchall()
        assert [(name, kind, null) for name, kind, null, *_ in described][1:] == [
            (EFFECTIVE_DATE, "DATE", "NO"),
            (AS_AT_DATE, "TIMESTAMP WITH TIME ZONE", "NO"),
            (SOURCED_AT, "TIMESTAMP WITH TIME ZONE", "NO"),
        ]
        with pytest.raises(duckdb.ConstraintException, match="NOT NULL"):
            con.execute(
                "insert into lake.main.stamped "
                "values (1, null, timestamptz '2026-05-15 14:00:00+00', now())"
            )


def test_table_spells_the_nested_path() -> None:
    assert table("raw", "bls.oews", "series") == "lake.raw.bls.oews.series"
    assert table("data", "bls.qcew", "annual") == "lake.data.bls.qcew.annual"
    assert table("raw", "ffiec.hmda", "lar") == "lake.raw.ffiec.hmda.lar"


def test_tables_lists_one_nested_schema(lake: Path) -> None:
    """``raw.bls.oews`` and ``data.bls.oews`` share a leaf and a parent name, and ``series`` and
    ``annual`` repeat across schemas: each listing holds only its own schema's tables."""
    with open_lake("write") as con:
        for schema in [
            *("raw", "data", "raw.bls", "raw.ffiec", "data.bls"),
            *("raw.bls.oews", "raw.bls.ces", "raw.bls.qcew", "raw.ffiec.hmda"),
            *("data.bls.oews", "data.bls.qcew"),
        ]:
            con.execute(f"create schema lake.{schema}")
        for name in [
            table("raw", "bls.oews", "series"),
            table("raw", "bls.oews", "oesm25all"),
            table("raw", "bls.oews", "area"),
            table("raw", "bls.ces", "series"),
            table("data", "bls.oews", "national"),
            table("data", "bls.oews", "geo"),
            table("data", "bls.qcew", "annual"),
            table("raw", "ffiec.hmda", "lar"),
        ]:
            con.execute(f"create table {name} as select 1::integer as x")
    with open_lake() as con:
        assert tables(con, "raw", "bls.oews") == ["area", "oesm25all", "series"]
        assert tables(con, "data", "bls.oews") == ["geo", "national"]
        assert tables(con, "raw", "bls.ces") == ["series"]
        assert tables(con, "data", "bls.qcew") == ["annual"]
        assert tables(con, "raw", "ffiec.hmda") == ["lar"]
        assert tables(con, "raw", "bls.qcew") == []  # a schema with no table yet
        for layer, dataset in [("raw", "bls.sae"), ("data", "bls.ces"), ("data", "ffiec.hmda")]:
            with pytest.raises(duckdb.CatalogException, match="incubate migrate"):
                tables(con, layer, dataset)
        # every listed name resolves through ``table``
        geo: str = table("data", "bls.oews", "geo")
        assert con.execute(f"select x from {geo}").fetchall() == [(1,)]  # noqa: S608
