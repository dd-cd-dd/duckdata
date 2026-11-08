"""The BLS flat-file engine: discover, download and sink any ``BlsDatabase``.

One BLS tabular file becomes one table of the lake's ``bls.raw`` schema, named after it
(``oe.series`` -> ``lake.bls.raw.oe_series``) and replaced whole on every sink. A database
has two kinds of tabular file: the *fixed* tables (mapping files and the series file, each with its
own schema in ``db.schemas``) and the data files (``<prefix>.data.*`` in ``time.series``, sharing
``DATA_SCHEMA``; ``qcew.<year>_{qtrly,annual}_singlefile``), recognised by the name patterns of
``db.data``, so their universe is the listing, not code. Every survey difference is data in the
descriptor: ``_schemas.OE``, ``_schemas.CE``, ``_schemas.SM`` and ``_schemas.QCEW``: where it is
listed (an IIS directory or an HTML page of links), where each file lives, its dialect (TSV or
CSV) and whether it comes zipped.

Every extraction is a ``Run``: its raw files land gzipped in ``<cache>/bls_<stamp>``, each named
``<name>_<stamp>.gz`` after the server's ``Last-Modified``, and every row it sinks carries the run's
start in ``dd_extracted_at`` and that ``Last-Modified`` in ``dd_src_modified_at``, so a row can
always be traced to the exact bytes it came from. Caching is explicit: given an earlier run's raw
file (``from_existing``), a download sends the stamp in its name as ``If-Modified-Since`` and a
``304`` sinks that file where it is.
"""

import gzip
import importlib.metadata
import os
import re
import shutil
import tempfile
import time
import zipfile
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path, PurePosixPath
from typing import Final, Literal, NamedTuple
from urllib.parse import urlsplit

import duckdb
import narwhals as nw
import niquests
import polars as pl
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from urllib3 import Retry

from dd_scrape.bls._schemas import NULL_TOKENS, BlsDatabase

type FileKind = Literal["table", "data", "doc", "unknown"]
"""How ``discover`` classifies a listed file: a fixed table (in ``db.schemas``), a data file (by
``db.data`` pattern), a prose file (in ``db.docs``), or something new that nothing sinks."""
type DownloadStatus = Literal["downloaded", "not_modified"]

HOST: Final = "download.bls.gov"
"""The session's base host; every request names an absolute URL (``file_url``, ``db.index_url``)."""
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
"""The IIS listing prints a fixed UTC-5 all year, no DST: ``5/15/2026 9:00 AM`` ==
``Last-Modified: 14:00 GMT``."""
LISTING_RE: Final = re.compile(
    r'(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(\d+)\s+<A HREF="[^"]+">([^<]+)</A>',
    re.IGNORECASE,
)
"""One file row of the ``<pre>`` index. ``<dir>`` rows (``sm/arcsm/``) have no byte count and never
match."""
HREF_RE: Final = re.compile(r'href="([^"]+)"', re.IGNORECASE)
"""One link of a ``links`` index page."""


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
    kind: FileKind


class RawFile(NamedTuple):
    """What ``download`` hands ``sink_bls_to_ducklake``: the raw bytes to read and their lineage."""

    path: Path
    status: DownloadStatus
    src_modified_at: datetime


class FetchResult(NamedTuple):
    name: str
    status: DownloadStatus
    src_modified_at: datetime
    bytes: int
    """Size of the gzipped raw file on disk, not of the body the server sent."""
    rows: int
    table: str
    """Where the rows went: ``lake.bls.raw.<table>`` (``bls_table(name)``)."""


def start_run(cache: Path = CACHE_ROOT) -> Run:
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

    This is the one place a name is checked: ``download`` (through ``file_url``) calls it before
    touching the network or the disk, ``sink_bls_to_ducklake`` to know what to read. A fixed table
    has its own schema; a data file has that of the first ``db.data`` pattern it matches.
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
    base_url=f"https://{HOST}",
    headers={"User-Agent": USER_AGENT},
    timeout=120.0,
    retries=Retry(
        total=5, backoff_factor=2, backoff_max=120, status_forcelist=(408, 429, 500, 502, 503, 504)
    ),
)
"""One keep-alive session for every request (gzip decoded by niquests). Its urllib3 ``Retry``
covers everything *before* a response is returned: connection failures and 408/429/5xx statuses,
with back-off and ``Retry-After``."""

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


def _polite(
    method: Literal["GET", "HEAD"], url: str, headers: Mapping[str, str]
) -> niquests.Response:
    """One streaming request of ``url`` after the polite delay; raises on any 4xx/5xx."""
    time.sleep(POLITE_DELAY_S)
    logger.info(f"{method} {url}" + "".join(f" {k}: {v}" for k, v in headers.items()))
    resp: niquests.Response = SESSION.request(method, url, headers=dict(headers), stream=True)
    return resp.raise_for_status()


@RETRY
def discover(db: BlsDatabase) -> list[ListingEntry]:
    """List every file of the database as table, data, doc or unknown.

    An ``iis`` listing is the ``<pre>`` index of the directory, parsed by ``LISTING_RE``; modified
    times are tz-aware, fixed ``LISTING_TZ``. A ``links`` listing is an HTML page: each href is
    named ``<prefix>.<file stem>`` and kept when that is a data file whose ``file_url`` is that
    very href (so an SIC or by-area zip, or a redesigned link, is never taken for a data file);
    then one HEAD per fixed table and per data file gives its size and ``Last-Modified`` (UTC); a
    HEAD without a size is followed by an identity GET whose body is counted and dropped, and a
    missing ``Last-Modified`` is a ``ValueError``.
    """
    with _polite("GET", db.index_url.format(prefix=db.prefix), {}) as resp:
        html: str = b"".join(resp.iter_content(CHUNK_BYTES)).decode()
    entries: list[ListingEntry] = []
    match db.listing:
        case "iis":
            for m in LISTING_RE.finditer(html):
                match m.groups():
                    case (str(day), str(clock), str(size), str(name)):
                        entries.append(
                            ListingEntry(
                                name,
                                int(size),
                                datetime.strptime(f"{day} {clock}", "%m/%d/%Y %I:%M %p").replace(
                                    tzinfo=LISTING_TZ
                                ),
                                "table"
                                if name in db.schemas
                                else "data"
                                if is_data_file(name, db)
                                else "doc"
                                if name in db.docs
                                else "unknown",
                            )
                        )
        case "links":
            data: set[str] = set()
            for m in HREF_RE.finditer(html):
                match m.groups():
                    case (str(href),):
                        name: str = f"{db.prefix}.{PurePosixPath(urlsplit(href).path).stem}"
                        if is_data_file(name, db) and file_url(db, name) == href:
                            data.add(name)
            for name in (*db.schemas, *sorted(data)):
                url: str = file_url(db, name)
                with _polite("HEAD", url, {"Accept-Encoding": "identity"}) as resp:
                    size_header: str | None = resp.headers.get("Content-Length")
                    modified_header: str | None = resp.headers.get("Last-Modified")
                if modified_header is None:
                    raise ValueError(f"{name}: HEAD without a Last-Modified")
                size: int
                if size_header is None:
                    # www.bls.gov withholds the identity Content-Length of its smallest title
                    # CSVs (agg-level-titles, 2,750 B) while sending it for the rest: count the body
                    with _polite("GET", url, {"Accept-Encoding": "identity"}) as resp:
                        size = sum(len(chunk) for chunk in resp.iter_content(CHUNK_BYTES))
                else:
                    size = int(size_header)
                entries.append(
                    ListingEntry(
                        name,
                        size,
                        parsedate_to_datetime(modified_header).astimezone(UTC),
                        "table" if name in db.schemas else "data",
                    )
                )
    return entries


def defaults(db: BlsDatabase) -> tuple[str, ...]:
    """What a bare ``fetch`` pulls: every fixed table, then ``db.all_data`` or the listing's data.

    With an empty ``all_data`` (``qcew``) every data file the listing shows is a default, and only
    then does this make a request.
    """
    return (*db.schemas, *(db.all_data or [e.name for e in discover(db) if e.kind == "data"]))


@RETRY
def download(db: BlsDatabase, name: str, run: Run, *, from_existing: Path | None = None) -> RawFile:
    """Stream one file into ``run.dir/<name>_<stamp>.gz`` unless ``from_existing`` is current.

    ``from_existing`` is a raw copy of ``name`` that an earlier run downloaded: the stamp in its
    name goes back as ``If-Modified-Since`` and a ``304`` returns that very path (nothing is linked
    or copied). Without it the GET is unconditional. A name that is not a file of ``db``, a
    ``from_existing`` not named ``<name>_<RUN_STAMP>.gz``, or a ``200`` without a ``Last-Modified``
    is a ``ValueError``. The body streams through gzip (level 1, its header stamped with
    ``Last-Modified``, so the same body always gives the same bytes) into a ``.part`` sibling
    renamed onto the stamped name only once complete (and deleted on any failure), so a partial
    download never carries a valid stamp nor lingers on disk. polars reads the ``.gz`` directly. A
    ``.zip`` URL (``qcew``) is first streamed into an anonymous temporary file in ``run.dir`` (gone
    on close), and its one member, CRC-checked (``zipfile.BadZipFile``), is what gets gzipped; any
    other member count is a ``ValueError``.
    """
    url: str = file_url(db, name)
    baseline: tuple[Path, datetime] | None = (
        None
        if from_existing is None
        else (
            from_existing,
            datetime.strptime(
                from_existing.name.removeprefix(f"{name}_"), f"{RUN_STAMP}.gz"
            ).replace(tzinfo=UTC),
        )
    )
    headers: dict[str, str] = (
        {} if baseline is None else {"If-Modified-Since": format_datetime(baseline[1], usegmt=True)}
    )
    with _polite("GET", url, headers) as resp:
        if resp.status_code == 304:
            if baseline is None:
                raise ValueError(f"{name}: HTTP 304 to an unconditional request")
            return RawFile(baseline[0], "not_modified", baseline[1])
        if (last_modified := resp.headers.get("Last-Modified")) is None:
            raise ValueError(f"{name}: HTTP {resp.status_code} without a Last-Modified header")
        src_modified_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        dest: Path = run.dir / f"{name}_{src_modified_at:{RUN_STAMP}}.gz"
        part: Path = dest.with_name(dest.name + ".part")
        try:
            with (
                part.open("wb") as out,
                gzip.GzipFile(dest.name, "wb", 1, out, int(src_modified_at.timestamp())) as fh,
            ):
                if url.endswith(".zip"):
                    with tempfile.TemporaryFile(dir=run.dir) as tmp:
                        for chunk in resp.iter_content(CHUNK_BYTES):
                            tmp.write(chunk)
                        with zipfile.ZipFile(tmp) as zf:
                            match zf.infolist():
                                case [member]:
                                    with zf.open(member) as body:
                                        shutil.copyfileobj(body, fh, CHUNK_BYTES)
                                case members:
                                    raise ValueError(
                                        f"{name}: {len(members)} zip members, expected 1"
                                    )
                else:
                    for chunk in resp.iter_content(CHUNK_BYTES):
                        fh.write(chunk)
            part.replace(dest)
        finally:
            # once renamed there is no .part; a failed body (a bad CRC is found only after the whole
            # member is gzipped, up to ~450 MB) leaves nothing behind
            part.unlink(missing_ok=True)
    return RawFile(dest, "downloaded", src_modified_at)


def bls_table(name: str) -> str:
    """The lake table of the BLS file ``name``, lowercase with ``_`` for ``.``.

    ``oe.data.1.AllData`` -> ``lake.bls.raw.oe_data_1_alldata``. ``file_schema`` only admits names
    of letters, digits, dots and underscores, so the table is ``[a-z0-9_]`` and needs no quoting.
    ``lake`` is the alias ``sink_bls_to_ducklake`` attaches the lake under, as ``egg.sql`` does.
    """
    return f"lake.{BLS_RAW}.{name.lower().replace('.', '_')}"


def sink_bls_to_ducklake(
    db: BlsDatabase,
    name: str,
    src: Path,
    *,
    extracted_at: datetime,
    src_modified_at: datetime,
) -> int:
    """Replace the lake table ``bls_table(name)`` with the BLS file ``src``; return its row count.

    ``src`` may be plain or gzipped (``download`` writes ``.gz``): polars detects the compression.

    The file is tab-separated, quoted only when it is in ``db.quoted``; a ``csv`` database's files
    are comma-separated and RFC-4180 quoted. Every field is read as a String and stripped (headers,
    ids and values are space-padded), then cast strictly to ``file_schema(db, name)``, so an
    unexpected token raises instead of becoming null; only the ``NULL_TOKENS`` columns can be null.
    ``EXTRACTED_AT`` and ``SRC_MODIFIED_AT`` are appended, every row stamped with both in UTC (each
    must be tz-aware: a naive one raises ``ValueError`` rather than being guessed at). The pipeline
    is narwhals over the polars scan; ``to_native()`` hands back the ``pl.LazyFrame``, whose
    ``collect_batches`` is an Arrow C stream that DuckDB pulls batch by batch (no pyarrow) into one
    ``create or replace table``, so the file is never in memory whole. That statement runs in an
    explicit DuckLake transaction, committed only once the rows written equal an independent count
    of the file's rows: a token that fails its cast anywhere in the file (it surfaces as
    ``duckdb.InvalidInputException``) rolls it back, so the table is always either the previous sink
    or this one. ``LAKE`` must already hold the ``bls.raw`` schema (``incubate init`` then
    ``incubate migrate``). DuckLake keeps the replaced table's parquet files as time-travel history
    until ``ducklake_expire_snapshots`` / ``ducklake_cleanup_old_files``.
    """
    for stamp in (extracted_at, src_modified_at):
        if stamp.utcoffset() is None:
            raise ValueError(f"{name}: lineage timestamp {stamp} is naive, it must be tz-aware")
    schema: nw.Schema = nw.Schema.from_polars(file_schema(db, name))
    lf: nw.LazyFrame[pl.LazyFrame] = nw.from_native(
        pl.scan_csv(
            src,
            separator="," if db.dialect == "csv" else "\t",
            quote_char='"' if db.dialect == "csv" or name in db.quoted else None,
            infer_schema=False,
            with_column_names=lambda cols: [c.strip() for c in cols],
            empty_string_is_null=False,
            raise_if_empty=True,
        )
    )
    if (got := lf.collect_schema().names()) != schema.names():
        raise ValueError(f"{name}: columns {got} != expected {schema.names()}")
    match lf.select(nw.len()).collect().rows():
        case [(int(expected),)]:
            pass
        case _:
            raise ValueError(f"{name}: counting the file's rows gave no row count")
    exprs: list[nw.Expr] = []
    for col, dtype in schema.items():
        e: nw.Expr = nw.col(col).str.strip_chars()
        if col in NULL_TOKENS:
            e = nw.when(e != NULL_TOKENS[col]).then(e)
        if dtype == nw.Boolean:  # T / F
            e = e.replace_strict({"T": True, "F": False}, return_dtype=nw.Boolean())
        exprs.append(e.cast(dtype).alias(col))
    native: pl.LazyFrame = (
        lf.select(exprs)
        .with_columns(
            nw.lit(extracted_at.astimezone(UTC), nw.Datetime("us", "UTC")).alias(EXTRACTED_AT),
            nw.lit(src_modified_at.astimezone(UTC), nw.Datetime("us", "UTC")).alias(
                SRC_MODIFIED_AT
            ),
        )
        .to_native()
    )
    with duckdb.connect() as con:
        con.execute("attach ? as lake", [LAKE])
        con.register("bls_src", native.collect_batches(engine="streaming", lazy=True))
        con.begin()
        match con.execute(f"create or replace table {bls_table(name)} as from bls_src").fetchall():
            case [(int(rows),)] if rows == expected:
                con.commit()
                return rows
            # raising leaves the block, which closes the connection: the transaction rolls back
            case [(int(rows),)]:
                raise ValueError(f"{name}: wrote {rows} rows, counted {expected}")
            case _:
                raise ValueError(f"{name}: the lake reported no row count, counted {expected}")


def fetch(db: BlsDatabase, name: str, *, run: Run, from_run: Path | None = None) -> FetchResult:
    """Download ``name`` into ``run.dir`` and sink it into the lake table ``bls_table(name)``.

    ``from_run`` is an earlier run's directory: its newest ``<name>_<stamp>.gz`` copy, if any, is
    the conditional baseline (``download(from_existing=)``), otherwise the GET is unconditional.
    """
    existing: Path | None = (
        None if from_run is None else max(from_run.glob(f"{name}_{STAMP_GLOB}.gz"), default=None)
    )
    raw: RawFile = download(db, name, run, from_existing=existing)
    rows: int = sink_bls_to_ducklake(
        db,
        name,
        raw.path,
        extracted_at=run.extracted_at,
        src_modified_at=raw.src_modified_at,
    )
    return FetchResult(
        name, raw.status, raw.src_modified_at, raw.path.stat().st_size, rows, bls_table(name)
    )
