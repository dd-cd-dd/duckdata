"""OEWS (``oe``): the dataset ``OE`` and its schemas, from two sources.

The ``time.series`` files (``/pub/time.series/oe/``) hold the current release only;
``oe.occupation`` is their one quoted file. History is the yearly all-data workbooks
``oe.oesm<YY>all`` (``www.bls.gov/oes/special-requests/oesm<YY>all.zip``, May 2011 on), each its own
all-text table. See
``docs/sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md``.
"""

import gzip
import re
from collections.abc import Mapping
from functools import partial
from typing import Final, NamedTuple

import fastexcel
import polars as pl

from dd_scrape._dataset import Facts
from dd_scrape._run import Landed, Listed, RawFile, Run
from dd_scrape.bls._common import (
    TimeSeries,
    download,
    head,
    lacks,
    page,
    sink_table,
    typed,
    unzipped,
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
"""BLS's spellings drifted; keyed as ``Oews.land`` normalises them."""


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


class Oews(NamedTuple):
    """The ``time.series`` files of the current release, and a history workbook per year."""

    current: TimeSeries

    @property
    def facts(self) -> Facts:
        """Those of ``current``, which speak for the workbooks too."""
        return self.current.facts

    def schema(self, name: str) -> pl.Schema:
        """A history file is all ``String``, the ``HISTORY_COLUMNS`` its year has.

        29 for 2011 to 2016, 30 from 2017, 31 in 2020, all 32 from 2021. BLS has no zip before
        ``oe.oesm11all``, and a year it lacks passes here and fails its request.
        """
        if (m := HISTORY_NAME_RE.fullmatch(name)) is None:
            return self.current.schema(name)
        year: int = 2000 + int(m[1])
        return pl.Schema({c: pl.String for c in HISTORY_COLUMNS if HISTORY_SINCE.get(c, 0) <= year})

    def url(self, name: str) -> str:
        """The workbook's yearly zip, or the ``time.series`` file."""
        if HISTORY_NAME_RE.fullmatch(name) is None:
            return self.current.url(name)
        return f"https://www.bls.gov/oes/special-requests/{name.removeprefix('oe.')}.zip"

    def check(self, token: str) -> None:
        """A file name."""
        self.schema(token)

    def discover(self) -> list[Listed]:
        """The ``time.series`` files, then every history file as ``data``, one HEAD each."""
        entries: list[Listed] = self.current.discover()
        for name in history_files():
            modified, size = head(self.url(name), follow=False)
            if size is None:
                raise ValueError(f"{name}: HEAD without a Content-Length")
            entries.append(Listed(name, size, modified, "data"))
        return entries

    def parts(self, subset: tuple[str, ...]) -> dict[str, str]:
        """The files named, or ``current``'s and every history workbook (one GET).

        BLS re-posts every year's workbook at each release, so all of them land again once a year.
        """
        return self.current.parts(subset or (*self.current.defaults, *history_files()))

    def lacks(self, name: str) -> bool:
        """Whether the lake lacks the upload of ``name`` BLS serves."""
        return lacks(self.facts.key, name, self.url(name))

    def download(self, part: str, run: Run, /, *, if_changed: bool) -> RawFile | None:
        """The workbook, unzipped, or the ``time.series`` file."""
        if HISTORY_NAME_RE.fullmatch(part) is None:
            return self.current.download(part, run, if_changed=if_changed)
        if if_changed and not self.lacks(part):
            return None
        xlsx = partial(unzipped, part, suffix=".xlsx")
        # level 0: an .xlsx is deflated already
        return download(part, self.url(part), run, xlsx, follow=False, level=0)

    def land(self, raw: RawFile) -> list[Landed]:
        """Land a history workbook, or a ``time.series`` file as they all do.

        ``fastexcel`` reads the workbook's first sheet (by position: its name changes yearly) with
        every cell as text; ``pl.read_excel`` is the same reader, but takes a pyarrow path whenever
        pyarrow is importable, and this package does not depend on it. The header, normalised and
        renamed, must be exactly ``schema(raw.name)``'s columns in order, else ``ValueError``. An
        empty cell is null (BLS writes "unset" as a space, an empty string or nothing, by year);
        everything else is kept as published, the sentinels ``*``, ``**``, ``#`` and ``~`` included.
        About 8 s and 1.3 GB per workbook, nearly all of it the parse.

        ``oe.release`` is checked first: every ``description`` must start with ``May ``, because
        ``effective_date`` takes it that OEWS's one period ``A01`` is May.
        """
        name, schema = raw.name, self.schema(raw.name)
        if HISTORY_NAME_RE.fullmatch(name) is None:
            if name == "oe.release" and (
                drifted := typed(raw, schema, separator="\t", quote_char=None)
                .filter(~pl.col("description").str.starts_with("May "))
                .collect()["description"]
                .to_list()
            ):
                raise ValueError(
                    f"{name}: descriptions {drifted} do not start with 'May ': the OEWS reference "
                    "month moved, and effective_date assumes A01 is May"
                )
            return self.current.land(raw)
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
        cells = df.lazy().rename(renames).select(pl.all().str.strip_chars().replace("", None))
        return sink_table(raw, cells, df.height)


OE: Final = Oews(
    TimeSeries(
        facts=Facts(
            key="bls.oews",
            about="OEWS wages: the current release and the yearly workbooks from May 2011 "
            "(26 files)",
            grammar="file names, e.g. oe.series oe.data.1.AllData oe.oesm24all",
        ),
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
)
