"""QCEW (``qcew``): the program's zipped yearly CSVs and the classification title CSVs.

Not a ``time.series`` database: BLS retired ``time.series/en/`` (404), so its names, URLs and sink
are its own. From 1990, one ``<year>_qtrly_singlefile`` and one ``<year>_annual_singlefile`` per
year, each that year's superset. The yearly files of one kind share one lake table partitioned by
``filename`` (declared by ``incubator/V5__raw_bls_qcew.sql``); a fetch adds to that file's partition
the quarters of the upload it lacks, deleting nothing. Suppression is ``disclosure_code = "N"`` with
every measure written as ``0``, kept as published. Opt-in: not in the CLI's default ``--db``. See
``docs/sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md``.
"""

from collections.abc import Iterable, Iterator, Mapping
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple, Self

import niquests
import polars as pl

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import FetchResult, RawFile, Run
from dd_scrape.bls._common import (
    CHUNK_BYTES,
    RETRY,
    SESSION,
    ListingEntry,
    QcewArgs,
    Qtr,
    bls_table,
    effective_date,
    page,
    store_raw,
    unzipped,
)
from duckdata import AS_AT_DATE, SOURCED_AT, exclusive, open_lake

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
INDEX_URL: Final = "https://www.bls.gov/cew/downloadable-data-files.htm"
"""The download page whose links ``defaults`` reads: an HTML page, not a directory listing."""


class Quarter(NamedTuple):
    """One calendar quarter, ``bls fetch --quarter YYYY-Q<1-4>`` parsed.

    The rows of ``name`` whose ``qtr`` column is ``qtr``.
    """

    year: int
    qtr: Qtr

    @classmethod
    def parse(cls, text: str) -> Self:
        """``2026-Q2`` -> ``Quarter(2026, "2")``; anything else is a ``ValueError``.

        The year is four ASCII digits (as ``is_data_file`` wants it), the quarter ``1``..``4``.
        """
        year, sep, qtr = text.partition("-Q")
        match qtr:
            case "1" | "2" | "3" | "4" if (
                sep and len(year) == 4 and year.isascii() and year.isdigit()
            ):
                return cls(int(year), qtr)
            case _:
                raise ValueError(f"not a quarter (YYYY-Q1 .. YYYY-Q4): {text!r}")

    @property
    def name(self) -> str:
        """The one file holding this quarter, its year's ``qcew.<year>_qtrly_singlefile``.

        BLS publishes no smaller one.
        """
        return f"qcew.{self.year}_qtrly_singlefile"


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

    A title has its own (``QCEW_SCHEMAS``), a data file (``is_data_file``) that of its kind. This is
    the one gate a name passes before the network or the disk: ``file_url``, ``qcew_table`` and the
    sink call it.
    """
    if name in QCEW_SCHEMAS:
        return QCEW_SCHEMAS[name]
    if is_data_file(name):
        return QCEW_QTRLY_SCHEMA if name.endswith("_qtrly_singlefile") else QCEW_ANNUAL_SCHEMA
    raise ValueError(
        f"not a qcew file (one of {', '.join(QCEW_SCHEMAS)} or "
        f"qcew.<year>_{{qtrly,annual}}_singlefile): {name!r}"
    )


def file_url(name: str) -> str:
    """The URL of the QCEW file ``name``: a title's CSV, or a data file's yearly zip.

    ``qcew.2025_qtrly_singlefile`` ->
    ``https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip``. ``file_schema``
    checks the name first, so only a QCEW file ever gets a URL.
    """
    if name in TITLE_URLS:
        return TITLE_URLS[name]
    file_schema(name)
    year, _, product = name.removeprefix("qcew.").partition("_")
    return f"https://data.bls.gov/cew/data/files/{year}/csv/{year}_{product}.zip"


def defaults() -> tuple[str, ...]:
    """What a bare ``fetch --db qcew`` pulls: the five titles, then every yearly singlefile linked.

    No yearly file is a superset of another, so this is the one ``defaults`` that makes a request:
    one GET of ``INDEX_URL``. An href is named ``qcew.`` plus its last path segment without
    ``.zip``, and kept when that is a data file whose ``file_url`` is that very href (so an SIC or
    by-area zip, or a redesigned link, is never taken for a data file); the data files follow the
    titles in name order (years ascending, each year's annual before its qtrly).
    """
    data: set[str] = set()
    for piece in page(INDEX_URL).split('href="')[1:]:
        href: str = piece.partition('"')[0]
        name: str = f"qcew.{href.rpartition('/')[2].removesuffix('.zip')}"
        if is_data_file(name) and file_url(name) == href:
            data.add(name)
    return (*QCEW_SCHEMAS, *sorted(data))


def year_files(year: int) -> tuple[str, ...]:
    """The data files of ``year`` the download page links: what ``bls fetch --year`` pulls.

    ``defaults()`` (one GET of ``INDEX_URL``) narrowed to ``qcew.<year>_*``, so the annual comes
    before the quarterly and a year whose annual BLS has not published yet (the current one, until
    its Q4 lands) is just its quarterly. No title. A year the page links nothing for (before 1990,
    or not yet started) is a ``ValueError``.
    """
    files: tuple[str, ...] = tuple(n for n in defaults() if n.startswith(f"qcew.{year}_"))
    if not files:
        raise ValueError(f"no qcew data file for {year} on {INDEX_URL}")
    return files


@RETRY
def head(name: str) -> tuple[int | None, datetime]:
    """One identity HEAD of the QCEW file ``name``: its ``Content-Length`` and ``Last-Modified``.

    The size is ``None`` when the server withholds it (``discover`` then counts the body); the
    ``Last-Modified`` is BLS's upload time in UTC, the instant ``download`` stamps the raw file and
    every sunk row with, and a HEAD without one is a ``ValueError``. A name that is not a QCEW file
    is a ``ValueError`` before any request.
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
            ListingEntry(name, size, modified, "table" if name in QCEW_SCHEMAS else "data")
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
def download(name: str, run: Run) -> RawFile:
    """GET one QCEW file into ``run.dir("bls.qcew")``; unconditional.

    Unzipped and with its ``filename`` column (``with_filename``), gzipped by ``store_raw``.

    A zip (``unzipped``) is held in memory whole: one copy of about 323,674,437 B (the 2023
    quarterly), below the sink's peak. Its one member (up to 2,244,163,685 B of CSV) streams out
    CRC-checked.
    """
    url: str = file_url(name)
    with SESSION.get(url, stream=True).raise_for_status() as resp:
        if (last_modified := resp.headers.get("Last-Modified")) is None:
            raise ValueError(f"{name}: HTTP {resp.status_code} without a Last-Modified header")
        as_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        chunks: Iterable[bytes] = resp.iter_content(CHUNK_BYTES)
        if url.endswith(".zip"):
            chunks = unzipped(name, chunks)
        return RawFile(store_raw(run, name, as_at, with_filename(name, chunks)), as_at)


def qcew_table(name: str) -> str:
    """The lake table the QCEW file ``name`` lands in: one per schema, not one per file.

    The yearly data files of one kind share a table named without the year:
    ``qcew.2024_qtrly_singlefile`` -> ``lake.raw.bls.qcew.qtrly_singlefile``,
    ``qcew.1990_annual_singlefile`` -> ``lake.raw.bls.qcew.annual_singlefile``. A title keeps its
    own, ``bls_table(name)``: ``qcew.area_titles`` -> ``lake.raw.bls.qcew.area_titles``. All
    seven are declared, each partitioned by ``filename``, by ``incubator/V5__raw_bls_qcew.sql``, so
    a file's rows, every upload of it ``sink_file`` landed, are a partition of their own. A name
    that is not a QCEW file is a ``ValueError``.
    """
    file_schema(name)
    return bls_table(name if name in QCEW_SCHEMAS else f"qcew.{name.partition('_')[2]}")


def quarter_of(name: str, qtr: Qtr | None) -> str:
    """The SQL expression of a row's quarter in ``qcew_table(name)``: ``qtr``, ``''`` for a title.

    The one gate a quarter passes before the lake or the network: a quarter of anything but a
    ``qcew.<year>_qtrly_singlefile`` (a title, an annual file whose ``qtr`` is ``A``) is a
    ``ValueError``, as is a name that is not a QCEW file (``file_schema``).
    """
    if qtr is not None and file_schema(name) is not QCEW_QTRLY_SCHEMA:
        raise ValueError(f"{name}: a quarter ({qtr}) is only of a qcew.<year>_qtrly_singlefile")
    return "''" if name in QCEW_SCHEMAS else "qtr"


def sink_file(
    name: str,
    src: Path,
    *,
    as_at: datetime,
    sourced_at: datetime,
    qtr: Qtr | None = None,
    force: bool = False,
) -> int:
    """Land the quarters of the upload ``src`` of ``name`` that ``qcew_table(name)`` lacks; count.

    Nothing is deleted: a quarter (a title or an annual file is one quarter) lands beside the
    uploads of it the partition holds, and readers take, per ``filename``, ``year`` and ``qtr``,
    the current one (``duckdata.current``: the latest ``dd_as_at_date``, then the latest
    ``dd_sourced_at``). A data file with a row of another year than its name's is a
    ``ValueError`` before the lake is opened: a period's read narrows ``current`` by ``year``
    alone, so that row would be read beside its year's own file. The table is shared by every
    yearly file of a kind (a title has its own) and is never created here:
    ``incubator/V5__raw_bls_qcew.sql`` partitions it by ``filename``. The sink's transaction is
    exclusive (``duckdata.exclusive``: of two landings in the table at once, one fails its
    commit). Which quarters of the upload land, read in that transaction: those the partition
    holds no row of this upload (``as_at``) of, or with ``force`` every one; with ``qtr`` only
    that quarter (a quarter the file has no rows of, not yet published, is a ``ValueError``
    before any write) and those of the file's quarters the partition holds no row of at all, so
    a quarter is never held short of the upload its file was sunk from. A quarter this run
    (``sourced_at``) landed already from this upload is left out even with ``force``, so a file
    named by ``--year`` and ``--quarter`` in one run lands once; one it landed from another
    upload (BLS re-posted mid-run) is a ``ValueError`` that writes nothing, since two landings of
    one run would read as one. No quarter to land writes nothing and returns 0. The rows are
    cast, then ``stamp`` appends the three lineage columns: ``effective_date(name, as_at)`` (per
    row from ``year`` and ``qtr`` for a data file, the UTC date of ``as_at`` for a title),
    ``as_at`` (the zip's or the CSV's ``Last-Modified``) and ``sourced_at`` (the run's start); a
    naive stamp is its ``ValueError``, before the lake is attached. A bad token, or a ``qtr`` the
    file's kind does not publish, raises when DuckDB pulls the stream instead of becoming null.
    Commits only when the insert's count equals an independent count, because an Arrow stream
    can be read only once and a short one would otherwise commit. A cast failure or a mismatch
    rolls back. The lake (``duckdata.LAKE``) must be migrated through V5, else the lookup is a
    ``duckdb.CatalogException``.
    """
    quarter_sql: str = quarter_of(name, qtr)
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
    title: bool = name in QCEW_SCHEMAS
    quarter: pl.Expr = pl.lit("") if title else pl.col("qtr").str.strip_chars()
    # a data file's rows are all of its name's year: the file key's ``year`` stands for the file
    year: str = "" if title else name.removeprefix("qcew.").partition("_")[0]
    per_quarter: dict[str, int] = {}
    for q, y, n in (
        lf.group_by(
            quarter.alias("q"),
            (pl.lit("") if title else pl.col("year").str.strip_chars()).alias("y"),
        )
        .len()
        .collect()
        .rows()
    ):
        match q, y, n:
            case str(), str(), int() if y == year:
                per_quarter[q] = per_quarter.get(q, 0) + n
            case _:
                raise ValueError(f"{name}: {n} rows of year {y!r} quarter {q!r}, not of {year}")
    if qtr is not None and qtr not in per_quarter:
        raise ValueError(f"{name}: no rows of quarter {qtr}")
    exprs: list[pl.Expr] = []
    for col, dtype in schema.items():
        e: pl.Expr = pl.col(col).str.strip_chars()
        # the only nullable columns: an empty ``*disclosure_code`` is "disclosed, no flag". ``N``
        # (not disclosable, measures written as ``0``) and ``-`` (no such cell) stay text
        if col in ("disclosure_code", "lq_disclosure_code", "oty_disclosure_code"):
            e = pl.when(e != "").then(e)
        exprs.append(e.cast(dtype).alias(col))

    def stamped(raw: pl.LazyFrame) -> pl.LazyFrame:
        return stamp(
            raw.select(exprs),
            effective_date=effective_date(name, as_at),
            as_at=as_at,
            sourced_at=sourced_at,
        )

    stamped(lf)  # a naive stamp raises here, before the lake
    with open_lake("write") as con, transaction(con):
        exclusive(con, table)
        # per quarter held: (a row of this upload, a row of this run, a row of this run's other)
        held: dict[str, tuple[bool, bool, bool]] = {}
        for row in con.execute(
            f"select {quarter_sql}, bool_or({AS_AT_DATE} = $as_at), "  # noqa: S608
            f"bool_or({SOURCED_AT} = $run and {AS_AT_DATE} = $as_at), "
            f"bool_or({SOURCED_AT} = $run and {AS_AT_DATE} <> $as_at) "
            f"from {table} where {FILENAME} = $name group by all",
            {"as_at": as_at, "run": sourced_at, "name": name},
        ).fetchall():
            match row:
                case (str(q), bool(upload), bool(ran), bool(ran_other)):
                    held[q] = (upload, ran, ran_other)
                case got:
                    raise ValueError(f"{name}: the lake answered {got!r} for its quarters")
        sunk: list[str] = []
        for q in sorted(per_quarter):
            upload, ran, ran_other = held.get(q, (False, False, False))
            if (qtr is None or q == qtr or q not in held) and (force or not upload) and not ran:
                if ran_other:
                    raise ValueError(
                        f"{name}: the run of {sourced_at} landed quarter {q!r} from another upload"
                    )
                sunk.append(q)
        if not sunk:
            return 0
        rows: int = sum(per_quarter[q] for q in sunk)
        con.register(
            "bls_src",
            stamped(lf.filter(quarter.is_in(sunk))).collect_batches(engine="streaming", lazy=True),
        )
        wrote: list[tuple[object, ...]] = con.execute(
            f"insert into {table} by name from bls_src"
        ).fetchall()
        # raising inside the transaction rolls it back
        if wrote != [(rows,)]:
            raise ValueError(f"{name}: the lake wrote {wrote}, counted {rows}")
    return rows


def held_uploads(name: str) -> dict[str, frozenset[datetime]]:
    """The ``dd_as_at_date`` of every upload of ``name`` its partition holds, per quarter.

    Keyed by ``qtr`` (``''`` for a title, whose file is one quarter); empty if never sunk. A sink
    lands an upload's quarters (``sink_file``), so a quarter holds a stamp once some sink landed
    it from that upload. Read as ``epoch_us``, as in ``_common.raw_table_uploads``.
    """
    quarter_sql: str = quarter_of(name, None)
    held: dict[str, set[datetime]] = {}
    with open_lake("read") as con:
        for row in con.execute(
            f"select distinct {quarter_sql}, epoch_us({AS_AT_DATE}) from {qcew_table(name)} "  # noqa: S608
            f"where {FILENAME} = ?",
            [name],
        ).fetchall():
            match row:
                case (str(q), int(us)):
                    held.setdefault(q, set()).add(
                        datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us)
                    )
                case got:
                    raise ValueError(f"{name}: the lake answered {got!r} for its {AS_AT_DATE}")
    return {q: frozenset(stamps) for q, stamps in held.items()}


def fetch(run: Run, name: str, args: QcewArgs) -> FetchResult:
    """Download ``name`` and land the quarters of it the lake lacks, unless it lacks none.

    ``unchanged`` (one HEAD, nothing downloaded or written) when every quarter the partition
    holds (with ``args.qtr``, that quarter) holds rows of the upload BLS serves, its
    ``Last-Modified`` being the latest stamp held or an older one; the two stamps are the same
    header of the same URL. Else the zip is downloaded whole (there is no smaller one) and
    ``sink_file`` lands what the partition lacks of it: ``rows`` counts those, which is 0 when the
    only quarters lacking the upload are ones it no longer has. ``args.force`` skips the lookup
    and the HEAD and lands every quarter of the upload again (with ``args.qtr``, that one), a
    second copy that readers then take. The sink is one transaction, so a run that died needs no
    resuming, only rerunning.
    """
    quarter_of(name, args.qtr)  # a quarter of a title or an annual file fails before any request
    table: str = qcew_table(name)
    if not args.force and (held := held_uploads(name)):
        _, served = head(name)
        if all(
            served in stamps for q, stamps in held.items() if args.qtr is None or q == args.qtr
        ) and (args.qtr is None or args.qtr in held):
            return FetchResult(name, "unchanged", served, 0, 0, table)
    raw: RawFile = download(name, run)
    return FetchResult(
        name,
        "downloaded",
        raw.as_at,
        raw.path.stat().st_size,
        sink_file(
            name,
            raw.path,
            as_at=raw.as_at,
            sourced_at=run.sourced_at,
            qtr=args.qtr,
            force=args.force,
        ),
        table,
    )
