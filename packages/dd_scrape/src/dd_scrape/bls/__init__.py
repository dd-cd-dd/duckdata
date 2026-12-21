"""The public surface of BLS flat files (``time.series`` OEWS and CES; QCEW) into ``lake.raw.bls``.

Each database code has its own schema there (``BLS_DATASETS``: ``oe`` -> ``oews``, ``ce`` ->
``ces``, ``sm`` -> ``sae``, ``qcew`` -> ``qcew``). OEWS history (the yearly ``oe.oesm<YY>all``
workbooks) is part of ``oe``.

``app`` is the ``dd-scrape bls`` cyclopts sub-app (``discover`` | ``fetch``) over ``DATASETS``,
which ``dd_scrape.cli`` registers. Its commands ``print`` what they return, one record per line on
stdout (a listing entry, a fetched file); progress and failures are loguru's, on stderr.
"""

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
from loguru import logger

from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import CACHE_ROOT, RUN_STAMP, FetchResult, RawFile, Run
from dd_scrape.bls import _ces as ces
from dd_scrape.bls import _oews as oews
from dd_scrape.bls import _qcew as qcew
from dd_scrape.bls._ces import CE, SM
from dd_scrape.bls._common import (
    BLS_DATASETS,
    CesArgs,
    FetchArgs,
    ListingEntry,
    OewsArgs,
    QcewArgs,
    Qtr,
    bls_dataset,
    bls_table,
    effective_date,
    file_schema,
    file_url,
    is_data_file,
    raw_table_uploads,
    served_modified,
    sink_raw_table,
    store_raw,
    table_uploads,
)
from dd_scrape.bls._oews import OE
from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase, Prefix
from duckify import App, Parameter, Token

__all__ = [
    "BLS_DATASETS",
    "CACHE_ROOT",
    "CE",
    "DATASETS",
    "DATA_SCHEMA",
    "LINEAGE_SCHEMA",
    "OE",
    "RUN_STAMP",
    "SM",
    "AnyDataset",
    "BlsDatabase",
    "CesArgs",
    "Dataset",
    "Datasets",
    "FetchArgs",
    "FetchResult",
    "ListingEntry",
    "OewsArgs",
    "Prefix",
    "QcewArgs",
    "Qtr",
    "RawFile",
    "Run",
    "app",
    "bls_dataset",
    "bls_table",
    "ces",
    "effective_date",
    "file_schema",
    "file_url",
    "is_data_file",
    "oews",
    "qcew",
    "raw_table_uploads",
    "served_modified",
    "sink_raw_table",
    "stamp",
    "store_raw",
    "table_uploads",
]

app: Final = App(
    name="bls",
    help="BLS flat files into lake.raw.bls: the time.series databases oe (OEWS, into "
    "lake.raw.bls.oews), ce (CES national, lake.raw.bls.ces) and sm (CES state and metro, "
    "lake.raw.bls.sae) and the yearly OEWS history workbooks (oe.oesmYYall, May 2011 on), one "
    "table per file, and the QCEW CSVs (qcew, opt-in, lake.raw.bls.qcew), one table per schema "
    "partitioned by filename.",
)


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
"""What one file or listing can fail with and the run still goes on: HTTP and network
(``niquests.exceptions.RequestException`` is an ``OSError``), disk, parse or cast, a missing
header or an unexpected column, a corrupt zip (qcew), or the lake refusing the write
(``duckdb.Error``)."""


def quarters(_type: object, tokens: Sequence[Token]) -> tuple[qcew.Quarter, ...]:
    """``--quarter``'s cyclopts converter: each token a ``YYYY-Q<1-4>``, else a usage error."""
    return tuple(qcew.Quarter.parse(token.value) for token in tokens)


@app.command(name="discover")
def discover(*, db: tuple[Prefix, ...] = ("oe", "ce", "sm")) -> None:
    """List each database's files: name, kind (table / data / doc / unknown), size, modified.

    oe, ce and sm list their time.series directory; oe then the history workbooks its tables page
    links and qcew the links of its download page, both sized by one HEAD per file. One line per
    file on stdout; a listing that fails is logged (stderr) and the
    rest still run; the exit status is 1 if any failed.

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
                print(
                    f"{e.name:<45} {e.kind:<8} {e.size:>15,} B  {e.modified:%Y-%m-%d %H:%M %z}",
                    flush=True,
                )
        except _FAILURES as e:
            logger.error(f"{prefix} listing: {e!r}")
            failed.append(prefix)
    if failed:
        sys.exit(f"{len(failed)} of {len(prefixes)} listings failed: {', '.join(failed)}")


@app.command(name="fetch")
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
    """Download files into a CACHE/raw/bls/DATASET/TIMESTAMP/ run and sink each into lake.raw.bls.

    Files are fetched one at a time. Each database has its own schema: oe -> lake.raw.bls.oews, ce
    -> lake.raw.bls.ces, sm -> lake.raw.bls.sae, qcew -> lake.raw.bls.qcew. An oe, ce or sm file
    lands in its own table, named by the file name after its first dot (oe.data.1.AllData ->
    lake.raw.bls.oews.data_1_alldata; an OEWS history workbook, every cell as text, oe.oesm19all
    -> lake.raw.bls.oews.oesm19all); a qcew file lands in the table its schema shares
    (qcew.2024_qtrly_singlefile -> lake.raw.bls.qcew.qtrly_singlefile, partitioned by
    filename). Nothing is deleted: a new upload of a file lands beside the ones the table holds,
    and readers take the current one (the latest dd_as_at_date, then the latest dd_sourced_at;
    duckdata.current). Every row ends with three lineage columns, never null:
    dd_effective_date, the first day of the month BLS schedules the row's first release in (a CES
    month the month after, an OEWS May the next April, a QCEW quarter five to six months after it
    ends; the date of the file's Last-Modified for a file with no period, such as a code list);
    dd_as_at_date, the file's Last-Modified; and dd_sourced_at, the run's start. A file the lake
    already holds an upload of with the Last-Modified BLS serves now is unchanged: one HEAD, no
    download, no sink (--force downloads and lands it anyway, a second copy of that upload that
    readers then take), so a rerun after a run that died fetches only what the lake lacks. A run
    lands a file at most once, so a name given twice is fetched once. Each file is one line on
    stdout as it lands (name, downloaded | unchanged, its dd_as_at_date, bytes, rows, table); the
    run directories and each request are logged (stderr). A file that fails (HTTP, network, parse,
    lake) is logged and skipped; the exit status is 1 if any failed.

    Run from the repo root: the lake is ducklake:postgres: with its data under
    duckdata/, and must already be migrated (`incubate init && incubate migrate`): V1 creates
    lake.raw.bls, V2 to V4 the oews, ces and sae schemas, V5 the qcew schema and its tables.

    Parameters
    ----------
    names
        BLS files as `bls discover` lists them: a fixed table (oe.series, ce.industry, sm.area,
        qcew.area_titles, ...) or a data file (`oe.data.*`, `oe.oesmYYall`, `ce.data.*`,
        `sm.data.*`, `qcew.<year>_{qtrly,annual}_singlefile`). Each goes to the database its
        prefix names (the text before the first dot), and a name that database does not have (not
        one of its tables, not shaped as one of its data files) is a usage error before any run
        starts; a data file of the right shape that BLS does not serve is an HTTP 404 (a 301 for a
        history workbook). Default: every database in --db at its defaults, its fixed tables plus
        its `All*` data file (for oe, also every history workbook its tables page links, ~1.1 GB
        of zips; for qcew, every yearly file its page lists).
    db
        Databases to fetch at their defaults when no names are given; repeat for several. qcew is
        opt-in: --db qcew (~11 GB zipped, ~76 GB of CSV).
    year
        Fetch only this year of qcew: its data files the download page lists
        (qcew.YYYY_annual_singlefile then qcew.YYYY_qtrly_singlefile; the current year has no
        annual until its Q4 lands), each landed as usual. Repeat for several years. Instead of
        names and --db, not with names.
    quarter
        Fetch only this quarter of qcew, YYYY-Q1 .. YYYY-Q4. BLS publishes no file smaller than the
        year's qcew.YYYY_qtrly_singlefile, so that zip is downloaded whole, but only the quarter's
        rows are compared with the lake and landed; the file's other quarters stay at the uploads
        the lake holds, and those it holds no row of are landed too. A quarter the file has no
        rows of yet fails. Repeat for several quarters. Instead of names and --db, not with names.
    cache
        Where run directories go: this run's raw files land gzipped in
        CACHE/raw/bls/DATASET/TIMESTAMP/ (DATASET is oews, ces, sae or qcew, mirroring the lake
        schema the file feeds; TIMESTAMP is the run's start, dd_sourced_at, shared by every
        dataset of the run), each named after its Last-Modified (dd_as_at_date).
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
        # only a bare fetch reads the defaults: oe's and qcew's each cost a page read
        for name in dict.fromkeys(
            names
            or (
                []
                if year or quarter
                else [n for p in dict.fromkeys(db) for n in DATASETS[p].defaults()]
            )
        ):  # once each: a run lands a file at most once
            match name.partition(".")[0]:  # each database rejects a name it does not have
                case "oe":
                    oews.file_schema(name)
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
                case _:
                    bls_dataset(name)  # its ValueError: not a database prefix
    except _FAILURES as e:
        sys.exit(str(e))
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    for d in dict.fromkeys(bls_dataset(name) for _, name in todo):
        # no exist_ok: two runs of one dataset in one second must not share a directory
        run.dir(d).mkdir(parents=True)
        logger.info(f"run directory {run.dir(d)}")
    failed: list[str] = []
    for dataset, name in todo:
        try:
            r: FetchResult = dataset.fetch_with(run, name, args)
            print(
                f"{r.name:<45} {r.status:<10} {r.as_at:%Y-%m-%dT%H:%M:%SZ} "
                f"{r.bytes:>15,} B {r.rows:>12,} rows -> {r.table}",
                flush=True,
            )
        except _FAILURES as e:
            logger.error(f"{name}: {e!r}")
            failed.append(name)
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")
