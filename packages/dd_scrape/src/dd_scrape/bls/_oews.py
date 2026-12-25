"""OEWS (``oe``): the descriptor ``OE``, its schemas and its scrape, from two sources.

The ``time.series`` files (``/pub/time.series/oe/``) hold the current release only;
``oe.occupation`` is their one quoted file. History is the yearly all-data workbooks
``oe.oesm<YY>all`` (``www.bls.gov/oes/special-requests/oesm<YY>all.zip``, May 2011 on), each its own
all-text table. See
``docs/sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md``.
"""

import gzip
import re
from collections.abc import Mapping
from datetime import datetime
from functools import partial
from typing import Final

import fastexcel
import polars as pl

from dd_scrape._run import Dataset, Landed, Listed, Mode, RawFile, Run, Subset, Task, uploads
from dd_scrape.bls._common import (
    BlsDatabase,
    bls_table,
    download,
    head,
    page,
    sink_raw_table,
    sink_table,
    typed,
    unzipped,
)

OE: Final = BlsDatabase(
    prefix="oe",
    # every fixed tabular file in /pub/time.series/oe/, in the order to scrape; the data
    # files use DATA_SCHEMA; codes stay String (leading zeros, "11--12")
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
    # oe.data.0.Current is a byte-identical subset: scraped only by name
    all_data=("oe.data.1.AllData",),
    docs=frozenset({"oe.txt", "oe.contacts"}),
)
HISTORY_NAME_RE: Final = re.compile(r"oe\.oesm([0-9]{2})all")
"""Matched whole: it also guards a name typed at the CLI before it is part of a URL or a path."""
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
"""In sheet order, as a workbook's header must match them, less those its year predates."""
HISTORY_SINCE: Final[Mapping[str, int]] = {"i_group": 2017, "prim_state": 2020, "pct_rpt": 2021}
"""BLS added these columns in these years: an earlier workbook without them is whole."""
HISTORY_RENAMES: Final[Mapping[str, str]] = {
    "group": "o_group",  # 2011 to 2016
    "loc_q": "loc_quotient",  # 2011
    "pct_tot": "pct_total",  # 2011, 2012
    "jobs_1000_orig": "jobs_1000",  # 2019 (its own field descriptions call it jobs_1000)
}
"""BLS's spellings drifted; keyed as ``sink_history_table`` normalises them."""


def file_schema(name: str) -> pl.Schema:
    """The exact schema of the ``oe`` file ``name`` as its sink writes it, else ``ValueError``.

    A history file is all ``String``, the ``HISTORY_COLUMNS`` its year has: 29 for 2011 to 2016, 30
    from 2017, 31 in 2020, all 32 from 2021. The one gate an ``oe`` name passes before the network,
    the disk or the lake; BLS has no zip before ``oe.oesm11all``, and a year it lacks passes here
    and fails its request.
    """
    if (m := HISTORY_NAME_RE.fullmatch(name)) is None:
        return OE.schema(name)
    year: int = 2000 + int(m[1])
    return pl.Schema({c: pl.String for c in HISTORY_COLUMNS if HISTORY_SINCE.get(c, 0) <= year})


def file_url(name: str) -> str:
    """The URL of the ``oe`` file ``name``: a history file's zip, else its ``time.series`` file."""
    if HISTORY_NAME_RE.fullmatch(name) is None:
        return OE.url(name)
    return f"https://www.bls.gov/oes/special-requests/{name.removeprefix('oe.')}.zip"


def history_files() -> tuple[str, ...]:
    """The all-data workbooks BLS's tables page links, oldest first: one GET.

    They must be every year from 2011 with no gap, else ``ValueError``: a page BLS moved, restyled
    or split would otherwise shrink a whole scrape to the current release without a word.
    """
    index: str = "https://www.bls.gov/oes/tables.htm"
    # it also links per-level zips (oesm25nat, oes97st), the only form 1997 to 2010 exists in
    stems: list[str] = re.findall(r"special-requests/(oesm[0-9]{2}all)\.zip", page(index))
    names: list[str] = sorted({f"oe.{stem}" for stem in stems})
    if not names or names != [f"oe.oesm{yy}all" for yy in range(11, 11 + len(names))]:
        raise ValueError(f"{index} links {names}, expected oe.oesm11all on with no gap")
    return tuple(names)


def discover() -> list[Listed]:
    """``OE.discover()``, then every history file as ``data``, sized by one HEAD each."""
    entries: list[Listed] = OE.discover()
    for name in history_files():
        modified, size = head(file_url(name), follow=False)
        if size is None:
            raise ValueError(f"{name}: HEAD without a Content-Length")
        entries.append(Listed(name, size, modified, "data"))
    return entries


def sink_history_table(name: str, raw: RawFile, sourced_at: datetime) -> Landed:
    """Land the history workbook ``raw`` in the lake table ``bls_table(name)``; count it.

    ``fastexcel`` reads the first sheet (by position: its name changes yearly) with every cell as
    text; ``pl.read_excel`` is the same reader, but takes a pyarrow path whenever pyarrow is
    importable, and this package does not depend on it. The header, normalised and renamed, must be
    exactly ``file_schema(name)``'s columns in order, else ``ValueError``. An empty cell is null
    (BLS writes "unset" as a space, an empty string or nothing, by year); everything else is kept
    as published, the sentinels ``*``, ``**``, ``#`` and ``~`` included. About 8 s and 1.3 GB per
    workbook, nearly all of it the parse.
    """
    schema: pl.Schema = file_schema(name)
    with gzip.open(raw.path) as fh:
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
        as_at=raw.as_at,
        sourced_at=sourced_at,
    )


def scrape(name: str, run: Run, mode: Mode) -> list[Landed]:
    """Download ``name`` and land it; nothing where ``if-changed`` finds the upload served held.

    BLS re-posts every year's workbook at each release, so all of them land again once a year.
    ``oe.release`` is checked before its sink: every ``description`` must start with ``May ``,
    because ``effective_date`` takes it that OEWS's one period ``A01`` is May.
    """
    history: bool = HISTORY_NAME_RE.fullmatch(name) is not None
    url: str = file_url(name)
    if (held := uploads(mode, bls_table(name))) and head(url, follow=not history)[0] in held:
        return []
    if history:
        xlsx = partial(unzipped, name, suffix=".xlsx")
        # level 0: an .xlsx is deflated already
        raw: RawFile = download(name, url, run, xlsx, follow=False, level=0)
        return [sink_history_table(name, raw, run.sourced_at)]
    raw = download(name, url, run)
    if name == "oe.release" and (
        drifted := typed(name, raw.path, OE.schema(name), separator="\t", quote_char=None)
        .filter(~pl.col("description").str.starts_with("May "))
        .collect()["description"]
        .to_list()
    ):
        raise ValueError(
            f"{name}: descriptions {drifted} do not start with 'May ': the OEWS reference month "
            "moved, and effective_date assumes A01 is May"
        )
    return [sink_raw_table(OE, name, raw, run.sourced_at)]


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """The files named, or ``OE.defaults`` and every history workbook (one GET)."""
    names = subset or (*OE.defaults, *history_files())
    return [Task(n, partial(scrape, n)) for n in dict.fromkeys(names)]


DATASET: Final = Dataset(
    "OEWS wages: the current release and the yearly workbooks from May 2011 (26 files)",
    tasks,
    Subset("file names, e.g. oe.series oe.data.1.AllData oe.oesm24all", file_schema),
    discover=discover,
)
