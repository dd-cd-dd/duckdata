"""What the BLS dataset modules share: the session, raw files, names, and the ``time.series`` sink.

Nothing here branches on the dataset (QCEW's checks and sink live in ``_qcew``) beyond routing a
file name to its ``lake.raw.bls.<dataset>`` schema and cache directory (``bls_dataset``). The run
model (``Run``, ``RawFile``, ``FetchResult``) is ``dd_scrape._run``'s. A run directory is lineage
only: ``fetch`` compares against the ``Last-Modified`` the lake's rows carry, never an earlier run.
A sink inserts: a table keeps every upload of its file that was landed, and readers take the
current one (``duckdata.current``).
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

from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Run
from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase, Prefix
from duckdata import (
    AS_AT_DATE,
    LINEAGE,
    SOURCED_AT,
    DataSet,
    exclusive,
    open_lake,
    table,
    tables,
    transaction,
)
from duckify import Parameter

CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "cd@mallard.fish")
"""Sent in the User-Agent (Akamai 403s generic agents): set ``DD_SCRAPE_CONTACT`` to whoever is
running this."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')} ({CONTACT})"
BLS_DATASETS: Final[Mapping[Prefix, DataSet]] = {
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


class ListingEntry(NamedTuple):
    name: str
    size: int
    modified: datetime
    kind: Literal["table", "data", "doc", "unknown"]
    """How ``discover`` classifies the file: a fixed table (in ``db.schemas``), a data file (by
    ``is_data_file``), a prose file (in ``db.docs``), or something new that nothing sinks."""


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
        serves now (without it such a file is unchanged: one HEAD, not downloaded, not sunk). The
        forced copy lands beside the one held, with the same dd_as_at_date and this run's
        dd_sourced_at, and is the one readers take.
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
        quarter's rows are compared and sunk; the file's other quarters stay at the uploads the
        lake holds, and those it holds no row of are sunk too. ``None`` is the whole file.
        Set on a title or an annual file, the fetch is a ``ValueError``.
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
    ``download`` and ``served_modified`` call it through ``file_url``, ``table_uploads`` and the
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
    ``_oews.fetch`` and ``_ces.fetch`` look up in ``table_uploads``. A HEAD without a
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
    """Gzip ``chunks`` into ``<run dir>/<name>_<stamp>.gz`` and return it; nothing left on failure.

    The run directory is ``run.dir(bls_dataset(name))``, which ``fetch`` created up front.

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


def bls_dataset(name: str) -> DataSet:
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
    force: bool = False,
) -> int:
    """Land the ``time.series`` file ``src`` in the lake table ``bls_table(name)``; count it.

    Headers are space-padded too. ``quoted`` is for ``oe.occupation`` alone; anywhere else a ``"``
    is data. The cast is strict: a bad token raises (``duckdb.InvalidInputException``, when DuckDB
    pulls the stream) instead of becoming null, so only ``value`` and ``footnote_codes`` can be
    null. The count is taken apart from the stream, for ``sink_table``, which lands nothing and
    returns 0 when the table holds the upload ``as_at`` already, unless ``force``.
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
    return sink_table(name, lf.select(exprs), rows, as_at=as_at, sourced_at=sourced_at, force=force)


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
    name: str,
    frame: pl.LazyFrame,
    rows: int,
    *,
    as_at: datetime,
    sourced_at: datetime,
    force: bool = False,
) -> int:
    """Insert ``frame`` plus the three lineage columns into the lake table ``bls_table(name)``.

    ``frame`` is cast already: ``stamp`` appends ``effective_date(name, as_at)``, ``as_at`` and
    ``sourced_at`` (a naive stamp is its ``ValueError``). Returns ``rows``, the caller's own count
    of ``frame``, or 0 when nothing landed. Nothing is deleted: the rows land beside every earlier
    upload of the file the table holds, and readers take the current one (``duckdata.current``:
    the latest ``dd_as_at_date``, then the latest ``dd_sourced_at``). The first landing creates
    the table (``create table ... as``: of two at once, DuckLake fails the second commit) and sets
    the lineage columns ``not null`` in the same transaction, which every later insert then meets:
    a null (a row with no ``year`` or period) fails it and rolls the sink back. A later landing
    makes its transaction exclusive (``duckdata.exclusive``: of two landings in the table at once,
    one fails its commit), then reads the table in it, before the insert: one that holds the
    upload ``as_at`` already lands nothing and returns 0, unless ``force`` (another run landed it
    since ``fetch`` looked); and each is a ``ValueError`` that writes nothing: a table whose
    columns or dtypes are not ``frame``'s stamped (a table holds one schema), and a table holding
    rows of this run already (``sourced_at``), since one run lands a file at most once and two
    landings of one run would read as one. One transaction, streamed,
    committed only when the rows written equal ``rows``: an Arrow stream can be read only once, so
    a short one would otherwise commit (``docs/dev/lake-patterns.md``). ``name`` goes into SQL
    through ``bls_table``, so the caller must have passed it through its dataset's
    ``file_schema`` first. The lake (``duckdata.LAKE``) must be migrated: ``incubator/V2`` ..
    ``V4`` create the schemas these tables land in.
    """
    stamped: pl.LazyFrame = stamp(
        frame, effective_date=effective_date(name, as_at), as_at=as_at, sourced_at=sourced_at
    )
    table: str = bls_table(name)
    with open_lake("write") as con, transaction(con):
        held: bool = table.rpartition(".")[2] in tables(con, "raw", bls_dataset(name))
        if held:
            exclusive(con, table)
            if (got := pl.DataFrame(con.table(table).limit(0)).schema) != (
                want := stamped.collect_schema()
            ):
                raise ValueError(f"{name}: {table} holds {dict(got)}, the file is {dict(want)}")
            match con.execute(  # (holds the upload, holds this run's rows); null when empty
                f"select bool_or({AS_AT_DATE} = $as_at), bool_or({SOURCED_AT} = $run) "  # noqa: S608
                f"from {table}",
                {"as_at": as_at, "run": sourced_at},
            ).fetchall():
                case [(True, _)] if not force:
                    return 0
                case [(_, True)]:
                    raise ValueError(f"{name}: the run of {sourced_at} landed it already")
                case [(bool() | None, False | None)]:
                    pass
                case got:
                    raise ValueError(f"{name}: the lake answered {got!r} for its landings")
        con.register("bls_src", stamped.collect_batches(engine="streaming", lazy=True))
        wrote: list[tuple[object, ...]] = con.execute(
            f"insert into {table} by name from bls_src"
            if held
            else f"create table {table} as from bls_src"
        ).fetchall()
        # raising inside the transaction rolls it back
        if wrote != [(rows,)]:
            raise ValueError(f"{name}: the lake wrote {wrote}, counted {rows}")
        if not held:
            for column in LINEAGE:
                con.execute(f"alter table {table} alter column {column} set not null")
    return rows


def table_uploads(db: BlsDatabase, name: str) -> frozenset[datetime]:
    """``raw_table_uploads`` of the ``time.series`` file ``name`` of ``db``, once it is one."""
    file_schema(db, name)
    return raw_table_uploads(name)


def raw_table_uploads(name: str) -> frozenset[datetime]:
    """The ``dd_as_at_date`` of every upload of ``name`` that ``bls_table(name)`` holds.

    One stamp per landing (a sink writes one upload per ``dd_sourced_at``); empty if the table is
    missing or empty. ``fetch`` skips a file whose served ``Last-Modified`` is one of them. Read as
    ``epoch_us``, which skips the pytz round trip DuckDB makes to hand a ``timestamptz`` to
    Python. ``name`` goes into SQL through ``bls_table``, so the caller must have passed it
    through its dataset's ``file_schema`` first (``table_uploads`` does; ``_oews.fetch`` does for
    a history workbook). A lake without the file's ``lake.raw.bls.<dataset>`` schema is
    ``duckdata.tables``'s ``duckdb.CatalogException``, which says to run ``incubate migrate``.
    """
    table: str = bls_table(name)
    with open_lake("read") as con:
        if table.rpartition(".")[2] not in tables(con, "raw", bls_dataset(name)):
            return frozenset()
        found: list[tuple[object, ...]] = con.execute(
            f"select distinct epoch_us({AS_AT_DATE}) from {table}"  # noqa: S608
        ).fetchall()
    uploads: set[datetime] = set()
    for row in found:
        match row:
            case (int(us),):
                uploads.add(datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us))
            case got:
                raise ValueError(f"{name}: the lake answered {got!r} for its {AS_AT_DATE}")
    return frozenset(uploads)
