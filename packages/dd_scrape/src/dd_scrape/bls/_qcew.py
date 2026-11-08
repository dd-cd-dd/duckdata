"""QCEW (``qcew``): the ``BlsDatabase`` descriptor ``QCEW``, its CSV schemas, and how it is pulled.

Not a ``time.series`` database: the program's zipped CSVs on ``data.bls.gov`` and the title CSVs
of ``www.bls.gov/cew/classifications/``. The descriptor and schemas are data over ``_schemas``
(``BlsDatabase``); the yearly ``qcew.<year>_{qtrly,annual}_singlefile`` data files are recognised
by name pattern and typed by ``QCEW_QTRLY_SCHEMA`` / ``QCEW_ANNUAL_SCHEMA``. Everything that made
QCEW a special case of the ``time.series`` engine is this module's own code over the primitives of
``_common``: ``discover`` reads the links of the download page and HEADs each file, ``defaults``
reads that listing (no yearly file is a superset of another), ``download`` unpacks the one member
of a zip and appends a ``filename`` column to every line as it streams (``with_filename``: the
on-disk contract every QCEW raw file keeps), and ``fetch`` sinks through this module's own
``replace_file_partition`` rather than ``_common.replace_raw_table``: one lake table per *schema*
(``qcew_table``: every ``qcew.<year>_qtrly_singlefile`` in ``lake.bls.raw.qcew_qtrly_singlefile``,
every annual file in ``qcew_annual_singlefile``, each title in its own), partitioned by
``filename``, each sink one DuckLake transaction that deletes the file's rows and inserts the new
ones, so 78 yearly files are two tables rather than 78 with identical schemas. QCEW never sends
``If-Modified-Since``: ``from_existing`` is an earlier run to *continue*, not a baseline
(``fetch``). See ``docs/qcew-extraction-plan.md`` for the reasoning behind every column.
"""

import re
import tempfile
import zipfile
from collections.abc import Iterable, Iterator, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path, PurePosixPath
from typing import Final, Literal
from urllib.parse import urlsplit

import duckdb
import polars as pl

from dd_scrape.bls._common import (
    BLS_RAW,
    CHUNK_BYTES,
    LAKE,
    RETRY,
    RUN_STAMP,
    STAMP_GLOB,
    DownloadStatus,
    FetchResult,
    ListingEntry,
    QcewArgs,
    Run,
    TypedFile,
    bls_table,
    file_schema,
    file_url,
    is_data_file,
    polite,
    store_raw,
    typed_file,
)
from dd_scrape.bls._schemas import BlsDatabase

# qcew: Quarterly Census of Employment and Wages

type QcewKind = Literal["qtrly", "annual"]
"""The two QCEW data-file kinds: ``<year>_qtrly_singlefile`` and ``<year>_annual_singlefile``."""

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
QCEW_MEASURES: Final[Mapping[QcewKind, tuple[str, ...]]] = {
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
"""The level measures of each data kind, in file column order; the ``lq_`` and ``oty_`` blocks
repeat them."""
_QCEW_SCHEMAS_BY_KIND: Final[Mapping[QcewKind, pl.Schema]] = {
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
QCEW_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "qcew.area_titles": pl.Schema(
        {"area_fips": pl.String, "area_title": pl.String, FILENAME: pl.String}
    ),
    "qcew.industry_titles": pl.Schema(
        {"industry_code": pl.String, "industry_title": pl.String, FILENAME: pl.String}
    ),
    "qcew.ownership_titles": pl.Schema(
        {"own_code": pl.String, "own_title": pl.String, FILENAME: pl.String}
    ),
    "qcew.size_titles": pl.Schema(
        {"size_code": pl.String, "size_title": pl.String, FILENAME: pl.String}
    ),
    "qcew.agglevel_titles": pl.Schema(
        {"agglvl_code": pl.String, "agglvl_title": pl.String, FILENAME: pl.String}
    ),
}
"""The 5 title CSVs the ``www.bls.gov/cew/classifications/`` pages link (current vintage, so
historic codes in the data may be orphans), each with the ``filename`` column ``download``
appends; key order is fetch order."""
QCEW_NULL_TOKENS: Final[Mapping[str, str]] = {
    "disclosure_code": "",
    "lq_disclosure_code": "",
    "oty_disclosure_code": "",
}
"""QCEW's only nullable columns: an empty ``*disclosure_code`` is "disclosed, no flag". ``N`` (not
disclosable, measures written as ``0``) and ``-`` (no such cell) stay text; every measure, code and
title is never null."""
_CLASSIFICATIONS: Final = "https://www.bls.gov/cew/classifications"
QCEW: Final = BlsDatabase(
    prefix="qcew",
    schemas=QCEW_SCHEMAS,
    data={
        r"qcew\.[0-9]{4}_qtrly_singlefile": QCEW_QTRLY_SCHEMA,
        r"qcew\.[0-9]{4}_annual_singlefile": QCEW_ANNUAL_SCHEMA,
    },
    # no superset across years: every listed yearly file is a default
    all_data=(),
    urls={
        r"qcew\.(?P<y>[0-9]{4})_(?P<k>qtrly|annual)_singlefile": (
            r"https://data.bls.gov/cew/data/files/\g<y>/csv/\g<y>_\g<k>_singlefile.zip"
        ),
        r"qcew\.area_titles": f"{_CLASSIFICATIONS}/areas/area-titles-csv.csv",
        r"qcew\.industry_titles": f"{_CLASSIFICATIONS}/industry/industry-titles.csv",
        r"qcew\.ownership_titles": f"{_CLASSIFICATIONS}/ownerships/ownership-titles-csv.csv",
        r"qcew\.size_titles": f"{_CLASSIFICATIONS}/size/size-titles-csv.csv",
        r"qcew\.agglevel_titles": f"{_CLASSIFICATIONS}/aggregation/agg-level-titles-csv.csv",
    },
    null_tokens=QCEW_NULL_TOKENS,
)
"""QCEW: the quarterly census of UI-covered establishments, employment and wages by area x
ownership x NAICS industry, 1990 on. There is no ``time.series`` ``en`` database any more (404):
the data are the program's zipped CSVs on ``data.bls.gov``, one ``<year>_qtrly_singlefile`` and one
``<year>_annual_singlefile`` per year, each the superset of that year's other products. Every file
of one kind has the same schema (``file_schema(QCEW, name)``, ``filename`` last), so the yearly
files of a kind belong in one table partitioned by ``filename``. The universe is the links of
``INDEX_URL``. Suppression is ``disclosure_code = "N"`` with every measure written as ``0``, kept as
published. Opt-in: not in the CLI's default ``--db``.
"""
INDEX_URL: Final = "https://www.bls.gov/cew/downloadable-data-files.htm"
"""The download page whose links ``discover`` reads: an HTML page, not a directory listing."""
HREF_RE: Final = re.compile(r'href="([^"]+)"', re.IGNORECASE)
"""One link of the download page."""
YEAR_RE: Final = re.compile(r"\.[0-9]{4}_")
"""The year of a data-file name, ``qcew.2024_qtrly_singlefile`` -> ``qcew.qtrly_singlefile``:
what ``qcew_table`` drops so a kind's yearly files share one table."""
TABLE_EXISTS: Final = (
    "select count(*) from duckdb_tables() t join duckdb_schemas() s on t.schema_oid = s.oid "
    "where s.database_name = 'lake' and s.parent_schema = ? and s.schema_name = ? "
    "and t.table_name = ?"
)
"""``1`` when the table ``<parent>.<schema>.<table>`` (the three parameters) exists in the attached
lake, as seen by the current transaction: ``replace_file_partition`` creates and partitions a table
only then. Nested DuckLake schemas show in ``duckdb_schemas`` as ``schema_name`` under
``parent_schema``."""


@RETRY
def discover() -> list[ListingEntry]:
    """List the title CSVs and every yearly singlefile the download page links, sized by HEAD.

    Each href of ``INDEX_URL`` is named ``qcew.<file stem>`` and kept when that is a data file
    whose ``file_url`` is that very href (so an SIC or by-area zip, or a redesigned link, is never
    taken for a data file); then one HEAD per fixed table and per data file gives its size and
    ``Last-Modified`` (UTC); a HEAD without a size is followed by an identity GET whose body is
    counted and dropped, and a missing ``Last-Modified`` is a ``ValueError``. Nothing here is a
    ``doc`` or ``unknown``: the page links far more than QCEW's files and only these are listed.
    """
    with polite("GET", INDEX_URL, {}) as resp:
        html: str = b"".join(resp.iter_content(CHUNK_BYTES)).decode()
    data: set[str] = set()
    for m in HREF_RE.finditer(html):
        match m.groups():
            case (str(href),):
                name: str = f"{QCEW.prefix}.{PurePosixPath(urlsplit(href).path).stem}"
                if is_data_file(name, QCEW) and file_url(QCEW, name) == href:
                    data.add(name)
    entries: list[ListingEntry] = []
    for name in (*QCEW.schemas, *sorted(data)):
        url: str = file_url(QCEW, name)
        with polite("HEAD", url, {"Accept-Encoding": "identity"}) as resp:
            size_header: str | None = resp.headers.get("Content-Length")
            modified_header: str | None = resp.headers.get("Last-Modified")
        if modified_header is None:
            raise ValueError(f"{name}: HEAD without a Last-Modified")
        size: int
        if size_header is None:
            # www.bls.gov withholds the identity Content-Length of its smallest title CSVs
            # (agg-level-titles, 2,750 B) while sending it for the rest: count the body
            with polite("GET", url, {"Accept-Encoding": "identity"}) as resp:
                size = sum(len(chunk) for chunk in resp.iter_content(CHUNK_BYTES))
        else:
            size = int(size_header)
        entries.append(
            ListingEntry(
                name,
                size,
                parsedate_to_datetime(modified_header).astimezone(UTC),
                "table" if name in QCEW.schemas else "data",
            )
        )
    return entries


def defaults() -> tuple[str, ...]:
    """What a bare ``fetch --db qcew`` pulls: the five titles, then every listed yearly singlefile.

    No yearly file is a superset of another (``QCEW.all_data`` is empty), so this is the one
    ``defaults`` that makes requests: a ``discover`` (one GET, then one HEAD per file).
    """
    return (*QCEW.schemas, *[e.name for e in discover() if e.kind == "data"])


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
    url: str = file_url(QCEW, name)
    with polite("GET", url, {}) as resp:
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
    own, ``bls_table(name)``: ``qcew.area_titles`` -> ``lake.bls.raw.qcew_area_titles``. Every
    one is partitioned by ``filename``, so a file's rows are a partition of their own, which
    ``replace_file_partition`` replaces. A name that is not a file of ``QCEW`` is a ``ValueError``.
    """
    file_schema(QCEW, name)
    return bls_table(YEAR_RE.sub(".", name, count=1))


def replace_file_partition(
    name: str, src: Path, *, extracted_at: datetime, src_modified_at: datetime
) -> int:
    """Replace the rows of the QCEW file ``name`` in ``qcew_table(name)``; return the count.

    QCEW's sink, where ``_common.replace_raw_table`` is the ``time.series`` one: the table is
    shared by every file of the schema, so this replaces one file's rows and leaves the others'.
    ``src`` is read by ``typed_file`` (comma-separated, RFC-4180 quoted, cast strictly to
    ``file_schema(QCEW, name)``, which ends in ``filename``, then the two lineage columns), and
    everything below is one DuckLake transaction on a fresh connection:

    1. If the table does not exist (``TABLE_EXISTS``) it is created from the typed frame's empty
       Arrow stream, so its columns are exactly the frame's (``VARCHAR``, ``SMALLINT``, ``BIGINT``,
       ``DOUBLE``, ``TIMESTAMP WITH TIME ZONE``, in the same order) with no second type mapping to
       drift, and ``alter table ... set partitioned by (filename)`` is applied: DuckLake records
       that on the table and lays every later insert out in ``filename=<name>/`` parquet files.
       ``bls.raw`` tables are created on first file, not declared in a migration (``egg.sql``), so
       an already-existing table (an earlier run's) is taken as is; it is never re-partitioned
       here (re-issuing the ``alter`` on a partitioned table in the inserting transaction trips a
       DuckLake internal error), so a table that predates partitioning must be dropped once.
    2. ``delete from ... where filename = <name>``: with the partition, a whole-file drop of
       metadata, no rows rewritten. For a single-file table (a title) this is the whole table.
    3. ``insert into ... by name`` from the stream, which DuckDB pulls batch by batch (no pyarrow).

    It commits only when the rows the insert reports equal ``TypedFile.rows``; a token that fails
    its cast anywhere in the file (``duckdb.InvalidInputException``) or a count mismatch
    (``ValueError``) leaves the block uncommitted, which closes the connection and rolls back, so
    the table is always either its previous state or that with this file's rows replaced. Sinking
    the same file twice (``fetch``'s ``"reused"``) gives the same rows as sinking it once, and a
    yearly file BLS revised replaces only its own. ``LAKE`` must already hold the ``bls.raw``
    schema (``incubate init`` then ``incubate migrate``); DuckLake keeps the deleted rows' parquet
    files as time-travel history until ``ducklake_expire_snapshots`` /
    ``ducklake_cleanup_old_files``.
    """
    table: str = qcew_table(name)
    typed: TypedFile = typed_file(
        QCEW,
        name,
        src,
        separator=",",
        quoted=True,
        extracted_at=extracted_at,
        src_modified_at=src_modified_at,
    )
    with duckdb.connect() as con:
        con.execute("attach ? as lake", [LAKE])
        con.register("bls_src", typed.frame.collect_batches(engine="streaming", lazy=True))
        con.begin()
        parent, _, schema = BLS_RAW.partition(".")
        match con.execute(TABLE_EXISTS, [parent, schema, table.rpartition(".")[2]]).fetchall():
            case [(0,)]:
                con.register(
                    "bls_empty", typed.frame.clear().collect_batches(engine="streaming", lazy=True)
                )
                con.execute(f"create table {table} as from bls_empty")
                con.execute(f"alter table {table} set partitioned by ({FILENAME})")
        con.execute(f"delete from {table} where {FILENAME} = ?", [name])  # noqa: S608
        match con.execute(f"insert into {table} by name from bls_src").fetchall():
            case [(int(rows),)] if rows == typed.rows:
                con.commit()
                return rows
            # raising leaves the block, which closes the connection: the transaction rolls back
            case [(int(rows),)]:
                raise ValueError(f"{name}: wrote {rows} rows, counted {typed.rows}")
            case _:
                raise ValueError(f"{name}: the lake reported no row count, counted {typed.rows}")


def fetch(run: Run, name: str, args: QcewArgs) -> FetchResult:
    """Download ``name`` into ``run.dir`` and sink it, or continue the run ``args.from_existing``.

    Without ``args.from_existing`` every file is downloaded then sunk (``"downloaded"``). With it,
    the flag is an earlier run's directory to continue from, not a baseline for a conditional GET:
    QCEW never sends ``If-Modified-Since`` (a bare ``--db qcew`` is 78 files and ~11 GB, and
    re-sinking 76 GB of CSV on 78 ``304``s is the cost this exists to avoid). The CLI fetches the
    names one at a time in ``defaults()`` order, each downloaded then sunk, so a run that died left
    exactly the complete ``.gz`` files it had sunk, except possibly the last one completed, whose
    sink may have been cut short. Hence, over the complete ``qcew.*_<stamp>.gz`` files there (a
    ``.part`` never counts; ``store_raw`` renames the ``.part`` onto its stamped name at
    completion, so mtime is completion time): the most recently completed one is re-sunk from
    where it is (``"reused"``, no request); any other name with a complete copy is ``"skipped"``
    (no request, no sink, ``rows`` 0, ``bytes`` that copy's size); a name with no copy is
    downloaded. Nothing is linked or copied into ``run.dir``. A directory from a run of another
    dataset holds no ``qcew.*`` file, so everything is downloaded; a name that is not a file of
    ``QCEW`` is a ``ValueError`` before anything is read. In every case ``src_modified_at`` is the
    stamp in the raw file's name, which ``store_raw`` set from the response's ``Last-Modified``.
    The sink is ``replace_file_partition``: the file's rows replace their own partition of
    ``qcew_table(name)`` (the table shared by its schema, which ``FetchResult.table`` names) in
    one transaction, so a ``"reused"`` re-sink is idempotent and a revised year touches no other.
    """
    file_schema(QCEW, name)
    src: Path
    status: DownloadStatus
    if args.from_existing is None:
        src, status = download(name, run), "downloaded"
    else:
        done: list[Path] = sorted(
            args.from_existing.glob(f"{QCEW.prefix}.*_{STAMP_GLOB}.gz"),
            key=lambda p: p.stat().st_mtime_ns,
        )
        mine: list[Path] = [p for p in done if p.match(f"{name}_{STAMP_GLOB}.gz")]
        if not mine:
            src, status = download(name, run), "downloaded"
        else:
            src, status = mine[-1], "reused" if mine[-1] == done[-1] else "skipped"
    src_modified_at: datetime = datetime.strptime(
        src.name.removeprefix(f"{name}_"), f"{RUN_STAMP}.gz"
    ).replace(tzinfo=UTC)
    rows: int = (
        0
        if status == "skipped"
        else replace_file_partition(
            name, src, extracted_at=run.extracted_at, src_modified_at=src_modified_at
        )
    )
    return FetchResult(name, status, src_modified_at, src.stat().st_size, rows, qcew_table(name))
