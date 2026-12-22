"""CES: ``CE`` (national) and ``SM`` (state and metro), in one module.

They share mapping layouts and the series tail, so ``discover``, ``defaults`` and ``download`` take
the database and ``fetch`` reads ``args.dataset``. See
``docs/sourcing/bls/CES_current_employment_statistics_national.md`` and its SAE sibling.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Final, Literal

import polars as pl

from dd_scrape._run import FetchResult, RawFile, Run
from dd_scrape.bls._common import (
    CHUNK_BYTES,
    LISTING_RE,
    LISTING_TZ,
    RETRY,
    SESSION,
    CesArgs,
    ListingEntry,
    bls_table,
    file_url,
    is_data_file,
    page,
    served_modified,
    sink_raw_table,
    store_raw,
    table_uploads,
)
from dd_scrape.bls._schemas import BlsDatabase

# Shared by both CES databases

_SERIES_COLUMNS_TAIL: Final = {
    "begin_year": pl.Int16,
    "begin_period": pl.String,
    "end_year": pl.Int16,
    "end_period": pl.String,
}
# Mapping files with the same layout in ``ce`` and ``sm`` (``ce.datatype`` and ``sm.data_type``
# share a schema).
FOOTNOTE_SCHEMA: Final = pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String})
PERIOD_SCHEMA: Final = pl.Schema(
    {"period": pl.String, "mm": pl.String, "month": pl.String}
)  # LF-only, space-padded
SEASONAL_SCHEMA: Final = pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String})
SUPERSECTOR_SCHEMA: Final = pl.Schema(
    {"supersector_code": pl.String, "supersector_name": pl.String}
)
DATA_TYPE_SCHEMA: Final = pl.Schema({"data_type_code": pl.String, "data_type_text": pl.String})

# ce: CES National

CE: Final = BlsDatabase(
    prefix="ce",
    # every fixed tabular file in /pub/time.series/ce/, in fetch order (mappings, then the series
    # file); the 55 ce.data.* files use DATA_SCHEMA
    schemas={
        "ce.datatype": DATA_TYPE_SCHEMA,
        "ce.footnote": FOOTNOTE_SCHEMA,
        "ce.industry": pl.Schema(
            {
                "industry_code": pl.String,
                # free text: 236, "part 238", "21221,3,9", and the sentinel "-" on aggregates
                "naics_code": pl.String,
                "publishing_status": pl.String,
                "industry_name": pl.String,
                "display_level": pl.Int8,
                "selectable": pl.Boolean,
                "sort_sequence": pl.Int16,
            }
        ),
        "ce.period": PERIOD_SCHEMA,
        "ce.seasonal": SEASONAL_SCHEMA,
        "ce.supersector": SUPERSECTOR_SCHEMA,
        "ce.series": pl.Schema(
            {
                "series_id": pl.String,
                "supersector_code": pl.String,
                "industry_code": pl.String,
                "data_type_code": pl.String,
                "seasonal": pl.String,
                "series_title": pl.String,
                "footnote_codes": pl.String,
            }
            | _SERIES_COLUMNS_TAIL
        ),
    },
    # the union of the 50 per-supersector files plus 4 rate series found only here
    all_data=("ce.data.0.AllCESSeries",),
    docs=frozenset({"ce.txt", "ce.contacts"}),
)
"""CES National, ``/pub/time.series/ce/``: 13-char ids, monthly from 1939."""

# sm: CES State and Metro Area

SM: Final = BlsDatabase(
    prefix="sm",
    # every fixed tabular file in /pub/time.series/sm/, in fetch order (mappings, then the series
    # file); the 86 sm.data.* files use DATA_SCHEMA
    schemas={
        "sm.area": pl.Schema({"area_code": pl.String, "area_name": pl.String}),
        "sm.data_type": DATA_TYPE_SCHEMA,
        "sm.footnote": FOOTNOTE_SCHEMA,
        "sm.industry": pl.Schema({"industry_code": pl.String, "industry_name": pl.String}),
        "sm.period": PERIOD_SCHEMA,
        "sm.seasonal": SEASONAL_SCHEMA,
        "sm.state": pl.Schema({"state_code": pl.String, "state_name": pl.String}),
        "sm.supersector": SUPERSECTOR_SCHEMA,
        "sm.series": pl.Schema(
            {
                "series_id": pl.String,
                "state_code": pl.String,
                "area_code": pl.String,
                "supersector_code": pl.String,
                "industry_code": pl.String,
                "data_type_code": pl.String,
                "seasonal": pl.String,
                "benchmark_year": pl.Int16,
                "footnote_codes": pl.String,
            }
            | _SERIES_COLUMNS_TAIL
        ),
    },
    # the union of the 61 per-state files; 0.Current is this from 2006 on
    all_data=("sm.data.1.AllData",),
    docs=frozenset({"sm.txt", "sm.contacts"}),
)
"""CES State and Metro Area, ``/pub/time.series/sm/``: 20-char ids, monthly, mostly from 1990.

The number in a state file name is an index, not the FIPS code (``40.PuertoRico`` is state ``72``).
"""
DATABASES: Final[Mapping[Literal["ce", "sm"], BlsDatabase]] = {"ce": CE, "sm": SM}
"""The two CES databases by prefix: what ``CesArgs.dataset`` selects."""

# Both


def discover(db: BlsDatabase) -> list[ListingEntry]:
    """List every file of ``/pub/time.series/<prefix>/`` as table, data, doc or unknown.

    The listing is the IIS ``<pre>`` index of the directory (the trailing slash matters: without it
    the server redirects), parsed by ``LISTING_RE``; modified times are tz-aware, fixed
    ``LISTING_TZ``.
    """
    entries: list[ListingEntry] = []
    for m in LISTING_RE.finditer(page(f"https://download.bls.gov/pub/time.series/{db.prefix}/")):
        match m.groups():
            case (str(day), str(clock), str(size), str(name)):
                modified: datetime = datetime.strptime(
                    f"{day} {clock}", "%m/%d/%Y %I:%M %p"
                ).replace(tzinfo=LISTING_TZ)
                kind: Literal["table", "data", "doc", "unknown"] = "unknown"
                if name in db.schemas:
                    kind = "table"
                elif is_data_file(name, db):
                    kind = "data"
                elif name in db.docs:
                    kind = "doc"
                entries.append(ListingEntry(name, int(size), modified, kind))
    return entries


def defaults(db: BlsDatabase) -> tuple[str, ...]:
    """What a bare ``fetch`` of ``CE`` or ``SM`` pulls: every fixed table, then its ``All*`` file.

    ``ce.data.0.AllCESSeries`` or ``sm.data.1.AllData``; offline.
    """
    return db.defaults


@RETRY
def download(db: BlsDatabase, name: str, run: Run) -> RawFile:
    """GET one ``db`` file into its run directory, named by its ``Last-Modified``; unconditional."""
    with SESSION.get(file_url(db, name), stream=True).raise_for_status() as resp:
        if (last_modified := resp.headers.get("Last-Modified")) is None:
            raise ValueError(f"{name}: HTTP {resp.status_code} without a Last-Modified header")
        as_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        return RawFile(store_raw(run, name, as_at, resp.iter_content(CHUNK_BYTES)), as_at)


def fetch(run: Run, name: str, args: CesArgs) -> FetchResult:
    """Download ``name`` and land it beside the uploads its table holds, unless it holds this one.

    ``unchanged`` (one HEAD, nothing downloaded or written) when the ``Last-Modified`` BLS serves
    is the stamp of an upload the table holds, the latest or an older one. ``args.force`` skips
    the lookup and the HEAD, and lands a second copy of a held upload, which readers then take.
    """
    db: BlsDatabase = DATABASES[args.dataset]
    if (
        not args.force
        and (held := table_uploads(db, name))
        and (served := served_modified(db, name)) in held
    ):
        return FetchResult(name, "unchanged", served, 0, 0, bls_table(name))
    raw: RawFile = download(db, name, run)
    return FetchResult(
        name,
        "downloaded",
        raw.as_at,
        raw.path.stat().st_size,
        sink_raw_table(
            db,
            name,
            raw.path,
            quoted=False,
            as_at=raw.as_at,
            sourced_at=run.sourced_at,
            force=args.force,
        ),
        bls_table(name),
    )
