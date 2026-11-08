"""QCEW (``qcew``): the ``BlsDatabase`` descriptor ``QCEW``, its CSV schemas, and how it is pulled.

Not a ``time.series`` database: the program's zipped CSVs on ``data.bls.gov`` and the title CSVs
of ``www.bls.gov/cew/classifications/``. The descriptor and schemas are data over ``_schemas``
(``BlsDatabase``); the yearly ``qcew.<year>_{qtrly,annual}_singlefile`` data files are recognised
by name pattern and typed by ``QCEW_QTRLY_SCHEMA`` / ``QCEW_ANNUAL_SCHEMA``. Everything that made
QCEW a special case of the ``time.series`` engine is this module's own code over the primitives of
``_common``: ``discover`` reads the links of the download page and HEADs each file, ``defaults``
reads that listing (no yearly file is a superset of another), ``download`` unpacks the one member
of a zip, and ``fetch`` reads every file comma-separated and RFC-4180 quoted. See
``docs/qcew-extraction-plan.md`` for the reasoning behind every column.
"""

import re
import tempfile
import zipfile
from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path, PurePosixPath
from typing import Final, Literal
from urllib.parse import urlsplit

import polars as pl

from dd_scrape.bls._common import (
    CHUNK_BYTES,
    RETRY,
    RUN_STAMP,
    STAMP_GLOB,
    FetchArgs,
    FetchResult,
    ListingEntry,
    RawFile,
    Run,
    bls_table,
    file_url,
    is_data_file,
    polite,
    sink_bls_to_ducklake,
    store_raw,
)
from dd_scrape.bls._schemas import BlsDatabase

# qcew: Quarterly Census of Employment and Wages

type QcewKind = Literal["qtrly", "annual"]
"""The two QCEW data-file kinds: ``<year>_qtrly_singlefile`` and ``<year>_annual_singlefile``."""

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
    )
    for kind, measures in QCEW_MEASURES.items()
}
QCEW_QTRLY_SCHEMA: Final = _QCEW_SCHEMAS_BY_KIND["qtrly"]
"""Every ``qcew.<year>_qtrly_singlefile`` (42 columns, header identical 1990-2026): the keys, the 8
quarterly measures (Int64: wages reach ~3e12), ``lq_disclosure_code`` and 8 location quotients
(Float64), ``oty_disclosure_code`` and each measure's over-the-year ``_chg`` (Int64) and
``_pct_chg`` (Float64), interleaved."""
QCEW_ANNUAL_SCHEMA: Final = _QCEW_SCHEMAS_BY_KIND["annual"]
"""Every ``qcew.<year>_annual_singlefile`` (38 columns, ``qtr = "A"``): the same layout over the 7
annual measures."""
QCEW_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "qcew.area_titles": pl.Schema({"area_fips": pl.String, "area_title": pl.String}),
    "qcew.industry_titles": pl.Schema({"industry_code": pl.String, "industry_title": pl.String}),
    "qcew.ownership_titles": pl.Schema({"own_code": pl.String, "own_title": pl.String}),
    "qcew.size_titles": pl.Schema({"size_code": pl.String, "size_title": pl.String}),
    "qcew.agglevel_titles": pl.Schema({"agglvl_code": pl.String, "agglvl_title": pl.String}),
}
"""The 5 title CSVs the ``www.bls.gov/cew/classifications/`` pages link (current vintage, so
historic codes in the data may be orphans); key order is fetch order."""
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
)
"""QCEW: the quarterly census of UI-covered establishments, employment and wages by area x
ownership x NAICS industry, 1990 on. There is no ``time.series`` ``en`` database any more (404):
the data are the program's zipped CSVs on ``data.bls.gov``, one ``<year>_qtrly_singlefile`` and one
``<year>_annual_singlefile`` per year, each the superset of that year's other products, each its
own table. The universe is the links of ``INDEX_URL``. Suppression is ``disclosure_code = "N"`` with
every measure written as ``0``, kept as published. Opt-in: not in the CLI's default ``--db``.
"""
INDEX_URL: Final = "https://www.bls.gov/cew/downloadable-data-files.htm"
"""The download page whose links ``discover`` reads: an HTML page, not a directory listing."""
HREF_RE: Final = re.compile(r'href="([^"]+)"', re.IGNORECASE)
"""One link of the download page."""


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


@RETRY
def download(name: str, run: Run, *, from_existing: Path | None = None) -> RawFile:
    """Fetch one file, unzipped, into ``run.dir/<name>_<stamp>.gz`` unless ``from_existing`` holds.

    ``from_existing`` is a raw copy of ``name`` that an earlier run downloaded: the stamp in its
    name goes back as ``If-Modified-Since`` and a ``304`` returns that very path (nothing is linked
    or copied). Without it the GET is unconditional. A name that is not a file of ``QCEW``, a
    ``from_existing`` not named ``<name>_<RUN_STAMP>.gz``, or a ``200`` without a ``Last-Modified``
    is a ``ValueError``. A title CSV streams straight to ``store_raw``. A ``.zip`` URL (every
    singlefile) is first streamed into an anonymous temporary file in ``run.dir`` (gone on close:
    zips reach 324 MB, so the cache disk, not ``/tmp``), and its one member, CRC-checked as it is
    read (``zipfile.BadZipFile``), is what ``store_raw`` gzips; any other member count is a
    ``ValueError``. Either way a failed attempt leaves nothing behind.
    """
    url: str = file_url(QCEW, name)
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
    with polite("GET", url, headers) as resp:
        if resp.status_code == 304:
            if baseline is None:
                raise ValueError(f"{name}: HTTP 304 to an unconditional request")
            return RawFile(baseline[0], "not_modified", baseline[1])
        if (last_modified := resp.headers.get("Last-Modified")) is None:
            raise ValueError(f"{name}: HTTP {resp.status_code} without a Last-Modified header")
        src_modified_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        dest: Path
        if not url.endswith(".zip"):
            dest = store_raw(run, name, src_modified_at, resp.iter_content(CHUNK_BYTES))
        else:
            with tempfile.TemporaryFile(dir=run.dir) as tmp:
                for chunk in resp.iter_content(CHUNK_BYTES):
                    tmp.write(chunk)
                with zipfile.ZipFile(tmp) as zf:
                    match zf.infolist():
                        case [member]:
                            with zf.open(member) as body:
                                dest = store_raw(
                                    run,
                                    name,
                                    src_modified_at,
                                    iter(lambda: body.read(CHUNK_BYTES), b""),
                                )
                        case members:
                            raise ValueError(f"{name}: {len(members)} zip members, expected 1")
    return RawFile(dest, "downloaded", src_modified_at)


def fetch(run: Run, name: str, args: FetchArgs) -> FetchResult:
    """Download ``name`` into ``run.dir`` and sink it into the lake table ``bls_table(name)``.

    ``args["from_existing"]``, when given, is an earlier run's directory: its newest
    ``<name>_<stamp>.gz`` copy, if any, is the conditional baseline (``download(from_existing=)``),
    otherwise the GET is unconditional. Every QCEW file is read comma-separated and RFC-4180 quoted
    (every code is double-quoted, measures are bare).
    """
    from_run: Path | None = args.get("from_existing")
    existing: Path | None = (
        None if from_run is None else max(from_run.glob(f"{name}_{STAMP_GLOB}.gz"), default=None)
    )
    raw: RawFile = download(name, run, from_existing=existing)
    rows: int = sink_bls_to_ducklake(
        QCEW,
        name,
        raw.path,
        separator=",",
        quote_char='"',
        extracted_at=run.extracted_at,
        src_modified_at=raw.src_modified_at,
    )
    return FetchResult(
        name, raw.status, raw.src_modified_at, raw.path.stat().st_size, rows, bls_table(name)
    )
