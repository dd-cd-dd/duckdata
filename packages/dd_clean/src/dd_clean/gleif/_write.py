"""Builds the nine tables of ``lake.data.gleif.golden_copy``, checks them, replaces them as one.

DuckDB does all of it, in temporary tables that spill to disk: as polars frames for
``dd_clean._polars.replace_together`` the nine take 12 GB before any check.
"""

from collections.abc import Mapping
from typing import Final

import duckdb
import polars as pl

from dd_clean._lake import verified
from dd_clean._polars import refuse, snapshot
from dd_clean.gleif._tables import RAW, SELECTS, TABLES, GoldenCopyTable
from dd_flock.staging import transaction
from duckdata import current

_DANGLING: Final = 100
"""Relationships whose child or parent has no LEI record: GLEIF publishes a few (4 in 2026)."""


def write(con: duckdb.DuckDBPyConnection) -> Mapping[GoldenCopyTable, int]:
    """Replace the nine tables by the latest publish landed; the rows of each.

    A failed check raises, and all nine keep their rows: they are one publish or they are wrong.
    """
    # each table is sorted as it is inserted, so its order before that is not worth the memory
    con.execute("set memory_limit = '8GB'; set threads = 6; set preserve_insertion_order = false")
    version: int = snapshot(con)
    for name, raw in RAW.items():
        rows: str = current(raw.name, version=version)
        con.execute(f"create or replace temp view {name} as select * from {rows}")  # noqa: S608
        verified(con, raw, version=version)
    landings: str = " union ".join(
        f"select '{name}' as raw_table, dd_as_at_date, dd_sourced_at from {name}"  # noqa: S608
        for name in RAW
    )
    refuse(
        "lake.raw.gleif.golden_copy",
        "one_publish",
        "lei2, rr and repex each hold rows, and of one landing.",
        _found(
            con,
            f"with l as ({landings}) from l where (select count(*) <> 3 or "  # noqa: S608
            "count(distinct (dd_as_at_date, dd_sourced_at)) <> 1 from l) "
            "union all select 'none landed', null, null where not exists (from l)",
        ),
    )
    built: dict[GoldenCopyTable, int] = {}
    for name, target in TABLES.items():
        verified(con, target)
        names: str = ", ".join(target.schema.names())
        con.execute(f"create or replace temp table {name} as select {names} from ({SELECTS[name]})")  # noqa: S608
        refuse(
            target.name,
            "unique_key",
            f"one row per {target.key}.",
            _found(
                con,
                f"select {', '.join(target.key)}, count(*) as rows from {name} group by all "  # noqa: S608
                "having count(*) > 1",
            ),
        )
        match con.sql(f"select count(*) from {name}").fetchall():  # noqa: S608
            case [(0,)]:
                raise ValueError(f"{target.name}: nothing to write")
            case [(int() as count,)]:
                built[name] = count
            case other:
                raise ValueError(f"{target.name}: counted {other}")
        filled: str = ", ".join(f"count({column}) as {column}" for column in target.schema.names())
        refuse(
            target.name,
            "column_emptied",
            "a column with values in the rows being replaced has some in the new ones.",
            _found(
                con,
                f"from (unpivot (select {filled} from {name}) on columns(*) "  # noqa: S608
                f"into name emptied value filled) join (unpivot (select {filled} from "
                f"{target.name}) on columns(*) into name emptied value filled_before) "
                "using (emptied) where filled = 0 and filled_before > 0",
            ),
        )
    refuse(
        "lake.data.gleif.golden_copy.lei_relationships",
        "ends_have_leis",
        f"at most {_DANGLING} relationships whose child or parent is not in lei_entities.",
        _found(
            con,
            "select child_lei, parent_lei, relationship_type, count(*) over () as dangling from "  # noqa: S608
            "lei_relationships where child_lei not in (select lei from lei_entities) or parent_lei "
            f"not in (select lei from lei_entities) qualify dangling > {_DANGLING}",
        ),
    )
    with transaction(con):
        for name, target in TABLES.items():
            con.execute(f"delete from {target.name}")  # noqa: S608
            con.execute(f"insert into {target.name} by name from {name}")
    return built


def _found(con: duckdb.DuckDBPyConnection, offending: str) -> pl.LazyFrame:
    """The first rows of the query ``offending``, for ``refuse`` to show."""
    return pl.DataFrame(con.sql(offending).limit(5)).lazy()
