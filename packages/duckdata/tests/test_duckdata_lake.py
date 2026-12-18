"""``open_lake`` and ``transaction`` on one real lake (``lake``)."""

import duckdb
import polars as pl
import pytest

from duckdata import open_lake, transaction


def rows(con: duckdb.DuckDBPyConnection) -> list[tuple[object, ...]]:
    return con.execute("select x from lake.main.tx order by x").fetchall()


def write(con: duckdb.DuckDBPyConnection, *sql: str, fail: Exception | None = None) -> None:
    """Run ``sql`` in one ``transaction`` on ``con``, then raise ``fail`` inside it if given."""
    with transaction(con):
        for statement in sql:
            con.execute(statement)
        if fail is not None:
            raise fail


@pytest.mark.usefixtures("lake")
def test_a_transaction_commits_or_rolls_back_everything_and_a_read_cannot_write() -> None:
    with open_lake("write") as con:
        con.execute("create table lake.main.tx as select 1::integer as x")
        write(con, "delete from lake.main.tx", "insert into lake.main.tx values (2), (3)")
        with pytest.raises(ValueError, match="counted"):
            write(con, "delete from lake.main.tx", fail=ValueError("the lake wrote 0, counted 2"))
        assert rows(con) == [(2,), (3,)]  # the connection is still usable after the rollback
        # a cast failing deep in a registered Arrow stream rolls back the delete before it too
        bad: pl.LazyFrame = pl.LazyFrame({"x": ["4", "y"]}).select(pl.col("x").cast(pl.Int32))
        con.register("src", bad.collect_batches(engine="streaming", lazy=True))
        with pytest.raises(duckdb.InvalidInputException):
            write(con, "delete from lake.main.tx", "insert into lake.main.tx by name from src")
    with open_lake() as con:
        assert rows(con) == [(2,), (3,)]
        assert con.execute("select current_setting('TimeZone')").fetchall() == [("UTC",)]
        with pytest.raises(duckdb.Error, match="read-only"):
            con.execute("insert into lake.main.tx values (4)")
