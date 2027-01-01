"""Shared fixtures: a real lake seeded with raw CES, FRED and RCL rows.

``raw_lake`` is a clone of the session's migrated repo lake (the root conftest's ``hatched``) whose
raw tables are written once a session as ``dd_scrape`` writes them (CES at its ``bls_table`` path,
stamped by its ``stamp`` with its ``effective_date``; FRED's into the tables V15 and V16 declare,
with the lineage its landing stamps; RCL's into those V28 declares, likewise), so ``dd_clean``
reads the real catalog, dtypes and lineage; only the rows are small. Every test writes to a clone
of its own (``lake``).
"""

import json
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest
from pdfs import pdf
from seed_house_disbursement_scans import RAW as RAW_HOUSE_DISBURSEMENT_SCANS
from seed_house_disbursements import RAW as RAW_HOUSE_DISBURSEMENTS
from seed_house_financial_disclosures import RAW as RAW_HOUSE_FINANCIAL_DISCLOSURES
from seed_house_foreign_travel import RAW as RAW_HOUSE_FOREIGN_TRAVEL
from seed_house_gift_travel import RAW as RAW_HOUSE_GIFT_TRAVEL
from seed_house_lobbying_disclosures import RAW as RAW_HOUSE_LOBBYING_DISCLOSURES
from seed_house_members import RAW as RAW_HOUSE_MEMBERS
from seed_house_post_employment import RAW as RAW_HOUSE_POST_EMPLOYMENT
from seed_house_printed_financial_disclosures import RAW as RAW_HOUSE_PRINTED_FINANCIAL_DISCLOSURES
from seed_name_keys import NAME_KEYS
from seed_senate_financial_disclosures import RAW as RAW_SENATE_FINANCIAL_DISCLOSURES
from seed_senate_gift_travel import RAW as RAW_SENATE_GIFT_TRAVEL
from seed_senate_lobbying_disclosures import RAW as RAW_SENATE_LOBBYING_DISCLOSURES
from seed_senate_members import RAW as RAW_SENATE_MEMBERS
from seed_senate_post_employment import RAW as RAW_SENATE_POST_EMPLOYMENT
from seed_senate_disbursements import RAW as RAW_SENATE_DISBURSEMENTS

from dd_clean._lake import Declared
from dd_clean.orcl.rcl._raw import RAW as RCL
from dd_scrape._lineage import stamp
from dd_scrape.bls import CE, bls_table, effective_date
from dd_scrape.fred import catalog, series
from dd_scrape.gleif.code_lists import SCHEMAS, CodeList
from dd_scrape.orcl.rcl._lake import due
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT, open_lake, transaction
from duckdata.registry import table

type Execute = Callable[[str], object]
"""The ``lake`` fixture: ``lake(sql)`` runs one statement on a writable lake."""
SOURCED: Final = datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)
AS_AT: Final = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)


CES_MANUFACTURING: Final[Mapping[str, float]] = {
    "01": 12649.0, "02": 40.6, "03": 36.93, "04": 3.1, "06": 8756.0, "07": 41.8, "08": 30.38,
    "09": 4.1, "10": 3631.0, "11": 1499.36, "12": 448.73, "13": 11.05, "15": 35.57, "16": 92.4,
    "17": 158.8, "30": 1269.88, "31": 387.89, "32": 9.28, "33": 28.96, "34": 84.0, "35": 166.9,
    "56": 513549.0, "57": 18965365.0, "58": 39212.0, "81": 366001.0, "82": 11119110.0,
    "83": 35900.0,
}  # fmt: skip
"""Real, by data type: no two are equal, so a swapped ``CES_MEASURES`` entry moves a value."""
CES_DATA: Final = pl.DataFrame(
    [
        # total private, October 2025: no CPI, so BLS printed - for real earnings (footnote A)
        ("CES0500000001", 2025, "M10", 135018.0, None),
        ("CES0500000012", 2025, "M10", None, "A"),
        ("CES0500000013", 2025, "M10", None, "A"),
        # manufacturing, August 2026: every measure adjusted, two unadjusted ...
        *((f"CES30000000{code}", 2026, "M08", v, None) for code, v in CES_MANUFACTURING.items()),
        ("CEU3000000001", 2026, "M08", 12715.0, None),
        ("CEU3000000006", 2026, "M08", 8799.0, None),
        # ... and its four diffusion indexes: 1, 3 and 6 months adjusted, 12 months not
        ("CES3000000021", 2026, "M08", 68.8, None),
        ("CES3000000022", 2026, "M08", 63.2, None),
        ("CES3000000023", 2026, "M08", 52.1, None),
        ("CEU3000000024", 2026, "M08", 50.0, None),
        # a detailed industry with a NAICS code, published to 100 jobs
        ("CES6562110001", 2026, "M08", 3058.8, None),
        ("CES6562110010", 2026, "M08", 2430.3, None),
        # employment only, for the NAICS and supersector rules of CES_INDUSTRY: a 2-digit code,
        # 3-, 4-, 5- and 6-digit ones, a list, a part code, a multi-code sector; level-2 rows and
        # their children. 515.3 * 1000 is 515299.99999999994 in float: cast without round, 1 low
        ("CES2000000001", 2026, "M08", 8354.0, None),
        ("CES2023611801", 2026, "M08", 455.3, None),
        ("CEU2023820101", 2026, "M08", 1059.9, None),
        ("CES3133600101", 2026, "M08", 961.6, None),
        ("CES3133610001", 2026, "M08", 294.9, None),
        ("CES3133630001", 2026, "M08", 515.3, None),
        ("CES3133640001", 2026, "M08", 596.7, None),
        ("CES4000000001", 2026, "M08", 28767.0, None),
        ("CES4142300001", 2026, "M08", 3419.2, None),
        ("CES4200000001", 2026, "M08", 15482.6, None),
        ("CES6000000001", 2026, "M08", 22526.0, None),
        ("CES6056132001", 2026, "M08", 2513.0, None),
        # collection rates: every rate of August 2026; October 2025's first closing lapsed
        # (footnote A) and its second was footnoted E,F; October 2026 has its first closing only;
        # an annual average (M13), which no table takes
        ("CEU00000000C1", 2026, "M08", 64.7, None),
        ("CEU00000000C2", 2026, "M08", 90.6, None),
        ("CEU00000000C3", 2026, "M08", 91.1, None),
        ("CEU05000000RR", 2026, "M08", 42.8, None),
        ("CEU00000000C1", 2025, "M10", None, "A"),
        ("CEU00000000C2", 2025, "M10", 73.9, "E,F"),
        ("CEU00000000C1", 2026, "M10", 59.7, None),
        ("CEU00000000C1", 2025, "M13", 65.2, "D"),
        # total nonfarm: a 3-month average change (no column) alone in its month, so no row ...
        ("CES0000000026", 2026, "M09", 119.0, "P"),
        # ... and the latest month, preliminary
        ("CES0000000001", 2026, "M10", 159293.0, "P"),
        ("CES0000000026", 2026, "M10", 137.0, "P"),
        ("CEU0000000001", 2026, "M10", 160277.0, "P"),
        # total private's diffusion indexes, preliminary
        ("CES0500000021", 2026, "M10", 57.6, "P"),
        ("CES0500000022", 2026, "M10", 60.4, "P"),
        ("CES0500000023", 2026, "M10", 57.0, "P"),
        ("CEU0500000024", 2026, "M10", 51.8, "P"),
        # annual averages of 2025 (M13, unadjusted only); real earnings of 11 months (footnote B)
        ("CEU0500000001", 2025, "M13", 134948.0, None),
        ("CEU0500000002", 2025, "M13", 34.3, None),
        ("CEU0500000003", 2025, "M13", 36.45, None),
        ("CEU0500000011", 2025, "M13", 1248.86, None),
        ("CEU0500000012", 2025, "M13", 387.63, "B"),
        ("CEU0500000013", 2025, "M13", 11.31, "B"),
        ("CEU0500000057", 2025, "M13", 168530592.0, None),
        ("CEU6562110001", 2025, "M13", 3008.8, None),
    ],
    schema=CE.schema("ce.data.0.AllCESSeries"),
    orient="row",
)
"""Real but for the lone ``26``: every kind of row the tables have, and some that none takes."""
CES_INDUSTRY: Final = pl.DataFrame(
    [
        ("00000000", "-", "B", "Total nonfarm", 0, True, 1),
        ("05000000", "-", "A", "Total private", 1, True, 2),
        ("20000000", "23", "A", "Construction", 2, True, 28),
        ("20236118", "236118", "A", "Residential remodelers", 7, True, 34),
        ("20238201", "part 2382", "C", "Residential building equipment contractors", 5, True, 61),
        ("30000000", "-", "AO", "Manufacturing", 2, True, 80),
        ("31336001", "3361,2,3", "AO", "Motor vehicles and parts", 5, True, 174),
        ("31336100", "3361", "AO", "Motor vehicle manufacturing", 5, True, 175),
        ("31336300", "3363", "AO", "Motor vehicle parts manufacturing", 5, True, 177),
        ("31336400", "3364", "AO", "Aerospace product and parts manufacturing", 5, True, 183),
        ("40000000", "-", "A", "Trade, transportation, and utilities", 2, True, 286),
        ("41423000", "423", "A", "Merchant wholesalers, durable goods", 4, True, 288),
        ("42000000", "-", "A", "Retail trade", 3, True, 351),
        ("60000000", "-", "A", "Professional and business services", 2, True, 563),
        ("60561320", "56132", "A", "Temporary help services", 6, True, 625),
        ("65000000", "-", "A", "Private education and health services", 2, True, 665),
        ("65621100", "6211", "A", "Offices of physicians", 5, True, 686),
    ],
    schema=CE.schema("ce.industry"),
    orient="row",
)
"""Real: every shape of BLS NAICS text, and code prefixes that are not the supersector's."""
RAW: Final[Mapping[str, pl.DataFrame]] = {
    name: stamp(
        df.lazy(), effective_date=effective_date(name, AS_AT), as_at=AS_AT, sourced_at=SOURCED
    ).collect()
    for name, df in (
        {name: pl.DataFrame(schema=CE.schema(name)) for name in CE.defaults}
        | {"ce.data.0.AllCESSeries": CES_DATA, "ce.industry": CES_INDUSTRY}
    ).items()
}
"""By source file name, stamped as the sink does; those no build reads are empty."""


FRED_RUNS: Final = (SOURCED, datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC))
_FRED_LANDED: Final = (
    datetime(2026, 11, 7, 16, 51, 30, tzinfo=UTC),
    datetime(2026, 12, 5, 12, 0, 40, tzinfo=UTC),
)
"""After each run began: FRED generates the responses ALFRED has vintages for on request."""
SP500_MODIFIED: Final = (
    datetime(2026, 11, 6, 21, 5, 0, tzinfo=UTC),
    datetime(2026, 12, 4, 23, 1, 33, tzinfo=UTC),
)
"""Before each run began: FRED's ``Last-Modified`` is when the index last changed."""


def _observation(
    series_id: str, vintage: str | None, day: str, value: str, run: int
) -> tuple[str, str | None, str, str, date, datetime, datetime]:
    """A row of ``raw.fred.series.observations`` as landed by seeded run ``run`` (0 or 1)."""
    landed: datetime = (SP500_MODIFIED if vintage is None else _FRED_LANDED)[run]
    return (series_id, vintage, day, value, date.fromisoformat(day), landed, FRED_RUNS[run])


def _version(
    series_id: str,
    vintages: tuple[str, str] | None,
    frequency: tuple[str, str],
    units: str,
    adjustment: tuple[str, str],
    *,
    notes: str | None = None,
) -> tuple[
    str, str | None, str | None, str, str, str, str, str, str, str, str, str, str, int, str | None,
    date, datetime, datetime,
]:  # fmt: skip
    """A row of ``raw.fred.series.series`` (one metadata version) as landed by the second run."""
    start, end = vintages or (None, None)
    return (
        series_id, start, end, f"{series_id}: a title", "1776-07-04", "2026-12-04",
        *frequency, units, units, *adjustment, "2026-12-04 07:48:03-06", 50, notes,
        _FRED_LANDED[1].date(), _FRED_LANDED[1], FRED_RUNS[1],
    )  # fmt: skip


FRED_RELEASES: Final[Mapping[str, int]] = {
    "DFEDTARU": 18, "FYFSD": 86, "GDP": 53, "ICSA": 180, "IORB": 18, "PAYEMS": 50,
    "REITMIQ027S": 52, "SP500": 321, "UNRATE": 50,
}  # fmt: skip
"""UNRATE is in the catalog alone: nothing scrapes it."""
RAW_FRED: Final[Mapping[series.Table, pl.DataFrame]] = {
    "observations": pl.DataFrame(
        [
            _observation("DFEDTARU", "2008-12-17", "2008-12-16", "0.25", 0),  # before its version
            _observation("DFEDTARU", "2026-12-02", "2026-12-01", "4.00", 1),
            _observation("FYFSD", "2026-10-09", "2026-09-30", "-1775000", 1),  # fiscal year end
            _observation("GDP", "2026-07-30", "2026-04-01", "30000.1", 0),  # the first vintage
            _observation("GDP", "2026-10-30", "2026-07-01", "30500.2", 0),  # CDT
            _observation("GDP", "2026-11-25", "2026-07-01", "30510.3", 1),  # CST
            _observation("ICSA", "2026-12-03", "2026-11-28", "216000", 1),  # week ending Saturday
            _observation("IORB", "2026-12-02", "2026-12-03", "4.15", 1),  # set the day before
            _observation("PAYEMS", "2026-09-05", "2026-08-01", "159400", 0),
            _observation("PAYEMS", "2026-10-03", "2026-09-01", "159500", 0),
            _observation("PAYEMS", "2026-10-03", "2026-09-01", "159520", 1),  # same vintage
            _observation("PAYEMS", "2026-11-07", "2026-09-01", "159550", 1),  # revised
            _observation("PAYEMS", "2026-12-05", "2026-09-01", ".", 1),  # withdrawn
            _observation("REITMIQ027S", "2025-12-11", "2025-07-01", "41000", 1),  # "Quarterly"
            _observation("REITMIQ027S", "2026-03-12", "2025-10-01", "42000", 1),  # End of Period
            _observation("SP500", None, "2026-11-06", "6700.1", 0),  # no vintage: Last-Modified
            _observation("SP500", None, "2026-11-06", "6700.5", 1),
        ],
        schema=series.COLUMNS["observations"],
        orient="row",
    ),
    "series": pl.DataFrame(
        [
            _version("DFEDTARU", ("2012-01-01", series.LAST), ("Daily", "D"), "Percent",
                     ("Not Seasonally Adjusted", "NSA"), notes="The target.\n\nSee the FOMC."),
            _version("FYFSD", ("2026-01-01", series.LAST), ("Annual, Fiscal Year", "A"),
                     "Millions of Dollars", ("Not Seasonally Adjusted", "NSA")),
            _version("GDP", ("2026-01-01", series.LAST), ("Quarterly", "Q"), "Billions of Dollars",
                     ("Seasonally Adjusted Annual Rate", "SAAR")),
            _version("ICSA", ("2020-01-01", series.LAST), ("Weekly, Ending Saturday", "W"),
                     "Number", ("Seasonally Adjusted", "SA")),
            _version("IORB", ("2021-07-29", series.LAST), ("Daily, 7-Day", "D"), "Percent",
                     ("Not Seasonally Adjusted", "NSA")),
            _version("PAYEMS", ("2026-09-10", "2026-10-31"), ("Monthly", "M"),
                     "Thousands of Persons", ("Seasonally Adjusted", "SA"), notes="Payroll notes."),
            _version("PAYEMS", ("2026-11-01", series.LAST), ("Monthly", "M"),
                     "Thousands of Jobs", ("Seasonally Adjusted", "SA"), notes="Payroll notes."),
            _version("REITMIQ027S", ("2020-09-21", "2026-01-08"), ("Quarterly", "Q"),
                     "Millions of Dollars", ("Not Seasonally Adjusted", "NSA"), notes="Z.1 notes."),
            _version("REITMIQ027S", ("2026-01-09", series.LAST), ("Quarterly, End of Period", "Q"),
                     "Millions of Dollars", ("Not Seasonally Adjusted", "NSA"),
                     notes="Z.1 notes, relabelled."),
            _version("SP500", None, ("Daily, Close", "D"), "Index",
                     ("Not Seasonally Adjusted", "NSA"), notes="Copyright S&P."),
        ],
        schema=series.COLUMNS["series"],
        orient="row",
    ),
    "release": pl.DataFrame(
        [
            (series_id, release,
             *((None, None) if series_id == "SP500" else ("2020-01-01", series.LAST)),
             f"Release {release}", True, None, None, _FRED_LANDED[1].date(), _FRED_LANDED[1],
             FRED_RUNS[1])
            for series_id, release in FRED_RELEASES.items()
            if series_id != "UNRATE"
        ],
        schema=series.COLUMNS["release"],
        orient="row",
    ),
    "tags": pl.DataFrame(
        [
            (series_id, name, group, None, "2012-02-27 10:18:19-06", 50, _FRED_LANDED[1].date(),
             _FRED_LANDED[1], FRED_RUNS[1])
            for series_id in FRED_RELEASES
            if series_id != "UNRATE"
            for name, group in (("usa", "geo"), ("public domain: citation requested", "cc"))
        ],
        schema=series.COLUMNS["tags"],
        orient="row",
    ),
}  # fmt: skip
"""One real quirk a series, marked on its rows."""
type _Cell = str | int | bool | date | datetime | None
FRED_CRAWL: Final = datetime(2026, 12, 1, 19, 12, 0, tzinfo=UTC)
"""Before the second series run: a build must not need the catalog to be the newer."""
_LISTED: Final[Mapping[str, _Cell]] = {
    "realtime_start": "2026-12-01", "realtime_end": "2026-12-01", "press_release": True,
    "observation_start": "1776-07-04", "observation_end": "2026-11-30", "frequency": "Monthly",
    "frequency_short": "M", "units": "Units", "units_short": "Units",
    "seasonal_adjustment": "Not Seasonally Adjusted", "seasonal_adjustment_short": "NSA",
    "last_updated": "2026-11-30 07:48:03-06", "popularity": 50, "group_popularity": 50,
    EFFECTIVE_DATE: FRED_CRAWL.date(), AS_AT_DATE: FRED_CRAWL, SOURCED_AT: FRED_CRAWL,
}  # fmt: skip
"""A catalog item's fields the crawl lands that no test tells apart: one value for all."""


def _catalog(name: catalog.Table, rows: Sequence[Mapping[str, _Cell]]) -> pl.DataFrame:
    """``rows`` of ``raw.fred.catalog.<name>`` as the crawl lands them: a field not given is
    ``_LISTED``'s, or null."""
    columns: pl.Schema = catalog.SWEEPS[name].columns
    return pl.DataFrame(
        [{c: row.get(c, _LISTED.get(c)) for c in columns} for row in rows], schema=columns
    )


RAW_FRED_CATALOG: Final[Mapping[catalog.Table, pl.DataFrame]] = {
    "releases": _catalog(
        "releases",
        [{"id": r, "name": f"Release {r}"} for r in sorted(set(FRED_RELEASES.values()))],
    ),
    "sources": _catalog(
        "sources",
        [
            {"id": 1, "name": "Board of Governors of the Federal Reserve System (US)",
             "link": "http://www.federalreserve.gov/"},
            {"id": 18, "name": "U.S. Bureau of Economic Analysis", "link": "http://www.bea.gov/"},
            {"id": 19, "name": "U.S. Department of the Treasury. Fiscal Service",
             "link": "http://www.fiscal.treasury.gov/"},
            {"id": 21, "name": "U.S. Employment and Training Administration",
             "link": "http://www.doleta.gov/"},
            {"id": 22, "name": "U.S. Bureau of Labor Statistics", "link": "http://www.bls.gov/"},
            {"id": 57, "name": "S&P Dow Jones Indices LLC", "link": ""},  # FRED gives no link
        ],
    ),
    "source_releases": _catalog(
        "source_releases",
        [
            {"source_id": source, "id": release, "name": f"Release {release}"}
            for source, release in ((1, 18), (1, 52), (18, 52), (18, 53), (19, 86), (21, 180),
                                    (22, 50), (57, 321))
        ],  # Z.1 (52) has two sources
    ),
    "release_series": _catalog(
        "release_series",
        [
            {"release_id": release, "id": series_id, "title": f"{series_id}: a title"}
            for series_id, release in FRED_RELEASES.items()
        ],
    ),
    "category_children": _catalog(
        "category_children",
        [
            {"category_id": parent, "id": category, "name": name, "parent_id": parent}
            for category, name, parent in (
                (32991, "Money, Banking, & Finance", 0), (22, "Interest Rates", 32991),
                (10, "Population, Employment, & Labor Markets", 0),
                (32992, "National Accounts", 0),
            )
        ],
    ),
    "category_series": _catalog(
        "category_series",
        [
            {"category_id": category, "id": series_id, "title": f"{series_id}: a title"}
            for series_id, category in (
                ("DFEDTARU", 22), ("FYFSD", 32992), ("GDP", 32992), ("ICSA", 10), ("IORB", 22),
                ("PAYEMS", 10), ("REITMIQ027S", 32992), ("SP500", 32991), ("UNRATE", 10),
                ("UNRATE", 32992),  # filed twice
            )
        ],
    ),
}  # fmt: skip
"""One crawl: Z.1 has two sources, S&P no link, and the category tree is two levels deep."""


RCL_SOURCED: Final = datetime(2026, 12, 21, 17, 27, 31, tzinfo=UTC)
RCL_AS_AT: Final = datetime(2026, 12, 21, 17, 37, 32, tzinfo=UTC)
"""After the crawl began: the register renders each page on request."""
ACCOUNTS_AS_AT: Final = datetime(2026, 7, 20, 11, 34, 56, tzinfo=UTC)
"""When GOV.UK last changed each statement's page and PDFs."""
MILLTOWN: Final = "0014J000008kw6XQAQ"
"""The real id the hand-kept ``SETTLED_NAMES`` ties Taso Advisory Ltd to."""
_NIL: Final = (
    "No clients listed. During this quarter, {} made no communications which meet the definition "
    "of consultant lobbying as defined by the Transparency of Lobbying, Non-Party Campaigning and "
    "Trade Union Administration Act."
)
RCL_PROFILES: Final[Mapping[str, tuple[object, ...]]] = {
    # a number short of its zeros, a comma after the town, a postcode with no space and a small
    # letter, "none"s, "."
    "001ALDER": (
        "Alder Public Affairs Ltd", None, "none", "20 March 2015", "1 High Street\nMayfair",
        ["London,", "England", "Sw1A1AA"], "123456", "http://none", "Yes", None,
        "This organisation adheres to the PRCA Professional Charter.", "Directors",
        "Displaying 1-3 of 3.", ".",
    ),
    # renamed: files call it Hill Strategy Ltd; no country
    "001BIRCH": (
        "Birch & Hill LLP", None, None, "01 February 2019", "2 Low Road",
        ["Belfast", "", "BT1 1AA"],
        "OC123456", "www.birch.example", "Yes", "https://birch.example/code", None, "Partners",
        "No records to display", ". An earlier name is on old files.",
    ),
    # renamed, then ceased: only the day it registered ties it to its record
    "001SWAN": (
        "Swan FS Limited", "3 April 2025", None, "05 June 2018", "3 Lake View",
        ["Leeds", "UK", "LS1 1AA"], "not known", None, "No", None, None, "Directors",
        "No records to display", None,
    ),
    MILLTOWN: (
        "Milltown Partners GBR Limited", None, "Taso Advisory Ltd", "10 January 2020", "4 Mill La",
        ["Paris", "France", "75008"], "01234567", "https://milltown.example", "Yes", "Our own",
        None, "Executives", "Displaying 1-50 of 51.", None,
    ),
    # registered again in 2026, after its old entry was removed; no return yet
    "001KREAB": (
        "Kreab Limited", None, None, "01 July 2026", "5 Cross Street",
        ["Glasgow", "Scotland", "G1 1AA"], "SC123456", None, "No", None, None, "Directors",
        "No records to display", None,
    ),
    # an individual: no officer list, no company number
    "001FIR": (
        "Jane Fir", None, None, "09 May 2021", "6 Quay", ["Dublin 2", "Ireland", "D02X285"], None,
        None, "No", None, None, None, None, None,
    ),
}  # fmt: skip
"""The seeded profiles by id: ``raw.orcl.rcl.public_profile``'s columns after ``id``."""
RCL_RETURNS: Final[Mapping[str, Sequence[tuple[str, Sequence[tuple[str, str | None]] | None]]]] = {
    "001ALDER": [
        (
            "July to September 2026",
            [
                ("Ticketmaster", None),  # two client records differ in case alone: one client_name
                ("TicketMaster", None),
                ("Oak\u00a0 Energy plc ", None),
                ("APPG on Hedges", "Hedge Trust\r\nFence Co"),  # drawn again, its block empty
                ("APPG on hedges", ""),
            ],
        ),
        ("April to June 2026", None),
        ("January to March 2023", [("Oak Energy PLC", None), ("Elder Foods", None)]),
        ("October to December 2015", [("Elder Foods", None)]),  # the quarter twice
        ("October to December 2015", [("Rowan Group\u2060", None)]),
    ],
    "001BIRCH": [
        ("January to March 2023", [("Elder Foods", None)]),
        ("October to December 2022", []),
    ],
    "001SWAN": [("January to March 2023", [("Yew Bank", None)])],
    MILLTOWN: [
        ("July to September 2023", [("Elder Foods", None), ("Adobe Systems Eurrope Ltd", None)])
    ],
    "001FIR": [("July to September 2026", None)],
}
"""The latest first; ``None`` is the nil sentence, an empty list one drawn blank."""
RCL_CLIENTS: Final[Mapping[str, tuple[str, str | None, str | None, bool]]] = {
    "a08TICKET1": ("Ticketmaster", None, None, False),
    "a08TICKET2": ("TicketMaster", None, None, False),
    "a08OAK": ("Oak Energy plc", None, "Credited to a wrong firm in 2016.", False),
    "a08APPG": ("APPG on Hedges", "Hedge Trust\r\nFence Co", None, False),
    "a08ELDER": ("Elder Foods", None, None, True),
    "a08YEW": ("Yew Bank", "", None, False),
}
"""Name, funders, notes, page withheld. Rowan Group and Adobe have no record."""
RCL_CLIENT_PAGES: Final[Mapping[str, Sequence[tuple[str, Sequence[str]]]]] = {
    "a08OAK": [
        ("July to September 2026", ["Alder Public Affairs Ltd"]),  # on its return
        ("January to March 2023", ["Alder Public Affairs Ltd"] * 2 + ["Swan FS Limited"]),
    ],
    "a08YEW": [
        ("April to June 2026", ["Alder Public Affairs Ltd"]),  # its return says nil
        ("January to March 2023", ["Swan FS Limited"]),
        ("October to December 2022", ["Birch & Hill LLP", "Swan FS Limited"]),  # blank; no return
    ],
}
"""Each client page's quarters, the latest first, with the firms it names."""
RCL_QUARTERS: Final[Mapping[str, Sequence[tuple[str, str]]]] = {
    "Quarter One 2023": [
        ("Alder Public Affairs Ltd", "Oak Energy PLC"),
        ("Alder Public Affairs Ltd", "OAK  ENERGY PLC"),
        ("Hill Strategy Ltd", "Elder Foods"),  # Birch & Hill LLP's name then ...
        ("Birch & Hill LLP", "Willow Homes"),  # ... beside another firm of its name now
        ("Swan Global Services Limited", "Yew Bank"),
        ("Kreab Limited", "Nettle Ltd"),  # the entry removed, not the one registered in 2026
        ("Test CMS", "A test"),
    ],
    "Quarter Two 2023": [("TEST CMS", "A test")],  # partial; the quarter is on no profile
    "Quarter Three 2023": [
        ("Taso Advisory Ltd", "Elder Foods"),
        ("Taso Advisory Ltd", "Adobe Systems Europe"),
    ],
}
"""The quarterly files: a firm and a client a line."""
RCL_REGISTERS: Final[Mapping[str, Sequence[tuple[str, str, str]]]] = {
    "2023 yearly report": [
        ("Hill Strategy Ltd", "Partnership", "2019-02-01 09:30:00"),
        ("Swan Global Services Limited", "Company", "2018-06-05 11:00:00"),
        ("Kreab Limited", "Company", "2016-01-04 12:00:00"),
        ("Gorse Limited", "Company", "2015-05-01 08:00:00"),  # gone since
        ("Alder Public Affairs Ltd", "Company", "2015-03-20 10:00:00"),
    ],
    "2024 yearly report": [
        (
            "Gorse Limited",
            "Individual",
            "2020-03-03 08:00:00",
        ),  # another firm of the name, gone too
        ("Hill Strategy Ltd", "Partnership", "2019-02-01 09:30:00"),
        ("Alder Public Affairs Ltd", "Company", "2015-03-20 10:00:00"),
    ],
    "ORCL-CurrentRegister2026": [
        ("Kreab Limited", "Company", "2026-07-01 09:00:00"),
        ("Jane Fir", "Individual", "2021-05-09 09:00:00"),
        ("Milltown Partners GBR Limited", "Other", "2020-01-10 09:00:00"),
        ("Birch & Hill LLP", "Partnership", "2019-02-01 09:30:00"),
        ("Alder Public Affairs Ltd", "Company", "2015-03-20 10:00:00"),
    ],
}
"""The register files: name, type and ``created_date``, the last made first."""


_LEDGER: Final = (  # the cost has the mark of footnote 1 at its end
    "Registrants 213, 240 and 247, penalties nil, fees 950 and 12.50, income one, receipts 2, "
    "cost 375,2621"
)
_FINES: Final = [
    "\u2022 Swan Global Services Limited was issued a civil penalty of £150 on 14 May 2024.",
    (
        "The Registrar\u2019s other fines of £150 on 14 May 2024: Swan FS Limited, "
        "Hill Strategy Ltd, Alder Public Affairs, Taso Advisory Ltd, Gorse Limited, Kreab Limited."
    ),
]
RCL_PDFS: Final[Mapping[str, bytes]] = {
    "asset2025web": pdf(
        ["  HC 1166", "ISBN 978-1-5286-5448-7 "],
        [],  # no text, so no row
        ["At 31 March 2025 the Register had 240 registrants.", _LEDGER, "Total 375,262 324,147"],
        _FINES,
    ),
    # the print version: the same characters, spaced otherwise
    "asset2025print": pdf(
        ["HC  1166", "ISBN 978-1-5286-5448-7"],
        ["At 31 March 2025 the Register had 240 regis trants.", _LEDGER, "Total 375,262 324,147"],
        _FINES,
    ),
    "asset2026": pdf(
        ["HC 506", "ISBN \u2013 978-1-5286-6350-2"],
        ["At 31 March 2026 the Register had 247 registrants."],
    ),
}
"""The statements' PDFs by asset id, their text made up but for the figures it quotes."""


def _file(asset: str, pages: int, **stated: str) -> dict[str, object]:
    """An attachment of one PDF as GOV.UK describes it; ``stated`` is what it says of it."""
    return {
        "accessible": False, "assets": [{"asset_manager_id": asset, "filename": f"{asset}.pdf"}],
        "attachment_type": "file", "content_type": "application/pdf",
        "file_size": len(RCL_PDFS[asset]), "filename": f"{asset}.pdf", "hoc_paper_number": "",
        "isbn": "", "number_of_pages": pages, "title": f" {asset} ", "unique_reference": "",
        "url": f"https://assets.publishing.service.gov.uk/media/{asset}/{asset}.pdf", **stated,
    }  # fmt: skip


_STATEMENT: Final = "/government/publications/statement-of-accounts-"
RCL_STATEMENTS: Final[Mapping[int, Mapping[str, object]]] = {
    2025: {  # two PDFs, of which the first is read; the paper's session is in `documents` alone
        "attachments": [
            _file("asset2025web", 4, hoc_paper_number="1166", isbn="978-1-5286-5448-7"),
            _file("asset2025print", 3, unique_reference="CP 1"),
        ],
        "body": "<div><p>It covers the period from 1 April 2024 to 31 March 2025.</p></div>",
        "documents": [
            f'<a href="{_file("asset2025web", 4)["url"]}">PDF</a> Ref: ISBN 978, HC 1166 2024-25',
            f'<a href="{_file("asset2025print", 3)["url"]}">PDF</a> Ref: CP 1',
        ],
    },
    2026: {  # a PDF GOV.UK gives no numbers for, and a web page
        "attachments": [
            _file("asset2026", 2),
            {
                "attachment_type": "html", "hoc_paper_number": "", "isbn": "",
                "title": "Statement of Accounts 2025-26 (HTML)", "unique_reference": "",
                "url": f"{_STATEMENT}2025-to-2026/html",
            },
        ],
        "body": "<div><p>For the financial year 2025-26.</p></div>",
    },
}  # fmt: skip
"""``details`` of each statement's content item, by the year it closes in."""


def _rcl(
    raw: Declared,
    rows: Sequence[tuple[object, ...]],
    effective: Sequence[date] | None = None,
    as_at: datetime = RCL_AS_AT,
) -> tuple[str, pl.DataFrame]:
    """``raw``'s lake name and ``rows`` of it as one crawl lands them, each with its ``effective``
    date, or the day it was served, ``as_at``."""
    days: Sequence[date] = effective or [as_at.date()] * len(rows)
    return raw.name, pl.DataFrame(
        [(*r, day, as_at, RCL_SOURCED) for r, day in zip(rows, days, strict=True)],
        schema=raw.schema.to_polars(),
        orient="row",
    )


def _displaying(drawn: Sequence[object]) -> str:
    """The counter above a list of ``drawn`` rows."""
    return f"Displaying 1-{len(drawn)} of {len(drawn)}." if drawn else "No records to display"


_LISTS: Final = [(i, n, *r) for i, lists in RCL_RETURNS.items() for n, r in enumerate(lists)]
_LINES: Final = [
    (due(quarter), (i, n, 1, row, *line))
    for i, n, quarter, clients in _LISTS
    for row, line in enumerate(clients or (), 1)
]
_PAGES: Final = [(i, n, *q) for i, held in RCL_CLIENT_PAGES.items() for n, q in enumerate(held)]
_FIRMS: Final = [
    (due(quarter), (i, n, row, firm))
    for i, n, quarter, firms in _PAGES
    for row, firm in enumerate(firms, 1)
]
_FILED: Final = [
    (due(name), (name, n, *line))
    for name, lines in RCL_QUARTERS.items()
    for n, line in enumerate(lines, 1)
]
_YEARLY: Final = [
    (day, (name, n, *line))
    for name, day in (
        ("2023 yearly report", date(2024, 3, 1)),
        ("2024 yearly report", date(2024, 11, 1)),
    )
    for n, line in enumerate(RCL_REGISTERS[name], 1)
]
_CURRENT: Final = "ORCL-CurrentRegister2026"
_LINKS: Final = [  # the files of 2022 are not held: their links have no ids
    (2022, "Whole year download", "https://old.example/2022.xlsx"),
    (2022, "Quarter Four (October-December 2022)", "https://old.example/2022-4.xlsx"),
    (2023, "Whole year download", "https://orcl.example/download/?ids=068Y23&d=x"),
    (2023, "Quarter One (January-March 2023)", "https://orcl.example/download/?ids=068Q1&d=x"),
    (2023, "Quarter Two (April-June 2023)", "https://orcl.example/download/?ids=068Q2&d=x"),
    (2023, "Quarter Three (July-September 2023)", "https://orcl.example/download/?ids=068Q3&d=x"),
    (2024, "Whole year download", "https://orcl.example/download/?ids=068Y24&d=x"),
]
RAW_RCL: Final[Mapping[str, pl.DataFrame]] = dict(
    (
        _rcl(
            RCL.annual_returns_downloads,
            [(n, f"The {year} Register", *link) for n, (year, *link) in enumerate(_LINKS, 1)],
        ),
        _rcl(RCL.quarter, [r for _, r in _FILED], [day for day, _ in _FILED]),
        _rcl(RCL.yearly_report, [r for _, r in _YEARLY], [day for day, _ in _YEARLY]),
        _rcl(
            RCL.currentregister,
            [(_CURRENT, n, *line) for n, line in enumerate(RCL_REGISTERS[_CURRENT], 1)],
        ),
        _rcl(
            RCL.search_lobbyists,
            [
                (1, n, name, ceased is not None, i)
                for n, (i, (name, ceased, *_)) in enumerate(RCL_PROFILES.items(), 1)
            ],
        ),
        _rcl(
            RCL.search_clients,
            [
                (1, n, name, funded_by, i)
                for n, (i, (name, funded_by, _, _)) in enumerate(RCL_CLIENTS.items(), 1)
            ],
        ),
        _rcl(RCL.public_profile, [(i, *profile) for i, profile in RCL_PROFILES.items()]),
        _rcl(
            RCL.public_profile_officers,
            [
                ("001ALDER", 1, 1, "Ann Alder", "Director"),
                ("001ALDER", 1, 2, "Ann Alder", "Director"),  # drawn twice
                ("001ALDER", 1, 3, "ALDER Ben", None),
                *((MILLTOWN, 1, n, "Mel Mill", "Partner") for n in range(1, 51)),
                (MILLTOWN, 2, 1, "Last Mill", "Partner"),  # the list's second page
            ],
        ),
        _rcl(
            RCL.public_profile_returns,
            [
                (i, n, quarter, _NIL.format(RCL_PROFILES[i][0]), None)
                if clients is None
                else (i, n, quarter, None, _displaying(clients))
                for i, n, quarter, clients in _LISTS
            ],
            [due(quarter) for _, _, quarter, _ in _LISTS],
        ),
        _rcl(RCL.public_profile_clients, [r for _, r in _LINES], [day for day, _ in _LINES]),
        _rcl(
            RCL.client_profile,
            [
                (i, name, funded_by, notes)
                for i, (name, funded_by, notes, withheld) in RCL_CLIENTS.items()
                if not withheld
            ],
        ),
        _rcl(
            RCL.client_profile_quarters,
            [(i, n, quarter, _displaying(firms)) for i, n, quarter, firms in _PAGES],
            [due(quarter) for _, _, quarter, _ in _PAGES],
        ),
        _rcl(RCL.client_profile_lobbyists, [r for _, r in _FIRMS], [day for day, _ in _FIRMS]),
        _rcl(
            RCL.client_profile_withheld,
            [(i, "/CLR_Login_Page") for i, (_, _, _, withheld) in RCL_CLIENTS.items() if withheld],
        ),
        _rcl(
            RCL.accounts_search,
            [
                (
                    [{"link": f"{_STATEMENT}{year - 1}-to-{year}"} for year in RCL_STATEMENTS],
                    len(RCL_STATEMENTS), 0, "{}", "[]", "[]", "A",
                )
            ],
        ),
        _rcl(
            RCL.accounts_content,
            [
                (
                    None, f"{_STATEMENT}{year - 1}-to-{year}", f"content-{year}",
                    f"Accounts of {year}.", json.dumps(details), "publication",
                    f"{year}-07-16T00:30:00+01:00", "{}", "en", "live",
                    f"{year}-07-16T00:30:00+01:00", "whitehall", "1-1", None, "frontend", None,
                    "publication", f"Statement of Accounts {year - 1} to {year}",
                    ACCOUNTS_AS_AT.isoformat(), "{}",
                )
                for year, details in RCL_STATEMENTS.items()
            ],
            [date(year, 7, 15) for year in RCL_STATEMENTS],  # half past midnight in London
            ACCOUNTS_AS_AT,
        ),
        _rcl(
            RCL.accounts_media,
            list(RCL_PDFS.items()),
            [date(int(asset[5:9]), 7, 15) for asset in RCL_PDFS],
            ACCOUNTS_AS_AT,
        ),
    )
)  # fmt: skip
"""Made-up firms, one quirk of the real register each, agreeing as its pages do."""


def _lei(lei: str, name: str, form: str, **more: object) -> tuple[str, str, str, str]:
    """A record of ``raw.gleif.golden_copy.lei2`` of a US entity, ``more`` of its ``Entity``."""
    address: dict[str, object] = {
        "@xml:lang": "en", "FirstAddressLine": {"$": "1 High Street"}, "City": {"$": "Albany"},
        "Region": {"$": "US-NY"}, "Country": {"$": "US"}, "PostalCode": {"$": "12201"},
    }  # fmt: skip
    entity: dict[str, object] = {
        "LegalName": {"@xml:lang": "en", "$": name},
        "LegalAddress": address,
        "HeadquartersAddress": address,
        "RegistrationAuthority": {
            "RegistrationAuthorityID": {"$": "RA000602"},
            "RegistrationAuthorityEntityID": {"$": "N/A" if form == "9999" else lei[-4:]},
        },
        "LegalJurisdiction": {"$": "US-DE"},
        "EntityCategory": {"$": "GENERAL"},
        "LegalForm": {"EntityLegalFormCode": {"$": form}},
        "EntityStatus": {"$": "ACTIVE"},
        "EntityCreationDate": {"$": "2001-02-03T23:00:00-05:00"},
        **more,
    }
    registration: dict[str, object] = {
        **_REGISTRATION,
        "RegistrationStatus": {"$": "ISSUED"},
        "ValidationAuthority": {"ValidationAuthorityID": {"$": "RA999999"}},
        "OtherValidationAuthorities": {
            "OtherValidationAuthority": {"ValidationAuthorityID": {"$": "RA000602"}}
        },
    }
    conforms: dict[str, object] = {
        "gleif:conformity": {"gleif:conformityflag": {"$": "CONFORMING"}}
    }
    return lei, json.dumps(entity), json.dumps(registration), json.dumps(conforms)


def _parent(child: str, parent: str, kind: str) -> tuple[str, str]:
    """A record of ``raw.gleif.golden_copy.rr``: ``parent`` is ``kind`` of ``child``."""
    period: dict[str, object] = {
        "StartDate": {"$": "2020-01-01T00:00:00Z"}, "PeriodType": {"$": "RELATIONSHIP_PERIOD"},
    }  # fmt: skip
    relationship: dict[str, object] = {
        "StartNode": {"NodeID": {"$": child}},
        "EndNode": {"NodeID": {"$": parent}},
        "RelationshipType": {"$": f"IS_{kind}_CONSOLIDATED_BY"},
        "RelationshipStatus": {"$": "ACTIVE"},
        "RelationshipPeriods": {"RelationshipPeriod": period},
        "RelationshipQualifiers": {"RelationshipQualifier": [{"QualifierCategory": {"$": "IFRS"}}]},
    }
    registration: dict[str, object] = {
        **_REGISTRATION,
        "RegistrationStatus": {"$": "PUBLISHED"},
        "ValidationDocuments": {"$": "ACCOUNTS_FILING"},
    }
    return json.dumps(relationship), json.dumps(registration)


_REGISTRATION: Final[Mapping[str, object]] = {
    "InitialRegistrationDate": {"$": "2015-06-01T01:00:00+02:00"},
    "LastUpdateDate": {"$": "2026-06-01T00:00:00.250Z"},
    "NextRenewalDate": {"$": "2027-06-01T00:00:00Z"},
    "ManagingLOU": {"$": "LOU"},
    "ValidationSources": {"$": "FULLY_CORROBORATED"},
}
_RENAMED: Final[Mapping[str, object]] = {
    "@event_status": "COMPLETED", "@group_type": "STANDALONE",
    "LegalEntityEventType": {"$": "CHANGE_LEGAL_NAME"},
    "LegalEntityEventEffectiveDate": {"$": "2024-01-01T00:00:00Z"},
    "LegalEntityEventRecordedDate": {"$": "2024-01-02T00:00:00Z"},
    "ValidationDocuments": {"$": "SUPPORTING_DOCUMENTS"},
}  # fmt: skip
RAW_GLEIF: Final[Mapping[str, pl.DataFrame]] = {
    name: pl.DataFrame(rows, orient="row", schema=dict.fromkeys(columns, pl.String())).with_columns(
        dd_effective_date=pl.lit(date(2026, 5, 15)),
        dd_as_at_date=pl.lit(AS_AT),
        dd_sourced_at=pl.lit(SOURCED),
    )
    for name, columns, rows in (
        (
            "lei2",
            ("lei", "entity", "registration", "extension"),
            [
                _lei("TOP", "Top Corp", "XTIQ"),
                # midnight in India
                _lei(
                    "MIDDLE",
                    "Middle LLC",
                    "HZEH",
                    EntityCreationDate={"$": "1981-07-01T18:30:00.001Z"},
                ),
                # one alone is an object, two are a list; the event is sent twice
                _lei(
                    "BOTTOM",
                    "Bottom LLC",
                    "HZEH",
                    OtherEntityNames={
                        "OtherEntityName": [
                            {"@type": "PREVIOUS_LEGAL_NAME", "$": "Bottom Inc"},
                            {"@type": "PREVIOUS_LEGAL_NAME", "$": "Bottoms Up"},
                        ]
                    },
                    LegalEntityEvents={"LegalEntityEvent": [_RENAMED, _RENAMED]},
                    SuccessorEntity={"SuccessorEntityName": {"$": "Rock Bottom"}},
                ),
                # as an issuer in Germany sends 1 July
                _lei(
                    "ALONE", "Alone", "9999", EntityCreationDate={"$": "1998-06-30T23:00:00+02:00"}
                ),
            ],
        ),
        (
            "rr",
            ("relationship", "registration"),
            [
                _parent("BOTTOM", "MIDDLE", "DIRECTLY"),
                _parent("MIDDLE", "TOP", "DIRECTLY"),
                _parent("BOTTOM", "TOP", "ULTIMATELY"),
            ],
        ),
        (
            "repex",
            ("lei", "exceptioncategory", "exceptionreason", "exceptionreference", "extension"),
            [
                (
                    "ALONE",
                    "DIRECT_ACCOUNTING_CONSOLIDATION_PARENT",
                    '[{"$": "NATURAL_PERSONS"}, {"$": "NO_KNOWN_PERSON"}]',
                    None,
                    None,
                )
            ],
        ),
    )
}
"""A chain of three companies and one on its own, as GLEIF lays out a record."""
_CODE_LISTS: Final[Mapping[CodeList, Sequence[Mapping[str, object]]]] = {
    "legal_forms": [
        {
            "elf_code": code, "language_code": language, "local_name": form,
            "elf_status": "ACTV", "date_created": "2017-11-30", "reason": reason,
        }
        for code, language, form, reason in (
            ("MVII", "fr", "Société anonyme", ""),
            ("MVII", "en", "Company limited by shares\u00a0", ""),
            ("XTIQ", "en", "Corporation", ""),
            ("9999", "", "", "no separate legal form"),
        )
    ],
    "roles": [
        {
            "oor_code": code, "elf_code": form, "official_organizational_role": "Director",
            "transliterated_name": "Director", "language_code": "en", "elf_local_name": "Form",
            "country_code": "US", "country_of_formation": "United States of America",
            "oor_status": "ACTV", "date_created": "2023-06-28",
            "applicable_legislation_regulation": "An Act",
        }
        for code, form in (("AAAAAA", "XTIQ"), ("BBBBBB", "TTB4"))
    ],
    "registration_authorities": [
        {"registration_authority_code": "RA999999", "comments": "none"},
        *(
            {
                "registration_authority_code": "RA000189", "register_local_name": "Sirene",
                "country": country, "country_code": code, "jurisdiction": country,
            }
            for code, country in (("FR", "France"), ("BL", "Saint Barthélemy"))
        ),
    ],
    "jurisdictions": [
        {"code": "US-DE", "jurisdiction": "Delaware (United States)", "type": "X"}
    ],
    "regions": [
        {
            "code": "US-NY",
            "names": json.dumps([
                {"language": language, "name": region}
                for language, region in (
                    (None, "N.Y."), ("fr", "Nouvelle York"), ("en", "New York"),
                    ("fr", "Nouvelle York"),
                )
            ]),
        }
    ],
    "countries": [{"code": "US", "name": "United States of America (the)"}],
    "issuers": [
        {
            "lei": "LOU", "name": "Issuer", "marketingname": "Issuer", "website": "https://x",
            "accreditationdate": "2018-01-30T00:00:00+00:00",
            "jurisdictions": json.dumps([
                {
                    "id": "1",
                    "attributes": {
                        "countryCode": "US", "accreditedAs": r"FULLY\/PARTIALLY CORROBORATED",
                        "startDate": "2018-02-20T00:00:00+00:00", "endDate": None,
                        "isAccreditedForFunds": True,
                    },
                }
            ]),
        }
    ],
}  # fmt: skip
"""A row or two of each list, with what makes it more than a copy; a column not named is empty."""
RAW_CODE_LISTS: Final[Mapping[CodeList, pl.DataFrame]] = {
    name: pl.DataFrame(
        [{**dict.fromkeys(SCHEMAS[name], ""), "row_no": no, **row} for no, row in enumerate(rows)],
        schema=SCHEMAS[name],
    ).with_columns(
        dd_effective_date=pl.lit(date(2026, 5, 15)),
        dd_as_at_date=pl.lit(AS_AT),
        dd_sourced_at=pl.lit(SOURCED),
    )
    for name, rows in _CODE_LISTS.items()
}


@pytest.fixture(scope="session")
def raw_lake(
    clone: Callable[[tuple[Path, str], Path], str],
    hatched: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """``hatched`` with the rows below written once a session, as ``(root, database)``; never
    written to afterwards (``lake`` clones it). The rows of a dataset may be a module's of their
    own, ``seed_<source>_<dataset>.RAW``, by table path as ``RAW_RCL``'s are."""
    root: Path = tmp_path_factory.mktemp("raw_lake")
    name: str = clone(hatched, root)
    with pytest.MonkeyPatch.context() as m:
        m.chdir(root)
        m.setenv("PGDATABASE", name)
        with open_lake("write") as con, transaction(con):
            for target, df in (
                *((bls_table(n), df) for n, df in RAW.items()),
                *((table("raw", "fred.series", n), df) for n, df in RAW_FRED.items()),
                *((table("raw", "fred.catalog", n), df) for n, df in RAW_FRED_CATALOG.items()),
                *RAW_HOUSE_FINANCIAL_DISCLOSURES.items(),
                *RAW_SENATE_FINANCIAL_DISCLOSURES.items(),
                *RAW_HOUSE_GIFT_TRAVEL.items(),
                *RAW_SENATE_GIFT_TRAVEL.items(),
                *RAW_HOUSE_LOBBYING_DISCLOSURES.items(),
                *RAW_HOUSE_DISBURSEMENTS.items(),
                *RAW_HOUSE_MEMBERS.items(),
                *RAW_SENATE_MEMBERS.items(),
                *RAW_HOUSE_POST_EMPLOYMENT.items(),
                *RAW_SENATE_POST_EMPLOYMENT.items(),
                *RAW_HOUSE_FOREIGN_TRAVEL.items(),
                *RAW_SENATE_LOBBYING_DISCLOSURES.items(),
                *RAW_HOUSE_DISBURSEMENT_SCANS.items(),
                *RAW_HOUSE_PRINTED_FINANCIAL_DISCLOSURES.items(),
                *RAW_SENATE_DISBURSEMENTS.items(),
                *RAW_RCL.items(),
                *((table("raw", "gleif.golden_copy", n), df) for n, df in RAW_GLEIF.items()),
                *((table("raw", "gleif.code_lists", n), df) for n, df in RAW_CODE_LISTS.items()),
            ):
                con.register("src", df.lazy().collect_batches(lazy=True))
                # a migration declares every table but those of BLS, whose sinks create their own
                con.execute(f"create table if not exists {target} as from src with no data")
                con.execute(f"insert into {target} by name from src")
                con.unregister("src")
    return root, name


@pytest.fixture
def lake(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    raw_lake: tuple[Path, str],
) -> Iterator[Execute]:
    """A clone of ``raw_lake`` in ``tmp_path``, chdir'd into so ``duckdata.LAKE`` resolves to it.
    ``lake(sql)`` runs one statement on its one ``open_lake("write")`` (UTC session).
    """
    monkeypatch.setenv("PGDATABASE", clone(raw_lake, tmp_path))
    monkeypatch.chdir(tmp_path)
    with open_lake("write") as con:
        yield con.execute


@pytest.fixture
def name_keys(lake: Execute) -> Execute:
    """``lake`` once ``house.members`` is built, so names have a Bioguide ID."""
    with open_lake("write") as con:
        con.register("src", NAME_KEYS.lazy().collect_batches(lazy=True))
        con.execute("insert into lake.data.house.members.name_keys by name from src")
    return lake
