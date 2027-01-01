"""Builds ``lake.data.senate.lobbying_disclosures`` from what raw holds of LDA.gov, all at once.

A filing is a row, and so is each item it lists. Who files, for whom and by whom are directories of
the last state read of each id, from the API's lists and from the filings, which name ids before
their list has landed. So a build is right on any part of the crawl, and ``coverage`` says what is
whole. See ``docs/knowledge-base/senate/lobbying_disclosures/clean_tables.md``.
"""

from collections.abc import Mapping
from typing import Final

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._documents import write_documents
from dd_clean._lake import Table
from dd_clean._polars import refuse, snapshot
from dd_clean._sql import stage, swap
from dd_clean.senate.lobbying_disclosures._tables import ACTIVITIES, BUILDS, MACROS
from dd_flock.staging import transaction
from duckdata import current
from duckdata.registry import KnownDatasetName, table

NAME: Final[KnownDatasetName] = "senate.lobbying_disclosures"
_RAW: Final = (
    "filings",
    "contributions",
    "registrants",
    "clients",
    "lobbyists",
    "constants",
    "listings",
    "unlisted",
)
_HELD: Final[Mapping[str, str]] = {
    "filings": "select count(*) from raw_filings",
    "activities": "select sum(json_array_length(lobbying_activities)) from raw_filings",
    "activity_lobbyists": (
        "select sum(len(lobbying_activities->'$[*].lobbyists[*]')) from raw_filings"
    ),
    "activity_government_entities": (
        "select sum(len(lobbying_activities->'$[*].government_entities[*]')) from raw_filings"
    ),
    "foreign_entities": "select sum(json_array_length(foreign_entities)) from raw_filings",
    "affiliated_organizations": (
        "select sum(json_array_length(affiliated_organizations)) from raw_filings"
    ),
    "convictions": "select sum(json_array_length(conviction_disclosures)) from raw_filings",
    "contribution_reports": "select count(*) from raw_contributions",
    "contributions": "select sum(json_array_length(contribution_items)) from raw_contributions",
    "codes": "select count(*) from raw_constants",
}
"""How many rows each table has by raw, counted apart from how they are made."""


def build(con: duckdb.DuckDBPyConnection) -> Mapping[str, int]:
    """Replace every table by what raw now holds; the rows of each. All keep theirs if one fails."""
    target: str = f"lake.data.{NAME}"

    def require(check: str, invariant: str, offending: str) -> None:
        refuse(target, check, invariant, pl.DataFrame(con.sql(f"{offending} limit 5")).lazy())

    con.execute("set memory_limit = '4GB'; set threads = 4; set preserve_insertion_order = false")
    con.execute(MACROS)
    version: int = snapshot(con)
    for leaf in _RAW:
        rows: str = current(table("raw", NAME, leaf), version=version)
        con.execute(f"create or replace temp view raw_{leaf} as select * from {rows}")  # noqa: S608
    con.execute("create or replace temp view listed_registrants as from raw_registrants")
    for leaf in ("clients", "lobbyists"):
        con.execute(
            f"create or replace temp view listed_{leaf} as select * exclude (registrant), "  # noqa: S608
            f"(registrant->>'$.id')::bigint as registrant_id from raw_{leaf}"
        )
    require(
        "url_by_id",
        "url, which no table has, is the API's address with the id.",
        " union all ".join(
            f"select url, {key}::varchar as id from raw_{leaf} "  # noqa: S608
            f"where url <> 'https://lda.gov/api/v1/{leaf}/' || {key} || '/'"
            for leaf, key in (
                ("filings", "filing_uuid"),
                ("contributions", "filing_uuid"),
                ("registrants", "id"),
                ("clients", "id"),
            )
        ),
    )
    require(
        "types_read",
        "the letters of a filing type say what its name does.",
        "select distinct filing_type, filing_type_display from (select filing_type, "
        "filing_type_display from raw_filings union all select filing_type, filing_type_display "
        "from raw_contributions) where (filing_type[1] = 'R') <> "
        "(filing_type_display like 'Registration%') or (filing_type[2] in ('A', '@')) <> "
        "(filing_type_display like '%Amendment%') or (filing_type[2] in ('T', '@')) <> "
        "(filing_type_display like '%Termination%') or (length(filing_type) = 3) <> "
        "(filing_type_display like '%(No Activity)')",
    )
    con.execute(f"create or replace temp table raw_activities as {ACTIVITIES}")
    tables: dict[str, Table] = {}
    built: dict[str, int] = {}
    for name, made in BUILDS.items():
        path: str = table("data", NAME, name)
        declared: pl.Schema = pl.DataFrame(con.sql(f"from {path} limit 0")).schema
        tables[name] = Table(path, nw.Schema.from_polars(declared), made.key)
        # with some of the crawl there may be no filing, or none that lists an item
        built[path] = stage(con, tables[name], made.select, sparse=made.sparse, rowless=True)
        staged: pl.Schema = pl.DataFrame(con.sql(f"from {name} limit 0")).schema
        if staged != declared:
            raise ValueError(f"{path}: the migration has {declared}, the build {staged}")
        logger.info(f"{path}: built {built[path]:,} rows")
    counted: str = " union all ".join(
        f"select '{name}' as name, (select count(*) from {name}) as built, "  # noqa: S608
        f"coalesce(({held}), 0)::bigint as held"
        for name, held in _HELD.items()
    )
    require(
        "rows_reconcile",
        "a table has a row for each record or item raw holds.",
        f"from ({counted}) where built <> held",
    )
    unread: list[tuple[str, int]] = con.sql(
        "from ("
        + " union all ".join(
            f"select '{name}.{read_as}' as dated, count({text}) - count({read_as}) as unread "  # noqa: S608
            f"from {name}"
            for name, text, read_as in (
                ("filings", "posted_at_text", "posted_at"),
                ("filings", "termination_date_text", "termination_date"),
                ("clients", "effective_date_text", "effective_date"),
                ("convictions", "conviction_date_text", "conviction_date"),
                ("contribution_reports", "posted_at_text", "posted_at"),
                ("contributions", "contribution_date_text", "contribution_date"),
            )
        )
        + ") where unread > 0"
    ).fetchall()
    for dated, rows_unread in unread:
        logger.info(f"{target}.{dated}: null on {rows_unread:,} rows, whose day cannot be")
    with transaction(con):
        for one in tables.values():
            swap(con, one)
    return built | write_documents(con, NAME, workers=2)
