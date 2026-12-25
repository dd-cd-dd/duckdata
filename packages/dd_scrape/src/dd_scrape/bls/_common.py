"""What the BLS dataset modules share: the session, raw files, names, and the ``time.series`` sink.

Nothing here branches on the dataset (QCEW's checks and sink live in ``_qcew``) beyond routing a
file name to its ``lake.raw.bls.<dataset>`` schema and cache directory (``bls_dataset``). The run
model is ``dd_scrape._run``'s. A sink inserts: a table keeps every upload of its file that was
landed, and readers take the current one (``duckdata.current``).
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
from typing import Final, Literal

import niquests
import polars as pl
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from urllib3 import Retry

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Landed, Run, insert
from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase, Prefix
from duckdata import LINEAGE, claim, open_lake, tables
from duckdata.registry import KnownDatasetName, table

CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "cd@mallard.fish")
"""Sent in the User-Agent (Akamai 403s generic agents): set ``DD_SCRAPE_CONTACT`` to whoever is
running this."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')} ({CONTACT})"
BLS_DATASETS: Final[Mapping[Prefix, KnownDatasetName]] = {
    "oe": "bls.oews",
    "ce": "bls.ces",
    "sm": "bls.sae",
    "qcew": "bls.qcew",
}
"""Each BLS database code (a file name's text before its first dot) and the dataset it feeds:
``lake.raw.<dataset>`` holds its tables, ``Run.dir(<dataset>)`` its raw downloads. The schemas are
created by ``incubator/V2`` .. ``V5``."""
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
    ``download`` and ``served_modified`` call it through ``file_url``, the sink directly.
    QCEW has its own ``_qcew.file_schema``.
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
        total=5,
        backoff_factor=2,
        backoff_max=120,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        raise_on_status=False,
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
connection failures and 408/429/5xx statuses, with back-off and ``Retry-After``. A status that
outlasts it is returned, so ``raise_for_status`` names it and a 429 reads as a refusal
(``dd_scrape._run.refused``)."""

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
(``HTTPError``) is not repeated: repeating a 403 or a 429 risks a ban. A connect
failure that exhausted ``Retry`` is also a ``ConnectionError``, so it is repeated."""


@RETRY
def page(url: str) -> str:
    """One GET of the index page ``url``, decoded: what every ``discover`` and page-read parses."""
    with SESSION.get(url, stream=True).raise_for_status() as resp:
        return b"".join(resp.iter_content(CHUNK_BYTES)).decode()


@RETRY
def served_modified(db: BlsDatabase, name: str) -> datetime:
    """One HEAD of the ``time.series`` file ``name`` of ``db``: the ``Last-Modified`` served now.

    In UTC: the instant a ``download`` now would stamp the raw file and every sunk row with.
    A HEAD without a ``Last-Modified`` is a ``ValueError``, and so is a name that is not a file of
    ``db``, before any request. QCEW has its own ``_qcew.head``, which also reads the size its
    ``discover`` lists.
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
    """Gzip ``chunks`` into ``<run dir>/<name>_<stamp>.gz`` and return it; nothing left on failure.

    The run directory is ``run.dir(bls_dataset(name))``, which the caller created.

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
    dest: Path = run.dir(bls_dataset(name)) / f"{name}_{as_at:{RUN_STAMP}}.gz"
    try:
        with gzip.GzipFile(dest, "wb", level, mtime=int(as_at.timestamp())) as fh:
            fh.writelines(chunks)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return dest


def bls_dataset(name: str) -> KnownDatasetName:
    """The dataset of the BLS file ``name``, by its database code: ``oe.series`` -> ``bls.oews``.

    The code is the text before the first dot; one that is not a BLS database is a ``ValueError``.
    """
    prefix: str = name.partition(".")[0]
    if prefix not in BLS_DATASETS:
        raise ValueError(
            f"{name!r} is not a BLS file: {prefix!r} is not a database prefix "
            f"({', '.join(BLS_DATASETS)})"
        )
    return BLS_DATASETS[prefix]


def bls_table(name: str) -> str:
    """The lake table of the BLS file ``name``: its dataset's raw schema, then the rest of the name.

    ``oe.data.1.AllData`` -> ``lake.raw.bls.oews.data_1_alldata``: the database code picks the
    schema (``bls_dataset``) and the name after its first dot, lowercase with ``_`` for ``.``, is
    the table. ``file_schema`` (and ``_qcew.file_schema``) only admit names of ASCII letters,
    digits, dots and underscores, so the table is ``[a-z0-9_]`` and needs no quoting. ``lake`` is
    the alias ``duckdata.open_lake`` attaches the lake under. The QCEW data files do not use this
    directly: ``_qcew.qcew_table`` drops the year first, so a kind's yearly files share one table.
    """
    return table("raw", bls_dataset(name), name.partition(".")[2].lower().replace(".", "_"))


def sink_raw_table(
    db: BlsDatabase,
    name: str,
    src: Path,
    *,
    quoted: bool,
    as_at: datetime,
    sourced_at: datetime,
) -> Landed:
    """Land the ``time.series`` file ``src`` in the lake table ``bls_table(name)``; count it.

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
) -> Landed:
    """Land ``frame``, ``rows`` typed rows of the BLS file ``name``, in ``bls_table(name)``.

    One transaction adds one landing. The file's first creates the table, its lineage columns
    ``not null``. A ``ValueError``, nothing written, for a file without rows, columns or dtypes
    that are not the table's, a run that landed the file already (``duckdata.claim``) or a count
    the lake does not write (``insert``). ``name`` goes into SQL through ``bls_table``, so the
    caller must have passed it through its dataset's ``file_schema`` first.
    """
    if not rows:
        raise ValueError(f"{name}: a file of no rows")
    stamped: pl.LazyFrame = stamp(
        frame, effective_date=effective_date(name, as_at), as_at=as_at, sourced_at=sourced_at
    )
    want: pl.Schema = stamped.collect_schema()
    target: str = bls_table(name)
    with open_lake("write") as con, transaction(con):
        if target.rpartition(".")[2] not in tables(con, "raw", bls_dataset(name)):
            con.register("header", pl.LazyFrame(schema=want).collect_batches(lazy=True))
            con.execute(f"create table {target} as from header")
            for column in LINEAGE:
                con.execute(f"alter table {target} alter column {column} set not null")
        claim(con, target, sourced_at)
        if (got := pl.DataFrame(con.table(target).limit(0)).schema) != want:
            raise ValueError(f"{name}: {target} holds {dict(got)}, the file is {dict(want)}")
        return insert(con, target, stamped, rows)
