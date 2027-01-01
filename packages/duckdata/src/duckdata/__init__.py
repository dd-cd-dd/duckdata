"""The lake, as every package shares it.

Where it is (``LAKE``), a connection to it, a transaction, the lineage columns' names and the rules
of a raw table's landings. A table is at ``lake.<layer>.<source>.<dataset>.<table>``, spelled by
``duckdata.registry``.

The lake's data path, ``duckdata/``, is relative to the working directory: run from the repo root
(tests ``chdir`` to a lake of their own).
"""

from collections.abc import Generator, Mapping
from contextlib import contextmanager
from datetime import datetime
from typing import Final, Literal

import duckdb

from duckdata.registry import DuckdataLocator, KnownDatasetName, LayerName

LAKE: Final = "ducklake:postgres:"
"""libpq finds the catalog from ``PGSERVICEFILE``; ``incubator.lake_database()`` must match."""
EFFECTIVE_DATE: Final = "dd_effective_date"
"""When the source meant the row to be available: a late release never moves it."""
AS_AT_DATE: Final = "dd_as_at_date"
"""A timestamp despite its name: a date would miss a same-day re-upload."""
SOURCED_AT: Final = "dd_sourced_at"
"""The start of the run that downloaded the row, never a build's own clock."""
LINEAGE: Final = (EFFECTIVE_DATE, AS_AT_DATE, SOURCED_AT)
"""In column order, as every raw and data table ends; see docs/dev/ARCHITECTURE.md#lineage."""

_UNITS: Final[Mapping[str, tuple[str, ...]]] = {
    "bls.oews": (),
    "bls.ces": (),
    "bls.sae": (),
    "bls.qcew": ("filename",),
    "fanniemae.sflp": ("filename",),
    "ffiec.hmda": ("filename",),
    "fred.catalog": (),
    "fred.series.release": ("series_id",),
    "fred.series.series": ("id",),
    "fred.series.tags": ("series_id",),
    "gleif.golden_copy": (),
    "gleif.code_lists": (),
    "house.financial_disclosures": (),
    "house.financial_disclosures.yearly_index": ("filename",),
    "house.financial_disclosures.documents_missing": ("document_id",),
    "senate.financial_disclosures": (),
    "senate.financial_disclosures.report_pages": ("report_id",),
    "senate.financial_disclosures.reports_not_opened": ("report_id",),
    "house.gift_travel": ("filename",),
    "house.gift_travel.search_results": (),
    "senate.gift_travel": (),
    "house.lobbying_disclosures": ("filename",),
    "house.disbursements": ("quarter",),
    "house.disbursements.files": (),
    "house.members": ("filename",),
    "house.members.directory_editions": ("package_id",),
    "house.members.directory_granules": ("package_id",),
    "house.members.directory_members": ("package_id",),
    "house.members.gpo_records": ("package_id",),
    "house.members.gpo_record_members": ("package_id",),
    "senate.members": (),
    "house.post_employment": (),
    "senate.post_employment": (),
    "senate.post_employment.separations": ("filename",),
    "senate.post_employment.pages": ("filename",),
    "house.foreign_travel": (),
    "house.foreign_travel.report_texts": ("filename",),
    "senate.lobbying_disclosures": ("filing_uuid",),
    "senate.lobbying_disclosures.registrants": ("id",),
    "senate.lobbying_disclosures.clients": ("id",),
    "senate.lobbying_disclosures.lobbyists": ("id",),
    "senate.lobbying_disclosures.constants": ("list",),
    "senate.lobbying_disclosures.listings": ("listing",),
    "senate.lobbying_disclosures.unlisted": ("endpoint", "id"),
    "house.disbursement_scans": ("package_id",),
    "house.disbursement_scans.listing": (),
    "house.printed_financial_disclosures": ("package_id",),
    "house.printed_financial_disclosures.listing": (),
    "senate.disbursements": ("package_id",),
    "senate.disbursements.report_files": (),
    "senate.disbursements.senate_documents": (),
    "orcl.rcl": (),
    "ukec.pef": (),
}
"""The key of ``unit_key`` of a dataset's raw tables, any documents apart; of one table, named
``<source>.<dataset>.<table>``, where it is another than its dataset's or they have none in common.
"""
_LAST_READ: Final[frozenset[KnownDatasetName]] = frozenset(
    {
        "fred.catalog",
        "fred.series",
        "gleif.code_lists",
        "house.financial_disclosures",
        "senate.financial_disclosures",
        "house.gift_travel",
        "senate.gift_travel",
        "house.lobbying_disclosures",
        "house.disbursements",
        "house.members",
        "senate.members",
        "house.post_employment",
        "senate.post_employment",
        "house.foreign_travel",
        "senate.lobbying_disclosures",
        "house.disbursement_scans",
        "house.printed_financial_disclosures",
        "senate.disbursements",
        "orcl.rcl",
        "ukec.pef",
    }
)
"""Those whose current landing is the last read, whatever its as-at date: see ``current``."""


def unit_key(name: str, /) -> tuple[str, ...] | None:
    """The columns that tell the units of the raw table ``name`` apart; ``()``: the table is one.

    A unit is a file, a whole crawled table, a document or one FRED series; a landing is a unit's
    rows of one ``dd_sourced_at``, added whole or not at all, and ``current`` picks it whole.
    ``None``: every row counts (a data table, and ``raw.fred.series.observations``, whose readers
    take the last sourced row of each ``series_id``, ``date`` and ``realtime_start``). A
    ``ValueError`` for any other name, so every raw table must be placed here.
    """
    loc = DuckdataLocator(name)
    match loc.layer, loc.dataset, loc.table:
        case "raw", str(), "documents":  # of any dataset (dd_scrape._documents)
            return ("document_id",)
        case ("data", _, str()) | ("raw", "fred.series", "observations"):
            return None
        case "raw", str() as dataset, str() as leaf:
            for key in (f"{dataset}.{leaf}", dataset):
                if key in _UNITS:
                    return _UNITS[key]
    raise ValueError(f"{name}: not a lake table whose unit is known")


def _only(name: str, unit: Mapping[str, str | tuple[str, ...]]) -> str:
    """``unit`` as SQL: the rows of ``name`` whose key columns equal the values given.

    A tuple is any of its values.
    """
    key: tuple[str, ...] = unit_key(name) or ()
    if stray := sorted(set(unit) - set(key)):
        raise ValueError(f"{name}: {stray} are not of its unit's key {key}")

    def quoted(value: str) -> str:
        return f"'{value.replace("'", "''")}'"

    return (
        " and ".join(
            f"{c} = {quoted(v)}" if isinstance(v, str) else f"{c} in ({', '.join(map(quoted, v))})"
            for c, v in unit.items()
        )
        or "true"
    )


def current(
    name: str, /, *, version: int | Literal["latest"] = "latest", **unit: str | tuple[str, ...]
) -> str:
    """The current landing of each unit of the lake table ``name``, as SQL to follow ``from``.

    That is the unit's landing with the latest ``dd_as_at_date``, then the latest
    ``dd_sourced_at``. Of a dataset in ``_LAST_READ`` it is the one with the latest
    ``dd_sourced_at``. Most are crawled: their pages are stamped one by one, and the latest stamp
    of a crawl can be earlier than that of the crawl before it. Of others, such as GLEIF's code
    lists, the list last read is the one published, even where it went back to an older file. So it
    is for documents, which land only when they have changed.
    ``<name> where true`` where every row counts.

    It ends in a ``where``, so a query may go on with ``and ...``; put it in parentheses to join or
    alias it. ``version`` is the lake snapshot to read. ``unit`` narrows the rows and the scan to
    one unit (``filename="hmda.snapshot_2024_lar"``), or to several, given as a tuple; a column
    outside the key could hide a later landing, so it is a ``ValueError``.

    It opens every landing of the units read, so a table's files must all be on this machine, those
    of a landing another machine has just committed included: ``just pull raw`` fetches them, and
    ``dd_flock.lakes.require`` says so by name where DuckDB only reports a file it cannot open.
    """
    key: tuple[str, ...] | None = unit_key(name)
    where: str = _only(name, unit)
    source: str = name if version == "latest" else f"{name} at (version => {version:d})"
    if key is None:
        return f"{source} where true"
    keyed: str = "".join(f"{column}, " for column in key)
    loc = DuckdataLocator(name)
    last_read: bool = loc.dataset in _LAST_READ or loc.table == "documents"
    return (  # name is a table unit_key knows, the values quoted above
        f"{source} where ({where} and ({keyed}{SOURCED_AT}) in (select {keyed}"  # noqa: S608
        f"arg_max({SOURCED_AT}, (latest, {SOURCED_AT})) from (select {keyed}{SOURCED_AT}, "
        f"max({SOURCED_AT if last_read else AS_AT_DATE}) as latest from {source} where {where} "
        "group by all) group by all))"
    )


def claim(
    con: duckdb.DuckDBPyConnection,
    name: str,
    sourced_at: datetime,
    /,
    **unit: str | tuple[str, ...],
) -> None:
    """Begin a landing of ``name`` in the open transaction: the only one meanwhile, once per run.

    DuckLake lets two transactions that only insert into one table both commit, whatever they
    read. After a delete, even of no rows, the commit fails (``duckdb.TransactionException``) if
    another transaction has inserted since this one began, whichever unit it landed: rerun the one
    that failed. The delete opens no data file and writes no delete file or snapshot change.

    A ``ValueError`` if the lake holds rows of this run (``sourced_at``) for the unit named, or for
    any of the units a tuple names, or in all of the table where none is: two landings of one run
    would read as one. The stamps of every other landing prune its files, so none of them need be
    on this machine.
    """
    con.execute(f"delete from {name} where false")  # noqa: S608
    if con.execute(
        f"from {name} where {SOURCED_AT} = ? and {_only(name, unit)} limit 1",
        [sourced_at],
    ).fetchall():
        units = [v if isinstance(v, str) else f"one of {len(v)}" for v in unit.values()]
        raise ValueError(
            f"{', '.join([name, *units])}: the run of {sourced_at:%Y-%m-%dT%H:%M:%SZ} "
            "has landed already"
        )


def tables(
    con: duckdb.DuckDBPyConnection, layer: LayerName, dataset: KnownDatasetName
) -> list[str]:
    """The table names in ``lake.<layer>.<dataset>``, sorted.

    Empty for a schema holding no table; ``duckdb.CatalogException`` where the schema does not
    exist (the lake is not migrated).

    DuckDB's catalog functions name only a schema's leaf and its immediate parent, so
    ``raw.bls.oews`` and ``data.bls.oews`` look alike there: the full path is rebuilt by walking
    ``parent_schema_oid`` from the lake's root schemas.
    """
    path = f"{layer}.{dataset}"
    found: list[tuple[str | None]] = con.execute(
        """
        with recursive s(oid, path) as (
            select oid, schema_name from duckdb_schemas()
            where database_name = 'lake' and parent_schema_oid is null
            union all
            select c.oid, s.path || '.' || c.schema_name
            from duckdb_schemas() c join s on c.parent_schema_oid = s.oid
            where c.database_name = 'lake'
        )
        select t.table_name
        from s left join duckdb_tables() t on t.schema_oid = s.oid and t.database_name = 'lake'
        where s.path = ?
        order by all
        """,
        [path],
    ).fetchall()
    if not found:
        raise duckdb.CatalogException(
            f"no schema lake.{path}: the lake is not migrated, run `incubate migrate`"
        )
    return [name for (name,) in found if name is not None]


@contextmanager
def open_lake(
    mode: Literal["read", "write"] = "read", *, target: str = LAKE
) -> Generator[duckdb.DuckDBPyConnection]:
    """A fresh in-memory DuckDB connection with the lake attached as ``lake``, closed on exit.

    ``"read"`` attaches it ``read_only``, so any write raises ``duckdb.Error``; ``target`` is for a
    test or another lake. ``lake`` is fixed, not a parameter: ``incubator/egg.sql`` and every
    migration spell ``lake.<layer>.<source>.<dataset>.<table>`` too.

    The session time zone is ``UTC``, so ``timestamp with time zone`` columns read back as
    ``Datetime("us", "UTC")`` whatever the machine's zone. Closing the connection rolls back any
    transaction still open on it. A lake that was never hatched fails here with a ``duckdb.Error``.

    ``ducklake_max_retry_count`` is 100 on every connection, not DuckLake's 10: concurrent writers
    of different tables contend on the catalog, and a commit that runs out of retries is lost.
    """
    with duckdb.connect(config={"TimeZone": "UTC"}) as con:
        con.execute(f"attach ? as lake (read_only {mode == 'read'})", [target])
        con.execute("set ducklake_max_retry_count = 100")
        yield con


@contextmanager
def transaction(con: duckdb.DuckDBPyConnection) -> Generator[duckdb.DuckDBPyConnection]:
    """``begin`` on ``con``, ``commit`` when the block finishes, ``rollback`` when it raises.

    Every statement in the block lands in the lake as one snapshot, or not at all: raise inside the
    block (a row count that does not match, a cast that fails deep in a registered Arrow stream)
    and nothing it wrote is kept, the exception propagating unchanged. The commit runs outside the
    rollback: a DuckLake commit that fails (another writer won) has already ended the transaction,
    so its ``duckdb.TransactionException`` propagates as is, nothing written.

    A dataset's writer uses ``dd_flock.staging.transaction``: this, unless staging is on.
    """
    con.begin()
    try:
        yield con
    except BaseException:
        con.rollback()
        raise
    con.commit()
