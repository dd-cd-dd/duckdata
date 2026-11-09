"""QCEW (``qcew``): the ``BlsDatabase`` descriptor ``QCEW``, its CSV schemas, and how it is pulled.

Not a ``time.series`` database: the program's zipped CSVs on ``data.bls.gov`` and the title CSVs of
``www.bls.gov/cew/classifications/``. The descriptor and schemas are data over ``_schemas``
(``BlsDatabase``); the yearly ``qcew.<year>_{qtrly,annual}_singlefile`` data files are recognised by
name (``is_data_file``) and typed by ``QCEW_QTRLY_SCHEMA`` / ``QCEW_ANNUAL_SCHEMA``
(``file_schema``), and every file's URL is ``file_url``: this module's own, not ``_common``'s.
Everything that made QCEW a special case of the ``time.series`` engine is this module's own code
over the primitives of ``_common``: ``defaults`` reads the links of the download page (no yearly
file is a superset of another), ``discover`` HEADs each of them (``head``), ``download`` unpacks the
one member of a zip and appends a ``filename`` column to every line as it streams
(``with_filename``: the on-disk contract every QCEW raw file keeps), and ``fetch`` sinks through
this module's own ``replace_file_partition`` rather than ``_common.replace_raw_table``: one lake
table per *schema* (``qcew_table``: every ``qcew.<year>_qtrly_singlefile`` in
``lake.bls.raw.qcew_qtrly_singlefile``, every annual file in ``qcew_annual_singlefile``, each title
in its own), partitioned by ``filename``, each sink one DuckLake transaction that deletes the file's
rows and inserts the new ones, so 78 yearly files are two tables rather than 78 with identical
schemas. Those seven tables and their partitioning are declared by the
``incubator/V4__bls_raw_qcew.sql`` migration, never created here. What a bare run downloads is
decided against the lake, not an earlier run: ``fetch`` skips a file whose partition already carries
the ``Last-Modified`` BLS serves now (``partition_modified`` against ``head``) unless ``force``. See
``docs/qcew-extraction-plan.md`` for the reasoning behind every column.
"""

import re
import tempfile
import zipfile
from collections.abc import Iterable, Iterator, Mapping
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path, PurePosixPath
from typing import Final, Literal
from urllib.parse import urlsplit

import duckdb
import niquests
import polars as pl

from dd_scrape.bls._common import (
    CHUNK_BYTES,
    EXTRACTED_AT,
    LAKE,
    RETRY,
    RUN_STAMP,
    SESSION,
    SRC_MODIFIED_AT,
    FetchResult,
    ListingEntry,
    QcewArgs,
    Run,
    bls_table,
    store_raw,
)
from dd_scrape.bls._schemas import BlsDatabase

FILENAME: Final = "filename"
"""The trailing column ``download`` appends to every QCEW raw file (``with_filename``): the BLS
file name (``qcew.2024_qtrly_singlefile``, ``qcew.area_titles``) on every row, so every QCEW
schema ends in ``filename: String`` and a table holding several files can be partitioned by it."""
QCEW_KEYS: Final[Mapping[str, type[pl.DataType]]] = {
    "area_fips": pl.String,
    "own_code": pl.String,
    "industry_code": pl.String,
    "agglvl_code": pl.String,
    "size_code": pl.String,
    "year": pl.Int16,
    "qtr": pl.String,
    "disclosure_code": pl.String,
}
"""The first 8 columns of both data kinds: the 7-column key (``qtr`` is ``1``..``4`` or ``A``) and
the disclosure flag. Codes stay String (``01000``, ``C1018``, ``31-33``)."""
QCEW_MEASURES: Final[Mapping[Literal["qtrly", "annual"], tuple[str, ...]]] = {
    "qtrly": (
        "qtrly_estabs",
        "month1_emplvl",
        "month2_emplvl",
        "month3_emplvl",
        "total_qtrly_wages",
        "taxable_qtrly_wages",
        "qtrly_contributions",
        "avg_wkly_wage",
    ),
    "annual": (
        "annual_avg_estabs",
        "annual_avg_emplvl",
        "total_annual_wages",
        "taxable_annual_wages",
        "annual_contributions",
        "annual_avg_wkly_wage",
        "avg_annual_pay",
    ),
}
"""The level measures of each data kind (``<year>_qtrly_singlefile``, ``<year>_annual_singlefile``),
in file column order; the ``lq_`` and ``oty_`` blocks repeat them."""
_QCEW_SCHEMAS_BY_KIND: Final = {
    kind: pl.Schema(
        {**QCEW_KEYS, **dict.fromkeys(measures, pl.Int64)}
        | {"lq_disclosure_code": pl.String}
        | {f"lq_{m}": pl.Float64 for m in measures}
        | {"oty_disclosure_code": pl.String}
        | {
            col: dtype
            for m in measures
            for col, dtype in ((f"oty_{m}_chg", pl.Int64), (f"oty_{m}_pct_chg", pl.Float64))
        }
        | {FILENAME: pl.String}
    )
    for kind, measures in QCEW_MEASURES.items()
}
QCEW_QTRLY_SCHEMA: Final = _QCEW_SCHEMAS_BY_KIND["qtrly"]
"""Every ``qcew.<year>_qtrly_singlefile`` as ``download`` writes it (43 columns: BLS's 42, header
identical 1990-2026, then ``filename``): the keys, the 8 quarterly measures (Int64: wages reach
~3e12), ``lq_disclosure_code`` and 8 location quotients (Float64), ``oty_disclosure_code`` and each
measure's over-the-year ``_chg`` (Int64) and ``_pct_chg`` (Float64), interleaved, then
``filename``."""
QCEW_ANNUAL_SCHEMA: Final = _QCEW_SCHEMAS_BY_KIND["annual"]
"""Every ``qcew.<year>_annual_singlefile`` as ``download`` writes it (39 columns, ``qtr = "A"``):
the same layout over the 7 annual measures, then ``filename``."""
_CLASSIFICATIONS: Final = "https://www.bls.gov/cew/classifications"
_TITLES: Final[tuple[tuple[str, str, str, str], ...]] = (
    ("qcew.area_titles", "area_fips", "area_title", "areas/area-titles-csv.csv"),
    ("qcew.industry_titles", "industry_code", "industry_title", "industry/industry-titles.csv"),
    ("qcew.ownership_titles", "own_code", "own_title", "ownerships/ownership-titles-csv.csv"),
    ("qcew.size_titles", "size_code", "size_title", "size/size-titles-csv.csv"),
    ("qcew.agglevel_titles", "agglvl_code", "agglvl_title", "aggregation/agg-level-titles-csv.csv"),
)
"""``(name, code column, title column, path under _CLASSIFICATIONS)`` of each title CSV, in fetch
order: the one source of ``QCEW_SCHEMAS`` and ``TITLE_URLS``, so both have the same keys."""
QCEW_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    name: pl.Schema(dict.fromkeys((code, title, FILENAME), pl.String))
    for name, code, title, _ in _TITLES
}
"""The 5 title CSVs the ``www.bls.gov/cew/classifications/`` pages link (current vintage, so
historic codes in the data may be orphans): a code and its title, both String, then the
``filename`` column ``download`` appends; key order is fetch order."""
TITLE_URLS: Final[Mapping[str, str]] = {
    name: f"{_CLASSIFICATIONS}/{path}" for name, _, _, path in _TITLES
}
"""Where each title CSV lives: ``file_url`` of a title."""
QCEW: Final = BlsDatabase(
    prefix="qcew",
    schemas=QCEW_SCHEMAS,
    # no superset across years: every listed yearly file is a default
    all_data=(),
    # QCEW's only nullable columns: an empty ``*disclosure_code`` is "disclosed, no flag". ``N``
    # (not disclosable, measures written as ``0``) and ``-`` (no such cell) stay text; every
    # measure, code and title is never null.
    null_tokens=dict.fromkeys(("disclosure_code", "lq_disclosure_code", "oty_disclosure_code"), ""),
)
"""QCEW: the quarterly census of UI-covered establishments, employment and wages by area x
ownership x NAICS industry, 1990 on. There is no ``time.series`` ``en`` database any more (404):
the data are the program's zipped CSVs on ``data.bls.gov``, one ``<year>_qtrly_singlefile`` and one
``<year>_annual_singlefile`` per year, each the superset of that year's other products. Every file
of one kind has the same schema (``file_schema(name)``, ``filename`` last), so the yearly
files of a kind belong in one table partitioned by ``filename``. The universe is the links of
``INDEX_URL``. Suppression is ``disclosure_code = "N"`` with every measure written as ``0``, kept as
published. Opt-in: not in the CLI's default ``--db``.
"""
INDEX_URL: Final = "https://www.bls.gov/cew/downloadable-data-files.htm"
"""The download page whose links ``defaults`` reads: an HTML page, not a directory listing."""


def is_data_file(name: str) -> bool:
    """True for ``qcew.<year>_qtrly_singlefile`` and ``qcew.<year>_annual_singlefile``.

    The year is four ASCII digits. These are the two products this sinks, each year's superset of
    the others. The download page links many other zips (by area, by size, SIC...): ``defaults``
    keeps an href only when its name passes here and ``file_url`` rebuilds that very href. The same
    check guards a name typed at the CLI before it reaches a URL or a cache path, which is why the
    name is rebuilt from its parts and compared whole: ``qcew.area_titles``, ``.../../x``,
    ``qcew.20251_...`` and fullwidth or Arabic-Indic digits all fail.
    """
    year, _, kind = name.removeprefix("qcew.").removesuffix("_singlefile").partition("_")
    return (
        name == f"qcew.{year}_{kind}_singlefile"
        and len(year) == 4
        and year.isascii()
        and year.isdigit()
        and kind in QCEW_MEASURES
    )


def file_schema(name: str) -> pl.Schema:
    """The exact schema of the QCEW file ``name`` as ``download`` writes it, else ``ValueError``.

    A title has its own (``QCEW.schemas``), a data file (``is_data_file``) that of its kind. This is
    the one gate a name passes before the network or the disk: ``file_url``, ``qcew_table`` and the
    sink call it.
    """
    if name in QCEW.schemas:
        return QCEW.schemas[name]
    if is_data_file(name):
        match name.removesuffix("_singlefile").partition("_")[2]:
            case "qtrly":
                return QCEW_QTRLY_SCHEMA
            case "annual":
                return QCEW_ANNUAL_SCHEMA
            case _:
                pass
    raise ValueError(
        f"not a qcew file (one of {', '.join(QCEW.schemas)} or "
        f"qcew.<year>_{{qtrly,annual}}_singlefile): {name!r}"
    )


def file_url(name: str) -> str:
    """The URL of the QCEW file ``name``: a title's CSV, or a data file's yearly zip.

    ``qcew.2025_qtrly_singlefile`` ->
    ``https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip``. ``file_schema``
    checks the name first, so only a file of ``QCEW`` ever gets a URL.
    """
    if name in TITLE_URLS:
        return TITLE_URLS[name]
    file_schema(name)
    year, _, product = name.removeprefix("qcew.").partition("_")
    return f"https://data.bls.gov/cew/data/files/{year}/csv/{year}_{product}.zip"


@RETRY
def defaults() -> tuple[str, ...]:
    """What a bare ``fetch --db qcew`` pulls: the five titles, then every yearly singlefile linked.

    No yearly file is a superset of another (``QCEW.all_data`` is empty), so this is the one
    ``defaults`` that makes a request: one GET of ``INDEX_URL``, and no HEAD (``fetch`` HEADs a file
    only when the lake already holds it; ``discover`` HEADs them all). Each href is named
    ``qcew.<file stem>`` and kept when that is a data file whose ``file_url`` is that very href (so
    an SIC or by-area zip, or a redesigned link, is never taken for a data file); the data files
    follow the titles in name order (years ascending, each year's annual before its qtrly).
    """
    with SESSION.get(INDEX_URL, stream=True).raise_for_status() as resp:
        html: str = b"".join(resp.iter_content(CHUNK_BYTES)).decode()
    data: set[str] = set()
    for m in re.finditer(r'href="([^"]+)"', html, re.IGNORECASE):
        match m.groups():
            case (str(href),):
                name: str = f"{QCEW.prefix}.{PurePosixPath(urlsplit(href).path).stem}"
                if is_data_file(name) and file_url(name) == href:
                    data.add(name)
    return (*QCEW.schemas, *sorted(data))


@RETRY
def head(name: str) -> tuple[int | None, datetime]:
    """One identity HEAD of the QCEW file ``name``: its ``Content-Length`` and ``Last-Modified``.

    The size is ``None`` when the server withholds it (``discover`` then counts the body); the
    ``Last-Modified`` is BLS's upload time in UTC, the instant ``download`` stamps the raw file and
    every sunk row with, and a HEAD without one is a ``ValueError``. A name that is not a file of
    ``QCEW`` is a ``ValueError`` before any request.
    """
    resp: niquests.Response = SESSION.head(
        file_url(name), headers={"Accept-Encoding": "identity"}, allow_redirects=True
    ).raise_for_status()
    size_header: str | None = resp.headers.get("Content-Length")
    modified_header: str | None = resp.headers.get("Last-Modified")
    if modified_header is None:
        raise ValueError(f"{name}: HEAD without a Last-Modified")
    return (
        None if size_header is None else int(size_header),
        parsedate_to_datetime(modified_header).astimezone(UTC),
    )


@RETRY
def discover() -> list[ListingEntry]:
    """List the title CSVs and every yearly singlefile the download page links, sized by HEAD.

    The names are ``defaults()`` (one GET of the page); then one ``head`` per file gives its size
    and ``Last-Modified`` (UTC); a HEAD without a size is followed by an identity GET whose body is
    counted and dropped, and a missing ``Last-Modified`` is a ``ValueError``. Nothing here is a
    ``doc`` or ``unknown``: the page links far more than QCEW's files and only these are listed.
    """
    entries: list[ListingEntry] = []
    for name in defaults():
        sent_size, modified = head(name)
        size: int
        if sent_size is None:
            # www.bls.gov withholds the identity Content-Length of its smallest title CSVs
            # (agg-level-titles, 2,750 B) while sending it for the rest: count the body
            with SESSION.get(
                file_url(name), headers={"Accept-Encoding": "identity"}, stream=True
            ).raise_for_status() as resp:
                size = sum(len(chunk) for chunk in resp.iter_content(CHUNK_BYTES))
        else:
            size = sent_size
        entries.append(
            ListingEntry(name, size, modified, "table" if name in QCEW.schemas else "data")
        )
    return entries


def with_filename(name: str, chunks: Iterable[bytes]) -> Iterator[bytes]:
    r"""The CSV ``chunks`` of the BLS file ``name`` with a trailing ``filename`` column appended.

    This is the on-disk contract of every QCEW raw file: the BLS CSV with ``,"filename"`` appended
    to its header line and ``,"<name>"`` (e.g. ``,"qcew.2024_qtrly_singlefile"``) to every other
    line, inserted before the line's terminator, which is kept as sent (``\r\n`` on every BLS
    file today; ``\n`` is handled alike, and a terminator split across two chunks is rejoined). The
    value is double-quoted like every BLS code (the sink reads it ``quoted``, so it reads
    the same bare, but the text columns of a data file stay uniformly quoted). A final line without
    a terminator gets the column and still no terminator. Blank lines (empty, or a lone ``\r``,
    anywhere in the file) are dropped: polars would read one as an all-null row, which no QCEW
    schema admits. Rechunked by output line batch; ``store_raw`` gzips whatever it is given.
    """
    tag: bytes = f',"{FILENAME}"'.encode()
    row: bytes = f',"{name}"'.encode()
    tail: bytes = b""
    for chunk in chunks:
        *lines, tail = (tail + chunk).split(b"\n")
        out: list[bytes] = []
        for line in lines:
            if line.rstrip(b"\r"):
                out.append(
                    line[:-1] + tag + b"\r\n" if line.endswith(b"\r") else line + tag + b"\n"
                )
                tag = row
        yield b"".join(out)
    if tail.rstrip(b"\r"):
        yield tail.rstrip(b"\r") + tag


@RETRY
def download(name: str, run: Run) -> Path:
    """Fetch one file, unzipped and with its ``filename`` column, into ``run.dir``; return the path.

    The GET is unconditional. The path is ``run.dir/<name>_<stamp>.gz``, the stamp the response's
    ``Last-Modified`` in UTC (``store_raw``), so the file's lineage is its name and nothing else
    needs returning. A name that is not a file of ``QCEW`` or a response without a
    ``Last-Modified`` is a ``ValueError``. A title CSV streams through ``with_filename`` straight to
    ``store_raw``. A ``.zip`` URL (every singlefile) is first streamed into an anonymous temporary
    file in ``run.dir`` (gone on close: zips reach 324 MB, so the cache disk, not ``/tmp``), and
    its one member, CRC-checked as it is read (``zipfile.BadZipFile``), goes through the same
    ``with_filename`` into ``store_raw``; any other member count is a ``ValueError``. Either way a
    failed attempt leaves nothing behind.
    """
    url: str = file_url(name)
    with SESSION.get(url, stream=True).raise_for_status() as resp:
        if (last_modified := resp.headers.get("Last-Modified")) is None:
            raise ValueError(f"{name}: HTTP {resp.status_code} without a Last-Modified header")
        src_modified_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        if not url.endswith(".zip"):
            return store_raw(
                run, name, src_modified_at, with_filename(name, resp.iter_content(CHUNK_BYTES))
            )
        with tempfile.TemporaryFile(dir=run.dir) as tmp:
            for chunk in resp.iter_content(CHUNK_BYTES):
                tmp.write(chunk)
            with zipfile.ZipFile(tmp) as zf:
                match zf.infolist():
                    case [member]:
                        with zf.open(member) as body:
                            return store_raw(
                                run,
                                name,
                                src_modified_at,
                                with_filename(name, iter(lambda: body.read(CHUNK_BYTES), b"")),
                            )
                    case members:
                        raise ValueError(f"{name}: {len(members)} zip members, expected 1")


def qcew_table(name: str) -> str:
    """The lake table the QCEW file ``name`` lands in: one per schema, not one per file.

    The yearly data files of one kind share a table named without the year:
    ``qcew.2024_qtrly_singlefile`` -> ``lake.bls.raw.qcew_qtrly_singlefile``,
    ``qcew.1990_annual_singlefile`` -> ``lake.bls.raw.qcew_annual_singlefile``. A title keeps its
    own, ``bls_table(name)``: ``qcew.area_titles`` -> ``lake.bls.raw.qcew_area_titles``. All
    seven are declared, each partitioned by ``filename``, by ``incubator/V4__bls_raw_qcew.sql``, so
    a file's rows are a partition of their own, which ``replace_file_partition`` replaces. A name
    that is not a file of ``QCEW`` is a ``ValueError``.
    """
    file_schema(name)
    return bls_table(name if name in QCEW.schemas else f"qcew.{name.partition('_')[2]}")


def replace_file_partition(
    name: str, src: Path, *, extracted_at: datetime, src_modified_at: datetime
) -> int:
    """Replace the rows of the QCEW file ``name`` in ``qcew_table(name)``; return the count.

    QCEW's sink, where ``_common.replace_raw_table`` is the ``time.series`` one: the table is
    shared by every file of the schema, so this replaces one file's rows and leaves the others'.
    ``src`` is comma-separated, RFC-4180 quoted; the three ``*disclosure_code`` columns are null
    when empty. Every field is read as a String, stripped and cast strictly to
    ``file_schema(name)``, which ends in ``filename``, then the two lineage columns are appended
    (a naive stamp raises). The table is not created here: ``incubator/V4__bls_raw_qcew.sql``
    declares all seven, their columns exactly the typed frame's (names, order, types; NOT NULL but
    the three ``*disclosure_code``) and each ``set partitioned by (filename)``, so DuckLake lays
    every insert out in ``filename=<name>/`` parquet files. Then, in one DuckLake transaction on a
    fresh connection:

    1. ``delete from ... where filename = <name>``: with the partition, a whole-file drop of
       metadata, no rows rewritten. For a single-file table (a title) this is the whole table.
    2. ``insert into ... by name`` from the stream, which DuckDB pulls batch by batch (no pyarrow).

    It commits only when the rows the insert reports equal an independent count of the file's rows
    (the Arrow stream can be read once, so a short one would otherwise commit); a token that fails
    its cast anywhere in the file (``duckdb.InvalidInputException``) or a count mismatch
    (``ValueError``) leaves the block uncommitted, which closes the connection and rolls back, so
    the table is always either its previous state or that with this file's rows replaced. Sinking
    the same file twice (``fetch`` with ``force``) gives the same rows as sinking it once, and a
    yearly file BLS revised replaces only its own. ``LAKE`` must already be migrated through V4
    (``incubate init`` then ``incubate migrate``), else the ``delete`` is a
    ``duckdb.CatalogException``. DuckLake keeps the deleted rows' parquet files as time-travel
    history until ``ducklake_expire_snapshots`` / ``ducklake_cleanup_old_files``.
    """
    if extracted_at.utcoffset() is None or src_modified_at.utcoffset() is None:
        raise ValueError(f"{name}: a lineage stamp is naive, it must be tz-aware")
    table: str = qcew_table(name)
    schema: pl.Schema = file_schema(name)
    lf: pl.LazyFrame = pl.scan_csv(
        src,
        separator=",",
        infer_schema=False,
        with_column_names=lambda cols: [c.strip() for c in cols],
        empty_string_is_null=False,
        raise_if_empty=True,
    )
    if (got := lf.collect_schema().names()) != schema.names():
        raise ValueError(f"{name}: columns {got} != expected {schema.names()}")
    if not isinstance(rows := lf.select(pl.len()).collect().item(), int):
        raise TypeError(f"{name}: counting the file's rows gave {rows!r}")
    exprs: list[pl.Expr] = []
    for col, dtype in schema.items():
        e: pl.Expr = pl.col(col).str.strip_chars()
        if col in QCEW.null_tokens:
            e = pl.when(e != QCEW.null_tokens[col]).then(e)
        exprs.append(e.cast(dtype).alias(col))
    frame: pl.LazyFrame = lf.select(exprs).with_columns(
        pl.lit(extracted_at.astimezone(UTC), pl.Datetime("us", "UTC")).alias(EXTRACTED_AT),
        pl.lit(src_modified_at.astimezone(UTC), pl.Datetime("us", "UTC")).alias(SRC_MODIFIED_AT),
    )
    with duckdb.connect() as con:
        con.execute("attach ? as lake", [LAKE])
        con.register("bls_src", frame.collect_batches(engine="streaming", lazy=True))
        con.begin()
        con.execute(f"delete from {table} where {FILENAME} = ?", [name])  # noqa: S608
        wrote: list[tuple[object, ...]] = con.execute(
            f"insert into {table} by name from bls_src"
        ).fetchall()
        # raising leaves the block, which closes the connection: the transaction rolls back
        if wrote != [(rows,)]:
            raise ValueError(f"{name}: the lake wrote {wrote}, counted {rows}")
        con.commit()
        return rows


def partition_modified(name: str) -> datetime | None:
    """The ``dd_src_modified_at`` of the rows the lake holds for the QCEW file ``name``, if any.

    The lookup ``fetch`` asks before it downloads, the read beside ``replace_file_partition``'s
    write: ``max(dd_src_modified_at)`` of ``qcew_table(name)`` where ``filename = name`` (one
    partition, so pruned to it), on a fresh connection that attaches ``LAKE`` read only. Within a
    partition the stamp is constant (one sink writes it whole, from one raw file), so this is the
    ``Last-Modified`` of the upload the partition was sunk from, in UTC; ``None`` when the
    partition is empty (never sunk: a first pull, or a year BLS has just added). It is read as
    ``epoch_us`` (DuckDB hands a ``timestamptz`` to Python only through pytz, which this package
    does not depend on). A lake not migrated through V4 is a ``duckdb.CatalogException``, as for
    the sink, and a missing catalog a ``duckdb.Error`` (attached read only, it is never created); a
    name that is not a file of ``QCEW`` is a ``ValueError`` before the lake is opened.
    """
    table: str = qcew_table(name)
    with duckdb.connect() as con:
        con.execute("attach ? as lake (read_only)", [LAKE])
        match con.execute(
            f"select epoch_us(max({SRC_MODIFIED_AT})) from {table} where {FILENAME} = ?",  # noqa: S608
            [name],
        ).fetchall():
            case [(int(us),)]:
                return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us)
            case [(None,)]:
                return None
            case got:
                raise ValueError(f"{name}: the lake answered {got!r} for its {SRC_MODIFIED_AT}")


def fetch(run: Run, name: str, args: QcewArgs) -> FetchResult:
    """Download ``name`` into ``run.dir`` and sink it, unless the lake already holds that upload.

    Without ``args.force`` the lake is asked first (``partition_modified``). When it holds rows of
    ``name``, one ``head`` gives the ``Last-Modified`` BLS serves now, and when that is the very
    instant the rows carry, nothing is downloaded or sunk: ``"unchanged"``, ``src_modified_at``
    that instant, ``bytes`` and ``rows`` 0, ``run.dir`` untouched. Otherwise the file is downloaded
    and sunk (``"downloaded"``): when the partition is empty (a first pull, a new year; no HEAD is
    sent) or its stamp differs either way (BLS re-uploaded the file, or rolled it back: the lake
    follows the server, it does not keep the newest). ``args.force`` skips the lookup and the HEAD:
    every file is downloaded and sunk. Equality is safe because both stamps are one header: the
    sink stamps every row with the download's ``Last-Modified``, and the HEAD reads the same header
    of the same URL. A sink cut short is one rolled-back transaction, so the partition is the
    previous upload or none, and a rerun downloads exactly what is not in the lake: that is why a
    run that died needs no resuming, only rerunning. A lake not migrated through V4
    fails the lookup (``duckdb.CatalogException``) before any request, or with ``force`` the sink
    after the download. A name that is not a file of ``QCEW`` is a ``ValueError`` before anything is
    read. ``src_modified_at`` of a download is the stamp in the raw file's name, which
    ``store_raw`` set from the response's ``Last-Modified``. The sink is
    ``replace_file_partition``: the file's rows replace their own partition of ``qcew_table(name)``
    (the table shared by its schema, which ``FetchResult.table`` names) in one transaction, so a
    forced re-sink is idempotent and a revised year touches no other.
    """
    table: str = qcew_table(name)
    if not args.force and (held := partition_modified(name)) is not None:
        _, served = head(name)
        if served == held:
            return FetchResult(name, "unchanged", held, 0, 0, table)
    src: Path = download(name, run)
    src_modified_at: datetime = datetime.strptime(
        src.name.removeprefix(f"{name}_"), f"{RUN_STAMP}.gz"
    ).replace(tzinfo=UTC)
    return FetchResult(
        name,
        "downloaded",
        src_modified_at,
        src.stat().st_size,
        replace_file_partition(
            name, src, extracted_at=run.extracted_at, src_modified_at=src_modified_at
        ),
        table,
    )
