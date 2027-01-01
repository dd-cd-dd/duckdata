"""Builds the nine tables of ``lake.data.gleif.golden_copy``, checks them, replaces them as one.

DuckDB does all of it, in temporary tables that spill to disk: as polars frames for
``dd_clean._polars.replace_together`` the nine take 12 GB before any check.
"""

from collections.abc import Mapping
from typing import Final

import duckdb

from dd_clean._lake import verified
from dd_clean._polars import refuse, snapshot
from dd_clean._sql import found, stage, swap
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
        found(
            con,
            f"with l as ({landings}) from l where (select count(*) <> 3 or "  # noqa: S608
            "count(distinct (dd_as_at_date, dd_sourced_at)) <> 1 from l) "
            "union all select 'none landed', null, null where not exists (from l)",
        ),
    )
    built: dict[GoldenCopyTable, int] = {
        name: stage(con, target, SELECTS[name]) for name, target in TABLES.items()
    }
    refuse(
        "lake.data.gleif.golden_copy.lei_relationships",
        "ends_have_leis",
        f"at most {_DANGLING} relationships whose child or parent is not in lei_entities.",
        found(
            con,
            "select child_lei, parent_lei, relationship_type, count(*) over () as dangling from "  # noqa: S608
            "lei_relationships where child_lei not in (select lei from lei_entities) or parent_lei "
            f"not in (select lei from lei_entities) qualify dangling > {_DANGLING}",
        ),
    )
    with transaction(con):
        for target in TABLES.values():
            swap(con, target)
    return built
