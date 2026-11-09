from pathlib import Path

import duckdb
import polars as pl
import pytest

from duckdata import LAKE, open_lake, transaction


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
