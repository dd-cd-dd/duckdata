"""OEWS (``oe``): the ``BlsDatabase`` descriptor ``OE``, its schemas, and how it is pulled.

The descriptor and the schemas of its fixed tables are data over ``_schemas`` (``BlsDatabase``,
``DATA_SCHEMA``); the data files ``oe.data.0.Current`` and ``oe.data.1.AllData`` are recognised by
name pattern and share ``DATA_SCHEMA``. ``discover`` (the IIS directory listing), ``defaults``,
``download`` (a conditional GET streamed straight to gzip) and ``fetch`` (download, then sink) are
this database's own over the primitives of ``_common``; the one thing peculiar to OEWS in them is
that ``oe.occupation`` is RFC-4180 quoted. ``_ces`` is the same shape over ``ce`` and ``sm``. See
``docs/oews-extraction-plan.md`` for the reasoning behind every column.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal

import polars as pl

from dd_scrape.bls._common import (
    CHUNK_BYTES,
    LISTING_RE,
    LISTING_TZ,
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
from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase

OE_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "oe.area": pl.Schema(
        {
            "state_code": pl.String,
            "area_code": pl.String,
            "areatype_code": pl.String,
            "area_name": pl.String,
        }
    ),
    "oe.areatype": pl.Schema({"areatype_code": pl.String, "areatype_name": pl.String}),
    "oe.datatype": pl.Schema({"datatype_code": pl.String, "datatype_name": pl.String}),
    "oe.footnote": pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String}),
    "oe.industry": pl.Schema(
        {
            "industry_code": pl.String,
            "industry_name": pl.String,
            "display_level": pl.Int8,
            "selectable": pl.Boolean,
            "sort_sequence": pl.Int16,
        }
    ),
    "oe.occupation": pl.Schema(
        {
            "occupation_code": pl.String,
            "occupation_name": pl.String,
            "occupation_description": pl.String,
            "display_level": pl.Int8,
            "selectable": pl.Boolean,
            "sort_sequence": pl.Int16,
        }
    ),
    "oe.release": pl.Schema({"release_date": pl.String, "description": pl.String}),
    "oe.seasonal": pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String}),
    "oe.sector": pl.Schema({"sector_code": pl.String, "sector_name": pl.String}),
    "oe.series": pl.Schema(
        {
            "series_id": pl.String,
            "seasonal": pl.String,
            "areatype_code": pl.String,
            "industry_code": pl.String,
            "occupation_code": pl.String,
            "datatype_code": pl.String,
            "state_code": pl.String,
            "area_code": pl.String,
            "sector_code": pl.String,
            "series_title": pl.String,
            "footnote_codes": pl.String,
            "begin_year": pl.Int16,
            "begin_period": pl.String,
            "end_year": pl.Int16,
            "end_period": pl.String,
        }
    ),
}
"""Every fixed tabular file in ``/pub/time.series/oe/`` (the data files ``oe.data.0.Current`` and
``oe.data.1.AllData`` use ``DATA_SCHEMA``); key order is fetch order. Codes stay String (leading
zeros, ``11--12``); nothing uses ``pl.Enum``.
"""
OE: Final = BlsDatabase(
    prefix="oe",
    schemas=OE_SCHEMAS,
    data={r"oe\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
    # oe.data.0.Current is a byte-identical subset: fetch it only by name
    all_data=("oe.data.1.AllData",),
    docs=frozenset({"oe.txt", "oe.contacts"}),
)
"""OEWS, ``/pub/time.series/oe/``: occupational employment and wages, annual (``A01``), 25-char
``series_id``."""
INDEX_URL: Final = "https://download.bls.gov/pub/time.series/oe/"
"""The IIS directory ``discover`` lists. The trailing slash matters: without it the server
redirects."""
QUOTED: Final = frozenset({"oe.occupation"})
"""The one OEWS file with RFC-4180 quoted fields (6 occupation descriptions hold commas and
quotes); every other file has no quoting at all."""


@RETRY
def discover() -> list[ListingEntry]:
    """List every file of ``/pub/time.series/oe/`` as table, data, doc or unknown.

    The listing is the IIS ``<pre>`` index of the directory, parsed by ``LISTING_RE``; modified
    times are tz-aware, fixed ``LISTING_TZ``.
    """
    with polite("GET", INDEX_URL, {}) as resp:
        html: str = b"".join(resp.iter_content(CHUNK_BYTES)).decode()
    entries: list[ListingEntry] = []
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
                        if name in OE.schemas
                        else "data"
                        if is_data_file(name, OE)
                        else "doc"
                        if name in OE.docs
                        else "unknown",
                    )
                )
    return entries


def defaults() -> tuple[str, ...]:
    """What a bare ``fetch`` pulls: every fixed table, then ``oe.data.1.AllData``; offline."""
    return OE.defaults


@RETRY
def download(name: str, run: Run, *, from_existing: Path | None = None) -> RawFile:
    """Stream one file into ``run.dir/<name>_<stamp>.gz`` unless ``from_existing`` is current.

    ``from_existing`` is a raw copy of ``name`` that an earlier run downloaded: the stamp in its
    name goes back as ``If-Modified-Since`` and a ``304`` returns that very path (nothing is linked
    or copied). Without it the GET is unconditional. A name that is not a file of ``OE``, a
    ``from_existing`` not named ``<name>_<RUN_STAMP>.gz``, or a ``200`` without a ``Last-Modified``
    is a ``ValueError``. The body goes straight to ``store_raw`` (gzipped through a ``.part``, so a
    failed attempt leaves nothing behind).
    """
    url: str = file_url(OE, name)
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
        dest: Path = store_raw(run, name, src_modified_at, resp.iter_content(CHUNK_BYTES))
    return RawFile(dest, "downloaded", src_modified_at)


def fetch(run: Run, name: str, args: FetchArgs) -> FetchResult:
    """Download ``name`` into ``run.dir`` and sink it into the lake table ``bls_table(name)``.

    ``args["from_existing"]``, when given, is an earlier run's directory: its newest
    ``<name>_<stamp>.gz`` copy, if any, is the conditional baseline (``download(from_existing=)``),
    otherwise the GET is unconditional. The file is read tab-separated, quoted only for ``QUOTED``.
    """
    from_run: Path | None = args.get("from_existing")
    existing: Path | None = (
        None if from_run is None else max(from_run.glob(f"{name}_{STAMP_GLOB}.gz"), default=None)
    )
    raw: RawFile = download(name, run, from_existing=existing)
    quote_char: Literal['"'] | None = '"' if name in QUOTED else None
    rows: int = sink_bls_to_ducklake(
        OE,
        name,
        raw.path,
        separator="\t",
        quote_char=quote_char,
        extracted_at=run.extracted_at,
        src_modified_at=raw.src_modified_at,
    )
    return FetchResult(
        name, raw.status, raw.src_modified_at, raw.path.stat().st_size, rows, bls_table(name)
    )
