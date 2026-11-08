"""``dd-scrape``: the cyclopts entrypoint over every data source.

``dd-scrape bls discover|fetch`` covers the BLS flat files as one source: the ``time.series``
databases (OEWS ``oe``; CES ``ce`` and ``sm``) and the QCEW CSV files (``qcew``). Each command
dispatches by prefix through ``DATASETS`` to the dataset module that owns the database
(``bls.oews``, ``bls.ces``, ``bls.qcew``); the ``fetch`` flags land in one ``bls.FetchArgs``.
"""

import sys
import zipfile
from collections.abc import Callable, Mapping
from functools import partial
from typing import Annotated, Final, Literal, NamedTuple

import duckdb
import polars as pl
from cyclopts import App, Parameter
from loguru import logger

from dd_scrape.bls import (
    CE,
    OE,
    QCEW,
    SM,
    BlsDatabase,
    CesArgs,
    FetchArgs,
    FetchResult,
    ListingEntry,
    OewsArgs,
    Prefix,
    QcewArgs,
    Run,
    ces,
    is_data_file,
    oews,
    qcew,
    start_run,
)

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


class Dataset(NamedTuple):
    """One BLS database as the CLI drives it: its descriptor and its module's entry points.

    ``ces`` serves two databases, so its functions take the descriptor; ``partial`` binds it.
    """

    db: BlsDatabase
    discover: Callable[[], list[ListingEntry]]
    defaults: Callable[[], tuple[str, ...]]
    fetch: Callable[[Run, str, FetchArgs], FetchResult]


def _fetch_oe(run: Run, name: str, args: FetchArgs) -> FetchResult:
    return oews.fetch(run, name, OewsArgs(cache=args.cache, from_existing=args.from_existing))


def _fetch_ces(db: Literal["ce", "sm"], run: Run, name: str, args: FetchArgs) -> FetchResult:
    return ces.fetch(
        run, name, CesArgs(cache=args.cache, from_existing=args.from_existing, dataset=db)
    )


def _fetch_qcew(run: Run, name: str, args: FetchArgs) -> FetchResult:
    return qcew.fetch(run, name, QcewArgs(cache=args.cache, from_existing=args.from_existing))


DATASETS: Final[Mapping[Prefix, Dataset]] = {
    "oe": Dataset(OE, oews.discover, oews.defaults, _fetch_oe),
    "ce": Dataset(
        CE, partial(ces.discover, CE), partial(ces.defaults, CE), partial(_fetch_ces, "ce")
    ),
    "sm": Dataset(
        SM, partial(ces.discover, SM), partial(ces.defaults, SM), partial(_fetch_ces, "sm")
    ),
    "qcew": Dataset(QCEW, qcew.discover, qcew.defaults, _fetch_qcew),
}
"""Every database by prefix, in the order a bare ``fetch`` or ``discover`` runs them."""
NO_FETCH_ARGS: Final[FetchArgs] = FetchArgs()
"""The ``fetch`` flag group when no flag is given: every default applies."""
_FAILURES: Final = (
    OSError,
    pl.exceptions.PolarsError,
    ValueError,
    duckdb.Error,
    zipfile.BadZipFile,
)
"""What one file can fail with and the run still goes on: HTTP and network
(``niquests.exceptions.RequestException`` is an ``OSError``), disk, parse or cast, a missing
header or an unexpected column, a corrupt zip (qcew), or the lake refusing the write
(``duckdb.Error``)."""


def dataset_of_file(name: str) -> Dataset:
    """The dataset a file name belongs to (a table or a data file), else ``ValueError``."""
    for dataset in DATASETS.values():
        if name in dataset.db.schemas or is_data_file(name, dataset.db):
            return dataset
    tables: str = ", ".join(name for d in DATASETS.values() for name in d.db.schemas)
    patterns: str = " | ".join(p for d in DATASETS.values() for p in d.db.data)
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
            for e in sorted(DATASETS[prefix].discover(), key=lambda e: (e.kind, e.name)):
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
    args: Annotated[FetchArgs, Parameter(name="*")] = NO_FETCH_ARGS,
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

    --cache and --from-existing are the fields of FetchArgs; see their help. A failed file (HTTP,
    network, parse, lake) is logged and skipped; the exit status is 1 if any failed.
    """
    try:
        todo: list[tuple[Dataset, str]] = [
            (dataset_of_file(n), n)
            for n in names or [n for p in dict.fromkeys(db) for n in DATASETS[p].defaults()]
        ]
    except _FAILURES as e:
        sys.exit(str(e))
    if (from_existing := args.from_existing) is not None and not from_existing.is_dir():
        sys.exit(f"--from-existing {from_existing}: not a directory")
    run: Run = start_run(args.cache)
    failed: list[str] = []
    for dataset, name in todo:
        try:
            r: FetchResult = dataset.fetch(run, name, args)
            logger.info(
                f"{r.name:<45} {r.status:<13} {r.src_modified_at:%Y-%m-%dT%H:%M:%SZ} "
                f"{r.bytes:>15,} B {r.rows:>12,} rows -> {r.table}"
            )
        except _FAILURES as e:
            logger.error(f"{name}: {e!r}")
            failed.append(name)
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")
