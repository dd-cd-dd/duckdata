"""The primitives every BLS dataset module is built from: runs, the session, raw files, the sink.

Every BLS tabular file lands in the lake's ``bls.raw`` schema, typed exactly (``typed_file``: every
field read as a String, stripped, cast strictly to its database's ``file_schema``, the two lineage
columns appended) and streamed in through the Arrow C stream inside one DuckLake transaction that
commits only when the rows written equal an independent count. Two sinks share that step. A
``time.series`` file (oe/ce/sm) becomes one table named after it (``oe.series`` ->
``lake.bls.raw.oe_series``), replaced whole on every sink: ``replace_raw_table``, here. A QCEW file
lands in one table per *schema* (``qcew.2024_qtrly_singlefile`` ->
``lake.bls.raw.qcew_qtrly_singlefile``, partitioned by its ``filename`` column), only its own rows
deleted and inserted: ``_qcew.replace_file_partition``, in its module. A database has two kinds of
tabular file: the *fixed* tables (mapping files and the series file, each with its own schema in
``db.schemas``) and the data files, listed nowhere in code and recognised by name
(``<prefix>.data.<stem>`` in ``time.series``, sharing ``DATA_SCHEMA``: ``is_data_file``, here;
``qcew.<year>_{qtrly,annual}_singlefile``: ``_qcew.is_data_file``), so their universe is the
listing. Nothing here branches on which dataset it serves: how a database is listed (an IIS
directory or an HTML page of links), how its bytes arrive (a plain stream or a zip) and how its
files are read (TSV or CSV, quoted or not) is code in the dataset modules ``_oews``, ``_ces`` and
``_qcew``, each with its own ``discover``, ``defaults``, ``download`` and ``fetch`` over what is
here: ``polite`` requests on ``SESSION`` under ``RETRY``, ``served_modified`` for the
``Last-Modified`` a ``time.series`` file is served with now, ``store_raw`` for the gzipped raw file,
``typed_file``, ``replace_raw_table`` and ``table_modified`` for the lake. ``FetchArgs`` is what the
CLI's ``fetch`` flags populate and every dataset's ``fetch`` reads.

Every extraction is a ``Run``: its raw files land gzipped in ``<cache>/bls_<stamp>``, each named
``<name>_<stamp>.gz`` after the server's ``Last-Modified``, and every row it sinks carries the run's
start in ``dd_extracted_at`` and that ``Last-Modified`` in ``dd_src_modified_at``, so a row can
always be traced to the exact bytes it came from. What a ``fetch`` compares against is the lake,
never an earlier run: a file whose rows already carry the ``Last-Modified`` BLS serves now is
``unchanged`` (one HEAD, neither downloaded nor sunk) unless ``FetchArgs.force``. A ``time.series``
file's rows are its whole table (``table_modified`` beside ``replace_raw_table``, then
``served_modified``); a QCEW file's are its partition (``_qcew.partition_modified``, then
``_qcew.head``). Every download is unconditional, so a run directory is lineage, never a cache.
"""

import gzip
import importlib.metadata
import os
import re
import time
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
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

from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase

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
    ``is_data_file``), a prose file (in ``db.docs``), or something new that nothing sinks."""


class RawFile(NamedTuple):
    """What ``_oews.download`` and ``_ces.download`` hand ``replace_raw_table``.

    The raw bytes to read and their lineage. ``_qcew.download`` returns the path alone: its lineage
    is the stamp in the name.
    """

    path: Path
    """``run.dir/<name>_<stamp>.gz``, freshly written by ``store_raw``."""
    src_modified_at: datetime
    """The response's ``Last-Modified`` in UTC: the stamp in ``path``'s name."""


class FetchResult(NamedTuple):
    name: str
    status: Literal["downloaded", "unchanged"]
    """What ``fetch`` did for the file: ``downloaded`` (a fresh raw file in ``run.dir``, sunk), or
    ``unchanged`` (the lake already holds the file's rows from the very upload BLS serves now, so
    nothing was downloaded or sunk: ``bytes`` and ``rows`` are 0)."""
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

    ``Parameter(name="*")`` makes cyclopts expose the fields as the command's own ``--cache`` and
    ``--force`` flags (the help below is theirs), and subclasses inherit it. Each dataset's
    ``fetch`` reads its own subclass (``OewsArgs``, ``CesArgs``, ``QcewArgs``), which adds
    ``dataset``; the CLI evolves that from this one. Every dataset reads every field.

    Attributes
    ----------
    cache
        Where run directories go: this run's raw files land gzipped in CACHE/bls_TIMESTAMP/, each
        named after its Last-Modified.
    force
        Download and sink every file even when the lake already holds its rows from the upload BLS
        serves now (without it such a file is unchanged: one HEAD, not downloaded, not sunk).
    """

    cache: Path = CACHE_ROOT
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
    # CHANGEME: another terrible helper function - the exact kind of hting that we should be repeating - the role
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    run.dir.mkdir(parents=True)
    logger.info(f"run directory {run.dir}")
    return run


def is_data_file(name: str, db: BlsDatabase) -> bool:
    """True when ``name`` is a data file of the ``time.series`` database ``db``.

    A data file is named ``<prefix>.data.<stem>``, the stem ASCII letters, digits and dots
    (``ce.data.0.AllCESSeries``, ``sm.data.1.AllData``). Data files are not listed in code (2 in
    oe, 55 in ce, 86 in sm, and BLS adds and renames them), so the directory listing is their
    universe and a name is recognised by its shape: ``discover`` uses this to tell data from unknown
    files, the CLI to route a name. It is also the guard on a name typed at the CLI: the name
    becomes the last segment of the file's URL and of its cache path, so anything with a ``/``, a
    space or a non-ASCII digit is refused before any request or write. QCEW has its own
    ``_qcew.is_data_file``.
    """
    stem: str = name.removeprefix(f"{db.prefix}.data.")
    return stem != name and stem.isascii() and stem.replace(".", "").isalnum()


def file_schema(db: BlsDatabase, name: str) -> pl.Schema:
    """The exact schema of the ``time.series`` file ``name`` of ``db``, else ``ValueError``.

    A fixed table has its own schema (``db.schemas``), a data file (``is_data_file``)
    ``DATA_SCHEMA``. This is the one gate a name passes before the network or the disk: a dataset's
    ``download`` and ``served_modified`` call it through ``file_url``, ``table_modified`` and the
    sink directly. QCEW has its own ``_qcew.file_schema``.
    """
    if name in db.schemas:
        return db.schemas[name]
    if is_data_file(name, db):
        return DATA_SCHEMA
    raise ValueError(
        f"not a {db.prefix} file "
        f"(one of {', '.join(db.schemas)} or {db.prefix}.data.<letters, digits, dots>): {name!r}"
    )


def file_url(db: BlsDatabase, name: str) -> str:
    """The URL of the ``time.series`` file ``name`` of ``db``: its name in the prefix's directory.

    ``ce.footnote`` -> ``https://download.bls.gov/pub/time.series/ce/ce.footnote``. ``file_schema``
    checks the name first, so only a file of ``db`` ever gets a URL. QCEW has its own
    ``_qcew.file_url``.
    """
    file_schema(db, name)
    return f"https://download.bls.gov/pub/time.series/{db.prefix}/{name}"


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
    # Ditch this helper function. Handle the friendly sleep with a niquests pre-request hook of lambda *_, **__ : time.sleep(POLITE_DELAY) when creating the session
    logger.info(f"{method} {url}" + "".join(f" {k}: {v}" for k, v in headers.items()))
    return SESSION.request(method, url, headers=dict(headers), stream=True).raise_for_status()


@RETRY
def served_modified(db: BlsDatabase, name: str) -> datetime:
    """One HEAD of the ``time.series`` file ``name`` of ``db``: the ``Last-Modified`` served now.

    In UTC: the instant a ``download`` now would stamp the raw file and every sunk row with, which
    ``_oews.fetch`` and ``_ces.fetch`` compare with ``table_modified``. A HEAD without a
    ``Last-Modified`` is a ``ValueError``, and so is a name that is not a file of ``db``, before any
    request. QCEW has its own ``_qcew.head``, which also reads the size its ``discover`` lists.
    """
    with polite("HEAD", file_url(db, name), {}) as resp:
        last_modified: str | None = resp.headers.get("Last-Modified")
    if last_modified is None:
        raise ValueError(f"{name}: HEAD without a Last-Modified")
    return parsedate_to_datetime(last_modified).astimezone(UTC)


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
    # CHANGEME: is there any reason to bother with the streaming request here?
    # even if yes, wouldn't it make more sense to read the entire thing as a single file rather
    # than manually juggling parts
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

    ``oe.data.1.AllData`` -> ``lake.bls.raw.oe_data_1_alldata``. ``file_schema`` (and
    ``_qcew.file_schema``) only admit names of ASCII letters, digits, dots and underscores, so the
    table is ``[a-z0-9_]`` and needs no quoting.
    ``lake`` is the alias both sinks attach the lake under, as ``egg.sql`` does. The QCEW data files
    do not use this directly: ``_qcew.qcew_table`` drops the year first, so a kind's yearly files
    share one table.
    """
    return f"lake.{BLS_RAW}.{name.lower().replace('.', '_')}"


class TypedFile(NamedTuple):
    """One BLS file read and typed (``typed_file``): what either sink streams into the lake."""

    frame: pl.LazyFrame
    """The file cast to its exact schema with ``EXTRACTED_AT`` and ``SRC_MODIFIED_AT``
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
    schema: pl.Schema,
    separator: Literal[",", "\t"],
    quoted: bool,
    extracted_at: datetime,
    src_modified_at: datetime,
) -> TypedFile:
    """Read the BLS file ``src`` as ``name`` of ``db``, typed and stamped: what both sinks share.

    ``src`` may be plain or gzipped (``store_raw`` writes ``.gz``): polars detects the compression.
    The caller states the file's dialect: ``separator`` (``time.series`` files are tab-separated,
    QCEW's comma-separated) and ``quoted`` (RFC-4180 ``"``-quoted fields, or no quoting at all, so a
    ``"`` in the file is data). The header must be exactly the columns of ``schema``, the file's
    exact schema as its database's ``file_schema`` gives it (else ``ValueError``), and an empty
    file is a polars ``NoDataError``. Every field is read as a String and stripped (headers, ids
    and values are space-padded), then cast strictly to that schema, so an unexpected token raises
    instead of becoming null (it surfaces when the stream is read, as
    ``duckdb.InvalidInputException``); only the ``db.null_tokens`` columns can be null, and a
    Boolean column is ``T``/``F``. ``EXTRACTED_AT`` and ``SRC_MODIFIED_AT`` are appended, every
    row stamped with both in UTC (each must be tz-aware: a naive one raises ``ValueError`` rather
    than being guessed at). The pipeline is narwhals over the polars scan; ``to_native()`` hands
    back the ``pl.LazyFrame``. Nothing is read but the row count: the frame is collected by the sink
    that registers it.
    """
    # CHANGEME: this feels much more complicated than it needs to be.
    # it shouldn't be generalized to _common.py given that it's clearly very different between qcew/oews/ce
    lineage: dict[str, datetime] = {EXTRACTED_AT: extracted_at, SRC_MODIFIED_AT: src_modified_at}
    for stamp in lineage.values():
        if stamp.utcoffset() is None:
            raise ValueError(f"{name}: lineage timestamp {stamp} is naive, it must be tz-aware")
    exact: nw.Schema = nw.Schema.from_polars(schema)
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
    if (got := lf.collect_schema().names()) != exact.names():
        raise ValueError(f"{name}: columns {got} != expected {exact.names()}")
    rows: int
    match (
        lf.select(nw.len()).collect().rows()
    ):  # CHANGEME - i don't see why this is a match not an if
        case [(int(n),)]:
            rows = n
        case _:
            raise ValueError(f"{name}: counting the file's rows gave no row count")
    exprs: list[nw.Expr] = []
    for col, dtype in exact.items():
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
        schema=file_schema(db, name),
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


def table_modified(db: BlsDatabase, name: str) -> datetime | None:
    """The ``dd_src_modified_at`` of the lake table ``bls_table(name)``, if it holds any rows.

    The lookup ``_oews.fetch`` and ``_ces.fetch`` make before they download, the read beside
    ``replace_raw_table``'s write: ``max(dd_src_modified_at)`` of the whole table (constant across
    it: one sink writes it whole, from one raw file), so the ``Last-Modified`` of the upload it was
    sunk from, in UTC. ``None`` when the table does not exist yet (the sink creates it: a first
    pull, or a data file never fetched by name before) or has no rows. It runs on a fresh
    connection that attaches ``LAKE`` read only, and reads ``epoch_us`` (DuckDB hands a
    ``timestamptz`` to Python only through pytz, which this package does not depend on). A lake
    without the ``bls.raw`` schema (not migrated through V1) is a ``duckdb.CatalogException``, a
    missing catalog a ``duckdb.Error`` (attached read only, it is never created), and a name that is
    not a file of ``db`` a ``ValueError`` before the lake is opened.
    """
    file_schema(db, name)
    table: str = bls_table(name)
    parent, schema, bare = table.removeprefix("lake.").split(".")
    with duckdb.connect() as con:
        con.execute("attach ? as lake (read_only)", [LAKE])
        match con.execute(
            "select count(*), count(t.table_name) from duckdb_schemas() s "
            "left join duckdb_tables() t on t.schema_oid = s.oid and t.table_name = ? "
            "where s.database_name = 'lake' and s.parent_schema = ? and s.schema_name = ?",
            [bare, parent, schema],
        ).fetchall():
            case [(0, 0)]:
                raise duckdb.CatalogException(
                    f"{name}: the lake has no {BLS_RAW} schema: run `incubate migrate`"
                )
            case [(1, 0)]:
                return None
            case [(1, 1)]:
                pass
            case got:
                raise ValueError(f"{name}: the lake's catalog answered {got!r} for {table}")
        match con.execute(f"select epoch_us(max({SRC_MODIFIED_AT})) from {table}").fetchall():  # noqa: S608
            case [(int(us),)]:
                return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us)
            case [(None,)]:
                return None
            case got:
                raise ValueError(f"{name}: the lake answered {got!r} for its {SRC_MODIFIED_AT}")
