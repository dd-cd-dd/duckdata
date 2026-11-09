"""The public surface of HMDA's national loan-level files into ``hmda.raw``.

The 2018+ LAR and TS of the snapshot and dynamic products.

Self-contained: its own session, retry, run directory and sink; nothing from ``dd_scrape.bls``.
See ``docs/hmda-extraction-plan.md``.

``app`` is the ``dd-scrape hmda`` cyclopts sub-app (``discover`` | ``fetch``), which
``dd_scrape.cli`` registers; its commands are ``hmda_discover`` and ``hmda_fetch`` here, the
plain names being the functions they call.
"""

import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Final

import duckdb
import polars as pl
from cyclopts import App, Parameter
from loguru import logger

from dd_scrape.hmda._files import (
    BASE,
    CACHE_ROOT,
    DEFAULT_PRODUCTS,
    FIRST_YEAR,
    KINDS,
    PRODUCTS,
    SESSION,
    HmdaFile,
    ListingEntry,
    RawFile,
    Run,
    defaults,
    discover,
    download,
    head,
)
from dd_scrape.hmda._lake import (
    FetchResult,
    fetch,
    partition_modified,
    replace_file_partition,
)
from dd_scrape.hmda._schemas import (
    COLUMNS,
    EXTRACTED_AT,
    FILENAME,
    LAR_2018_COLUMNS,
    LAR_COLUMNS,
    SCHEMAS,
    SRC_MODIFIED_AT,
    TS_COLUMNS,
    Kind,
    Product,
)

__all__ = [
    "BASE",
    "CACHE_ROOT",
    "COLUMNS",
    "DEFAULT_PRODUCTS",
    "EXTRACTED_AT",
    "FILENAME",
    "FIRST_YEAR",
    "KINDS",
    "LAR_2018_COLUMNS",
    "LAR_COLUMNS",
    "PRODUCTS",
    "SCHEMAS",
    "SESSION",
    "SRC_MODIFIED_AT",
    "TS_COLUMNS",
    "FetchResult",
    "HmdaFile",
    "Kind",
    "ListingEntry",
    "Product",
    "RawFile",
    "Run",
    "app",
    "defaults",
    "discover",
    "download",
    "fetch",
    "head",
    "partition_modified",
    "replace_file_partition",
]

app: Final = App(
    name="hmda",
    help="HMDA national loan-level files (2018+ LAR and transmittal sheet, snapshot and dynamic) "
    "from files.ffiec.cfpb.gov into lake.hmda.raw: one table per kind (lar, ts), one filename "
    "partition per file.",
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

    HEADs each product's TS and LAR zips from 2018 up to the first 404 (9 per product and kind
    today); never a GET. A product that fails is logged and the rest still run; the exit status is
    1 if any failed.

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
                logger.info(f"{e.name:<25} {e.size:>15,} B  {e.modified:%Y-%m-%d %H:%M:%S %z}")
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
    all_years: bool = False,
    cache: Path = CACHE_ROOT,
    force: bool = False,
) -> None:
    """Download HMDA files into a new CACHE/hmda_TIMESTAMP/ run and sink each into lake.hmda.raw.

    Each file replaces its own filename partition of lake.hmda.raw.lar or lake.hmda.raw.ts, every
    row stamped with the run's start (dd_extracted_at) and the zip's Last-Modified
    (dd_src_modified_at). Within a year the TS (~200 KB) goes before the LAR (0.6-1.5 GB zipped).
    A file whose partition already carries the Last-Modified served now is unchanged: one HEAD, no
    download, no sink (--force downloads it anyway). A file that fails (HTTP, network, zip, parse,
    lake) is logged and skipped; the exit status is 1 if any failed.

    Run from the repo root: the lake is ducklake:sqlite:duckdata/catalog.sqlite with its data under
    duckdata/, migrated through V5 (`incubate init && incubate migrate`).

    Parameters
    ----------
    names
        Files as `hmda discover` lists them, `hmda.<snapshot|dynamic>_<year>_<lar|ts>`, from
        2018; a name outside that grammar is a usage error before any request. Not with
        --product, --year or --all-years. Default: the newest published year's TS and LAR of each
        --product (bare: the newest snapshot year only, ~0.74 GB today).
    product
        snapshot (default: frozen, the yearly published dataset) or dynamic (rebuilt weekly for the
        latest years); repeat for both. Not with names.
    year
        Fetch this year's TS and LAR of each --product; repeat for several. Not with --all-years.
    all_years
        Fetch every published year of each --product (HEADs from 2018 up to the first 404): the
        only way to pull them all, ~7.7 GB of zips per product.
    cache
        Where run directories go: this run's files land gzipped in CACHE/hmda_TIMESTAMP/, each
        named after its Last-Modified.
    force
        Download and sink even when the lake already holds the file's rows from the upload served
        now (without it such a file is unchanged: one HEAD, no download, no sink).
    """
    todo: list[str] = []
    try:
        if names and (product or year or all_years):
            raise ValueError(
                "names choose their own product and year: not with --product, --year or --all-years"
            )
        if year and all_years:
            raise ValueError("--year and --all-years: give one, not both")
        products: tuple[Product, ...] = tuple(dict.fromkeys(product)) or DEFAULT_PRODUCTS
        if names:
            todo = list(names)
        elif year:
            todo = [
                HmdaFile(p, y, k).name for p in products for y in dict.fromkeys(year) for k in KINDS
            ]
        elif all_years:
            files: list[HmdaFile] = [HmdaFile.parse(e.name) for e in discover(products)]
            todo = [
                f.name
                for f in sorted(
                    files,
                    key=lambda f: (products.index(f.product), f.year, KINDS.index(f.kind)),
                )
            ]
        else:
            todo = list(defaults(products))
        # one gate for every name, typed or built from --year: the grammar, before any run
        todo = list(dict.fromkeys(HmdaFile.parse(n).name for n in todo))
        if not todo:
            raise ValueError("no HMDA files selected: nothing is published for these products")
    except _FAILURES as e:
        sys.exit(str(e))
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    run.dir.mkdir(parents=True)  # no exist_ok: two runs in one second must not share a directory
    logger.info(f"run directory {run.dir}")
    failed: list[str] = []
    for name in todo:
        try:
            r: FetchResult = fetch(run, name, force=force)
            logger.info(
                f"{r.name:<25} {r.status:<10} {r.src_modified_at:%Y-%m-%dT%H:%M:%SZ} "
                f"{r.bytes:>15,} B {r.rows:>12,} rows -> {r.table}"
            )
        except _FAILURES as e:
            logger.error(f"{name}: {e!r}")
            failed.append(name)
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")
