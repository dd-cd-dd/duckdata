"""Writing ``lake.data.orcl.rcl``: every table from one lake snapshot, checked, in one transaction.

``REGISTER`` are the ten tables tied to the register: they find a firm through ``read_shared`` and
carry its ``registrant_id``, or count what the others hold. A purge or a rename moves an id in all
of them, so they are built together, whichever is asked for, and if one is refused all ten keep
their previous rows. But ``civil_penalties`` holds back no other: what can be wrong with it alone is
in the statements of accounts.

``STATEMENTS`` are the three that read the statements of accounts and nothing of the register.
Each stands alone: whatever fails beside it, it is written if it is right, and a statement whose
figures nobody has read fails ``accounts_years`` only.
"""

from collections.abc import Callable, Collection, Mapping
from typing import Final, Literal, NamedTuple

import duckdb
import polars as pl

from dd_clean._lake import Columns, Declared, LakeFrame, Table
from dd_clean._polars import CheckError, replace_together, verified
from dd_clean.orcl.rcl._accounts import (
    ACCOUNTS_DOCUMENTS,
    ACCOUNTS_PAGES,
    ACCOUNTS_YEARS,
    CIVIL_PENALTIES,
    accounts_documents_checks,
    accounts_pages_checks,
    accounts_years_checks,
    build_accounts_documents,
    build_accounts_pages,
    build_accounts_years,
    build_civil_penalties,
    civil_penalties_checks,
)
from dd_clean.orcl.rcl._clients import (
    CLIENT_PAGE_REGISTRANTS,
    CLIENTS,
    build_client_page_registrants,
    build_clients,
    client_page_registrants_checks,
    clients_checks,
)
from dd_clean.orcl.rcl._files import (
    BULK_FILES,
    QUARTERLY_FILE_CLIENTS,
    build_bulk_files,
    build_quarterly_file_clients,
    bulk_files_checks,
    quarterly_file_clients_checks,
)
from dd_clean.orcl.rcl._raw import RAW, Crawl, latest_crawl
from dd_clean.orcl.rcl._registrants import (
    OFFICERS,
    REGISTER_EDITIONS,
    REGISTRANTS,
    build_officers,
    build_register_editions,
    build_registrants,
    officers_checks,
    register_editions_checks,
    registrants_checks,
)
from dd_clean.orcl.rcl._returns import (
    RETURN_CLIENTS,
    RETURNS,
    build_return_clients,
    build_returns,
    return_clients_checks,
    returns_checks,
)
from dd_clean.orcl.rcl._shared import Shared, UndecidedError, held, read_shared
from duckdata import current

type RegisterTable = Literal[
    "rcl.registrants",
    "rcl.register_editions",
    "rcl.officers",
    "rcl.returns",
    "rcl.return_clients",
    "rcl.clients",
    "rcl.client_page_registrants",
    "rcl.quarterly_file_clients",
    "rcl.bulk_files",
    "rcl.civil_penalties",
]
"""A table of ``lake.data.orcl`` tied to the register."""
type StatementsTable = Literal["rcl.accounts_years", "rcl.accounts_documents", "rcl.accounts_pages"]
"""A table of ``lake.data.orcl`` read from the statements of accounts alone."""
type RclTable = RegisterTable | StatementsTable
"""A table of ``lake.data.orcl.rcl`` as its path under ``lake.data.orcl``."""

type Staged = tuple[Declared, pl.DataFrame]
"""A table and the rows to replace its own by, built and checked."""
_FAILURES: Final = (ValueError, AssertionError, duckdb.Error, pl.exceptions.PolarsError)
"""What stops one table and not those beside it."""


class Written(NamedTuple):
    """What ``write`` did with each table it was to write: each is in one of the three."""

    rows: Mapping[RclTable, int]
    """The tables replaced, each with its rows."""
    failed: Mapping[RclTable, Exception]
    """The tables refused, those with a question for a person first."""
    held_back: tuple[RclTable, ...]
    """The tables not at fault that keep their previous rows, as one they share ids with failed."""


def _stage[S: Columns, F: LakeFrame, D: pl.DataFrame, G](
    target: Table[S, F, D],
    build: Callable[[G], pl.LazyFrame],
    checks: Callable[[D, G], None],
) -> Callable[[duckdb.DuckDBPyConnection, G], Staged]:
    """How to stage ``target``: ``build`` its rows from what is given, then ``checks`` on them."""

    def stage(con: duckdb.DuckDBPyConnection, given: G) -> Staged:
        verified(con, target)  # the migration is applied and agrees with schema: before work
        rows: D = held(target, build(given))
        checks(rows, given)
        if rows.is_empty():  # said here, where it stops one table: replace_together would stop all
            raise ValueError(f"{target.name}: nothing to write")
        return target, rows

    return stage


REGISTER: Final[Mapping[RegisterTable, Callable[[duckdb.DuckDBPyConnection, Shared], Staged]]] = {
    "rcl.registrants": _stage(REGISTRANTS, build_registrants, registrants_checks),
    "rcl.register_editions": _stage(
        REGISTER_EDITIONS, build_register_editions, register_editions_checks
    ),
    "rcl.officers": _stage(OFFICERS, build_officers, officers_checks),
    "rcl.returns": _stage(RETURNS, build_returns, returns_checks),
    "rcl.return_clients": _stage(RETURN_CLIENTS, build_return_clients, return_clients_checks),
    "rcl.clients": _stage(CLIENTS, build_clients, clients_checks),
    "rcl.client_page_registrants": _stage(
        CLIENT_PAGE_REGISTRANTS, build_client_page_registrants, client_page_registrants_checks
    ),
    "rcl.quarterly_file_clients": _stage(
        QUARTERLY_FILE_CLIENTS, build_quarterly_file_clients, quarterly_file_clients_checks
    ),
    "rcl.bulk_files": _stage(BULK_FILES, build_bulk_files, bulk_files_checks),
    "rcl.civil_penalties": _stage(CIVIL_PENALTIES, build_civil_penalties, civil_penalties_checks),
}
"""Each table tied to the register -> how to stage it, given what ``read_shared`` found.

``CheckError`` is a failed check, ``UndecidedError`` one that asks a person; ``ValueError`` a
drifted schema or no rows.
"""
STATEMENTS: Final[
    Mapping[StatementsTable, Callable[[duckdb.DuckDBPyConnection, Crawl], Staged]]
] = {
    "rcl.accounts_years": _stage(ACCOUNTS_YEARS, build_accounts_years, accounts_years_checks),
    "rcl.accounts_documents": _stage(
        ACCOUNTS_DOCUMENTS, build_accounts_documents, accounts_documents_checks
    ),
    "rcl.accounts_pages": _stage(ACCOUNTS_PAGES, build_accounts_pages, accounts_pages_checks),
}
"""Each table of the statements alone -> how to stage it, given the raw tables."""
TABLES: Final[tuple[RclTable, ...]] = (*REGISTER, *STATEMENTS)
"""All thirteen, in the order they are built."""


def write(con: duckdb.DuckDBPyConnection, tables: Collection[RclTable] = TABLES) -> Written:
    """Build and check ``tables``, then replace whole those that passed, all in one transaction.

    One of ``REGISTER`` brings the other nine. A table that fails is in ``Written.failed`` and not
    raised; which others keep their rows with it the module says. Where one asks a person, the
    faults of the register's other tables are cut to their names: they can follow from it.
    ``ValueError`` if raw holds no crawl; an error of the write itself is raised too, nothing
    written.
    """
    crawl: Crawl = latest_crawl(con)
    crawled: str = RAW["public_profile"].name
    if not con.sql(
        f"select 1 from {crawled} at (version => {crawl.version:d}) "  # noqa: S608
        f"where {current(crawled, version=crawl.version)} limit 1"
    ).fetchall():
        raise ValueError(
            f"{crawled} is empty, no crawl to build from: run just scrape --from-scratch orcl rcl"
        )
    staged: dict[RclTable, Staged] = {}
    failed: dict[RclTable, Exception] = {}
    held_back: list[RclTable] = []
    if not set(tables).isdisjoint(REGISTER):
        try:
            shared: Shared = read_shared(crawl)
        except _FAILURES as e:  # nothing of the register can be built: said once, of the first
            first, *others = REGISTER
            failed[first] = e
            held_back += others
        else:
            for name, stage in REGISTER.items():
                try:
                    staged[name] = stage(con, shared)
                except _FAILURES as e:
                    failed[name] = e
        asking: list[RclTable] = [
            name
            for name, e in failed.items()
            if isinstance(e, UndecidedError) and name != "rcl.civil_penalties"
        ]
        for name, e in failed.items():
            if asking and isinstance(e, CheckError) and not isinstance(e, UndecidedError):
                failed[name] = CheckError(
                    e.check,
                    f"failed check {e.check}, which may follow from what {', '.join(asking)} asks: "
                    "settle that and build again",
                )
        if any(name != "rcl.civil_penalties" for name in failed):
            held_back += [name for name in REGISTER if staged.pop(name, None)]
    for name, stage in STATEMENTS.items():
        if name in tables:
            try:
                staged[name] = stage(con, crawl)
            except _FAILURES as e:
                failed[name] = e
    if staged:
        replace_together(con, list(staged.values()))
    return Written(
        {name: len(rows) for name, (_, rows) in staged.items()},
        dict(sorted(failed.items(), key=lambda f: not isinstance(f[1], UndecidedError))),
        tuple(held_back),
    )
