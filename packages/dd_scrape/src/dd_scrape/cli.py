"""``dd-scrape``: the cyclopts entrypoint over every data source."""

import sys
import zipfile
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Annotated, Final, NamedTuple, TypedDict

import attrs
import duckdb
import polars as pl
from cyclopts import App, Parameter, Token
from loguru import logger

from dd_scrape import hmda
from dd_scrape.bls import (
    CACHE_ROOT,
    CE,
    OE,
    SM,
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
    help="Pull external data into the lake's raw schemas, typed close to how it is published: BLS "
    "flat files (bls) into lake.bls.raw, HMDA national loan-level files (hmda) into lake.hmda.raw.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
)
bls_app: Final = App(
    name="bls",
    help="BLS flat files into lake.bls.raw: the time.series databases oe (OEWS), ce (CES national) "
    "and sm (CES state and metro), one table per file, and the QCEW CSVs (qcew, opt-in), one table "
    "per schema partitioned by filename.",
)
app.command(bls_app)
hmda_app: Final = App(
    name="hmda",
    help="HMDA national loan-level files (2018+ LAR and transmittal sheet, snapshot and dynamic) "
    "from files.ffiec.cfpb.gov into lake.hmda.raw: one table per kind (lar, ts), one filename "
    "partition per file.",
)
app.command(hmda_app)


class Dataset[A: FetchArgs](NamedTuple):
    """One database: its module's entry points, its args with ``dataset`` set."""

    discover: Callable[[], list[ListingEntry]]
    defaults: Callable[[], tuple[str, ...]]
    fetch: Callable[[Run, str, A], FetchResult]
    args: A

    def fetch_with(self, run: Run, name: str, shared: FetchArgs) -> FetchResult:
        """``fetch`` one file with the shared ``bls fetch`` flags: ``args`` evolved with them."""
        return self.fetch(run, name, attrs.evolve(self.args, force=shared.force))


type AnyDataset = Dataset[OewsArgs] | Dataset[CesArgs] | Dataset[QcewArgs]
"""A ``DATASETS`` row: each module's ``fetch`` takes its own args model, so the table is a union."""


class Datasets(TypedDict):
    """Every database by prefix (the keys are ``Prefix``), each typed by its own args model.

    So ``DATASETS["qcew"]`` is known to take ``QcewArgs`` while ``DATASETS[prefix]`` is an
    ``AnyDataset``.
    """

    oe: Dataset[OewsArgs]
    ce: Dataset[CesArgs]
    sm: Dataset[CesArgs]
    qcew: Dataset[QcewArgs]


DATASETS: Final[Datasets] = {
    "oe": Dataset(oews.discover, oews.defaults, oews.fetch, OewsArgs()),
    "ce": Dataset(
        partial(ces.discover, CE),
        partial(ces.defaults, CE),
        ces.fetch,
        CesArgs(dataset="ce"),
    ),
    "sm": Dataset(
        partial(ces.discover, SM),
        partial(ces.defaults, SM),
        ces.fetch,
        CesArgs(dataset="sm"),
    ),
    "qcew": Dataset(qcew.discover, qcew.defaults, qcew.fetch, QcewArgs()),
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


def quarters(_type: object, tokens: Sequence[Token]) -> tuple[qcew.Quarter, ...]:
    """``--quarter``'s cyclopts converter: each token a ``YYYY-Q<1-4>``, else a usage error."""
    return tuple(qcew.Quarter.parse(token.value) for token in tokens)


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
    year: Annotated[tuple[int, ...], Parameter(metavar="YYYY", show_default=False)] = (),
    quarter: Annotated[
        tuple[qcew.Quarter, ...],
        Parameter(converter=quarters, n_tokens=1, metavar="YYYY-Qn", show_default=False),
    ] = (),
    cache: Path = CACHE_ROOT,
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
    year
        Fetch only this year of qcew: its data files the download page lists
        (qcew.YYYY_annual_singlefile then qcew.YYYY_qtrly_singlefile; the current year has no
        annual until its Q4 lands), each replacing its own rows as usual. Repeat for several
        years. Instead of names and --db, not with names.
    quarter
        Fetch only this quarter of qcew, YYYY-Q1 .. YYYY-Q4. BLS publishes no file smaller than the
        year's qcew.YYYY_qtrly_singlefile, so that zip is downloaded whole, but only the quarter's
        rows are compared with the lake, sunk and replaced; the file's other quarters keep their
        rows. A quarter the file has no rows of yet fails. Repeat for several quarters. Instead
        of names and --db, not with names.
    cache
        Where run directories go: this run's raw files land gzipped in CACHE/bls_TIMESTAMP/, each
        named after its Last-Modified.
    """
    todo: list[tuple[AnyDataset, str]] = []
    try:
        if names and (year or quarter):
            raise ValueError(
                "--year and --quarter choose the qcew files: give them or names, not both"
            )
        for y in dict.fromkeys(year):
            todo.extend((DATASETS["qcew"], n) for n in qcew.year_files(y))
        todo.extend(
            (DATASETS["qcew"]._replace(args=QcewArgs(qtr=q.qtr)), q.name)
            for q in dict.fromkeys(quarter)
        )
        defaults: list[str] = (
            []
            if year or quarter
            else [n for p in dict.fromkeys(db) for n in DATASETS[p].defaults()]
        )
        for name in names or defaults:
            match name.partition(".")[0]:  # each database rejects a name it does not have
                case "oe":
                    file_schema(OE, name)
                    todo.append((DATASETS["oe"], name))
                case "ce":
                    file_schema(CE, name)
                    todo.append((DATASETS["ce"], name))
                case "sm":
                    file_schema(SM, name)
                    todo.append((DATASETS["sm"], name))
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
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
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


@hmda_app.command(name="discover")
def hmda_discover(*, product: tuple[hmda.Product, ...] = hmda.PRODUCTS) -> None:
    """List every published HMDA file: name, size, Last-Modified.

    HEADs each product's TS and LAR zips from 2018 up to the first 404 (9 per product and kind
    today); never a GET. A product that fails is logged and the rest still run; the exit status is
    1 if any failed.

    Parameters
    ----------
    product
        Products to list; repeat for several.
    """
    products: list[hmda.Product] = list(dict.fromkeys(product))
    failed: list[str] = []
    for p in products:
        try:
            for e in hmda.discover((p,)):
                logger.info(f"{e.name:<25} {e.size:>15,} B  {e.modified:%Y-%m-%d %H:%M:%S %z}")
        except _FAILURES as e:
            logger.error(f"{p} listing: {e!r}")
            failed.append(p)
    if failed:
        sys.exit(f"{len(failed)} of {len(products)} listings failed: {', '.join(failed)}")


@hmda_app.command(name="fetch")
def hmda_fetch(
    *names: str,
    product: Annotated[tuple[hmda.Product, ...], Parameter(show_default=False)] = (),
    year: Annotated[tuple[int, ...], Parameter(metavar="YYYY", show_default=False)] = (),
    all_years: bool = False,
    cache: Path = hmda.CACHE_ROOT,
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
        products: tuple[hmda.Product, ...] = tuple(dict.fromkeys(product)) or hmda.DEFAULT_PRODUCTS
        if names:
            todo = list(names)
        elif year:
            todo = [
                hmda.HmdaFile(p, y, k).name
                for p in products
                for y in dict.fromkeys(year)
                for k in hmda.KINDS
            ]
        elif all_years:
            files: list[hmda.HmdaFile] = [
                hmda.HmdaFile.parse(e.name) for e in hmda.discover(products)
            ]
            todo = [
                f.name
                for f in sorted(
                    files,
                    key=lambda f: (products.index(f.product), f.year, hmda.KINDS.index(f.kind)),
                )
            ]
        else:
            todo = list(hmda.defaults(products))
        # one gate for every name, typed or built from --year: the grammar, before any run
        todo = list(dict.fromkeys(hmda.HmdaFile.parse(n).name for n in todo))
        if not todo:
            raise ValueError("no HMDA files selected: nothing is published for these products")
    except _FAILURES as e:
        sys.exit(str(e))
    run: hmda.Run = hmda.Run(datetime.now(UTC).replace(microsecond=0), cache)
    run.dir.mkdir(parents=True)  # no exist_ok: two runs in one second must not share a directory
    logger.info(f"run directory {run.dir}")
    failed: list[str] = []
    for name in todo:
        try:
            r: hmda.FetchResult = hmda.fetch(run, name, force=force)
            logger.info(
                f"{r.name:<25} {r.status:<10} {r.src_modified_at:%Y-%m-%dT%H:%M:%SZ} "
                f"{r.bytes:>15,} B {r.rows:>12,} rows -> {r.table}"
            )
        except _FAILURES as e:
            logger.error(f"{name}: {e!r}")
            failed.append(name)
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")
