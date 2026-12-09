"""``open_lake``, ``transaction`` and ``tables`` on one real lake (``lake``), each test on tables of
its own."""

import duckdb
import polars as pl
import pytest

from duckdata import Layer, open_lake, table, tables, transaction


def rows(con: duckdb.DuckDBPyConnection, name: str) -> list[tuple[object, ...]]:
    return con.execute(f"select x from lake.main.{name} order by x").fetchall()  # noqa: S608


def write(con: duckdb.DuckDBPyConnection, *sql: str, fail: Exception | None = None) -> None:
    """Run ``sql`` in one ``transaction`` on ``con``, then raise ``fail`` inside it if given."""
    with transaction(con):
        for statement in sql:
            con.execute(statement)
        if fail is not None:
            raise fail


@pytest.mark.usefixtures("lake")
def test_open_lake_modes() -> None:
    with open_lake("write") as con:
        con.execute("create table lake.main.modes as select 1::integer as x")
    with open_lake() as con:
        assert con.execute(
            "select current_setting('TimeZone'), current_setting('ducklake_max_retry_count')"
        ).fetchall() == [("UTC", 100)]
        with pytest.raises(duckdb.Error, match="read-only"):
            con.execute("insert into lake.main.modes values (2)")
    with open_lake("write") as con:
        con.execute("insert into lake.main.modes values (2)")
    with open_lake() as con:
        assert rows(con, "modes") == [(1,), (2,)]


@pytest.mark.usefixtures("lake")
def test_transaction_commits_or_rolls_back_everything() -> None:
    with open_lake("write") as con:
        con.execute("create table lake.main.tx as select 1::integer as x")
        write(con, "delete from lake.main.tx", "insert into lake.main.tx values (2), (3)")
        with pytest.raises(ValueError, match="counted"):
            write(con, "delete from lake.main.tx", fail=ValueError("the lake wrote 0, counted 2"))
        assert rows(con, "tx") == [(2,), (3,)]  # the connection is still usable after the rollback
        # a cast failing deep in a registered Arrow stream rolls back the delete before it too
        bad: pl.LazyFrame = pl.LazyFrame({"x": ["4", "y"]}).select(pl.col("x").cast(pl.Int32))
        con.register("src", bad.collect_batches(engine="streaming", lazy=True))
        with pytest.raises(duckdb.InvalidInputException):
            write(con, "delete from lake.main.tx", "insert into lake.main.tx by name from src")
    with open_lake() as con:
        assert rows(con, "tx") == [(2,), (3,)]


@pytest.mark.usefixtures("lake")
def test_tables_lists_one_nested_schema() -> None:
    """``raw.bls.oews`` and ``data.bls.oews`` share a leaf and a parent name, and ``series``
    repeats across schemas: each listing holds only its own schema's tables."""
    with open_lake("write") as con:
        for schema in ("raw", "data", "raw.bls", "data.bls", "raw.bls.oews", "data.bls.oews"):
            con.execute(f"create schema lake.{schema}")
        con.execute("create schema lake.raw.bls.qcew")
        made: list[tuple[Layer, str]] = [("raw", "series"), ("raw", "area"), ("data", "series")]
        for layer, name in made:
            con.execute(f"create table {table(layer, 'bls.oews', name)} as select 1 as x")
    with open_lake() as con:
        assert tables(con, "raw", "bls.oews") == ["area", "series"]
        assert tables(con, "data", "bls.oews") == ["series"]
        assert tables(con, "raw", "bls.qcew") == []  # a schema with no table yet
        with pytest.raises(duckdb.CatalogException, match="incubate migrate"):
            tables(con, "data", "bls.qcew")  # missing, though raw.bls.qcew shares leaf and parent
