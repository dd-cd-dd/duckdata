"""Clean tables built in DuckDB SQL, for those too large to be polars frames.

``stage`` builds a table into a temporary one, which spills to disk, and checks it there; ``swap``
then replaces the lake's rows by the staged ones, in the transaction the caller opened for all the
tables that are one snapshot. ``dd_clean._polars`` is the same for frames.
"""

from collections.abc import Collection

import duckdb
import polars as pl

from dd_clean._lake import Table, verified
from dd_clean._polars import refuse


def stage(
    con: duckdb.DuckDBPyConnection,
    target: Table,
    select: str,
    *,
    sparse: Collection[str] = (),
    rowless: bool = False,
) -> int:
    """Build ``target`` by ``select`` into a temp table of its last name, and check it; its rows.

    So few rows fill a ``sparse`` column that all may lose it; none at all is refused but where
    ``rowless`` says that the source can hold none.
    """
    verified(con, target)
    name: str = target.name.rpartition(".")[2]
    names: str = ", ".join(target.schema.names())
    con.execute(f"create or replace temp table {name} as select {names} from ({select})")  # noqa: S608
    refuse(
        target.name,
        "unique_key",
        f"one row per {target.key}.",
        found(
            con,
            f"select {', '.join(target.key)}, count(*) as rows from {name} group by all "  # noqa: S608
            "having count(*) > 1",
        ),
    )
    match con.sql(f"select count(*) from {name}").fetchall():  # noqa: S608
        case [(int() as count,)] if count or rowless:
            pass
        case _:
            raise ValueError(f"{target.name}: nothing to write")
    filled: str = ", ".join(f"count({column}) as {column}" for column in target.schema.names())
    refuse(
        target.name,
        "column_emptied",
        "a column with values in the rows being replaced has some in the new ones.",
        found(
            con,
            f"from (unpivot (select {filled} from {name}) on columns(*) "  # noqa: S608
            f"into name emptied value filled) join (unpivot (select {filled} from "
            f"{target.name}) on columns(*) into name emptied value filled_before) "
            "using (emptied) where filled = 0 and filled_before > 0 "
            f"and not list_contains({[*sparse]}::varchar[], emptied)",
        ),
    )
    return count


def swap(con: duckdb.DuckDBPyConnection, target: Table) -> None:
    """Replace the rows of ``target`` by those staged, in the open transaction."""
    con.execute(f"delete from {target.name}")  # noqa: S608
    con.execute(f"insert into {target.name} by name from {target.name.rpartition('.')[2]}")


def found(con: duckdb.DuckDBPyConnection, offending: str) -> pl.LazyFrame:
    """The first rows of the query ``offending``, for ``refuse`` to show."""
    return pl.DataFrame(con.sql(offending).limit(5)).lazy()
