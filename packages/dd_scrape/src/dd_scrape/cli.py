"""``dd-scrape``: the cyclopts entrypoint over every data source.

``dd-scrape bls discover|fetch`` covers the BLS flat files as one source: the ``time.series``
databases (OEWS ``oe``; CES ``ce`` and ``sm``) and the QCEW CSV files (``qcew``). Each command
dispatches by prefix through ``DATASETS`` to the dataset module that owns the database
(``bls.oews``, ``bls.ces``, ``bls.qcew``). The ``fetch`` flags are the fields of ``bls.FetchArgs``,
a cyclopts user class flattened by ``Parameter(name="*")``; each ``Dataset`` row carries its
module's own args model with ``dataset`` set, and ``Dataset.fetch_with`` evolves that with the
shared flags before calling the module's ``fetch``.
"""

import sys
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from functools import partial
from typing import Final, NamedTuple

import attrs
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
    file_schema,
    oews,
    qcew,
)

app: Final = App(
    name="dd-scrape",
    help="Pull external data into the lake's raw schemas, typed exactly as published.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
)
bls_app: Final = App(
    name="bls",
    help="BLS flat files into lake.bls.raw: the time.series databases oe (OEWS), ce (CES national) "
    "and sm (CES state and metro), one table per file, and the QCEW CSVs (qcew, opt-in), one table "
    "per schema partitioned by filename.",
)
app.command(bls_app)


class Dataset[A: FetchArgs](NamedTuple):
    """One BLS database as the CLI drives it: its descriptor, its module's entry points, its args.

    ``args`` is the module's own args model (``OewsArgs``, ``CesArgs``, ``QcewArgs``) with
    ``dataset`` set and every shared field at its default; ``fetch`` is the module function that
    reads it. ``ces`` serves two databases, so its ``discover`` and ``defaults`` take the
    descriptor (``partial`` binds it) and its ``fetch`` reads ``args.dataset``.
    """

    db: BlsDatabase
    discover: Callable[[], list[ListingEntry]]
    defaults: Callable[[], tuple[str, ...]]
    fetch: Callable[[Run, str, A], FetchResult]
    args: A

    def fetch_with(self, run: Run, name: str, shared: FetchArgs) -> FetchResult:
        """``fetch`` one file with the shared ``bls fetch`` flags: ``args`` evolved with them."""
        return self.fetch(
            run, name, attrs.evolve(self.args, cache=shared.cache, force=shared.force)
        )


type AnyDataset = Dataset[OewsArgs] | Dataset[CesArgs] | Dataset[QcewArgs]
"""A ``DATASETS`` row: each module's ``fetch`` takes its own args model, so the table is a union."""
DATASETS: Final[Mapping[Prefix, AnyDataset]] = {
    "oe": Dataset(OE, oews.discover, oews.defaults, oews.fetch, OewsArgs()),
    "ce": Dataset(
        CE,
        partial(ces.discover, CE),
        partial(ces.defaults, CE),
        ces.fetch,
        CesArgs(dataset="ce"),
    ),
    "sm": Dataset(
        SM,
        partial(ces.discover, SM),
        partial(ces.defaults, SM),
        ces.fetch,
        CesArgs(dataset="sm"),
    ),
    "qcew": Dataset(QCEW, qcew.discover, qcew.defaults, qcew.fetch, QcewArgs()),
}
"""Every database by prefix, in the order a bare ``fetch`` or ``discover`` runs them."""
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


@bls_app.command(name="discover")
def discover(*, db: tuple[Prefix, ...] = ("oe", "ce", "sm")) -> None:
    """List each database's files: name, kind (table / data / doc / unknown), size, modified.

    oe, ce and sm list their time.series directory; qcew the links of its download page, sized by
    one HEAD per file. A listing that fails is logged and the rest still run; the exit status is 1
    if any failed.

    Parameters
    ----------
    db
        Databases to list; repeat for several. qcew is opt-in: --db qcew.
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
    args: FetchArgs = FetchArgs(),
) -> None:
    """Download files into a new CACHE/bls_TIMESTAMP/ run and sink each into lake.bls.raw.

    Files are fetched one at a time. An oe, ce or sm file replaces its own table
    (oe.data.1.AllData -> lake.bls.raw.oe_data_1_alldata); a qcew file replaces its own rows of the
    table its schema shares (qcew.2024_qtrly_singlefile -> lake.bls.raw.qcew_qtrly_singlefile,
    partitioned by filename). Every row is stamped with the run's start (dd_extracted_at) and the
    file's Last-Modified (dd_src_modified_at). A file whose rows in the lake already carry the
    Last-Modified BLS serves now is unchanged: one HEAD, no download, no sink (--force downloads
    it anyway), so a rerun after a run that died fetches only what the lake lacks. A file that
    fails (HTTP, network, parse, lake) is logged and skipped; the exit status is 1 if any failed.

    Run from the repo root: the lake is ducklake:sqlite:duckdata/catalog.sqlite with its data under
    duckdata/, and must already be migrated (`incubate init && incubate migrate`): V1 creates the
    bls.raw schema, V4 the qcew tables.

    Parameters
    ----------
    names
        BLS files as `bls discover` lists them: a fixed table (oe.series, ce.industry, sm.area,
        qcew.area_titles, ...) or a data file (`oe.data.*`, `ce.data.*`, `sm.data.*`,
        `qcew.<year>_{qtrly,annual}_singlefile`). Each goes to the database its prefix names (the
        text before the first dot), and a name that database does not have (not one of its tables,
        not shaped as one of its data files) is a usage error before any run starts; a data file
        of the right shape that BLS does not serve is an HTTP 404. Default: every database in --db
        at its defaults, its fixed tables plus its `All*` data file (for qcew, every yearly file its
        page lists).
    db
        Databases to fetch at their defaults when no names are given; repeat for several. qcew is
        opt-in: --db qcew (~11 GB zipped, ~76 GB of CSV).
    """
    todo: list[tuple[AnyDataset, str]] = []
    try:
        for name in names or [n for p in dict.fromkeys(db) for n in DATASETS[p].defaults()]:
            match name.partition(".")[0]:  # each database rejects a name it does not have
                case "oe" | "ce" | "sm" as prefix:
                    file_schema(DATASETS[prefix].db, name)
                    todo.append((DATASETS[prefix], name))
                case "qcew":
                    qcew.file_schema(name)
                    todo.append((DATASETS["qcew"], name))
                case other:
                    raise ValueError(
                        f"{name!r} is not a BLS file: {other!r} is not a database prefix "
                        f"({', '.join(DATASETS)})"
                    )
    except _FAILURES as e:
        sys.exit(str(e))
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), args.cache)
    run.dir.mkdir(parents=True)  # no exist_ok: two runs in one second must not share a directory
    logger.info(f"run directory {run.dir}")
    failed: list[str] = []
    for dataset, name in todo:
        try:
            r: FetchResult = dataset.fetch_with(run, name, args)
            logger.info(
                f"{r.name:<45} {r.status:<10} {r.src_modified_at:%Y-%m-%dT%H:%M:%SZ} "
                f"{r.bytes:>15,} B {r.rows:>12,} rows -> {r.table}"
            )
        except _FAILURES as e:
            logger.error(f"{name}: {e!r}")
            failed.append(name)
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")
