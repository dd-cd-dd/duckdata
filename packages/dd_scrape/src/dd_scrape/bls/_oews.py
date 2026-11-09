"""OEWS (``oe``): the ``BlsDatabase`` descriptor ``OE``, its schemas, and how it is pulled.

The descriptor and the schemas of its fixed tables are data over ``_schemas`` (``BlsDatabase``,
``DATA_SCHEMA``); the data files ``oe.data.0.Current`` and ``oe.data.1.AllData`` are recognised by
name (``_common.is_data_file``) and share ``DATA_SCHEMA``. ``discover`` (the IIS directory
listing), ``defaults``, ``download`` (a GET streamed straight to gzip) and ``fetch`` (unless the
lake already holds the upload BLS serves, download, then sink) are this database's own over the
primitives of ``_common``; the one thing peculiar to OEWS in them is that ``oe.occupation`` is
RFC-4180 quoted. ``_ces`` is the same shape over ``ce`` and ``sm``. See
``docs/oews-extraction-plan.md`` for the reasoning behind every column.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Final

import polars as pl

from dd_scrape.bls._common import (
    CHUNK_BYTES,
    LISTING_RE,
    LISTING_TZ,
    RETRY,
    SESSION,
    FetchResult,
    ListingEntry,
    OewsArgs,
    RawFile,
    Run,
    bls_table,
    file_url,
    is_data_file,
    replace_raw_table,
    served_modified,
    store_raw,
    table_modified,
)
from dd_scrape.bls._schemas import BlsDatabase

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
    with SESSION.get(INDEX_URL, stream=True).raise_for_status() as resp:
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
def download(name: str, run: Run) -> RawFile:
    """Stream one file into ``run.dir/<name>_<stamp>.gz``; the stamp is its ``Last-Modified``.

    The GET is unconditional: whether to make it at all is ``fetch``'s to decide. A name that is
    not a file of ``OE`` (checked first) or a response without a ``Last-Modified`` is a
    ``ValueError``. The body goes straight to ``store_raw`` (gzipped through a ``.part``, so a
    failed attempt leaves nothing behind).
    """
    with SESSION.get(file_url(OE, name), stream=True).raise_for_status() as resp:
        if (last_modified := resp.headers.get("Last-Modified")) is None:
            raise ValueError(f"{name}: HTTP {resp.status_code} without a Last-Modified header")
        src_modified_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        return RawFile(
            store_raw(run, name, src_modified_at, resp.iter_content(CHUNK_BYTES)), src_modified_at
        )


def fetch(run: Run, name: str, args: OewsArgs) -> FetchResult:
    """Download ``name`` into ``run.dir`` and sink it, unless the lake already holds that upload.

    Without ``args.force`` the lake is asked first (``table_modified``). When the table
    ``bls_table(name)`` holds rows, one HEAD (``served_modified``) gives the ``Last-Modified`` BLS
    serves now, and when that is the very instant the rows carry, nothing is downloaded or sunk:
    ``"unchanged"``, ``src_modified_at`` that instant, ``bytes`` and ``rows`` 0, ``run.dir``
    untouched. Otherwise the file is downloaded and sunk (``"downloaded"``): when the table does not
    exist yet (no HEAD is sent) or its stamp differs either way (BLS re-uploaded the file, or rolled
    it back: the lake follows the server). ``args.force`` skips the lookup and the HEAD. The sink is
    ``replace_raw_table``, one transaction, so a run cut short leaves each table its previous
    upload or its new one and a rerun downloads exactly what the lake lacks. The file is read
    tab-separated, quoted only for ``QUOTED``.
    """
    if (
        not args.force
        and (held := table_modified(OE, name)) is not None
        and served_modified(OE, name) == held
    ):
        return FetchResult(name, "unchanged", held, 0, 0, bls_table(name))
    raw: RawFile = download(name, run)
    return FetchResult(
        name,
        "downloaded",
        raw.src_modified_at,
        raw.path.stat().st_size,
        replace_raw_table(
            OE,
            name,
            raw.path,
            quoted=name in QUOTED,
            extracted_at=run.extracted_at,
            src_modified_at=raw.src_modified_at,
        ),
        bls_table(name),
    )
