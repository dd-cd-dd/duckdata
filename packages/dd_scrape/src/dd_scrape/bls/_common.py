"""The primitives every BLS dataset module is built from: runs, the session, raw files, the sink.

Every BLS tabular file lands in the lake's ``bls.raw`` schema, typed exactly (``typed_file``: every
field read as a String, stripped, cast strictly to ``file_schema``, the two lineage columns
appended) and streamed in through the Arrow C stream inside one DuckLake transaction that commits
only when the rows written equal an independent count. Two sinks share that step. A
``time.series`` file (oe/ce/sm) becomes one table named after it (``oe.series`` ->
``lake.bls.raw.oe_series``), replaced whole on every sink: ``replace_raw_table``, here. A QCEW file
lands in one table per *schema* (``qcew.2024_qtrly_singlefile`` ->
``lake.bls.raw.qcew_qtrly_singlefile``, partitioned by its ``filename`` column), only its own rows
deleted and inserted: ``_qcew.replace_file_partition``, in its module. A database
has two kinds of tabular file: the *fixed* tables (mapping files and the series file, each with its
own schema in ``db.schemas``) and the data files (``<prefix>.data.*`` in ``time.series``, sharing
``DATA_SCHEMA``; ``qcew.<year>_{qtrly,annual}_singlefile``), recognised by the name patterns of
``db.data``, so their universe is the listing, not code. Nothing here branches on which dataset it
serves: how a database is listed (an IIS directory or an HTML page of links), how its bytes arrive
(a plain stream or a zip) and how its files are read (TSV or CSV, quoted or not) is code in the
dataset modules ``_oews``, ``_ces`` and ``_qcew``, each with its own ``discover``, ``defaults``,
``download`` and ``fetch`` over what is here: ``polite`` requests on ``SESSION`` under ``RETRY``,
``store_raw`` for the gzipped raw file, ``typed_file`` and ``replace_raw_table`` for the lake.
``FetchArgs`` is what the CLI's ``fetch`` flags populate and every dataset's ``fetch`` reads.

Every extraction is a ``Run``: its raw files land gzipped in ``<cache>/bls_<stamp>``, each named
``<name>_<stamp>.gz`` after the server's ``Last-Modified``, and every row it sinks carries the run's
start in ``dd_extracted_at`` and that ``Last-Modified`` in ``dd_src_modified_at``, so a row can
always be traced to the exact bytes it came from. What a ``fetch`` compares against differs by
dataset for now. A ``time.series`` download is conditional only against an earlier run's directory
(``from_existing``): it sends the stamp in its copy's name as ``If-Modified-Since`` and a ``304``
sinks that copy where it is. ``_qcew.fetch`` asks the lake instead: a file whose partition already
carries the ``Last-Modified`` BLS serves now is ``unchanged`` (neither downloaded nor sunk) unless
``FetchArgs.force``, and it never reads ``from_existing``.
"""

import gzip
import importlib.metadata
import os
import re
import time
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Final, Literal, NamedTuple

import attrs
import duckdb
import narwhals as nw
import niquests
import polars as pl
from cyclopts import Parameter
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from urllib3 import Retry

from dd_scrape.bls._schemas import BlsDatabase

CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "cd@mallard.fish")
"""Sent in the User-Agent (Akamai 403s generic agents): set ``DD_SCRAPE_CONTACT`` to whoever is
running this."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')} ({CONTACT})"
CACHE_ROOT: Final = Path(".cache")
"""Each run's raw downloads land in ``CACHE_ROOT / "bls_<stamp>"``: untrusted data that only polars
ever reads."""
LAKE: Final = "ducklake:sqlite:duckdata/catalog.sqlite"
"""The DuckDB ``ATTACH`` target of the lake, the same as ``incubator.lake_database()``: relative to
the working directory, so run from the repo root. ``incubate init`` hatches it and records its
``data_path`` (``duckdata/``), which is cwd-relative too: the only lake this package writes to is
the one whose data lives under ``./duckdata/``, so it takes no other."""
BLS_RAW: Final = "bls.raw"
"""The lake schema every BLS table lives in: DuckLake schema ``raw`` nested in ``bls``, both created
by ``incubator/V1__bls_raw_schema.sql``."""
RUN_STAMP: Final = "%Y%m%dT%H%M%SZ"
"""ISO 8601 basic format, UTC, whole seconds: run directories and raw files sort by time and carry
no ``:``."""
STAMP_GLOB: Final = "[0-9]" * 8 + "T" + "[0-9]" * 6 + "Z"
"""A ``RUN_STAMP`` as a glob: ``<name>_<STAMP_GLOB>.gz`` matches the raw copies of ``name`` and
never a ``.part``."""
EXTRACTED_AT: Final = "dd_extracted_at"
"""The first lineage column appended to every ``bls.raw`` table, ``Datetime("us", "UTC")``: the
start of the run that wrote it, the same instant as the run directory's stamp."""
SRC_MODIFIED_AT: Final = "dd_src_modified_at"
"""The second lineage column, ``Datetime("us", "UTC")``, never null: the server's ``Last-Modified``
of the bytes the row came from, the same instant as the raw file's stamp."""
POLITE_DELAY_S: Final = 1.0
CHUNK_BYTES: Final = 1 << 20
LISTING_TZ: Final = timezone(timedelta(hours=-5))
"""The ``time.series`` IIS listing prints a fixed UTC-5 all year, no DST: ``5/15/2026 9:00 AM`` ==
``Last-Modified: 14:00 GMT``."""
LISTING_RE: Final = re.compile(
    r'(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(\d+)\s+<A HREF="[^"]+">([^<]+)</A>',
    re.IGNORECASE,
)
"""One file row of a ``time.series`` ``<pre>`` index (``_oews.discover``, ``_ces.discover``).
``<dir>`` rows (``sm/arcsm/``) have no byte count and never match."""


class Run(NamedTuple):
    """One extraction: when it started and the cache its run directory lives in.

    A run knows nothing of other runs: what a download is compared against is passed in explicitly.
    """

    extracted_at: datetime
    """Whole UTC seconds: ``dd_extracted_at`` of every table this run sinks and the stamp of
    ``dir``."""
    cache: Path

    @property
    def dir(self) -> Path:
        """``cache/bls_<stamp>``: where this run's raw downloads land."""
        return self.cache / f"bls_{self.extracted_at:{RUN_STAMP}}"


class ListingEntry(NamedTuple):
    name: str
    size: int
    modified: datetime
    kind: Literal["table", "data", "doc", "unknown"]
    """How ``discover`` classifies the file: a fixed table (in ``db.schemas``), a data file (by
    ``db.data`` pattern), a prose file (in ``db.docs``), or something new that nothing sinks."""


class RawFile(NamedTuple):
    """What ``_oews.download`` and ``_ces.download`` hand ``replace_raw_table``.

    The raw bytes to read and their lineage. ``_qcew.download`` returns the path alone: its lineage
    is the stamp in the name.
    """

    path: Path
    status: Literal["downloaded", "not_modified"]
    """The two outcomes of a ``time.series`` conditional GET; ``unchanged`` is ``_qcew.fetch``'s and
    never comes from a download."""
    src_modified_at: datetime


class FetchResult(NamedTuple):
    name: str
    status: Literal["downloaded", "not_modified", "unchanged"]
    """What ``fetch`` did for the file: ``downloaded`` (a fresh raw file in ``run.dir``, sunk);
    ``not_modified`` (oe/ce/sm: the server answered ``304`` to ``If-Modified-Since`` and the
    ``from_existing`` copy was sunk); ``unchanged`` (qcew: the lake already holds the file's rows
    from the very upload BLS serves now, so nothing was downloaded or sunk: ``bytes`` and ``rows``
    are 0)."""
    src_modified_at: datetime
    bytes: int
    """Size of the gzipped raw file on disk, not of the body the server sent; 0 when ``unchanged``
    (no file)."""
    rows: int
    """Rows written to ``table``; 0 when ``unchanged`` (nothing written)."""
    table: str
    """Where the rows went: ``lake.bls.raw.<table>``, ``bls_table(name)`` for oe/ce/sm and
    ``_qcew.qcew_table(name)`` (the table its schema shares) for qcew."""


@Parameter(name="*")
@attrs.frozen(kw_only=True)
class FetchArgs:
    """The flags every dataset's ``fetch`` shares; the ``dd-scrape bls fetch`` flag group.

    ``Parameter(name="*")`` makes cyclopts expose the fields as the command's own ``--cache``,
    ``--from-existing`` and ``--force`` flags (the help below is theirs), and subclasses inherit it.
    Each dataset's ``fetch`` reads its own subclass (``OewsArgs``, ``CesArgs``, ``QcewArgs``), which
    adds ``dataset``; the CLI evolves that from this one. Not every dataset reads every field yet:
    ``from_existing`` is oe/ce/sm's alone and ``force`` qcew's alone, and the help says so.

    Attributes
    ----------
    cache
        Where run directories go: this run's raw files land gzipped in CACHE/bls_TIMESTAMP/, each
        named after its Last-Modified.
    from_existing
        oe, ce and sm only: an earlier run directory (e.g. .cache/bls_20261014T123000Z) whose raw
        copies make each download conditional (If-Modified-Since); a 304 sinks the copy. Without it
        every oe, ce and sm file is downloaded afresh. qcew ignores it: it asks the lake instead.
    force
        qcew only: download and sink every file even when the lake already holds its rows from the
        upload BLS serves now (without it such a file is unchanged: not downloaded, not sunk).
        oe, ce and sm do not read it yet.
    """

    cache: Path = CACHE_ROOT
    from_existing: Path | None = None
    force: bool = False


@attrs.frozen(kw_only=True)
class OewsArgs(FetchArgs):
    """``FetchArgs`` for ``oews.fetch``.

    Attributes
    ----------
    dataset
        The one OEWS database, ``oe``.
    """

    dataset: Literal["oe"] = "oe"


@attrs.frozen(kw_only=True)
class CesArgs(FetchArgs):
    """``FetchArgs`` for ``ces.fetch``.

    Attributes
    ----------
    dataset
        Which of its two databases: ``ce`` (CES national) or ``sm`` (CES state and metro).
    """

    dataset: Literal["ce", "sm"]


@attrs.frozen(kw_only=True)
class QcewArgs(FetchArgs):
    """``FetchArgs`` for ``qcew.fetch``.

    Attributes
    ----------
    dataset
        The one QCEW database, ``qcew``.
    """

    dataset: Literal["qcew"] = "qcew"


def start_run(cache: Path) -> Run:
    """Create ``cache/bls_<now>`` and return the run; two runs in one second is an error."""
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    run.dir.mkdir(parents=True)
    logger.info(f"run directory {run.dir}")
    return run


def is_data_file(name: str, db: BlsDatabase) -> bool:
    """True when ``name`` fully matches one of ``db.data``'s patterns.

    ``ce.data.0.AllCESSeries`` and ``qcew.2025_qtrly_singlefile`` are data files. Every pattern
    admits ASCII letters, digits, dots and underscores only, with no separators, so a data-file
    name can never escape the database's directory in a URL or a cache path.
    """
    return any(re.fullmatch(pattern, name) for pattern in db.data)


def file_schema(db: BlsDatabase, name: str) -> pl.Schema:
    """The exact schema of one file of ``db``, or ``ValueError`` for a name that is not its file.

    This is the one place a name is checked: a dataset's ``download`` (through ``file_url``) calls
    it before touching the network or the disk, ``typed_file`` to know what to read. A
    fixed table has its own schema; a data file has that of the first ``db.data`` pattern it
    matches.
    """
    if name in db.schemas:
        return db.schemas[name]
    for pattern, schema in db.data.items():
        if re.fullmatch(pattern, name):
            return schema
    raise ValueError(
        f"not a {db.prefix} file "
        f"(one of {', '.join(db.schemas)} or a name matching {' | '.join(db.data)}): {name!r}"
    )


def file_url(db: BlsDatabase, name: str) -> str:
    """The absolute URL of the file ``name`` of ``db``: the first ``db.urls`` match, expanded.

    ``ce.footnote`` -> ``https://download.bls.gov/pub/time.series/ce/ce.footnote``.
    ``file_schema`` checks the name first, so only a file of ``db`` ever gets a URL; a file with no
    matching template is a ``ValueError``.
    """
    file_schema(db, name)
    for pattern, template in db.urls.items():
        if (m := re.fullmatch(pattern, name)) is not None:
            return m.expand(template)
    raise ValueError(f"{name}: no URL template of {db.prefix} matches it")


SESSION: Final = niquests.Session(
    headers={"User-Agent": USER_AGENT},
    timeout=120.0,
    retries=Retry(
        total=5, backoff_factor=2, backoff_max=120, status_forcelist=(408, 429, 500, 502, 503, 504)
    ),
)
"""One keep-alive session for every request, each naming an absolute URL (``file_url``, a
dataset's index page), gzip decoded by niquests. Its urllib3 ``Retry`` covers everything
*before* a response is returned: connection failures and 408/429/5xx statuses, with back-off and
``Retry-After``."""

RETRY: Final = retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(niquests.exceptions.RequestException)
    & retry_if_not_exception_type(niquests.exceptions.HTTPError),
    reraise=True,
)
"""Covers what ``SESSION`` cannot: a body that fails *after* the response was returned (reset,
read timeout, truncated chunked body), by repeating the whole request up to 4 times with jittered
back-off. A final HTTP error status (403, 404, a 503 that outlived ``Retry``) is not retried:
repeating a 403 risks a ban. A local ``OSError`` (disk full) is not retried either."""


def polite(
    method: Literal["GET", "HEAD"], url: str, headers: Mapping[str, str]
) -> niquests.Response:
    """One streaming request of ``url`` after the polite delay; raises on any 4xx/5xx.

    Every request a dataset module makes goes through here, under its ``RETRY``.
    """
    time.sleep(POLITE_DELAY_S)
    logger.info(f"{method} {url}" + "".join(f" {k}: {v}" for k, v in headers.items()))
    return SESSION.request(method, url, headers=dict(headers), stream=True).raise_for_status()


def store_raw(run: Run, name: str, src_modified_at: datetime, chunks: Iterable[bytes]) -> Path:
    """Gzip ``chunks`` into ``run.dir/<name>_<stamp>.gz`` and return it; nothing is left on failure.

    The body streams through gzip (level 1, its header stamped with ``src_modified_at`` rather than
    the download time, so the same body always gives the same bytes) into a ``.part`` sibling
    renamed onto the stamped name only once complete (and deleted on any failure, including one
    raised while producing ``chunks``: a bad zip CRC is found only after the whole member is
    gzipped, up to ~450 MB), so a partial download never carries a valid stamp nor lingers on disk.
    polars reads the ``.gz`` directly.
    """
    dest: Path = run.dir / f"{name}_{src_modified_at:{RUN_STAMP}}.gz"
    part: Path = dest.with_name(dest.name + ".part")
    try:
        with (
            part.open("wb") as out,
            gzip.GzipFile(dest.name, "wb", 1, out, int(src_modified_at.timestamp())) as fh,
        ):
            for chunk in chunks:
                fh.write(chunk)
        part.replace(dest)
    finally:
        part.unlink(missing_ok=True)  # once renamed there is no .part
    return dest


def bls_table(name: str) -> str:
    """The lake table of the BLS file ``name``, lowercase with ``_`` for ``.``.

    ``oe.data.1.AllData`` -> ``lake.bls.raw.oe_data_1_alldata``. ``file_schema`` only admits names
    of letters, digits, dots and underscores, so the table is ``[a-z0-9_]`` and needs no quoting.
    ``lake`` is the alias both sinks attach the lake under, as ``egg.sql`` does. The QCEW data files
    do not use this directly: ``_qcew.qcew_table`` drops the year first, so a kind's yearly files
    share one table.
    """
    return f"lake.{BLS_RAW}.{name.lower().replace('.', '_')}"


class TypedFile(NamedTuple):
    """One BLS file read and typed (``typed_file``): what either sink streams into the lake."""

    frame: pl.LazyFrame
    """The file cast to ``file_schema(db, name)`` with ``EXTRACTED_AT`` and ``SRC_MODIFIED_AT``
    appended, still lazy: its ``collect_batches(engine="streaming", lazy=True)`` is the Arrow C
    stream a sink registers with DuckDB, read once, batch by batch, never whole in memory."""
    rows: int
    """The file's row count, taken independently of ``frame`` (polars counts lines without
    parsing, ~0.04 s on a 1.3 GB file): what the lake must report having written before a sink
    commits."""


def typed_file(
    db: BlsDatabase,
    name: str,
    src: Path,
    *,
    separator: Literal[",", "\t"],
    quoted: bool,
    extracted_at: datetime,
    src_modified_at: datetime,
) -> TypedFile:
    """Read the BLS file ``src`` as ``name`` of ``db``, typed and stamped: what both sinks share.

    ``src`` may be plain or gzipped (``store_raw`` writes ``.gz``): polars detects the compression.
    The caller states the file's dialect: ``separator`` (``time.series`` files are tab-separated,
    QCEW's comma-separated) and ``quoted`` (RFC-4180 ``"``-quoted fields, or no quoting at all, so a
    ``"`` in the file is data). The header must be exactly the columns of ``file_schema(db, name)``
    (else ``ValueError``), and an empty file is a polars ``NoDataError``. Every field is read as a
    String and stripped (headers, ids and values are space-padded), then cast strictly to that
    schema, so an unexpected token raises instead of becoming null (it surfaces when the stream is
    read, as ``duckdb.InvalidInputException``); only the ``db.null_tokens`` columns can be null, and
    a Boolean column is ``T``/``F``. ``EXTRACTED_AT`` and ``SRC_MODIFIED_AT`` are appended, every
    row stamped with both in UTC (each must be tz-aware: a naive one raises ``ValueError`` rather
    than being guessed at). The pipeline is narwhals over the polars scan; ``to_native()`` hands
    back the ``pl.LazyFrame``. Nothing is read but the row count: the frame is collected by the sink
    that registers it.
    """
    lineage: dict[str, datetime] = {EXTRACTED_AT: extracted_at, SRC_MODIFIED_AT: src_modified_at}
    for stamp in lineage.values():
        if stamp.utcoffset() is None:
            raise ValueError(f"{name}: lineage timestamp {stamp} is naive, it must be tz-aware")
    schema: nw.Schema = nw.Schema.from_polars(file_schema(db, name))
    lf: nw.LazyFrame[pl.LazyFrame] = nw.from_native(
        pl.scan_csv(
            src,
            separator=separator,
            quote_char='"' if quoted else None,
            infer_schema=False,
            with_column_names=lambda cols: [c.strip() for c in cols],
            empty_string_is_null=False,
            raise_if_empty=True,
        )
    )
    if (got := lf.collect_schema().names()) != schema.names():
        raise ValueError(f"{name}: columns {got} != expected {schema.names()}")
    rows: int
    match lf.select(nw.len()).collect().rows():
        case [(int(n),)]:
            rows = n
        case _:
            raise ValueError(f"{name}: counting the file's rows gave no row count")
    exprs: list[nw.Expr] = []
    for col, dtype in schema.items():
        e: nw.Expr = nw.col(col).str.strip_chars()
        if col in db.null_tokens:
            e = nw.when(e != db.null_tokens[col]).then(e)
        if dtype == nw.Boolean:  # T / F
            e = e.replace_strict({"T": True, "F": False}, return_dtype=nw.Boolean())
        exprs.append(e.cast(dtype).alias(col))
    return TypedFile(
        lf.select(exprs)
        .with_columns(
            [
                nw.lit(stamp.astimezone(UTC), nw.Datetime("us", "UTC")).alias(col)
                for col, stamp in lineage.items()
            ]
        )
        .to_native(),
        rows,
    )


def replace_raw_table(
    db: BlsDatabase,
    name: str,
    src: Path,
    *,
    quoted: bool,
    extracted_at: datetime,
    src_modified_at: datetime,
) -> int:
    """Replace the lake table ``bls_table(name)`` with the BLS file ``src``; return its row count.

    The sink of the ``time.series`` databases (``_oews.fetch``, ``_ces.fetch``): one table per
    file, replaced whole. Every ``time.series`` file is tab-separated; ``quoted`` is whether its
    fields are RFC-4180 quoted (``oe.occupation`` alone). The file is read and typed by
    ``typed_file`` (see it for the dialect, the strict casts and the lineage stamps), and its
    ``collect_batches`` Arrow C stream is pulled by DuckDB (no pyarrow) into one ``create or
    replace table`` in an explicit DuckLake transaction, committed only once the rows written
    equal ``TypedFile.rows``: a token that fails its cast anywhere in the file (it surfaces as
    ``duckdb.InvalidInputException``) or a count mismatch (``ValueError``) leaves the block
    uncommitted, which closes the connection and rolls back, so the table is always either the
    previous sink or this one. ``LAKE`` must already hold the ``bls.raw`` schema (``incubate init``
    then ``incubate migrate``). DuckLake keeps the replaced table's parquet files as time-travel
    history until ``ducklake_expire_snapshots`` / ``ducklake_cleanup_old_files``. QCEW files go
    through ``_qcew.replace_file_partition`` instead, which replaces one file's rows of a shared
    table.
    """
    typed: TypedFile = typed_file(
        db,
        name,
        src,
        separator="\t",
        quoted=quoted,
        extracted_at=extracted_at,
        src_modified_at=src_modified_at,
    )
    with duckdb.connect() as con:
        con.execute("attach ? as lake", [LAKE])
        con.register("bls_src", typed.frame.collect_batches(engine="streaming", lazy=True))
        con.begin()
        match con.execute(f"create or replace table {bls_table(name)} as from bls_src").fetchall():
            case [(int(rows),)] if rows == typed.rows:
                con.commit()
                return rows
            # raising leaves the block, which closes the connection: the transaction rolls back
            case [(int(rows),)]:
                raise ValueError(f"{name}: wrote {rows} rows, counted {typed.rows}")
            case _:
                raise ValueError(f"{name}: the lake reported no row count, counted {typed.rows}")
