"""Shared fixtures: no pyarrow, a log sink, and a real lake seeded with raw CES and FRED rows.

``raw_lake`` is a clone of the session's migrated repo lake (the root conftest's ``hatched``) whose
raw tables are written once a session as ``dd_scrape`` writes them (CES at its ``bls_table`` path,
stamped by its ``stamp`` with its ``effective_date``; FRED's into the tables V15 and V16 declare,
with the lineage its landing stamps), so ``dd_clean`` reads the real catalog, dtypes and lineage;
only the rows are small. Every test writes to a clone of its own (``lake``).
"""

import importlib.abc
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, date, datetime
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType
from typing import Final, override

import polars as pl
import pytest
from loguru import logger

from dd_scrape.bls import CE, bls_table, effective_date, file_schema, stamp
from dd_scrape.fred import catalog, series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT, open_lake, table

type Execute = Callable[[str], None]
"""The ``lake`` fixture: ``lake(sql)`` runs one statement with the lake attached writable as
``lake``."""
SOURCED: Final = datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)
"""Every seeded row's ``dd_sourced_at``: the start of the run that downloaded it."""
AS_AT: Final = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
"""Every seeded row's ``dd_as_at_date``: the ``Last-Modified`` of the file that delivered it."""


CES_MANUFACTURING: Final[Mapping[str, float]] = {
    "01": 12649.0, "02": 40.6, "03": 36.93, "04": 3.1, "06": 8756.0, "07": 41.8, "08": 30.38,
    "09": 4.1, "10": 3631.0, "11": 1499.36, "12": 448.73, "13": 11.05, "15": 35.57, "16": 92.4,
    "17": 158.8, "30": 1269.88, "31": 387.89, "32": 9.28, "33": 28.96, "34": 84.0, "35": 166.9,
    "56": 513549.0, "57": 18965365.0, "58": 39212.0, "81": 366001.0, "82": 11119110.0,
    "83": 35900.0,
}  # fmt: skip
"""``data_type_code`` -> value of manufacturing, seasonally adjusted, August 2026: the real
numbers, every one of the 27 ``CES_MEASURES`` data types, no two equal, so a swapped entry moves a
value the tests see."""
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
    schema=file_schema(CE, "ce.data.0.AllCESSeries"),
    orient="row",
)
"""Real CES observations (all but the lone ``26``): every kind of row the four
``lake.data.bls.ces`` tables have, both adjustments, the footnotes A, B, D, E, F and P, and a
data type (26) and a period (the rates' M13) no table takes. ``ce.series`` stays empty: the build
never reads it."""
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
    schema=file_schema(CE, "ce.industry"),
    orient="row",
)
"""Real ``ce.industry`` rows: the level-0 and -1 aggregates, five supersectors (level 2) and
industries below them whose code prefix is not their supersector's (31, 41), with every shape of
BLS NAICS text the build translates."""
RAW: Final[Mapping[str, pl.DataFrame]] = {
    name: stamp(
        df.lazy(), effective_date=effective_date(name, AS_AT), as_at=AS_AT, sourced_at=SOURCED
    ).collect()
    for name, df in (
        {name: pl.DataFrame(schema=file_schema(CE, name)) for name in CE.defaults}
        | {"ce.data.0.AllCESSeries": CES_DATA, "ce.industry": CES_INDUSTRY}
    ).items()
}
"""Every raw CES table of the seeded lake, keyed by its real file name and stamped as the sink
stamps it (``dd_effective_date`` from the production ``effective_date`` of that name, then
``AS_AT`` and ``SOURCED``); those nothing here fills are empty, with their exact schema."""


FRED_RUNS: Final = (SOURCED, datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC))
"""The ``dd_sourced_at`` of the two seeded FRED series runs."""
_FRED_LANDED: Final = (
    datetime(2026, 11, 7, 16, 51, 30, tzinfo=UTC),
    datetime(2026, 12, 5, 12, 0, 40, tzinfo=UTC),
)
"""FRED's ``Last-Modified`` of each run's responses about the series ALFRED holds: generated on
request, so after the run began."""
SP500_MODIFIED: Final = (
    datetime(2026, 11, 6, 21, 5, 0, tzinfo=UTC),
    datetime(2026, 12, 4, 23, 1, 33, tzinfo=UTC),
)
"""FRED's ``Last-Modified`` of each run's SP500 response: when the index last changed, before the
run."""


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
"""The release carrying each catalog series today: every seeded series, and UNRATE, which the
catalog lists and nothing scrapes."""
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
}  # fmt: skip
"""``raw.fred.series``'s observations and metadata versions, one real quirk each: PAYEMS' value
changed under one vintage between the two runs, revised, then withdrawn (``.``) and rebased
between its two versions; GDP's vintages either side of the end of daylight saving time; a fiscal
year dated its last day (FYFSD); a week dated its ending Saturday (ICSA); a series whose versions
differ only in their ``frequency`` text (REITMIQ027S); a rate published the day before it applies
(IORB); DFEDTARU's vintage older than its one version; and SP500, which ALFRED does not hold,
pulled twice with a changed value. Each series' current release row, from ``FRED_RELEASES``."""
type _Cell = str | int | bool | date | datetime | None
FRED_CRAWL: Final = datetime(2026, 12, 1, 19, 12, 0, tzinfo=UTC)
"""The seeded catalog crawl, before the second series run: every catalog row's ``dd_as_at_date``
and ``dd_sourced_at``."""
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
"""``raw.fred.catalog`` as one crawl lands it: each series of ``FRED_RELEASES`` on its release, the
releases' sources (Z.1 with two, S&P with no link), and a category tree two levels deep with every
series filed in it."""


class NoPyarrow(importlib.abc.MetaPathFinder):
    """Makes ``import pyarrow`` fail, as on a production install (dd-clean doesn't depend on it;
    the dev group drags it in through harlequin).
    """

    @override
    def find_spec(
        self, fullname: str, path: Sequence[str] | None, target: ModuleType | None = None
    ) -> ModuleSpec | None:
        if fullname.partition(".")[0] == "pyarrow":
            raise ModuleNotFoundError(f"No module named {fullname!r} (blocked in tests)")
        return None


@pytest.fixture(autouse=True)
def no_pyarrow(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test runs without pyarrow, so reads are tested on the Arrow C stream path only."""
    for mod in [mod for mod in sys.modules if mod.partition(".")[0] == "pyarrow"]:
        monkeypatch.delitem(sys.modules, mod)
    monkeypatch.setattr(sys, "meta_path", [NoPyarrow(), *sys.meta_path])


@pytest.fixture
def logs() -> Iterator[list[str]]:
    """Every loguru message emitted during the test (the default sink is invisible to capsys)."""
    lines: list[str] = []
    sink: int = logger.add(lambda m: lines.append(str(m).rstrip("\n")), format="{message}")
    yield lines
    logger.remove(sink)


def _execute(sql: str) -> None:
    """Run one statement on the lake ``PGDATABASE`` and the cwd name, attached writable."""
    with open_lake("write") as con:
        con.execute(sql)


def _enter(m: pytest.MonkeyPatch, lake: tuple[Path, str]) -> Execute:
    """chdir into the lake ``(root, database)`` and name its catalog in ``PGDATABASE``, so
    ``duckdata.LAKE`` resolves to it until ``m`` is undone; returns ``_execute``."""
    m.chdir(lake[0])
    m.setenv("PGDATABASE", lake[1])
    return _execute


@pytest.fixture(scope="session")
def raw_lake(
    clone: Callable[[tuple[Path, str], Path], str],
    hatched: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """``hatched`` with ``RAW``, ``RAW_FRED`` and ``RAW_FRED_CATALOG`` written once a session, as
    ``(root, database)``; never written to afterwards (``lake`` clones it)."""
    root: Path = tmp_path_factory.mktemp("raw_lake")
    lake: tuple[Path, str] = (root, clone(hatched, root))
    with pytest.MonkeyPatch.context() as m:
        _enter(m, lake)
        with open_lake("write") as con:
            for raw_name, df in RAW.items():
                con.register("src", df.lazy().collect_batches(lazy=True))
                con.execute(f"create or replace table {bls_table(raw_name)} as from src")
                con.unregister("src")
            for name, df in (  # V15 and V16 declare these
                *((table("raw", "fred.series", n), df) for n, df in RAW_FRED.items()),
                *((table("raw", "fred.catalog", n), df) for n, df in RAW_FRED_CATALOG.items()),
            ):
                con.register("src", df.lazy().collect_batches(lazy=True))
                con.execute(f"insert into {name} by name from src")
                con.unregister("src")
    return lake


@pytest.fixture
def lake(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    raw_lake: tuple[Path, str],
) -> Execute:
    """A clone of ``raw_lake`` in ``tmp_path``, chdir'd into so ``duckdata.LAKE`` resolves to it.
    ``lake(sql)`` runs one statement on it through ``open_lake("write")`` (UTC session).
    """
    return _enter(monkeypatch, (tmp_path, clone(raw_lake, tmp_path)))
