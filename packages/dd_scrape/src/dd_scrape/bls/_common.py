"""The BLS ``time.series`` flat-file engine: discover, download and convert any database described by a ``Database``.

One BLS tabular file becomes one parquet with the same name (``raw/oe.series.parquet``,
``raw/ce.data.0.AllCESSeries.parquet``). Every survey difference (directory, schemas, quoting) is data in the
descriptor: ``_oews.OE``, ``_ces.CE`` and ``_ces.SM``. A database has two kinds of tabular file: the *fixed* tables
(mapping files and the series file, each with its own schema in ``db.schemas``) and the ``<prefix>.data.*`` files,
which all share ``DATA_SCHEMA`` and are recognised by name pattern, so their universe comes from the directory listing,
not from code.

HTTP is one ``niquests.Session`` (gzip, keep-alive, connection-level retries with ``Retry-After``) plus one tenacity
``retry`` on each request for failures mid-body. Every extraction is a ``Run``: its raw files land in their own
``<cache>/bls_<stamp>`` directory, each named ``<name>_<stamp>`` after the server's ``Last-Modified``, and every parquet
it writes carries the run's start in ``dd_extracted_at`` and that ``Last-Modified`` in ``dd_src_modified_at``, so a
parquet can always be traced to the exact bytes it came from. Caching is explicit: given an earlier run's raw file
(``from_existing``), a download sends the stamp in its name as ``If-Modified-Since`` and a ``304`` converts that file
again instead of copying it. See ``docs/oews-extraction-plan.md`` and ``docs/ces-extraction-plan.md`` for the data.
"""

import importlib.metadata
import os
import re
import time
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path, PurePosixPath
from typing import Final, Literal, NamedTuple

import niquests
import polars as pl
from loguru import logger
from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception_type,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from urllib3 import Retry

from dd_scrape.bls._schemas import DATA_SCHEMA, NULL_TOKENS

type Prefix = Literal["oe", "ce", "sm"]
"""The ``/pub/time.series/<prefix>/`` directory and the file-name prefix."""
type FileKind = Literal["table", "data", "doc", "unknown"]
"""How ``discover`` classifies a listed file: a fixed table (in ``db.schemas``), a ``<prefix>.data.*`` file (by
pattern), a prose file (in ``db.docs``), or something new that nothing converts."""
type FetchStatus = Literal["downloaded", "not_modified"]

HOST: Final = "download.bls.gov"
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "cd@mallard.fish")
"""Sent in the User-Agent (Akamai 403s generic agents): set ``DD_SCRAPE_CONTACT`` to whoever is running this."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')} ({CONTACT})"
REMOTE_ROOT: Final = PurePosixPath("/pub/time.series")
"""Each database is the directory ``REMOTE_ROOT / db.prefix`` on ``HOST``, its files ``REMOTE_ROOT / prefix / name``."""
SOURCE: Final = "bls"
"""The data source's name: the prefix of every run directory."""
CACHE_ROOT: Final = Path(".cache")
"""Each run's raw downloads land in ``CACHE_ROOT / "bls_<stamp>"``: untrusted data that only polars ever reads."""
RAW: Final = Path("raw")
RUN_STAMP: Final = "%Y%m%dT%H%M%SZ"
"""ISO 8601 basic format, UTC, whole seconds: run directories and raw files sort by time and carry no ``:``."""
STAMP_GLOB: Final = "[0-9]" * 8 + "T" + "[0-9]" * 6 + "Z"
"""A ``RUN_STAMP`` as a glob: ``<name>_<STAMP_GLOB>`` matches the raw copies of ``name`` and never a ``.part``."""
EXTRACTED_AT: Final = "dd_extracted_at"
"""The first lineage column appended to every parquet, ``Datetime("us", "UTC")``: the start of the run that wrote it,
the same instant as the run directory's stamp."""
SRC_MODIFIED_AT: Final = "dd_src_modified_at"
"""The second lineage column, ``Datetime("us", "UTC")``, never null: the server's ``Last-Modified`` of the bytes the
parquet came from, the same instant as the raw file's stamp."""
TIMEOUT_S: Final = 120.0
POLITE_DELAY_S: Final = 1.0
CHUNK_BYTES: Final = 1 << 20
LISTING_TZ: Final = timezone(timedelta(hours=-5))
"""The IIS listing prints a fixed UTC-5 all year, no DST: ``5/15/2026 9:00 AM`` == ``Last-Modified: 14:00 GMT``."""
LISTING_RE: Final = re.compile(
    r'(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(\d+)\s+<A HREF="[^"]+">([^<]+)</A>', re.IGNORECASE
)
"""One file row of the ``<pre>`` index. ``<dir>`` rows (``sm/arcsm/``) have no byte count and never match."""
DATA_FILE_REST: Final = r"[A-Za-z0-9.]+"
"""What may follow ``<prefix>.data.`` in a data file name (``0.AllCESSeries``, ``00a.TotalNonfarm.Employment``,
``Goog``): no separators or spaces, so a name can never escape the database's directory in a URL or cache path."""


class Database(NamedTuple):
    """Everything that differs between two BLS ``time.series`` databases.

    Data files are not enumerated here: any ``<prefix>.data.*`` name is one (``is_data_file``) and the listing
    (``discover``) is their universe. (No field may be called ``index`` or ``count``: those are tuple methods.)
    """

    prefix: Prefix
    schemas: Mapping[str, pl.Schema]
    """Exact output schema of every fixed table, in fetch order. Codes stay String (leading zeros, ``11--12``)."""
    all_data: str
    """The one data file that is the union of every other: the only data file in ``defaults``."""
    quoted: frozenset[str] = frozenset()
    """Files with RFC-4180 quoted fields (read with ``quote_char='"'``); every other file has no quoting at all."""
    docs: frozenset[str] = frozenset()
    """Prose files: ``discover`` lists them, nothing converts them."""

    @property
    def defaults(self) -> tuple[str, ...]:
        """What a bare ``fetch`` pulls: every fixed table and ``all_data``."""
        return (*self.schemas, self.all_data)


class Run(NamedTuple):
    """One extraction: when it started and the directory its downloads land in (``start`` creates both).

    A run knows nothing of other runs: what a download is compared against is passed in explicitly.
    """

    extracted_at: datetime
    """Whole UTC seconds: ``dd_extracted_at`` of every parquet this run writes, and the stamp of ``dir``."""
    dir: Path

    @classmethod
    def start(cls, cache: Path = CACHE_ROOT) -> Run:
        """Create ``cache/bls_<now>`` (an existing one, from a run started this same second, is an error)."""
        at: datetime = datetime.now(UTC).replace(microsecond=0)
        run: Run = cls(at, cache / f"{SOURCE}_{at:{RUN_STAMP}}")
        run.dir.mkdir(parents=True)
        logger.info("run {} started at {:%Y-%m-%dT%H:%M:%SZ}", run.dir, at)
        return run


class ListingEntry(NamedTuple):
    name: str
    size: int
    modified: datetime
    kind: FileKind


class Download(NamedTuple):
    """What ``download`` hands ``convert``: the raw file to read, how it got there, and its ``Last-Modified``."""

    path: Path
    status: FetchStatus
    src_modified_at: datetime


class FetchResult(NamedTuple):
    name: str
    status: FetchStatus
    src_modified_at: datetime
    bytes: int
    rows: int
    parquet: Path


def is_data_file(name: str, prefix: Prefix) -> bool:
    """True when ``name`` is ``<prefix>.data.<DATA_FILE_REST>``: every such file has ``DATA_SCHEMA``."""
    return re.fullmatch(rf"{prefix}\.data\.{DATA_FILE_REST}", name) is not None


def schema_of(db: Database, name: str) -> pl.Schema:
    """The exact schema of one file of ``db``, or ``ValueError`` for a name that is not a file of this database."""
    if is_data_file(name, db.prefix):
        return DATA_SCHEMA
    if name in db.schemas:
        return db.schemas[name]
    raise ValueError(f"not a {db.prefix} file (one of {', '.join(db.schemas)} or {db.prefix}.data.<name>): {name!r}")


# --------------------------------------------------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------------------------------------------------

SESSION: Final = niquests.Session(
    base_url=f"https://{HOST}",
    headers={"User-Agent": USER_AGENT},
    timeout=TIMEOUT_S,
    retries=Retry(total=5, backoff_factor=2, backoff_max=120, status_forcelist=(408, 429, 500, 502, 503, 504)),
)
"""One session for the run: keep-alive between the sequential requests, gzip decoded by niquests, and urllib3 retrying
connection failures and throttling statuses (honouring ``Retry-After``) before a response is ever returned."""


def _log_retry(state: RetryCallState) -> None:
    exc: BaseException | None = state.outcome.exception() if state.outcome is not None else None
    logger.warning("attempt {} failed, retrying in {:.0f}s: {!r}", state.attempt_number, state.upcoming_sleep, exc)


RETRY: Final = retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(niquests.exceptions.RequestException)
    & retry_if_not_exception_type(niquests.exceptions.HTTPError),
    before_sleep=_log_retry,
    reraise=True,
)
"""Retries a whole request on what the session's own retries cannot cover: a body that fails mid-stream (reset, read
timeout, truncated chunked body) or a connection that outlived urllib3's attempts. A final HTTP error status (403, 404,
a 503 that outlived ``Retry``) is not retried: repeating a 403 risks a ban. A local ``OSError`` (disk full) is not
retried either."""


def _get(path: str, headers: Mapping[str, str]) -> niquests.Response:
    """One polite streaming GET of ``path`` on ``HOST``: sleeps first, raises ``HTTPError`` on any 4xx/5xx."""
    time.sleep(POLITE_DELAY_S)
    logger.info("GET {}{} {}", HOST, path, dict(headers) or "")
    resp: niquests.Response = SESSION.get(path, headers=dict(headers), stream=True)
    logger.debug("GET {}: HTTP {} {}", path, resp.status_code, dict(resp.headers))
    return resp.raise_for_status()


@RETRY
def discover(db: Database) -> list[ListingEntry]:
    """List every file in the database's directory, classifying each as table, data, doc or unknown."""
    # pathlib drops the trailing slash, which the IIS index needs: without it the server redirects.
    with _get(f"{REMOTE_ROOT / db.prefix}/", {}) as resp:
        return parse_listing(db, b"".join(resp.iter_content(CHUNK_BYTES)).decode())


def parse_listing(db: Database, html: str) -> list[ListingEntry]:
    """Parse the IIS ``<pre>`` directory index into entries (modified times are tz-aware, fixed ``LISTING_TZ``)."""
    entries: list[ListingEntry] = []
    for m in LISTING_RE.finditer(html):
        match m.groups():
            case (str(day), str(clock), str(size), str(name)):
                entries.append(
                    ListingEntry(
                        name,
                        int(size),
                        datetime.strptime(f"{day} {clock}", "%m/%d/%Y %I:%M %p").replace(tzinfo=LISTING_TZ),
                        "table"
                        if name in db.schemas
                        else "data"
                        if is_data_file(name, db.prefix)
                        else "doc"
                        if name in db.docs
                        else "unknown",
                    )
                )
    return entries


@RETRY
def download(db: Database, name: str, run: Run, *, from_existing: Path | None = None) -> Download:
    """Stream one file to ``run.dir/<name>_<Last-Modified stamp>``, unless ``from_existing`` is still current.

    ``from_existing`` is a raw copy of ``name`` that an earlier run downloaded: the stamp in its name goes back as
    ``If-Modified-Since`` and a ``304`` returns that very path, so ``convert`` reads it where it is (nothing is linked
    or copied). Without it the GET is unconditional. A ``from_existing`` whose name is not ``<name>_<RUN_STAMP>``, or a
    ``200`` without a ``Last-Modified``, is a ``ValueError``. The body streams to a ``.part`` sibling that is renamed
    onto the stamped name only once it is complete, so a partial download never carries a valid stamp.
    """
    since: datetime | None = (
        None
        if from_existing is None
        else datetime.strptime(from_existing.name.removeprefix(f"{name}_"), RUN_STAMP).replace(tzinfo=UTC)
    )
    headers: dict[str, str] = {} if since is None else {"If-Modified-Since": format_datetime(since, usegmt=True)}
    with _get(f"{REMOTE_ROOT / db.prefix / name}", headers) as resp:
        if resp.status_code == 304:
            if from_existing is None or since is None:
                raise ValueError(f"{name}: HTTP 304 to an unconditional request")
            logger.info("{}: not modified since {}, reading {}", name, headers["If-Modified-Since"], from_existing)
            return Download(from_existing, "not_modified", since)
        if (last_modified := resp.headers.get("Last-Modified")) is None:
            raise ValueError(f"{name}: HTTP {resp.status_code} without a Last-Modified header")
        src_modified_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        dest: Path = run.dir / f"{name}_{src_modified_at:{RUN_STAMP}}"
        part: Path = dest.with_name(dest.name + ".part")
        with part.open("wb") as fh:
            for chunk in resp.iter_content(CHUNK_BYTES):
                fh.write(chunk)
        part.replace(dest)
    logger.info("{}: {:,} bytes -> {}", name, dest.stat().st_size, dest)
    return Download(dest, "downloaded", src_modified_at)


# --------------------------------------------------------------------------------------------------------------------
# Convert
# --------------------------------------------------------------------------------------------------------------------


def scan_table(db: Database, name: str, src: Path) -> pl.LazyFrame:
    """Lazily read one BLS file into exactly its ``schema_of`` schema.

    Every field is read as a String and stripped (headers, ids and values are space-padded), then cast strictly, so an
    unexpected token raises at sink time instead of becoming null. Only the ``NULL_TOKENS`` columns can be null.
    """
    schema: pl.Schema = schema_of(db, name)
    lf: pl.LazyFrame = pl.scan_csv(
        src,
        separator="\t",
        quote_char='"' if name in db.quoted else None,
        infer_schema=False,
        with_column_names=lambda cols: [c.strip() for c in cols],
        empty_string_is_null=False,
        raise_if_empty=True,
    )
    if (got := lf.collect_schema().names()) != schema.names():
        raise ValueError(f"{name}: columns {got} != expected {schema.names()}")
    exprs: list[pl.Expr] = []
    for col, dtype in schema.items():
        e: pl.Expr = pl.col(col).str.strip_chars()
        if col in NULL_TOKENS:
            e = pl.when(e != NULL_TOKENS[col]).then(e)
        if dtype == pl.Boolean:  # T / F
            e = e.replace_strict({"T": True, "F": False}, return_dtype=pl.Boolean)
        exprs.append(e.cast(dtype, strict=True).alias(col))
    return lf.select(exprs)


def convert(db: Database, name: str, src: Path, out: Path, *, extracted_at: datetime, src_modified_at: datetime) -> int:
    """Stream ``src`` into ``out/<name>.parquet`` (zstd) and return its row count.

    The parquet is ``schema_of(db, name)`` plus ``EXTRACTED_AT`` and ``SRC_MODIFIED_AT``, every row stamped with both
    (tz-aware) datetimes. The sink writes a ``.part`` sibling that is renamed onto the parquet only once it is complete
    (polars leaves a partial file behind when a sink fails), so ``out`` never holds a half-written parquet.
    """
    out.mkdir(parents=True, exist_ok=True)
    parquet: Path = out / f"{name}.parquet"
    part: Path = parquet.with_name(parquet.name + ".part")
    scan_table(db, name, src).with_columns(
        pl.lit(extracted_at).alias(EXTRACTED_AT), pl.lit(src_modified_at).alias(SRC_MODIFIED_AT)
    ).sink_parquet(part, compression="zstd", engine="streaming")
    part.replace(parquet)
    match pl.scan_parquet(parquet).select(pl.len()).collect().item():
        case int(rows):
            return rows
        case other:
            raise ValueError(f"{name}: row count is not an int: {other!r}")


def fetch(db: Database, name: str, *, run: Run, out: Path = RAW, from_run: Path | None = None) -> FetchResult:
    """Download ``name`` into ``run.dir`` and convert it to ``out/<name>.parquet``.

    ``from_run`` is an earlier run's directory: its newest ``<name>_<stamp>`` copy, if it has one, is the conditional
    baseline (``download(from_existing=)``), otherwise the GET is unconditional. A name that is not a file of ``db`` is
    a ``ValueError`` before any request; a data file the server does not have is an ``HTTPError``.
    """
    schema_of(db, name)
    existing: Path | None = None if from_run is None else max(from_run.glob(f"{name}_{STAMP_GLOB}"), default=None)
    got: Download = download(db, name, run, from_existing=existing)
    rows: int = convert(db, name, got.path, out, extracted_at=run.extracted_at, src_modified_at=got.src_modified_at)
    return FetchResult(name, got.status, got.src_modified_at, got.path.stat().st_size, rows, out / f"{name}.parquet")
