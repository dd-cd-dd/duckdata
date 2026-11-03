"""The BLS ``time.series`` flat-file engine: discover, download and convert any database described by a ``Database``.

One BLS tabular file becomes one parquet with the same name (``raw/oe.series.parquet``,
``raw/ce.data.0.AllCESSeries.parquet``). Every survey difference (paths, schemas, null tokens, ``series_id``
layout, footnote sets) is data in the descriptor: ``oews.OE``, ``ces.CE`` and ``ces.SM``.
See ``docs/oews-extraction-plan.md`` and ``docs/ces-extraction-plan.md``.
"""

import importlib.metadata
import json
import os
import re
import ssl
import time
import zlib
from collections.abc import Generator, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Final, Literal, NamedTuple, TypedDict, TypeIs

import niquests
import polars as pl
from loguru import logger
from tenacity import RetryCallState, retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

# --------------------------------------------------------------------------------------------------------------------
# Names, constants and the database descriptor
# --------------------------------------------------------------------------------------------------------------------

type Prefix = Literal["oe", "ce", "sm"]
"""The ``/pub/time.series/<prefix>/`` directory, the file-name prefix and the cache subdirectory."""
type Survey = Literal["OE", "CE", "SM"]
"""The first two characters of every ``series_id`` in the database."""
type FileKind = Literal["table", "doc", "unknown"]
type FetchStatus = Literal["downloaded", "not_modified"]
type Json = dict[str, Json] | list[Json] | str | int | float | bool | None
"""What ``json.loads`` can actually return (typeshed says ``Any``): annotating it keeps the sidecar match typed."""

HOST: Final = "download.bls.gov"
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "cd@mallard.fish")
"""Sent in the User-Agent (Akamai 403s generic agents): set ``DD_SCRAPE_CONTACT`` to whoever is running this."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')} ({CONTACT})"
TIMEOUT_S: Final = 120.0
POLITE_DELAY_S: Final = 1.0
CHUNK_BYTES: Final = 1 << 20
MAX_WAIT_S: Final = 300.0
HOST_REFUSALS: Final = frozenset({403, 429, 503})
"""Statuses that refuse the client rather than one file (Akamai 403s the User-Agent, 429/503 throttle the host):
once one is final, every later request in the run would be refused too, and repeating a 403 risks a ban."""
CACHE_ROOT: Final = Path(".cache/bls")
"""Raw downloads land in ``CACHE_ROOT / db.prefix``: untrusted data that only polars ever reads."""
RAW: Final = Path("raw")
LISTING_TZ: Final = timezone(timedelta(hours=-5))
"""The IIS listing prints a fixed UTC-5 all year, no DST: ``5/15/2026 9:00 AM`` == ``Last-Modified: 14:00 GMT``."""
LISTING_RE: Final = re.compile(
    r'(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(\d+)\s+<A HREF="[^"]+">([^<]+)</A>', re.IGNORECASE
)
"""One file row of the ``<pre>`` index. ``<dir>`` rows (``sm/arcsm/``) have no byte count and never match."""

DATA_SCHEMA: Final = pl.Schema(
    {"series_id": pl.String, "year": pl.Int16, "period": pl.String, "value": pl.Float64, "footnote_codes": pl.String}
)
"""Every ``<prefix>.data.*`` file in every database has exactly these five columns."""
DATA_NULLABLE: Final[dict[str, str]] = {"value": "-", "footnote_codes": ""}
"""``value`` ``-`` is a suppressed observation (the footnote says why); an empty ``footnote_codes`` is no footnote."""


class Database[T: str, F: str](NamedTuple):
    """Everything that differs between two BLS ``time.series`` databases.

    ``T`` is the Literal of tabular file names and ``F`` the Literal of ``series_id`` fields, so a ``fetch`` of the
    wrong database's file is a type error. (No field may be called ``index`` or ``count``: those are tuple methods.)
    """

    prefix: Prefix
    survey: Survey
    schemas: Mapping[T, pl.Schema]
    """Exact output schema of every tabular file. Codes stay String (leading zeros, ``11--12``, ``C1``)."""
    defaults: tuple[T, ...]
    """What a bare ``fetch`` pulls: the All* data file, the series file and every mapping file."""
    data: frozenset[T]
    """Files with ``DATA_SCHEMA`` (``series_id, year, period, value, footnote_codes``)."""
    series: T
    docs: frozenset[str]
    """Prose files: ``discover`` lists them, nothing converts them."""
    nullable: Mapping[T, Mapping[str, str]]
    """``{column: null token}``: the only columns allowed to hold nulls. Every other column is asserted null-free."""
    quoted: frozenset[T]
    """Files with RFC-4180 quoted fields: read with ``quote_char='"'`` and exempt from the raw tab-count pass."""
    layout: Mapping[F, tuple[int, int]]
    """0-based ``[start, stop)`` slices of ``series_id``; every key after ``survey`` is a column of the series file."""
    id_len: int
    periods: tuple[str, ...]
    data_footnotes: tuple[str, ...]
    """Every code a data file's ``footnote_codes`` may hold."""
    suppressed: tuple[str, ...]
    """``value`` is null exactly when ``footnote_codes`` lists one of these (or the series is an unfootnoted gap)."""
    unfootnoted_gaps: tuple[str, ...]
    """The only ``series_id`` values whose ``-`` may carry no footnote: historical gaps BLS never explained."""
    series_footnotes: tuple[str, ...]
    """Every code the series file's ``footnote_codes`` may hold (a different code set from the data files)."""
    checks: Mapping[T, tuple[pl.Expr, ...]]
    """Survey-only extra invariants per file, each an aliased count of violating rows."""
    lookups: Mapping[F, tuple[T, str, str]]
    """``series_id`` field -> (mapping file, code column, label column), used by ``inspect``."""


class ListingEntry(NamedTuple):
    name: str
    size: int
    modified: datetime
    kind: FileKind


class CacheMeta(TypedDict, closed=True):
    """Sidecar ``<cache>/<name>.meta.json`` next to every downloaded file (``content_length`` = bytes on disk)."""

    url: str
    last_modified: str
    content_length: int
    fetched_at: str


class Download(NamedTuple):
    path: Path
    status: FetchStatus
    meta: CacheMeta


class FetchResult[T: str](NamedTuple):
    name: T
    status: FetchStatus
    bytes: int
    rows: int
    parquet: Path


class TransientError(Exception):
    """408/429/5xx, network failure, truncated body: worth retrying with backoff (at least ``retry_after`` seconds).

    ``status`` is the HTTP status, or 0 when the failure came before or after the response status (network, body).
    """

    def __init__(self, message: str, retry_after: float = 0.0, *, status: int = 0) -> None:
        super().__init__(message)
        self.retry_after: float = retry_after
        self.status: int = status


class PermanentError(Exception):
    """403/404 and anything else unexpected: retrying a 403 risks getting the client banned.

    ``status`` is the HTTP status, or 0 when there was none to blame (TLS certificate, malformed headers).
    """

    def __init__(self, message: str, *, status: int = 0) -> None:
        super().__init__(message)
        self.status: int = status


class InvariantError(Exception):
    """The parsed file does not match the schema or the documented invariants."""


def is_table[T: str, F: str](name: str, db: Database[T, F]) -> TypeIs[T]:
    return name in db.schemas


# --------------------------------------------------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------------------------------------------------

REMOTE_ROOT: Final = PurePosixPath("/pub/time.series")
"""Each database is the directory ``REMOTE_ROOT / db.prefix`` on ``HOST``, its files ``REMOTE_ROOT / prefix / name``."""
_SESSION: Final = niquests.Session()
"""One session for the run: the connection to ``HOST`` is kept alive between the sequential, polite requests."""
_BODY_FAILURES: Final = (niquests.exceptions.ChunkedEncodingError, niquests.exceptions.ConnectionError)
"""What ``Response.iter_raw`` raises mid-body: a reset or truncated chunked body (``ChunkedEncodingError``), a read
timeout or TLS error (``ConnectionError``, which ``niquests.exceptions.SSLError`` extends)."""
_RETRYABLE: Final = (TransientError, *_BODY_FAILURES)
"""``TransientError`` plus the mid-body failures. Connect-time failures are classified in ``_get``; a local ``OSError``
(``ENOSPC`` writing ``.part``) is deliberately not retryable."""
_BACKOFF: Final = wait_exponential_jitter(multiplier=5, max=MAX_WAIT_S)


def _wait(state: RetryCallState) -> float:
    """Exponential backoff with jitter, never sooner than the server's ``Retry-After`` (capped at ``MAX_WAIT_S``)."""
    exc: BaseException | None = state.outcome.exception() if state.outcome is not None else None
    return min(max(_BACKOFF(state), exc.retry_after if isinstance(exc, TransientError) else 0.0), MAX_WAIT_S)


def _before_sleep(state: RetryCallState) -> None:
    """Log the failed attempt, what it raised and how long the back-off is, before tenacity sleeps."""
    exc: BaseException | None = state.outcome.exception() if state.outcome is not None else None
    logger.warning(
        "attempt {} failed, retrying in {:.0f}s: {}: {}",
        state.attempt_number,
        state.upcoming_sleep,
        type(exc).__name__,
        exc,
    )


_RETRY: Final = retry(
    stop=stop_after_attempt(5),
    wait=_wait,
    retry=retry_if_exception_type(_RETRYABLE),
    before_sleep=_before_sleep,
    reraise=True,
)
"""The one retry policy shared by every request."""


@contextmanager
def _get(url: str, headers: Mapping[str, str]) -> Generator[niquests.Response]:
    """One polite GET of ``url``: yields 200/304 responses, classifies every other status and failure.

    The body is neither read nor decoded here (``stream=True``): callers pull wire bytes with ``resp.iter_raw`` so the
    gzip trailer and ``Content-Length`` checks in ``download`` see exactly what the server sent.
    """
    logger.info("GET {} ({})", url, ", ".join(f"{k}: {v}" for k, v in headers.items()) or "unconditional")
    try:
        try:
            resp: niquests.Response = _SESSION.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"} | dict(headers),
                timeout=TIMEOUT_S,
                stream=True,
                allow_redirects=False,
            )
        except niquests.exceptions.SSLError as e:
            # niquests wraps urllib3's SSLError, which wraps the ssl one: walk the chain, because a bad certificate
            # never fixes itself while a TLS EOF or reset during the handshake might.
            links: list[BaseException] = [e]
            while (link := links[-1].__cause__ or links[-1].__context__) is not None and link not in links:
                links.append(link)
            if any(isinstance(link, ssl.SSLCertVerificationError) for link in links):
                raise PermanentError(f"GET {url}: {e}") from e
            raise TransientError(f"GET {url}: {e!r}") from e
        except (niquests.exceptions.ConnectionError, niquests.exceptions.Timeout) as e:
            # DNS, unreachable, refused, reset, connect or read timeout
            raise TransientError(f"GET {url}: {e!r}") from e
        with resp:
            logger.debug("GET {}: HTTP {} {} {}", url, resp.status_code, resp.reason, dict(resp.headers))
            match resp.status_code, resp.headers.get("Retry-After", ""):
                case ((200 | 304), _):
                    yield resp
                case (429 | 503) as status, str(after) if after.isdigit():  # an HTTP-date Retry-After: plain backoff
                    raise TransientError(
                        f"GET {url}: HTTP {status} {resp.reason}, Retry-After {after}s", float(after), status=status
                    )
                case (408 | 429 | 500 | 502 | 503 | 504) as status, _:
                    raise TransientError(f"GET {url}: HTTP {status} {resp.reason}", status=status)
                case int(status), _:
                    raise PermanentError(f"GET {url}: HTTP {status} {resp.reason} (not retried)", status=status)
                case None, _:  # niquests types the status as optional; a response without one is not an HTTP response
                    raise PermanentError(f"GET {url}: response without a status line")
    finally:
        time.sleep(POLITE_DELAY_S)


@_RETRY
def discover[T: str, F: str](db: Database[T, F]) -> list[ListingEntry]:
    """List every file in the database's directory, classifying each as table, doc or unknown."""
    # pathlib drops the trailing slash, which the IIS index needs: without it the server redirects (not followed).
    with _get(f"https://{HOST}{REMOTE_ROOT / db.prefix}/", {}) as resp:
        body: bytes = b"".join(resp.iter_raw(CHUNK_BYTES))
        html: bytes = zlib.decompress(body, wbits=31) if resp.headers.get("Content-Encoding") == "gzip" else body
        return parse_listing(db, html.decode("utf-8"))


def parse_listing[T: str, F: str](db: Database[T, F], html: str) -> list[ListingEntry]:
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
                        "table" if is_table(name, db) else "doc" if name in db.docs else "unknown",
                    )
                )
    return entries


def _read_sidecar(dest: Path, meta_path: Path) -> CacheMeta | None:
    """The cached file's sidecar, or None (unconditional GET) when either is missing, malformed or the sizes differ."""
    if not (dest.is_file() and meta_path.is_file()):
        return None
    try:
        loaded: Json = json.loads(meta_path.read_text())
    except ValueError:  # JSONDecodeError / UnicodeDecodeError: truncated, emptied or hand-edited sidecar
        loaded = None
    match loaded:
        case {"url": str(url), "last_modified": str(lm), "content_length": int(n), "fetched_at": str(at)} if (
            dest.stat().st_size == n
        ):
            return CacheMeta(url=url, last_modified=lm, content_length=n, fetched_at=at)
        case _:
            logger.warning("ignoring stale or malformed cache sidecar {}", meta_path)
            return None


@_RETRY
def download[T: str, F: str](db: Database[T, F], name: T, cache: Path, *, force: bool = False) -> Download:
    """Stream one file to ``cache/name`` (via ``.part`` + atomic rename), skipping it on ``304 Not Modified``.

    The request offers gzip. A gzip body is inflated on the fly and its trailer (CRC32 + length) proves completeness
    even when the response is chunked; an identity body is checked against ``Content-Length`` when the server sends one
    (files over a few hundred KB arrive chunked without it). The cache always holds the decompressed file. Range is
    ignored by the server, so every attempt fetches the whole file again.
    """
    url: str = f"https://{HOST}{REMOTE_ROOT / db.prefix / name}"
    dest: Path = cache / name
    meta_path: Path = cache / f"{name}.meta.json"
    part: Path = cache / f"{name}.part"
    prior: CacheMeta | None = None if force else _read_sidecar(dest, meta_path)
    cache.mkdir(parents=True, exist_ok=True)
    with _get(url, {"If-Modified-Since": prior["last_modified"]} if prior else {}) as resp:
        if resp.status_code == 304:
            if prior is None:
                raise PermanentError(f"GET {name}: 304 without a conditional request")
            logger.info("{}: not modified since {}, keeping {}", name, prior["last_modified"], dest)
            return Download(dest, "not_modified", prior)
        match (
            resp.headers.get("Content-Encoding", "identity"),
            resp.headers.get("Content-Length", ""),
            resp.headers.get("Last-Modified"),
        ):
            case ("identity" | "gzip") as encoding, str(length), str(last_modified) if length.isdigit() or not length:
                declared: int | None = int(length) if length else None  # wire bytes; absent when chunked
            case encoding, length, last_modified:
                raise PermanentError(
                    f"GET {name}: unexpected Content-Encoding/Content-Length/Last-Modified "
                    f"({encoding!r}, {length!r}, {last_modified!r})"
                )
        started: float = time.monotonic()
        inflate = zlib.decompressobj(wbits=31)  # gzip framing only; unused for identity
        wire: int = 0
        try:
            with part.open("wb") as fh:
                # iter_raw streams the wire bytes undecoded: niquests must not inflate, or the trailer check and the
                # Content-Length comparison below would be meaningless.
                for chunk in resp.iter_raw(CHUNK_BYTES):
                    wire += len(chunk)
                    fh.write(inflate.decompress(chunk) if encoding == "gzip" else chunk)
                if encoding == "gzip":
                    fh.write(inflate.flush())
        except (zlib.error, *_BODY_FAILURES) as e:  # corrupt gzip, reset, timeout, truncated body: fetched again
            part.unlink(missing_ok=True)
            what: str = "corrupt gzip body" if isinstance(e, zlib.error) else "body failed"
            raise TransientError(f"GET {name}: {what} after {wire:,} bytes: {e}") from e
        except BaseException:  # ENOSPC, Ctrl-C: never leave up to 1.26 GB of .part behind
            part.unlink(missing_ok=True)
            raise
        size: int = part.stat().st_size
        logger.info(
            "{}: {:,} bytes ({:,} on the wire, {}) in {:.1f}s", name, size, wire, encoding, time.monotonic() - started
        )
    problem: str = (
        f"truncated gzip stream after {wire:,} bytes"
        if encoding == "gzip" and not (inflate.eof and not inflate.unused_data)
        else f"short body, {wire:,} of {declared:,} bytes"
        if declared is not None and wire != declared
        else ""
    )
    if problem:
        part.unlink()
        raise TransientError(f"GET {name}: {problem}")
    part.replace(dest)
    meta = CacheMeta(
        url=url,
        last_modified=last_modified,
        content_length=size,
        fetched_at=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    meta_part: Path = cache / f"{name}.meta.json.part"
    try:
        meta_part.write_text(json.dumps(meta, indent=2))
        meta_part.replace(meta_path)  # atomic, so a crash can never leave a half-written sidecar
    except BaseException:  # ENOSPC, Ctrl-C: the file is cached but sidecar-less, so the next run fetches it again
        meta_part.unlink(missing_ok=True)
        raise
    return Download(dest, "downloaded", meta)


# --------------------------------------------------------------------------------------------------------------------
# Convert
# --------------------------------------------------------------------------------------------------------------------


def scan_table[T: str, F: str](db: Database[T, F], name: T, src: Path) -> pl.LazyFrame:
    """Lazily read one BLS file into exactly ``db.schemas[name]``: everything read as String, stripped, strictly cast.

    Only the columns in ``db.nullable[name]`` can become null (from their single null token); an unseen token in a typed
    column raises at collect time instead of being silently nulled.
    """
    lf: pl.LazyFrame = pl.scan_csv(
        src,
        separator="\t",
        quote_char='"' if name in db.quoted else None,
        infer_schema=False,
        with_column_names=lambda cols: [c.strip() for c in cols],  # series_id/value headers are space-padded
        empty_string_is_null=False,
        truncate_ragged_lines=False,
        raise_if_empty=True,
    )
    schema: pl.Schema = db.schemas[name]
    nullable: Mapping[str, str] = db.nullable.get(name, {})
    if (got := lf.collect_schema().names()) != schema.names():
        raise InvariantError(f"{name}: header {got} != expected {schema.names()}")
    exprs: list[pl.Expr] = []
    for col, dtype in schema.items():
        e: pl.Expr = pl.col(col).str.strip_chars()
        e = (
            pl.when(e != nullable[col]).then(e) if col in nullable else e
        )  # elementwise, so it streams (replace doesn't)
        e = (
            e.replace_strict({"T": True, "F": False}, return_dtype=pl.Boolean)
            if dtype == pl.Boolean
            else e
            if dtype == pl.String
            else e.cast(dtype, strict=True)
        )
        exprs.append(e.alias(col))
    out: pl.LazyFrame = lf.select(exprs)
    if (final := out.collect_schema()) != schema:
        raise InvariantError(f"{name}: schema {final} != expected {schema}")
    return out


def check_invariants[T: str, F: str](db: Database[T, F], name: T, lf: pl.LazyFrame, src: Path) -> int:
    """Run every invariant on the written parquet ``lf`` (plus a structural pass over ``src``) in one collect.

    Returns the row count; raises ``InvariantError`` listing each violated check with its count. The structural pass
    exists because polars pads a short row with ``""`` (indistinguishable from an empty field): every raw line must
    have exactly ``len(schema) - 1`` tabs, and the parquet must have one row per non-header line. Quoted files are
    exempt (RFC-4180 fields may hold tabs); a short row there still fails the strict casts of trailing typed columns.
    """
    nullable: Mapping[str, str] = db.nullable.get(name, {})
    sid: pl.Expr = pl.col("series_id")
    checks: list[pl.Expr] = [
        pl.col(c).null_count().alias(f"nulls in {c}") for c in db.schemas[name].names() if c not in nullable
    ]
    # footnote_codes is a comma-separated list ("E,F" on ce 2025 M10); null splits to null, which .sum() skips.
    codes: pl.Expr = pl.col("footnote_codes").str.split(",")
    if name in db.data:
        suppressed: pl.Expr = codes.list.eval(pl.element().is_in(db.suppressed)).list.any().fill_null(False)
        checks.extend(
            (
                (
                    pl.col("value").is_null()
                    & ~suppressed
                    & ~(pl.col("footnote_codes").is_null() & sid.is_in(db.unfootnoted_gaps))
                )
                .sum()
                .alias(f"value null <> footnote in {db.suppressed}: null without one"),
                (pl.col("value").is_not_null() & suppressed)
                .sum()
                .alias(f"value null <> footnote in {db.suppressed}: footnote with a value"),
                (~codes.list.eval(pl.element().is_in(db.data_footnotes)).list.all())
                .sum()
                .alias(f"footnote not in {db.data_footnotes}"),
                (~pl.col("period").is_in(db.periods)).sum().alias(f"period not in {db.periods}"),
                ((pl.col("period") == "M13") & (sid.str.slice(2, 1) != "U")).sum().alias("M13 on a seasonal series"),
                ((sid.str.len_chars() != db.id_len) | ~sid.str.starts_with(db.survey))
                .sum()
                .alias(f"series_id not {db.id_len} chars starting {db.survey}"),
            )
        )
    if name == db.series:
        fields: list[str] = [f for f in db.layout if f != "survey"]
        checks.extend(
            (
                (pl.concat_str(pl.lit(db.survey), *(pl.col(f) for f in fields)) != sid)
                .sum()
                .alias(f"series_id <> {db.survey}+{'+'.join(fields)}"),
                (sid.str.len_chars() != db.id_len).sum().alias(f"series_id length <> {db.id_len}"),
                *(
                    (~pl.col(c).is_in(db.periods)).sum().alias(f"{c} not in {db.periods}")
                    for c in ("begin_period", "end_period")
                ),
                (~codes.list.eval(pl.element().is_in(db.series_footnotes)).list.all())  # null (no note) is allowed
                .sum()
                .alias(f"footnote_codes not in {db.series_footnotes}"),
            )
        )
    checks.extend(db.checks.get(name, ()))
    parsed: pl.LazyFrame = lf.select(pl.len().alias("rows"), *checks)
    if name not in db.quoted:
        lines: pl.LazyFrame = pl.scan_csv(
            src, has_header=False, separator="\x1f", quote_char=None, infer_schema=False, new_columns=["line"]
        ).select(
            # A blank line reads as null here but as a row of "" in scan_table: count it as 0 tabs so it is flagged.
            (pl.col("line").fill_null("").str.count_matches("\t", literal=True) != len(db.schemas[name]) - 1)
            .sum()
            .alias("ragged lines"),
            (pl.len() - 1).alias("source lines"),
        )
        parsed = (
            pl.concat([parsed, lines], how="horizontal")
            .with_columns((pl.col("rows") != pl.col("source lines")).alias("rows <> source lines"))
            .drop("source lines")
        )
    # Pinned: "auto" streams on polars 2.1, but in-memory (POLARS_ENGINE_AFFINITY) doubles the All* peak RSS.
    summary: pl.DataFrame = parsed.cast(pl.Int64).collect(engine="streaming")
    violations: pl.DataFrame = summary.unpivot(index="rows", variable_name="check", value_name="violations").filter(
        pl.col("violations") > 0
    )
    if not violations.is_empty():
        with pl.Config(fmt_str_lengths=120, tbl_width_chars=200):
            raise InvariantError(f"{name}: invariants violated\n{violations}")
    match summary.item(0, "rows"):
        case int(rows):
            return rows
        case other:
            raise InvariantError(f"{name}: row count is not an int: {other!r}")


def convert[T: str, F: str](db: Database[T, F], name: T, src: Path, out_dir: Path, meta: CacheMeta) -> int:
    """Stream ``src`` into ``out_dir/<name>.parquet`` (zstd, provenance in the file metadata) and return its row count.

    The parquet is written as ``.part``, re-scanned for the invariants, and only then renamed; any failure deletes it.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    part: Path = out_dir / f"{name}.parquet.part"
    try:
        scan_table(db, name, src).sink_parquet(
            part,
            compression="zstd",
            metadata={
                "source_url": meta["url"],
                "last_modified": meta["last_modified"],
                "fetched_at": meta["fetched_at"],
                "content_length": str(meta["content_length"]),
            },
            engine="streaming",
        )
        rows: int = check_invariants(db, name, pl.scan_parquet(part), src)
    except BaseException:  # invariant, parse, Ctrl-C mid-sink: never leave a partial .parquet.part behind
        part.unlink(missing_ok=True)
        raise
    part.replace(out_dir / f"{name}.parquet")
    return rows


def fetch[T: str, F: str](
    db: Database[T, F],
    names: Sequence[T],
    *,
    cache: Path,
    out: Path = RAW,
    force: bool = False,
) -> Iterator[FetchResult[T]]:
    """Download (conditionally) into ``cache`` and convert each file in turn, yielding as each one lands in ``out``.

    ``cache`` is the database's download directory, by convention ``CACHE_ROOT / db.prefix`` (``.cache/bls/ce``).
    """
    for name in names:
        dl: Download = download(db, name, cache, force=force)
        rows: int = convert(db, name, dl.path, out, dl.meta)
        yield FetchResult(name, dl.status, dl.meta["content_length"], rows, out / f"{name}.parquet")
