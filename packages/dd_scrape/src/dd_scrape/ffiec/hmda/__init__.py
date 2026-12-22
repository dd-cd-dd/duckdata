"""The public surface of HMDA's national loan-level files into ``lake.raw.ffiec.hmda``.

The 2018+ LAR and TS of the snapshot and dynamic products.

Self-contained: its own session, retry and sink; nothing from ``dd_scrape.bls`` (the run model,
``Run``, ``RawFile`` and ``FetchResult``, is ``dd_scrape._run``'s, re-exported here).
See ``docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md``.

``app`` is the ``dd-scrape ffiec hmda`` cyclopts sub-app (``discover`` | ``fetch``), which
``dd_scrape.ffiec`` registers on its own; its commands are ``hmda_discover`` and ``hmda_fetch``
here, the plain names being the functions they call. As in ``dd_scrape.bls``, a command ``print``s
what it returns, one record per line on stdout (a listing entry, a fetched file); progress and
failures are loguru's, on stderr.
"""

import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Final

import duckdb
import polars as pl
from loguru import logger

from dd_scrape._run import CACHE_ROOT, RUN_STAMP, FetchResult, RawFile, Run
from dd_scrape.ffiec.hmda._files import (
    BASE,
    FIRST_YEAR,
    KINDS,
    PRODUCTS,
    SESSION,
    HmdaFile,
    ListingEntry,
    discover,
    download,
    head,
)
from dd_scrape.ffiec.hmda._lake import (
    fetch,
    held_uploads,
    sink_file,
)
from dd_scrape.ffiec.hmda._schemas import (
    COLUMNS,
    FILENAME,
    LAR_2018_COLUMNS,
    LAR_COLUMNS,
    SCHEMAS,
    TS_COLUMNS,
    Kind,
    Product,
)
from duckify import App, Parameter

__all__ = [
    "BASE",
    "CACHE_ROOT",
    "COLUMNS",
    "FILENAME",
    "FIRST_YEAR",
    "KINDS",
    "LAR_2018_COLUMNS",
    "LAR_COLUMNS",
    "PRODUCTS",
    "RUN_STAMP",
    "SCHEMAS",
    "SESSION",
    "TS_COLUMNS",
    "FetchResult",
    "HmdaFile",
    "Kind",
    "ListingEntry",
    "Product",
    "RawFile",
    "Run",
    "app",
    "discover",
    "download",
    "fetch",
    "head",
    "held_uploads",
    "sink_file",
]

app: Final = App(
    name="hmda",
    help="HMDA national loan-level files (2018+ LAR and transmittal sheet, snapshot and dynamic) "
    "from files.ffiec.cfpb.gov into lake.raw.ffiec.hmda: one table per kind (lar, ts), one "
    "filename partition per file.",
)
_FAILURES: Final = (
    OSError,
    pl.exceptions.PolarsError,
    ValueError,
    duckdb.Error,
    zipfile.BadZipFile,
)
"""What one file or listing can fail with and the run still goes on: HTTP and network
(``niquests.exceptions.RequestException`` is an ``OSError``), disk, parse or cast, a name outside
the grammar or a missing header, a corrupt zip, or the lake refusing the write (``duckdb.Error``).
The same set as ``dd_scrape.bls``'s, kept here so this package stays self-contained."""


@app.command(name="discover")
def hmda_discover(*, product: tuple[Product, ...] = PRODUCTS) -> None:
    """List every published HMDA file: name, size, Last-Modified.

    HEADs each product's TS and LAR zips year by year from 2018 up to the first year with neither
    (18 per product today), printing each file on stdout as it is found, one per line; never a GET.
    A product that fails is logged (stderr) and the rest still run; the exit status is 1 if any
    failed.

    Parameters
    ----------
    product
        Products to list; repeat for several.
    """
    products: list[Product] = list(dict.fromkeys(product))
    failed: list[str] = []
    for p in products:
        try:
            for e in discover((p,)):
                print(
                    f"{e.name:<25} {e.size:>15,} B  {e.modified:%Y-%m-%d %H:%M:%S %z}", flush=True
                )
        except _FAILURES as e:
            logger.error(f"{p} listing: {e!r}")
            failed.append(p)
    if failed:
        sys.exit(f"{len(failed)} of {len(products)} listings failed: {', '.join(failed)}")


@app.command(name="fetch")
def hmda_fetch(
    *names: str,
    product: Annotated[tuple[Product, ...], Parameter(show_default=False)] = (),
    year: Annotated[tuple[int, ...], Parameter(metavar="YYYY", show_default=False)] = (),
    cache: Path = CACHE_ROOT,
    force: bool = False,
) -> None:
    """Download HMDA files into a new run directory and sink each into lake.raw.ffiec.hmda.

    With no names and no options this fetches EVERYTHING published: every year from 2018 of both
    products, TS and LAR (today 2018-2025: 32 zips, ~15.4 GB, ~275 million LAR rows). Narrow it
    with --product and --year, or name the files.

    Each file lands in its own filename partition of lake.raw.ffiec.hmda.lar or
    lake.raw.ffiec.hmda.ts, beside the uploads of it the partition holds (nothing is deleted;
    readers take the current upload: the latest dd_as_at_date, then the latest dd_sourced_at),
    every row stamped with three lineage columns: dd_effective_date
    (March 1 of the year after the file's activity year, the filing deadline, the same for
    snapshot and dynamic), dd_as_at_date (the zip's Last-Modified) and dd_sourced_at (this run's
    start). Within a year the TS (~200 KB) goes before the LAR (0.6-1.5 GB zipped).

    A file whose partition already holds an upload with the Last-Modified served now is unchanged:
    one HEAD, no download, no sink (--force downloads and lands it anyway, a second copy that
    readers then take). Each file is one line on stdout as it lands
    (name, downloaded | unchanged, Last-Modified, bytes, rows, table); the run directory and each
    request are logged (stderr). A file that fails (HTTP, network, zip, parse, lake) is logged and
    skipped; the exit status is 1 if any failed.

    Run from the repo root: the lake is ducklake:postgres: with its data under
    duckdata/, migrated through V6 (`incubate init && incubate migrate`).

    Parameters
    ----------
    names
        Files as `ffiec hmda discover` lists them, `hmda.<snapshot|dynamic>_<year>_<lar|ts>`,
        from 2018; a name outside that grammar is a usage error before any request. Not with
        --product or --year. Default: every published file (found as `ffiec hmda discover` finds
        them) that --product and --year let through.
    product
        Only this product: snapshot (frozen, the yearly published dataset) or dynamic (rebuilt
        weekly for the latest years). Default: both, ~7.7 GB of zips each.
    year
        Only this year's files; repeat for several. Default: every published year.
    cache
        Where run directories go: this run's files land gzipped in
        CACHE/raw/ffiec/hmda/TIMESTAMP/ (TIMESTAMP is this run's start, the rows'
        dd_sourced_at), each named after its Last-Modified.
    force
        Download and sink even when the lake already holds the file's rows from the upload served
        now (without it such a file is unchanged: one HEAD, no download, no sink). The copy lands
        beside the one held, with the same dd_as_at_date and this run's dd_sourced_at.
    """
    try:
        if names and (product or year):
            raise ValueError(
                "names choose their own product and year: not with --product or --year"
            )
        todo: list[str] = list(dict.fromkeys(HmdaFile.parse(n).name for n in names)) or [
            e.name
            for e in discover(product or PRODUCTS)
            if not year or HmdaFile.parse(e.name).year in year
        ]
        if not todo:
            raise ValueError("no HMDA files selected: nothing is published for --product/--year")
    except _FAILURES as e:
        sys.exit(str(e))
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    run_dir: Path = run.dir("ffiec.hmda")
    run_dir.mkdir(parents=True)  # no exist_ok: two runs in one second must not share a directory
    logger.info(f"run directory {run_dir}")
    failed: list[str] = []
    for name in todo:
        try:
            r: FetchResult = fetch(run, name, force=force)
            print(
                f"{r.name:<25} {r.status:<10} {r.as_at:%Y-%m-%dT%H:%M:%SZ} "
                f"{r.bytes:>15,} B {r.rows:>12,} rows -> {r.table}",
                flush=True,
            )
        except _FAILURES as e:
            logger.error(f"{name}: {e!r}")
            failed.append(name)
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")
