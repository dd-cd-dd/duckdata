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

from dd_clean._lake import Declared, LakeFrame, Table, verified
from dd_clean._polars import CheckError, replace_together
from dd_clean.orcl.rcl import _accounts, _clients, _files, _registrants, _returns
from dd_clean.orcl.rcl._raw import RAW, Crawl, latest_crawl
from dd_clean.orcl.rcl._shared import Shared, UndecidedError, held, read_shared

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
type StatementsTable = Literal["rcl.accounts_years", "rcl.accounts_documents", "rcl.accounts_pages"]
type RclTable = RegisterTable | StatementsTable

type Staged = tuple[Declared, pl.DataFrame]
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


def _stage[F: LakeFrame, D: pl.DataFrame, G](
    target: Table[F, D],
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
    "rcl.registrants": _stage(
        _registrants.REGISTRANTS, _registrants.build_registrants, _registrants.registrants_checks
    ),
    "rcl.register_editions": _stage(
        _registrants.REGISTER_EDITIONS,
        _registrants.build_register_editions,
        _registrants.register_editions_checks,
    ),
    "rcl.officers": _stage(
        _registrants.OFFICERS, _registrants.build_officers, _registrants.officers_checks
    ),
    "rcl.returns": _stage(_returns.RETURNS, _returns.build_returns, _returns.returns_checks),
    "rcl.return_clients": _stage(
        _returns.RETURN_CLIENTS, _returns.build_return_clients, _returns.return_clients_checks
    ),
    "rcl.clients": _stage(_clients.CLIENTS, _clients.build_clients, _clients.clients_checks),
    "rcl.client_page_registrants": _stage(
        _clients.CLIENT_PAGE_REGISTRANTS,
        _clients.build_client_page_registrants,
        _clients.client_page_registrants_checks,
    ),
    "rcl.quarterly_file_clients": _stage(
        _files.QUARTERLY_FILE_CLIENTS,
        _files.build_quarterly_file_clients,
        _files.quarterly_file_clients_checks,
    ),
    "rcl.bulk_files": _stage(_files.BULK_FILES, _files.build_bulk_files, _files.bulk_files_checks),
    "rcl.civil_penalties": _stage(
        _accounts.CIVIL_PENALTIES, _accounts.build_civil_penalties, _accounts.civil_penalties_checks
    ),
}
STATEMENTS: Final[
    Mapping[StatementsTable, Callable[[duckdb.DuckDBPyConnection, Crawl], Staged]]
] = {
    "rcl.accounts_years": _stage(
        _accounts.ACCOUNTS_YEARS, _accounts.build_accounts_years, _accounts.accounts_years_checks
    ),
    "rcl.accounts_documents": _stage(
        _accounts.ACCOUNTS_DOCUMENTS,
        _accounts.build_accounts_documents,
        _accounts.accounts_documents_checks,
    ),
    "rcl.accounts_pages": _stage(
        _accounts.ACCOUNTS_PAGES, _accounts.build_accounts_pages, _accounts.accounts_pages_checks
    ),
}
TABLES: Final[tuple[RclTable, ...]] = (*REGISTER, *STATEMENTS)


def write(con: duckdb.DuckDBPyConnection, tables: Collection[RclTable] = TABLES) -> Written:
    """Build and check ``tables``, then replace whole those that passed, all in one transaction.

    One of ``REGISTER`` brings the other nine. A table that fails is in ``Written.failed`` and not
    raised; which others keep their rows with it the module says. Where one asks a person, the
    faults of the register's other tables are cut to their names: they can follow from it.
    ``ValueError`` if raw holds no crawl; an error of the write itself is raised too, nothing
    written.
    """
    crawl: Crawl = latest_crawl(con)
    crawled: str = RAW.public_profile.name
    if not con.sql(f"select 1 from {crawled} at (version => {crawl.version:d}) limit 1").fetchall():  # noqa: S608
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
