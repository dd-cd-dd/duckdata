"""OEWS (``oe``): the descriptor ``OE``, its schemas and its pull, from two sources.

The ``time.series`` files (``/pub/time.series/oe/``) hold the current release only;
``oe.occupation`` is their one quoted file. History is the yearly all-data workbooks
``oe.oesm<YY>all`` (``www.bls.gov/oes/special-requests/oesm<YY>all.zip``, May 2011 on), each its own
all-text table. See
``docs/sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md``.
"""

import gzip
import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal

import fastexcel
import polars as pl

from dd_scrape._run import FetchResult, RawFile, Run
from dd_scrape.bls._common import (
    CHUNK_BYTES,
    LISTING_RE,
    LISTING_TZ,
    RETRY,
    SESSION,
    ListingEntry,
    OewsArgs,
    bls_table,
    is_data_file,
    page,
    raw_table_uploads,
    served_modified,
    sink_raw_table,
    sink_table,
    store_raw,
    unzipped,
)
from dd_scrape.bls._common import file_schema as time_series_schema
from dd_scrape.bls._common import file_url as time_series_url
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


HISTORY_INDEX: Final = "https://www.bls.gov/oes/tables.htm"
"""The page linking every year's zips, which ``history_files`` reads: HTML, not a listing."""
HISTORY_LINK_RE: Final = re.compile(r"special-requests/(oesm[0-9]{2}all)\.zip")
"""An all-data zip's link in ``HISTORY_INDEX``. The page also links per-level zips (``oesm25nat``,
``oesm10in4``, ``oes97st``: the only form 1997 to 2010 exists in), which this does not match."""
HISTORY_NAME_RE: Final = re.compile(r"oe\.oesm([0-9]{2})all")
"""A history file's name, matched whole: ``oe.`` plus its zip's name without ``.zip``."""
HISTORY_COLUMNS: Final[tuple[str, ...]] = (
    "area",
    "area_title",
    "area_type",
    "prim_state",
    "naics",
    "naics_title",
    "i_group",
    "own_code",
    "occ_code",
    "occ_title",
    "o_group",
    "tot_emp",
    "emp_prse",
    "jobs_1000",
    "loc_quotient",
    "pct_total",
    "pct_rpt",
    "h_mean",
    "a_mean",
    "mean_prse",
    "h_pct10",
    "h_pct25",
    "h_median",
    "h_pct75",
    "h_pct90",
    "a_pct10",
    "a_pct25",
    "a_median",
    "a_pct75",
    "a_pct90",
    "annual",
    "hourly",
)
"""The columns of an all-data workbook from May 2021 on, in sheet order; an earlier year has these
less the ``HISTORY_SINCE`` columns it predates."""
HISTORY_SINCE: Final[Mapping[str, int]] = {"i_group": 2017, "prim_state": 2020, "pct_rpt": 2021}
"""The first year of each column the early workbooks lack."""
HISTORY_RENAMES: Final[Mapping[str, str]] = {
    "group": "o_group",  # 2011 to 2016
    "loc_q": "loc_quotient",  # 2011
    "pct_tot": "pct_total",  # 2011, 2012
    "jobs_1000_orig": "jobs_1000",  # 2019 (its own field descriptions call it jobs_1000)
}
"""Header spellings that drifted, by their ``HISTORY_COLUMNS`` name; applied after the header is
stripped, lowercased and its spaces made ``_`` (``OCC CODE`` in 2014 to 2016)."""


def is_history_file(name: str) -> bool:
    """True for ``oe.oesm<YY>all``, the all-data workbook of May 20YY (two ASCII digits).

    Also the guard on a name typed at the CLI, before it reaches a URL, a cache path or a table
    name: ``oe.oesm5all``, ``oe.oesm25nat`` and ``oe.oesm25all.zip`` all fail. BLS has one from
    ``oe.oesm11all`` on; an earlier or future year passes here and fails its request (a 301).
    """
    return HISTORY_NAME_RE.fullmatch(name) is not None


def file_schema(name: str) -> pl.Schema:
    """The exact schema of the ``oe`` file ``name`` as its sink writes it, else ``ValueError``.

    A ``time.series`` file has ``_common.file_schema``'s. A history file is all ``String``, the
    ``HISTORY_COLUMNS`` its year has: 29 for 2011 to 2016, 30 from 2017 (``i_group``), 31 in 2020
    (``prim_state``), all 32 from 2021 (``pct_rpt``). This is the one gate an ``oe`` name passes
    before the network, the disk or the lake.
    """
    if (m := HISTORY_NAME_RE.fullmatch(name)) is not None:
        year: int = 2000 + int(m[1])
        return pl.Schema({c: pl.String for c in HISTORY_COLUMNS if HISTORY_SINCE.get(c, 0) <= year})
    if name in OE.schemas or is_data_file(name, OE):
        return time_series_schema(OE, name)
    raise ValueError(
        f"not a oe file (one of {', '.join(OE.schemas)}, oe.data.<letters, digits, dots> "
        f"or oe.oesm<YY>all): {name!r}"
    )


def file_url(name: str) -> str:
    """The URL of the ``oe`` file ``name``: a history file's zip, else its ``time.series`` file.

    ``oe.oesm25all`` -> ``https://www.bls.gov/oes/special-requests/oesm25all.zip``. ``file_schema``
    checks the name first.
    """
    file_schema(name)
    if is_history_file(name):
        return f"https://www.bls.gov/oes/special-requests/{name.removeprefix('oe.')}.zip"
    return time_series_url(OE, name)


def time_series_listing() -> list[ListingEntry]:
    """List every file of ``/pub/time.series/oe/`` as table, data, doc or unknown.

    The listing is the IIS ``<pre>`` index of the directory (the trailing slash matters: without it
    the server redirects), parsed by ``LISTING_RE``; modified times are tz-aware, fixed
    ``LISTING_TZ``.
    """
    entries: list[ListingEntry] = []
    for m in LISTING_RE.finditer(page("https://download.bls.gov/pub/time.series/oe/")):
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


def history_files() -> tuple[str, ...]:
    """The all-data workbooks ``HISTORY_INDEX`` links, oldest first: one GET.

    ``oe.oesm11all`` .. ``oe.oesm25all`` today; BLS adds one a year and nothing here lists them.
    They must be every year from 2011 with no gap, else ``ValueError``: a page BLS moved, restyled
    or split would otherwise shrink a bare ``fetch`` to the current release without a word.
    """
    names: list[str] = sorted(
        {f"oe.{stem}" for stem in HISTORY_LINK_RE.findall(page(HISTORY_INDEX))}
    )
    if not names or names != [f"oe.oesm{yy}all" for yy in range(11, 11 + len(names))]:
        raise ValueError(f"{HISTORY_INDEX} links {names}, expected oe.oesm11all on with no gap")
    return tuple(names)


@RETRY
def history_head(name: str) -> tuple[int, datetime]:
    """One identity HEAD of the history file ``name``: its zip's size and ``Last-Modified`` (UTC).

    Redirects are not followed and only a 200 counts: BLS answers a zip it does not have with a 301
    to ``/oes/home.htm``, which followed is a 200 page with a ``Last-Modified`` of its own. So a
    missing zip, like a HEAD without either header or a name that is not a history file (before any
    request), is a ``ValueError``.
    """
    if not is_history_file(name):
        raise ValueError(f"not a oe history file (oe.oesm<YY>all): {name!r}")
    resp = SESSION.head(
        file_url(name), headers={"Accept-Encoding": "identity"}, allow_redirects=False
    ).raise_for_status()
    size: str | None = resp.headers.get("Content-Length")
    modified: str | None = resp.headers.get("Last-Modified")
    if resp.status_code != 200 or size is None or modified is None:
        raise ValueError(
            f"{name}: HEAD answered {resp.status_code}, Content-Length {size!r}, "
            f"Last-Modified {modified!r}"
        )
    return int(size), parsedate_to_datetime(modified).astimezone(UTC)


def discover() -> list[ListingEntry]:
    """``time_series_listing()``, then every history file as ``data``, sized by one HEAD each."""
    return [
        *time_series_listing(),
        *(ListingEntry(name, *history_head(name), "data") for name in history_files()),
    ]


def defaults() -> tuple[str, ...]:
    """What a bare ``fetch`` pulls: ``OE.defaults``, then ``history_files()`` (one GET).

    ``OE.defaults`` (every fixed table, then ``oe.data.1.AllData``) stays offline: ``dd_clean``
    lists it (``describe``). Its builds read the history files.
    """
    return (*OE.defaults, *history_files())


@RETRY
def download(name: str, run: Run) -> RawFile:
    """GET one ``oe`` file into its run directory, named by its ``Last-Modified``; unconditional.

    A ``time.series`` file is stored as sent. A history zip is fetched without following redirects
    (a missing one is a 301, here a ``ValueError``) and must hold exactly one ``.xlsx`` (its inner
    path drifts by year): ``unzipped``. That workbook's bytes are what is stored, at gzip level 0
    because an ``.xlsx`` is deflated already (level 1 took 2.3 s to save 3%).
    """
    history: bool = is_history_file(name)
    with SESSION.get(
        file_url(name), stream=True, allow_redirects=not history
    ).raise_for_status() as resp:
        last_modified: str | None = resp.headers.get("Last-Modified")
        if resp.status_code != 200 or last_modified is None:
            raise ValueError(f"{name}: HTTP {resp.status_code}, Last-Modified {last_modified!r}")
        as_at: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
        chunks: Iterable[bytes] = resp.iter_content(CHUNK_BYTES)
        if history:
            chunks = unzipped(name, chunks, ".xlsx")
        return RawFile(store_raw(run, name, as_at, chunks, level=0 if history else 1), as_at)


def sink_history_table(
    name: str, src: Path, *, as_at: datetime, sourced_at: datetime, force: bool = False
) -> int:
    """Land the history workbook ``src`` in the lake table ``bls_table(name)``; count it.

    ``src`` is the gzipped ``.xlsx`` ``download`` stored. Its first sheet (by position: the name
    changes yearly) is read whole with every cell as text, header in row 0, by ``fastexcel``
    (calamine) directly: ``pl.read_excel`` is the same reader, but takes a pyarrow path whenever
    pyarrow is importable, and this package does not depend on it. The header, normalised
    (stripped, lowercased, space -> ``_``, then ``HISTORY_RENAMES``), must be exactly
    ``file_schema(name)``'s columns in order, else ``ValueError``. Every cell is stripped and an
    empty one is null (BLS writes "unset" as a space, an empty string or nothing, by year);
    everything else is kept as published, the sentinels ``*``, ``**``, ``#`` and ``~`` included, so
    nothing is cast and every column is nullable. The strip streams off the parsed sheet into
    ``sink_table`` (0 when the table holds the upload already, unless ``force``), which commits only
    when the rows written equal the sheet's and stamps every row
    with April of the year after the workbook's (``effective_date``: the sheet has no year column,
    so the file name is the source's label). About 8 s and 1.3 GB per workbook, nearly all of it
    the parse.
    """
    if not is_history_file(name):
        raise ValueError(f"not a oe history file (oe.oesm<YY>all): {name!r}")
    schema: pl.Schema = file_schema(name)
    with gzip.open(src) as fh:
        df: pl.DataFrame = (
            fastexcel.read_excel(fh.read()).load_sheet(0, dtypes="string").to_polars()
        )
    renames: dict[str, str] = {
        col: HISTORY_RENAMES.get(norm := col.strip().lower().replace(" ", "_"), norm)
        for col in df.columns
    }
    if list(renames.values()) != schema.names():
        raise ValueError(f"{name}: columns {df.columns} != expected {schema.names()}")
    return sink_table(
        name,
        df.lazy().rename(renames).select(pl.all().str.strip_chars().replace("", None)),
        df.height,
        as_at=as_at,
        sourced_at=sourced_at,
        force=force,
    )


def fetch(run: Run, name: str, args: OewsArgs) -> FetchResult:
    """Download ``name`` and land it beside the uploads its table holds, unless it holds this one.

    ``unchanged`` (one HEAD, nothing downloaded or written) when the ``Last-Modified`` BLS serves is
    the stamp of an upload the table holds, the latest or an older one. ``args.force`` skips the
    lookup and the HEAD, and lands a second copy of a held upload, which readers then take. A
    history file differs only in its HEAD (``history_head``) and its sink (``sink_history_table``);
    BLS re-posts every year's zip at each release, so all of them are pulled, and landed again, once
    a year. ``oe.release`` is checked before its sink: every ``description`` must start with ``May
    ``, else ``ValueError``, because ``effective_date`` holds as a constant that OEWS's one period
    ``A01`` is May (released the next April).
    """
    history: bool = is_history_file(name)
    file_schema(name)  # the gate raw_table_uploads needs: the name goes into SQL
    if (
        not args.force
        and (held := raw_table_uploads(name))
        and (served := history_head(name)[1] if history else served_modified(OE, name)) in held
    ):
        return FetchResult(name, "unchanged", served, 0, 0, bls_table(name))
    raw: RawFile = download(name, run)
    if name == "oe.release" and (
        drifted := pl.scan_csv(
            raw.path,
            separator="\t",
            quote_char=None,
            infer_schema=False,
            with_column_names=lambda cols: [c.strip() for c in cols],
            empty_string_is_null=False,
        )
        .select(pl.col("description").str.strip_chars())
        .filter(~pl.col("description").str.starts_with("May "))
        .collect()["description"]
        .to_list()
    ):
        raise ValueError(
            f"{name}: descriptions {drifted} do not start with 'May ': the OEWS reference month "
            "moved, and effective_date assumes A01 is May"
        )
    return FetchResult(
        name,
        "downloaded",
        raw.as_at,
        raw.path.stat().st_size,
        sink_history_table(
            name, raw.path, as_at=raw.as_at, sourced_at=run.sourced_at, force=args.force
        )
        if history
        else sink_raw_table(
            OE,
            name,
            raw.path,
            # the one RFC-4180 quoted file: 6 descriptions hold commas and quotes
            quoted=name == "oe.occupation",
            as_at=raw.as_at,
            sourced_at=run.sourced_at,
            force=args.force,
        ),
        bls_table(name),
    )
