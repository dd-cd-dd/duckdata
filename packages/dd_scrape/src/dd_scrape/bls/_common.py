"""What the BLS dataset modules share: the session, runs, raw files, and the ``time.series`` sink.

Nothing here branches on the dataset (QCEW's checks and sink live in ``_qcew``). A run directory is
lineage only: ``fetch`` compares against the ``Last-Modified`` the lake's rows carry, never an
earlier run.
"""

import gzip
import importlib.metadata
import io
import os
import re
import time
import zipfile
from collections.abc import Iterable, Iterator, Mapping
from datetime import UTC, date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple

import attrs
import duckdb
import niquests
import polars as pl
from cyclopts import Parameter
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from urllib3 import Retry

from dd_scrape._lineage import stamp
from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase
from duckdata import AS_AT_DATE, LINEAGE, open_lake, transaction

CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "cd@mallard.fish")
"""Sent in the User-Agent (Akamai 403s generic agents): set ``DD_SCRAPE_CONTACT`` to whoever is
running this."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')} ({CONTACT})"
CACHE_ROOT: Final = Path(".cache")
"""Each run's raw downloads land in ``CACHE_ROOT / "bls_<stamp>"``: untrusted data that only polars
ever reads."""
BLS_RAW: Final = "bls.raw"
"""The lake schema every BLS table lives in: DuckLake schema ``raw`` nested in ``bls``, both created
by ``incubator/V1__bls_raw_schema.sql``."""
RUN_STAMP: Final = "%Y%m%dT%H%M%SZ"
"""ISO 8601 basic format, UTC, whole seconds: run directories and raw files sort by time and carry
no ``:``."""
POLITE_DELAY_S: Final = 1.0
"""Seconds ``SESSION`` waits before each request it sends (its ``pre_request`` hook)."""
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
    """One extraction: its start and the cache root ``dir`` lives in.

    The start is whole UTC seconds: every row's ``dd_sourced_at`` and the stamp of ``dir``.
    """

    sourced_at: datetime
    cache: Path

    @property
    def dir(self) -> Path:
        """Where this run's raw downloads land."""
        return self.cache / f"bls_{self.sourced_at:{RUN_STAMP}}"


class ListingEntry(NamedTuple):
    name: str
    size: int
    modified: datetime
    kind: Literal["table", "data", "doc", "unknown"]
    """How ``discover`` classifies the file: a fixed table (in ``db.schemas``), a data file (by
    ``is_data_file``), a prose file (in ``db.docs``), or something new that nothing sinks."""


class RawFile(NamedTuple):
    """What each dataset's ``download`` returns: the raw bytes to read and their lineage."""

    path: Path
    """``run.dir/<name>_<stamp>.gz``, freshly written by ``store_raw``."""
    as_at: datetime
    """The response's ``Last-Modified`` in UTC: the stamp in ``path``'s name and every sunk row's
    ``dd_as_at_date``."""


class FetchResult(NamedTuple):
    name: str
    status: Literal["downloaded", "unchanged"]
    """What ``fetch`` did for the file: ``downloaded`` (a fresh raw file in ``run.dir``, sunk), or
    ``unchanged`` (the lake already holds the file's rows from the very upload BLS serves now, so
    nothing was downloaded or sunk: ``bytes`` and ``rows`` are 0)."""
    as_at: datetime
    """The ``Last-Modified`` of the upload the lake now holds: its rows' ``dd_as_at_date``."""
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
    """The flags every dataset's ``fetch`` reads; each dataset's subclass adds ``dataset``.

    ``Parameter(name="*")`` flattens the fields into ``dd-scrape bls fetch``'s own flags, so the
    Attributes below are their help.

    Attributes
    ----------
    force
        Download and sink every file even when the lake already holds its rows from the upload BLS
        serves now (without it such a file is unchanged: one HEAD, not downloaded, not sunk).
    """

    force: bool = False


@attrs.frozen(kw_only=True)
class OewsArgs(FetchArgs):
    """``FetchArgs`` for ``oews.fetch``."""

    dataset: Literal["oe"] = "oe"


@attrs.frozen(kw_only=True)
class CesArgs(FetchArgs):
    """``FetchArgs`` for ``ces.fetch``: ``ce`` national, ``sm`` state and metro."""

    dataset: Literal["ce", "sm"]


type Qtr = Literal["1", "2", "3", "4"]
"""A calendar quarter as QCEW's ``qtr`` column writes it (the annual files' ``A`` is not one)."""


@attrs.frozen(kw_only=True)
class QcewArgs(FetchArgs):
    """``FetchArgs`` for ``qcew.fetch``.

    Attributes
    ----------
    qtr
        Only this quarter of a ``qcew.<year>_qtrly_singlefile`` (``bls fetch --quarter``): the
        whole yearly zip is still downloaded (BLS publishes no smaller one), but only that
        quarter's rows are compared, sunk and replaced, the file's other quarters untouched.
        ``None`` is the whole file. Set on a title or an annual file, the fetch is a ``ValueError``.
    """

    dataset: Literal["qcew"] = "qcew"
    qtr: Qtr | None = None


def is_data_file(name: str, db: BlsDatabase) -> bool:
    """True when ``name`` is a data file of the ``time.series`` database ``db``.

    A data file is named ``<prefix>.data.<stem>``, the stem ASCII letters, digits and dots
    (``ce.data.0.AllCESSeries``, ``sm.data.1.AllData``). Data files are not listed in code (2 in
    oe, 55 in ce, 86 in sm, and BLS adds and renames them), so the directory listing is their
    universe and a name is recognised by its shape: ``discover`` uses this to tell data from unknown
    files, ``file_schema`` to accept one. It is also the guard on a name typed at the CLI: the name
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
    ``download`` and ``served_modified`` call it through ``file_url``, ``table_as_at`` and the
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
    hooks={
        "pre_request": [
            lambda _: time.sleep(POLITE_DELAY_S),
            lambda req: logger.info(f"{req.method} {req.url}"),
        ]
    },
)
"""One keep-alive session for every request, gzip decoded by niquests. Its ``pre_request`` hooks
wait ``POLITE_DELAY_S`` and log every request it sends, each redirect hop and ``RETRY`` attempt
included (urllib3's own retries happen inside one send and back off instead). Callers call
``.raise_for_status()`` themselves: a ``response`` hook is typed over ``PreparedRequest |
Response``, so it cannot. Its urllib3 ``Retry`` covers everything *before* a response is returned:
connection failures and 408/429/5xx statuses, with back-off and ``Retry-After``."""

RETRY: Final = retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ContentDecodingError,
            niquests.exceptions.ConnectionError,
        )
    ),
    reraise=True,
)
"""Repeats a request whose body broke after the response arrived, up to 4 times with jittered
back-off: what ``iter_content`` raises (``ChunkedEncodingError``, ``ContentDecodingError``, or a
``ConnectionError`` for a read timeout or SSL error). A final status ``Retry`` gave up on
(``RetryError``, ``HTTPError``) is not repeated: repeating a 403 or a 429 risks a ban. A connect
failure that exhausted ``Retry`` is also a ``ConnectionError``, so it is repeated."""


@RETRY
def page(url: str) -> str:
    """One GET of the index page ``url``, decoded: what every ``discover`` and page-read parses."""
    with SESSION.get(url, stream=True).raise_for_status() as resp:
        return b"".join(resp.iter_content(CHUNK_BYTES)).decode()


@RETRY
def served_modified(db: BlsDatabase, name: str) -> datetime:
    """One HEAD of the ``time.series`` file ``name`` of ``db``: the ``Last-Modified`` served now.

    In UTC: the instant a ``download`` now would stamp the raw file and every sunk row with, which
    ``_oews.fetch`` and ``_ces.fetch`` compare with ``table_as_at``. A HEAD without a
    ``Last-Modified`` is a ``ValueError``, and so is a name that is not a file of ``db``, before any
    request. QCEW has its own ``_qcew.head``, which also reads the size its ``discover`` lists.
    """
    last_modified: str | None = (
        SESSION.head(file_url(db, name), allow_redirects=True)
        .raise_for_status()
        .headers.get("Last-Modified")
    )
    if last_modified is None:
        raise ValueError(f"{name}: HEAD without a Last-Modified")
    return parsedate_to_datetime(last_modified).astimezone(UTC)


def unzipped(name: str, chunks: Iterable[bytes], suffix: str = "") -> Iterator[bytes]:
    """The one member named ``*<suffix>`` (any case) of the zip ``chunks``, in 1 MiB chunks.

    The zip is read into memory whole because ``zipfile`` must seek (324 MB at most, the 2023 QCEW
    quarterly); the member streams out CRC-checked, so a corrupt one raises at its end. No member
    or several is a ``ValueError``, a body that is not a zip a ``zipfile.BadZipFile``; both, like
    the read of ``chunks`` itself, happen at the first ``next``: inside ``store_raw``.
    """
    buf: io.BytesIO = io.BytesIO()
    buf.writelines(chunks)
    with zipfile.ZipFile(buf) as zf:
        members: list[str] = [m for m in zf.namelist() if m.lower().endswith(suffix)]
        if len(members) != 1:
            raise ValueError(
                f"{name}: {len(members)} zip members named *{suffix}, expected 1: {members}"
            )
        with zf.open(members[0]) as body:
            yield from iter(lambda: body.read(CHUNK_BYTES), b"")


def store_raw(
    run: Run, name: str, as_at: datetime, chunks: Iterable[bytes], *, level: int = 1
) -> Path:
    """Gzip ``chunks`` into ``run.dir/<name>_<stamp>.gz`` and return it; nothing is left on failure.

    On any failure, including one raised while producing ``chunks`` (a zip CRC is found only at
    the member's end) or a Ctrl-C, the file is deleted. It takes chunks, not a whole body, because
    the bodies are big: the largest QCEW member is the 2023 quarterly CSV, 2,244,163,685 B, and
    ``_qcew.with_filename`` over one whole chunk allocates about 4.4x its input on top of it
    (665 MB for a 150 MB body, against 7.5 MB fed in ``CHUNK_BYTES`` chunks), so read whole it
    would peak around 12 GB where streamed it stays at a few MiB; ``sm.data.1.AllData`` is 547 MB.
    Streaming is also the None-free way to read a niquests body (``iter_content`` is
    ``Generator[bytes]``, ``content`` is ``bytes | None``). Gzip ``level`` 1 (0, stored, for a body
    that is already deflated: an OEWS history ``.xlsx``), its header stamped with
    ``as_at`` rather than the download time, so the same body always gives the same
    bytes. A hard kill can leave a truncated ``.gz``, but only in a dead run directory, which
    nothing reads.
    """
    dest: Path = run.dir / f"{name}_{as_at:{RUN_STAMP}}.gz"
    try:
        with gzip.GzipFile(dest, "wb", level, mtime=int(as_at.timestamp())) as fh:
            fh.writelines(chunks)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return dest


def bls_table(name: str) -> str:
    """The lake table of the BLS file ``name``, lowercase with ``_`` for ``.``.

    ``oe.data.1.AllData`` -> ``lake.bls.raw.oe_data_1_alldata``. ``file_schema`` (and
    ``_qcew.file_schema``) only admit names of ASCII letters, digits, dots and underscores, so the
    table is ``[a-z0-9_]`` and needs no quoting. ``lake`` is the alias
    ``duckdata.open_lake`` attaches the lake under. The QCEW data files do not use this directly:
    ``_qcew.qcew_table`` drops the year first, so a kind's yearly files share one table.
    """
    return f"lake.{BLS_RAW}.{name.lower().replace('.', '_')}"


def replace_raw_table(
    db: BlsDatabase,
    name: str,
    src: Path,
    *,
    quoted: bool,
    as_at: datetime,
    sourced_at: datetime,
) -> int:
    """Replace the lake table ``bls_table(name)`` with the ``time.series`` file ``src``; count it.

    Headers are space-padded too. ``quoted`` is for ``oe.occupation`` alone; anywhere else a ``"``
    is data. The cast is strict: a bad token raises (``duckdb.InvalidInputException``, when DuckDB
    pulls the stream) instead of becoming null, so only ``value`` and ``footnote_codes`` can be
    null. The count is taken apart from the stream, for ``sink_table``.
    """
    schema: pl.Schema = file_schema(db, name)
    lf: pl.LazyFrame = pl.scan_csv(
        src,
        separator="\t",
        quote_char='"' if quoted else None,
        infer_schema=False,
        with_column_names=lambda cols: [c.strip() for c in cols],
        empty_string_is_null=False,
        raise_if_empty=True,
    )
    if (got := lf.collect_schema().names()) != schema.names():
        raise ValueError(f"{name}: columns {got} != expected {schema.names()}")
    if not isinstance(rows := lf.select(pl.len()).collect().item(), int):
        raise TypeError(f"{name}: counting the file's rows gave {rows!r}")
    # a ``value`` of ``-`` is a suppressed observation, an empty ``footnote_codes`` no footnote
    null_tokens: Mapping[str, str] = {"value": "-", "footnote_codes": ""}
    exprs: list[pl.Expr] = []
    for col, dtype in schema.items():
        e: pl.Expr = pl.col(col).str.strip_chars()
        if col in null_tokens:
            e = pl.when(e != null_tokens[col]).then(e)
        if dtype == pl.Boolean:
            e = e.replace_strict({"T": True, "F": False}, return_dtype=pl.Boolean)
        exprs.append(e.cast(dtype).alias(col))
    return sink_table(name, lf.select(exprs), rows, as_at=as_at, sourced_at=sourced_at)


def effective_date(name: str, as_at: datetime) -> pl.Expr:
    """``dd_effective_date`` of the BLS file ``name``: per row where the file carries a period.

    The first day of the month BLS schedules the row's first release in, by one fixed lag per
    dataset: nominal, so a slipped release or a revision never moves it. A period row reads the
    frame's typed ``year`` and its period column, mapped strictly to ``k``, the release month
    counted in months after January of ``year``: an unknown period code raises when the frame is
    collected, and a null ``year`` or period gives a null date for the sink's ``not null`` to
    reject.

    - ``oe.data.*``: ``A01`` (May) is April of ``year + 1``.
    - ``ce.data.*``, ``sm.data.*``: the month after; the annual average ``M13`` is January of
      ``year + 1``, with ``M12``.
    - ``oe.oesm<YY>all``: April of 20YY + 1, from the file name (the workbook has no year column).
    - ``qcew.<year>_qtrly_singlefile``: by ``qtr``, August, December, March of ``year + 1``, June of
      ``year + 1``; ``qcew.<year>_annual_singlefile``: June of ``year + 1``.
    - A file with no period (a mapping table, ``*.series``, ``oe.release``, ``qcew.*_titles``): the
      UTC date of ``as_at``, the day BLS posted the file.

    ``ValueError`` for a ``name`` of no known shape: nothing falls through to the as-at date. The
    year-less ``qcew.qtrly_singlefile`` is a table, not a file, and raises.
    """
    column: Literal["period", "qtr"]
    months: Mapping[str, int]
    match name.split("."):
        case ["oe", "data", *_]:
            column, months = "period", {"A01": 15}
        case ["ce" | "sm", "data", *_]:
            column, months = "period", {f"M{n:02}": n for n in range(1, 13)} | {"M13": 12}
        case ["oe", stem] if (m := re.fullmatch(r"oesm([0-9]{2})all", stem)) is not None:
            return pl.lit(date(2001 + int(m[1]), 4, 1), pl.Date)
        case ["qcew", stem] if re.fullmatch(r"[0-9]{4}_qtrly_singlefile", stem) is not None:
            column, months = "qtr", {"1": 7, "2": 11, "3": 14, "4": 17}
        case ["qcew", stem] if re.fullmatch(r"[0-9]{4}_annual_singlefile", stem) is not None:
            column, months = "qtr", {"A": 17}
        case ["oe" | "ce" | "sm", _]:
            return pl.lit(as_at.astimezone(UTC).date(), pl.Date)
        case ["qcew", stem] if stem.endswith("_titles"):
            return pl.lit(as_at.astimezone(UTC).date(), pl.Date)
        case _:
            raise ValueError(f"no effective date rule for a file named {name!r}")
    k: pl.Expr = pl.col(column).replace_strict(months, return_dtype=pl.Int32)
    return pl.date(pl.col("year") + k // 12, k % 12 + 1, 1)


def sink_table(
    name: str, frame: pl.LazyFrame, rows: int, *, as_at: datetime, sourced_at: datetime
) -> int:
    """Replace the lake table ``bls_table(name)`` with ``frame`` plus the three lineage columns.

    ``frame`` is cast already: ``stamp`` appends ``effective_date(name, as_at)``, ``as_at`` and
    ``sourced_at`` (a naive stamp is its ``ValueError``). Returns ``rows``, the caller's own count
    of ``frame``. One transaction, streamed, committed only when the rows written equal ``rows``:
    an Arrow stream can be read only once, so a short one would otherwise commit
    (``docs/dev/ducklake-streaming-sink.md``). The same transaction then sets the lineage columns
    ``not null``: a replaced table loses the constraint, so every sink re-applies it, and a null
    (a row with no ``year`` or period) fails it and rolls the sink back. ``name`` goes into SQL
    through ``bls_table``, so the caller must have passed it through its dataset's ``file_schema``
    first. The lake (``duckdata.LAKE``) must be migrated through V1.
    """
    stamped: pl.LazyFrame = stamp(
        frame, effective_date=effective_date(name, as_at), as_at=as_at, sourced_at=sourced_at
    )
    table: str = bls_table(name)
    with open_lake("write") as con, transaction(con):
        con.register("bls_src", stamped.collect_batches(engine="streaming", lazy=True))
        wrote: list[tuple[object, ...]] = con.execute(
            f"create or replace table {table} as from bls_src"
        ).fetchall()
        # raising inside the transaction rolls it back
        if wrote != [(rows,)]:
            raise ValueError(f"{name}: the lake wrote {wrote}, counted {rows}")
        for column in LINEAGE:
            con.execute(f"alter table {table} alter column {column} set not null")
    return rows


def table_as_at(db: BlsDatabase, name: str) -> datetime | None:
    """``raw_table_as_at`` of the ``time.series`` file ``name`` of ``db``, once it is one."""
    file_schema(db, name)
    return raw_table_as_at(name)


def raw_table_as_at(name: str) -> datetime | None:
    """``max(dd_as_at_date)`` of ``bls_table(name)``; ``None`` if it is missing or empty.

    Constant across the table: one sink writes it whole. Read as ``epoch_us`` because DuckDB hands a
    ``timestamptz`` to Python only through pytz, which this package does not depend on. ``name``
    goes into SQL through ``bls_table``, so the caller must have passed it through its dataset's
    ``file_schema`` first (``table_as_at`` does; ``_oews.fetch`` does for a history workbook).
    """
    table: str = bls_table(name)
    parent, schema, bare = table.removeprefix("lake.").split(".")
    with open_lake("read") as con:
        match con.execute(
            "select count(*), count(t.table_name) from duckdb_schemas() s "
            "left join duckdb_tables() t on t.schema_oid = s.oid and t.table_name = ? "
            "where s.database_name = ? and s.parent_schema = ? and s.schema_name = ?",
            [bare, "lake", parent, schema],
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
        match con.execute(f"select epoch_us(max({AS_AT_DATE})) from {table}").fetchall():  # noqa: S608
            case [(int(us),)]:
                return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us)
            case [(None,)]:
                return None
            case got:
                raise ValueError(f"{name}: the lake answered {got!r} for its {AS_AT_DATE}")
