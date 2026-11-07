"""``dd-scrape``: the cyclopts entrypoint over every data source.

``dd-scrape bls discover|fetch`` covers the BLS flat files as one source: the ``time.series``
databases (OEWS ``oe``; CES ``ce`` and ``sm``) and the QCEW CSV files (``qcew``).
"""

import sys
import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
from cyclopts import App
from loguru import logger

from dd_scrape import bls
from dd_scrape.bls import CACHE_ROOT, CE, OE, QCEW, SM, BlsDatabase, Prefix, Run

app: Final = App(
    name="dd-scrape", help="Pull external data sources into the lake, one table per source file."
)
bls_app: Final = App(
    name="bls",
    help="BLS flat files: the time.series databases oe (OEWS, annual), ce (CES national) and sm "
    "(CES state and metro), and qcew (QCEW, opt-in: data.bls.gov zipped CSVs, one table per "
    "yearly file), one lake.bls.raw table per BLS file, named after it.",
)
app.command(bls_app)

DATABASES: Final[Mapping[Prefix, BlsDatabase]] = {"oe": OE, "ce": CE, "sm": SM, "qcew": QCEW}
_FAILURES: Final = (
    OSError,
    pl.exceptions.PolarsError,
    ValueError,
    duckdb.Error,
    zipfile.BadZipFile,
)
"""What one file can fail with and the run still goes on: HTTP and network
(``niquests.exceptions.RequestException`` is an ``OSError``), disk, parse or cast, a missing
header or an unexpected column, a corrupt zip, or the lake refusing the write (``duckdb.Error``)."""


def database_of_file(name: str) -> BlsDatabase:
    """The database a file name belongs to (a table or a data file), else ``ValueError``."""
    for db in DATABASES.values():
        if name in db.schemas or bls.is_data_file(name, db):
            return db
    tables: str = ", ".join(name for db in DATABASES.values() for name in db.schemas)
    patterns: str = " | ".join(p for db in DATABASES.values() for p in db.data)
    raise ValueError(
        f"{name!r} is not a BLS file: expected one of {tables}, or a name matching {patterns}"
    )


@bls_app.command(name="discover")
def discover(*, db: tuple[Prefix, ...] = ("oe", "ce", "sm")) -> None:
    """List the files in each database's directory (qcew: its download page's links).

    Logs one line per file: name, kind (table / data / doc / unknown), size, modified time.

    Parameters
    ----------
    db
        Which databases to list (repeat the flag for several). qcew is opt-in: --db qcew (one HEAD
        per file, about 80 requests).

    A failed listing is logged and the others still run; the exit status is 1 if any failed.
    """
    prefixes: list[Prefix] = list(dict.fromkeys(db))
    failed: list[str] = []
    for prefix in prefixes:
        try:
            for e in sorted(bls.discover(DATABASES[prefix]), key=lambda e: (e.kind, e.name)):
                logger.info(
                    f"{e.name:<45} {e.kind:<8} {e.size:>15,} B  {e.modified:%Y-%m-%d %H:%M %z}"
                )
        except _FAILURES as e:
            logger.error(f"{prefix} listing: {e!r}")
            failed.append(prefix)
    if failed:
        sys.exit(f"{len(failed)} of {len(prefixes)} listings failed: {', '.join(failed)}")


@bls_app.command(name="fetch")
def fetch(
    *names: str,
    db: tuple[Prefix, ...] = ("oe", "ce", "sm"),
    cache: Path = CACHE_ROOT,
    from_existing: Path | None = None,
) -> None:
    """Download each file into a new CACHE/bls_TIMESTAMP/ and sink it into lake.bls.raw.

    Each file replaces its own table (oe.data.1.AllData -> lake.bls.raw.oe_data_1_alldata). Files
    are fetched sequentially; every row is stamped with that timestamp in
    dd_extracted_at and the server's Last-Modified in dd_src_modified_at.

    Run from the repo root: the lake is ducklake:sqlite:duckdata/catalog.sqlite with its data under
    duckdata/, both relative to the working directory, and must already hold the bls.raw schema
    (run `incubate init` and `incubate migrate` first). A replaced table's parquet files stay under
    duckdata/ as time-travel history until ducklake_expire_snapshots / ducklake_cleanup_old_files.

    Parameters
    ----------
    names
        BLS file names: a fixed table (`oe.series`, `ce.industry`, `sm.area`, `qcew.area_titles`
        and the other `qcew.*_titles`, ...) or any `oe.data.*` / `ce.data.*` / `sm.data.*` /
        `qcew.<year>_{qtrly,annual}_singlefile` file as `bls discover` lists it; each goes to its
        own database. Defaults to every fixed table plus the All* data file (oe.data.1.AllData,
        ce.data.0.AllCESSeries, sm.data.1.AllData) of each database in --db, every other data file
        being a subset of its All* file; for qcew, every yearly file its download page lists. A
        data file is validated by name pattern only, so a misspelt one fails at fetch time with
        HTTP 404.
    db
        Databases whose defaults to fetch when no names are given (repeat the flag for several).
        qcew is opt-in: --db qcew (78 files, ~11 GB zipped, ~76 GB of CSV).
    cache
        Where run directories go: this run's raw files land in CACHE/bls_TIMESTAMP/, each named
        NAME_STAMP.gz (gzipped) after its Last-Modified (untrusted data: only polars reads it).
    from_existing
        An earlier run directory (e.g. .cache/bls_20261014T123000Z) to download conditionally
        against: a file whose newest copy there the server reports unchanged is sunk from that
        copy instead of downloaded again. A file with no copy there, or every file when this is not
        given, is downloaded unconditionally.

    A failed file (HTTP, network, parse, lake) is logged and skipped; the exit status is 1 if any
    failed.
    """
    try:
        todo: list[tuple[BlsDatabase, str]] = [
            (database_of_file(n), n)
            for n in names or [n for p in dict.fromkeys(db) for n in bls.defaults(DATABASES[p])]
        ]
    except _FAILURES as e:
        sys.exit(str(e))
    if from_existing is not None and not from_existing.is_dir():
        sys.exit(f"--from-existing {from_existing}: not a directory")
    run: Run = bls.start_run(cache)
    failed: list[str] = []
    for database, name in todo:
        try:
            r: bls.FetchResult = bls.fetch(database, name, run=run, from_run=from_existing)
            logger.info(
                f"{r.name:<45} {r.status:<13} {r.src_modified_at:%Y-%m-%dT%H:%M:%SZ} "
                f"{r.bytes:>15,} B {r.rows:>12,} rows -> {r.table}"
            )
        except _FAILURES as e:
            logger.error(f"{name}: {e!r}")
            failed.append(name)
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")
