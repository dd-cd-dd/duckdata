"""``dd-scrape``: the cyclopts entrypoint over every data source.

``dd-scrape bls discover|fetch`` covers the BLS ``time.series`` databases (OEWS ``oe``; CES ``ce``
and ``sm``) as one source.
"""

import sys
from pathlib import Path
from typing import Annotated, Final

import polars as pl
from cyclopts import App, Parameter, validators
from loguru import logger

from dd_scrape import bls
from dd_scrape.bls import CACHE_ROOT, CE, OE, RAW, SM, BlsDatabase, Prefix, Run

app: Final = App(
    name="dd-scrape", help="Pull external data sources into raw/, one parquet per source file."
)
bls_app: Final = App(
    name="bls",
    help="BLS time.series flat files from download.bls.gov: oe (OEWS, annual), ce (CES national) "
    "and sm (CES state and metro), one parquet per BLS file, named after it.",
)
app.command(bls_app)

DATABASES: Final[dict[Prefix, BlsDatabase]] = {"oe": OE, "ce": CE, "sm": SM}
_FAILURES: Final = (OSError, pl.exceptions.PolarsError, ValueError)
"""What one file can fail with: HTTP and network (``niquests.exceptions.RequestException`` is an
``OSError``), disk, parse or cast, a name that is not a file of its database."""


@app.meta.default
def _launcher(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)], verbose: bool = False
) -> None:
    """Configure logging, then dispatch.

    Parameters
    ----------
    verbose
        Log at DEBUG (response status and headers) instead of INFO.
    """
    logger.remove()
    logger.add(
        sys.stderr,
        level="DEBUG" if verbose else "INFO",
        format="<green>{time:HH:mm:ss}</green> <level>{level: <8}</level> {name}: {message}",
    )
    app(tokens)


def database_of(name: str) -> BlsDatabase:
    """The database a file name belongs to (a table or ``<prefix>.data.*``), else ``ValueError``."""
    for db in DATABASES.values():
        if name in db.schemas or bls.is_data_file(name, db.prefix):
            return db
    tables: str = ", ".join(name for db in DATABASES.values() for name in db.schemas)
    raise ValueError(f"not a BLS file: expected one of {tables}, or <oe|ce|sm>.data.<name>")


def _check_name(_type: type[object], value: str) -> None:
    """Validate a file name for cyclopts: a bad one is a usage error, not a traceback."""
    database_of(value)


@bls_app.command(name="discover")
def discover(
    *, db: Annotated[tuple[Prefix, ...], Parameter(negative=())] = ("oe", "ce", "sm")
) -> None:
    """List the files in each database's directory.

    Prints one line per file: name, kind (table / data / doc / unknown), size, modified time.

    Parameters
    ----------
    db
        Which databases to list (repeat the flag for several).

    A failed listing is logged and the others still run; the exit status is 1 if any failed.
    """
    failed: list[str] = []
    for prefix in dict.fromkeys(db):
        try:
            for e in sorted(bls.discover(DATABASES[prefix]), key=lambda e: (e.kind, e.name)):
                print(f"{e.name:<45} {e.kind:<8} {e.size:>15,} B  {e.modified:%Y-%m-%d %H:%M %z}")
        except _FAILURES as e:
            logger.error("{} listing FAILED: {}: {}", prefix, type(e).__name__, e)
            failed.append(prefix)
    if failed:
        sys.exit(f"{len(failed)} of {len(dict.fromkeys(db))} listings failed: {', '.join(failed)}")


@bls_app.command(name="fetch")
def fetch(
    *names: Annotated[str, Parameter(validator=_check_name)],
    db: Annotated[tuple[Prefix, ...], Parameter(negative=())] = ("oe", "ce", "sm"),
    out: Path = RAW,
    cache: Path = CACHE_ROOT,
    from_existing: Annotated[
        Path | None, Parameter(validator=validators.Path(exists=True, file_okay=False))
    ] = None,
) -> None:
    """Download each file into a new CACHE/bls_TIMESTAMP/ and convert it to OUT/NAME.parquet.

    Files are fetched sequentially; every parquet row is stamped with that timestamp in
    dd_extracted_at and the server's Last-Modified in dd_src_modified_at.

    Parameters
    ----------
    names
        BLS file names: a fixed table (oe.series, ce.industry, sm.area, ...) or any oe.data.* /
        ce.data.* / sm.data.* file as `bls discover` lists it; each goes to its own database.
        Defaults to every fixed table plus the All* data file (oe.data.1.AllData,
        ce.data.0.AllCESSeries, sm.data.1.AllData) of each database in --db; every other data file
        is a subset of its All* file. A data file is validated by name pattern only, so a misspelt
        one fails at fetch time with HTTP 404.
    db
        Databases whose defaults to fetch when no names are given (repeat the flag for several).
    out
        Directory for the parquet files.
    cache
        Where run directories go: this run's raw files land in CACHE/bls_TIMESTAMP/, each named
        NAME_STAMP after its Last-Modified (untrusted data: only polars reads it).
    from_existing
        An earlier run directory (e.g. .cache/bls_20261014T123000Z) to download conditionally
        against: a file whose newest copy there the server reports unchanged is converted from that
        copy instead of downloaded again. A file with no copy there, or every file when this is not
        given, is downloaded unconditionally.

    A failed file (HTTP, network, parse) is logged and skipped; the exit status is 1 if any failed.
    """
    todo: list[tuple[BlsDatabase, str]] = (
        [(database_of(n), n) for n in names]
        if names
        else [(DATABASES[p], n) for p in dict.fromkeys(db) for n in DATABASES[p].defaults]
    )
    run: Run = Run.start(cache)
    failed: list[str] = []
    for database, name in todo:
        try:
            r: bls.FetchResult = bls.fetch(database, name, run=run, out=out, from_run=from_existing)
            print(
                f"{r.name:<45} {r.status:<13} {r.src_modified_at:%Y-%m-%dT%H:%M:%SZ} "
                f"{r.bytes:>15,} B {r.rows:>12,} rows -> {r.parquet}"
            )
        except _FAILURES as e:
            logger.error("{} FAILED: {}: {}", name, type(e).__name__, e)
            failed.append(name)
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")


def main() -> None:
    """The ``dd-scrape`` console script."""
    app.meta()
