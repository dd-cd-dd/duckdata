"""CES: the descriptors ``CE`` (national) and ``SM`` (state and metro), their schemas, their pull.

Both databases share mapping-file layouts (``FOOTNOTE_SCHEMA``, ``PERIOD_SCHEMA``,
``SEASONAL_SCHEMA``, ``SUPERSECTOR_SCHEMA``, ``DATA_TYPE_SCHEMA``) and the tail of their series
files, so they live in one module; the descriptors and schemas are data over ``_schemas``
(``BlsDatabase``, ``DATA_SCHEMA``), and the ``ce.data.*`` and ``sm.data.*`` files are recognised by
name pattern and share ``DATA_SCHEMA``. ``discover`` (the IIS directory listing), ``defaults``,
``download`` (a conditional GET streamed straight to gzip) and ``fetch`` (download, then sink) take
the database (``CE`` or ``SM``) as their first argument rather than existing twice; they are the
same shape as ``_oews``'s, over the primitives of ``_common``, and nothing in a CES file is quoted.
See ``docs/ces-extraction-plan.md`` for the reasoning behind every column.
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
    CesArgs,
    FetchResult,
    ListingEntry,
    RawFile,
    Run,
    bls_table,
    file_url,
    is_data_file,
    polite,
    replace_raw_table,
    store_raw,
)
from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase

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
    data={r"ce\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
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
    data={r"sm\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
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

INDEX_URL: Final = "https://download.bls.gov/pub/time.series/{prefix}/"
"""The IIS directory ``discover`` lists, ``.format(prefix=)``-ed. The trailing slash matters:
without it the server redirects."""


@RETRY
def discover(db: BlsDatabase) -> list[ListingEntry]:
    """List every file of ``/pub/time.series/<prefix>/`` as table, data, doc or unknown.

    ``db`` is ``CE`` or ``SM``. The listing is the IIS ``<pre>`` index of the directory, parsed by
    ``LISTING_RE``; modified times are tz-aware, fixed ``LISTING_TZ``.
    """
    with polite("GET", INDEX_URL.format(prefix=db.prefix), {}) as resp:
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
                        if name in db.schemas
                        else "data"
                        if is_data_file(name, db)
                        else "doc"
                        if name in db.docs
                        else "unknown",
                    )
                )
    return entries


def defaults(db: BlsDatabase) -> tuple[str, ...]:
    """What a bare ``fetch`` of ``CE`` or ``SM`` pulls: every fixed table, then its ``All*`` file.

    ``ce.data.0.AllCESSeries`` or ``sm.data.1.AllData``; offline.
    """
    return db.defaults


@RETRY
def download(db: BlsDatabase, name: str, run: Run, *, from_existing: Path | None = None) -> RawFile:
    """Stream one file of ``db`` into ``run.dir/<name>_<stamp>.gz`` unless ``from_existing`` holds.

    ``db`` is ``CE`` or ``SM``. ``from_existing`` is a raw copy of ``name`` that an earlier run
    downloaded: the stamp in its name goes back as ``If-Modified-Since`` and a ``304`` returns that
    very path (nothing is linked or copied). Without it the GET is unconditional. A name that is
    not a file of ``db``, a
    ``from_existing`` not named ``<name>_<RUN_STAMP>.gz``, or a ``200`` without a ``Last-Modified``
    is a ``ValueError``. The body goes straight to ``store_raw`` (gzipped through a ``.part``, so a
    failed attempt leaves nothing behind).
    """
    url: str = file_url(db, name)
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


def fetch(run: Run, name: str, args: CesArgs) -> FetchResult:
    """Download ``name`` into ``run.dir`` and sink it into the lake table of that name.

    ``args.dataset`` names the database, ``CE`` or ``SM``. ``args.from_existing``, when given, is
    an earlier run's
    directory: its newest ``<name>_<stamp>.gz`` copy, if any, is the conditional baseline
    (``download(from_existing=)``), otherwise the GET is unconditional. Every CES file is read
    tab-separated with no quoting.
    """
    db: BlsDatabase = DATABASES[args.dataset]
    from_run: Path | None = args.from_existing
    existing: Path | None = (
        None if from_run is None else max(from_run.glob(f"{name}_{STAMP_GLOB}.gz"), default=None)
    )
    raw: RawFile = download(db, name, run, from_existing=existing)
    rows: int = replace_raw_table(
        db,
        name,
        raw.path,
        quoted=False,
        extracted_at=run.extracted_at,
        src_modified_at=raw.src_modified_at,
    )
    return FetchResult(
        name, raw.status, raw.src_modified_at, raw.path.stat().st_size, rows, bls_table(name)
    )
