"""OEWS (``oe``): the descriptor ``OE``, its schemas and its pull.

``oe.occupation`` is its one quoted file. See ``docs/dev/oews-extraction-plan.md``.
"""

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Final, Literal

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

OE: Final = BlsDatabase(
    prefix="oe",
    # every fixed tabular file in /pub/time.series/oe/, in fetch order; the data files use
    # DATA_SCHEMA; codes stay String (leading zeros, "11--12")
    schemas={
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
    },
    # oe.data.0.Current is a byte-identical subset: fetch it only by name
    all_data=("oe.data.1.AllData",),
    docs=frozenset({"oe.txt", "oe.contacts"}),
)
"""OEWS, ``/pub/time.series/oe/``: occupational employment and wages, annual (``A01``), 25-char
``series_id``."""


@RETRY
def discover() -> list[ListingEntry]:
    """List every file of ``/pub/time.series/oe/`` as table, data, doc or unknown.

    The listing is the IIS ``<pre>`` index of the directory (the trailing slash matters: without it
    the server redirects), parsed by ``LISTING_RE``; modified times are tz-aware, fixed
    ``LISTING_TZ``.
    """
    with SESSION.get(
        "https://download.bls.gov/pub/time.series/oe/", stream=True
    ).raise_for_status() as resp:
        html: str = b"".join(resp.iter_content(CHUNK_BYTES)).decode()
    entries: list[ListingEntry] = []
    for m in LISTING_RE.finditer(html):
        match m.groups():
            case (str(day), str(clock), str(size), str(name)):
                modified: datetime = datetime.strptime(
                    f"{day} {clock}", "%m/%d/%Y %I:%M %p"
                ).replace(tzinfo=LISTING_TZ)
                kind: Literal["table", "data", "doc", "unknown"] = "unknown"
                if name in OE.schemas:
                    kind = "table"
                elif is_data_file(name, OE):
                    kind = "data"
                elif name in OE.docs:
                    kind = "doc"
                entries.append(ListingEntry(name, int(size), modified, kind))
    return entries


def defaults() -> tuple[str, ...]:
    """What a bare ``fetch`` pulls: every fixed table, then ``oe.data.1.AllData``; offline."""
    return OE.defaults


@RETRY
def download(name: str, run: Run) -> RawFile:
    """GET one ``OE`` file into ``run.dir``, stamped with its ``Last-Modified``; unconditional."""
    with SESSION.get(file_url(OE, name), stream=True).raise_for_status() as resp:
        if (last_modified := resp.headers.get("Last-Modified")) is None:
            raise ValueError(f"{name}: HTTP {resp.status_code} without a Last-Modified header")
        src_modified_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        return RawFile(
            store_raw(run, name, src_modified_at, resp.iter_content(CHUNK_BYTES)), src_modified_at
        )


def fetch(run: Run, name: str, args: OewsArgs) -> FetchResult:
    """Download ``name`` and replace its table, unless the lake holds the upload BLS serves.

    Equality, not "newer": a file BLS rolled back is re-sunk too. ``args.force`` skips the lookup
    and the HEAD.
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
            # the one RFC-4180 quoted file: 6 descriptions hold commas and quotes
            quoted=name == "oe.occupation",
            extracted_at=run.extracted_at,
            src_modified_at=raw.src_modified_at,
        ),
        bls_table(name),
    )
