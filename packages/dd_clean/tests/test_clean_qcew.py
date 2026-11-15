"""The QCEW tables: V9 and the model, then the lazy build, the checks, the write and the CLI over
a lake seeded with a few hand-written yearly files."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from typing import Final, NamedTuple

import duckdb
import narwhals as nw
import polars as pl
import polars.selectors as cs
import pytest
from polars.testing import assert_frame_equal

from dd_clean import cli
from dd_clean.bls import (
    OEWS_SERIES,
    OEWS_TABLES,
    QCEW_FILES,
    QCEW_KEYS,
    QCEW_LEVELS,
    QCEW_MEASURES,
    QCEW_RATIOS,
    QCEW_SOURCES,
    QCEW_TABLES,
    SAE_TABLES,
    AreaType,
    IndustryLevel,
    QcewFile,
    QcewTable,
    build_qcew,
    collect,
    qcew_checks,
    qcew_years,
    scan,
    write_qcew,
)
from dd_scrape.bls import effective_date, stamp
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, open_lake, tables

type Execute = Callable[[str], None]


class Cell(NamedTuple):
    """One seeded row of a yearly file: its key, its disclosure code and its level measures."""

    year: int
    qtr: str
    area_fips: str
    own_code: str
    industry_code: str
    agglvl_code: str
    disclosure_code: str | None
    measures: tuple[int, ...]
    """In ``QCEW_MEASURES`` order; BLS writes 0 for every one on an ``N`` or ``-`` row."""


QUARTERLY: Final[tuple[Cell, ...]] = (
    # 2025: the nation and a state, published
    Cell(2025, "1", "US000", "0", "10", "10", None,
         (11963690, 153630223, 154221484, 154686369, 3191034562757, 1172217530288, 20257826744,
          1593)),
    Cell(2025, "1", "56000", "0", "10", "50", None,
         (31012, 270001, 271002, 273003, 4100000000, 1500000000, 26000000, 1162)),
    # a county sector suppressed in Q1 (the establishment count survives) and published in Q2
    Cell(2025, "1", "56045", "5", "31-33", "74", "N", (12, 0, 0, 0, 0, 0, 0, 0)),
    Cell(2025, "2", "56045", "5", "31-33", "74", None,
         (12, 301, 305, 310, 5200000, 1700000, 31000, 1310)),
    # published, wages paid but no jobs: BLS's weekly wage of 0 is a division by zero
    Cell(2025, "1", "56045", "5", "236", "75", None, (1, 0, 0, 0, 5000, 5000, 90, 0)),
    # an MSA: a filler without its dash in Q1, a real row in Q2, and a "-" filler
    Cell(2025, "1", "C1018", "5", "10", "41", None, (0, 0, 0, 0, 0, 0, 0, 0)),
    Cell(2025, "2", "C1018", "5", "10", "41", None,
         (4400, 61000, 61500, 62000, 790000000, 230000000, 3100000, 989)),
    Cell(2025, "2", "C1018", "5", "31-33", "44", "-", (0, 0, 0, 0, 0, 0, 0, 0)),
    # 2002, before ESTABLISHMENTS_DISCLOSED_FROM: a suppressed row's establishments are 0 too
    Cell(2002, "1", "56045", "5", "31-33", "74", "N", (0, 0, 0, 0, 0, 0, 0, 0)),
    Cell(2002, "1", "56045", "5", "10", "71", None,
         (180, 1500, 1510, 1520, 9800000, 6000000, 110000, 499)),
)  # fmt: skip
"""``qcew.2025_qtrly_singlefile`` and ``qcew.2002_qtrly_singlefile``."""
ANNUAL: Final[tuple[Cell, ...]] = (
    # the nation, the real 2024 figures
    Cell(2024, "A", "US000", "0", "10", "10", None,
         (12057370, 154990441, 11714940541109, 2120711766214, 35127534278, 1454, 75585)),
    # employment rounds to 0 but pay is real (BLS divides by the unrounded mean): kept as published
    Cell(2024, "A", "56045", "5", "10", "71", None, (1, 0, 30500, 30500, 400, 1173, 61000)),
    Cell(2024, "A", "56045", "5", "31-33", "74", "N", (12, 0, 0, 0, 0, 0, 0)),
    # published and all 0: a real annual cell (its means round to 0), with no wage per job
    Cell(2024, "A", "56045", "5", "236", "75", None, (0, 0, 0, 0, 0, 0, 0)),
    Cell(2024, "A", "C1018", "5", "10", "41", "-", (0, 0, 0, 0, 0, 0, 0)),
    # either side of ESTABLISHMENTS_DISCLOSED_FROM. BLS zero-fills the count before it; a count
    # is seeded in both years so that only the year can decide what the build keeps
    Cell(2003, "A", "56045", "5", "31-33", "74", "N", (12, 0, 0, 0, 0, 0, 0)),
    Cell(2004, "A", "56045", "5", "31-33", "74", "N", (12, 0, 0, 0, 0, 0, 0)),
    # 2004 also holds the area types and title forms no other year here does
    Cell(2004, "A", "11000", "0", "10", "50", None,
         (30112, 654321, 37245000000, 5120000000, 91000000, 1095, 56922)),
    Cell(2004, "A", "C1010", "0", "10", "80", None,
         (1410, 20510, 560000000, 210000000, 2900000, 525, 27304)),
    Cell(2004, "A", "CS104", "0", "10", "30", None,
         (27040, 520300, 19800000000, 5300000000, 98000000, 732, 38055)),
    Cell(2004, "A", "CS122", "0", "10", "30", None,
         (140200, 2460100, 104000000000, 21000000000, 310000000, 813, 42275)),
    Cell(2004, "A", "US000", "5", "21111", "17", None,
         (7602, 123250, 13100000000, 1100000000, 14000000, 2044, 106288)),
)  # fmt: skip
"""``qcew.2003_annual_singlefile``, ``qcew.2004_annual_singlefile`` and
``qcew.2024_annual_singlefile``: the current year, 2025, has no annual file yet."""
CELLS: Final[Mapping[QcewTable, tuple[Cell, ...]]] = {
    "qcew.quarterly": QUARTERLY,
    "qcew.annual": ANNUAL,
}
TITLES: Final[Mapping[QcewFile, tuple[str, str, Mapping[str, str]]]] = {
    "qcew.area_titles": ("area_fips", "area_title", {
        "US000": "U.S. TOTAL",
        "56000": "Wyoming -- Statewide",
        "56045": "Weston County, Wyoming",
        "C1018": "Abilene, TX MSA",
        "11000": "District of Columbia, not unknown",
        "C1010": "Aberdeen, SD MicroSA",
        "CS104": "Albany-Schenectady, NY CSA",
        "CS122": "Atlanta--Athens-Clarke County--Sandy Springs, GA-AL Combined Statistical",
    }),
    "qcew.ownership_titles": ("own_code", "own_title", {"0": "Total Covered", "5": "Private"}),
    "qcew.industry_titles": ("industry_code", "industry_title", {
        "10": "10 Total, all industries",
        "31-33": "NAICS 31-33 Manufacturing",
        "236": "NAICS 236 Construction of buildings",
        "21111": "NAICS12 21111 Oil and gas extraction",  # a retired code: its NAICS vintage
    }),
}  # fmt: skip
"""Each title table: its code column, its title column and its rows, titles as BLS writes them."""
VINTAGES: Final[Mapping[int, tuple[datetime, datetime]]] = {
    year: (datetime(year + 1, 6, 4, 14, tzinfo=UTC), datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC))
    for year in (2002, 2003, 2004, 2024, 2025)
}
"""Year -> ``(dd_as_at_date, dd_sourced_at)`` of its yearly files: a vintage per year."""
RAW: Final[Mapping[QcewFile, pl.DataFrame]] = {
    **{
        QCEW_SOURCES[table]: pl.concat(
            [
                stamp(
                    pl.LazyFrame(
                        [
                            {
                                **cell._asdict(),
                                **dict(
                                    zip(QCEW_MEASURES[table].values(), cell.measures, strict=True)
                                ),
                                "size_code": "0",
                                "filename": name,
                            }
                            for cell in cells
                            if cell.year == year
                        ],
                        # drops "measures"; lq_* and oty_* null
                        schema={
                            column: dtype
                            for column, dtype in QCEW_FILES[QCEW_SOURCES[table]]
                            .schema.to_polars()
                            .items()
                            if column not in LINEAGE
                        },
                    ).with_columns(cs.numeric().fill_null(0)),  # dd_clean never reads lq_*, oty_*
                    effective_date=effective_date(name, VINTAGES[year][0]),
                    as_at=VINTAGES[year][0],
                    sourced_at=VINTAGES[year][1],
                )
                for year in sorted({cell.year for cell in cells})
                # the yearly file's own name: the year-less QcewFile is a table and has no rule
                for name in [f"qcew.{year}_{QCEW_SOURCES[table].removeprefix('qcew.')}"]
            ]
        ).collect()
        for table, cells in CELLS.items()
    },
    **{
        file: stamp(
            pl.LazyFrame(
                {code: list(titles), title: list(titles.values()), "filename": file},
                schema={
                    column: dtype
                    for column, dtype in QCEW_FILES[file].schema.to_polars().items()
                    if column not in LINEAGE
                },
            ),
            effective_date=effective_date(file, VINTAGES[2025][0]),
            as_at=VINTAGES[2025][0],
            sourced_at=VINTAGES[2025][1],
        ).collect()
        for file, (code, title, titles) in TITLES.items()
    },
}
"""Every raw QCEW table ``dd_clean`` reads, as ``dd_scrape`` lands it: each yearly file and title
file stamped by the sink's own ``stamp`` and ``effective_date``."""

WESTON: Final = ("56045", "Weston County, Wyoming", "5", "Private")
EXPECTED: Final[Mapping[tuple[QcewTable, int], list[tuple[object, ...]]]] = {
    ("qcew.quarterly", 2002): [
        (2002, 1, "county", *WESTON, "10", "Total, all industries", "total", "71",
         180, 1500, 1510, 1520, 9800000, 6000000, 110000, 499),
        (2002, 1, "county", *WESTON, "31-33", "Manufacturing", "sector", "74",
         None, None, None, None, None, None, None, None),
    ],
    ("qcew.quarterly", 2025): [
        (2025, 1, "state", "56000", "Wyoming", "0", "Total Covered",
         "10", "Total, all industries", "total", "50",
         31012, 270001, 271002, 273003, 4100000000, 1500000000, 26000000, 1162),
        (2025, 1, "county", *WESTON, "236", "Construction of buildings", "naics3", "75",
         1, 0, 0, 0, 5000, 5000, 90, None),
        (2025, 1, "county", *WESTON, "31-33", "Manufacturing", "sector", "74",
         12, None, None, None, None, None, None, None),
        (2025, 2, "county", *WESTON, "31-33", "Manufacturing", "sector", "74",
         12, 301, 305, 310, 5200000, 1700000, 31000, 1310),
        (2025, 2, "msa", "C1018", "Abilene, TX", "5", "Private",
         "10", "Total, all industries", "total", "41",
         4400, 61000, 61500, 62000, 790000000, 230000000, 3100000, 989),
        (2025, 1, "national", "US000", "U.S. TOTAL", "0", "Total Covered",
         "10", "Total, all industries", "total", "10",
         11963690, 153630223, 154221484, 154686369, 3191034562757, 1172217530288, 20257826744,
         1593),
    ],
    ("qcew.annual", 2003): [
        (2003, "county", *WESTON, "31-33", "Manufacturing", "sector", "74",
         None, None, None, None, None, None, None),
    ],
    ("qcew.annual", 2004): [
        (2004, "state", "11000", "District of Columbia", "0", "Total Covered",
         "10", "Total, all industries", "total", "50",
         30112, 654321, 37245000000, 5120000000, 91000000, 1095, 56922),
        (2004, "county", *WESTON, "31-33", "Manufacturing", "sector", "74",
         12, None, None, None, None, None, None),
        (2004, "microsa", "C1010", "Aberdeen, SD", "0", "Total Covered",
         "10", "Total, all industries", "total", "80",
         1410, 20510, 560000000, 210000000, 2900000, 525, 27304),
        (2004, "csa", "CS104", "Albany-Schenectady, NY", "0", "Total Covered",
         "10", "Total, all industries", "total", "30",
         27040, 520300, 19800000000, 5300000000, 98000000, 732, 38055),
        (2004, "csa", "CS122", "Atlanta--Athens-Clarke County--Sandy Springs, GA-AL",
         "0", "Total Covered", "10", "Total, all industries", "total", "30",
         140200, 2460100, 104000000000, 21000000000, 310000000, 813, 42275),
        (2004, "national", "US000", "U.S. TOTAL", "5", "Private",
         "21111", "Oil and gas extraction", "naics5", "17",
         7602, 123250, 13100000000, 1100000000, 14000000, 2044, 106288),
    ],
    ("qcew.annual", 2024): [
        (2024, "county", *WESTON, "10", "Total, all industries", "total", "71",
         1, 0, 30500, 30500, 400, 1173, 61000),
        (2024, "county", *WESTON, "236", "Construction of buildings", "naics3", "75",
         0, 0, 0, 0, 0, None, None),
        (2024, "county", *WESTON, "31-33", "Manufacturing", "sector", "74",
         12, None, None, None, None, None, None),
        (2024, "national", "US000", "U.S. TOTAL", "0", "Total Covered",
         "10", "Total, all industries", "total", "10",
         12057370, 154990441, 11714940541109, 2120711766214, 35127534278, 1454, 75585),
    ],
}  # fmt: skip
"""(table, year) -> the rows its build must give, in order, without the lineage columns: written
by hand from ``QUARTERLY``, ``ANNUAL`` and ``TITLES``."""
EFFECTIVE: Final[Mapping[tuple[QcewTable, int], list[date]]] = {
    ("qcew.quarterly", 2002): [date(2002, 8, 1), date(2002, 8, 1)],
    ("qcew.quarterly", 2025): [
        date(2025, 8, 1),
        date(2025, 8, 1),
        date(2025, 8, 1),
        date(2025, 12, 1),
        date(2025, 12, 1),
        date(2025, 8, 1),
    ],
    ("qcew.annual", 2003): [date(2004, 6, 1)],
    ("qcew.annual", 2004): [date(2005, 6, 1)] * 6,
    ("qcew.annual", 2024): [date(2025, 6, 1)] * 4,
}
"""(table, year) -> the ``dd_effective_date`` of each ``EXPECTED`` row, written by hand: Q1 is
August and Q2 December of the year, an annual row June of the next."""


@pytest.fixture
def seeded(lake: Execute) -> Execute:
    """The ``lake`` fixture with ``RAW`` inserted into V5's (empty) raw QCEW tables."""
    with open_lake("write") as con:
        for file, df in RAW.items():
            con.register("src", df.lazy().collect_batches(lazy=True))
            con.execute(f"insert into {QCEW_FILES[file].name} by name from src")
            con.unregister("src")
    return lake


def test_v9_declares_qcew_schemas_not_null_on_all_but_the_measures(lake: Execute) -> None:
    with open_lake() as con:
        assert tables(con, "data", "bls.qcew") == ["annual", "quarterly"]
        for table in QCEW_TABLES:
            scan(con, *QCEW_TABLES[table])  # raises unless names, order and dtypes are its schema's
            # describe, not duckdb_columns(): a leaf schema name is not unique in the hierarchy
            nullable: list[tuple[str, str]] = con.sql(  # the name is a constant, never input
                f'select column_name, "null" from (describe {QCEW_TABLES[table].name})'  # noqa: S608
            ).fetchall()
            assert nullable == [
                (c, "YES" if c in QCEW_MEASURES[table] else "NO") for c in QCEW_TABLES[table].schema
            ]


def test_qcew_files_are_the_raw_tables_v5_declares(lake: Execute) -> None:
    with open_lake() as con:
        for name in QCEW_FILES:
            scan(con, *QCEW_FILES[name])  # raises unless V5's table is exactly dd_scrape's schema


def test_qcew_measures_keys_and_ratios_name_columns_of_their_tables() -> None:
    assert list(QCEW_MEASURES) == list(QCEW_TABLES) == list(QCEW_SOURCES) == list(QCEW_KEYS)
    for table, (_, schema) in QCEW_TABLES.items():
        measures = QCEW_MEASURES[table]
        raw = QCEW_FILES[QCEW_SOURCES[table]].schema
        assert [c for c in schema if c in measures] == list(measures)  # in schema order
        assert {schema[c] for c in measures} == {raw[c] for c in measures.values()}  # no cast
        assert len(set(measures.values())) == len(measures)
        assert set(QCEW_RATIOS[table]) < set(measures)
        assert set(QCEW_KEYS[table]) <= set(schema) - set(measures)
    assert QCEW_KEYS["qcew.quarterly"] == (*QCEW_KEYS["qcew.annual"], "quarter")


def test_qcew_levels_are_the_44_aggregation_levels_of_the_single_files() -> None:
    # spelled out from BLS's aggregation level titles, not read back from QCEW_LEVELS
    industries: tuple[IndustryLevel, ...] = (
        "total", "total", "domain", "supersector", "sector", "naics3", "naics4", "naics5", "naics6"
    )  # fmt: skip
    areas: Mapping[str, AreaType] = {"1": "national", "4": "msa", "5": "state", "7": "county"}
    assert dict(QCEW_LEVELS) == {
        **{
            f"{digit}{depth}": (area, industry)
            for digit, area in areas.items()
            for depth, industry in enumerate(industries)
        },
        "30": ("csa", "total"),
        "80": ("microsa", "total"),
        "91": ("national_subtotal", "total"),
        "92": ("national_subtotal", "total"),
        "93": ("national_subtotal", "total"),
        "94": ("national", "total"),
        "95": ("national", "total"),
        "96": ("state", "total"),
    }
    assert len(QCEW_LEVELS) == 44
    assert QCEW_LEVELS["44"] == ("msa", "sector")
    assert QCEW_LEVELS["58"] == ("state", "naics6")
    assert QCEW_LEVELS["72"] == ("county", "domain")


def test_qcew_years_are_the_yearly_files_each_table_can_be_built_from(seeded: Execute) -> None:
    with open_lake() as con:
        assert qcew_years(con, "qcew.quarterly") == [2002, 2025]
        assert qcew_years(con, "qcew.annual") == [
            2003,
            2004,
            2024,
        ]  # no annual file for the current year


def test_qcew_years_refuses_a_lake_qcew_was_never_fetched_into(lake: Execute) -> None:
    with (
        open_lake() as con,
        pytest.raises(
            ValueError, match=r"qcew\.annual: nothing to build, .*qcew\.annual_singlefile is empty"
        ),
    ):
        qcew_years(con, "qcew.annual")


def test_build_qcew_lazily_builds_every_seeded_row_and_value(seeded: Execute) -> None:
    with open_lake() as con:
        for (table, year), expected in EXPECTED.items():
            lf = build_qcew(con, table, year)
            assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
            assert lf.collect_schema() == QCEW_TABLES[table].schema
            got: pl.DataFrame = collect(lf)
            assert got.drop(LINEAGE).rows() == expected, (table, year)
            assert got[EFFECTIVE_DATE].to_list() == EFFECTIVE[table, year]
            # the data file's vintage, not the titles' (stamped as the 2025 files are)
            assert got.select(AS_AT_DATE, SOURCED_AT).unique().rows() == [VINTAGES[year]]
            qcew_checks(con, table, year, lf)  # raises unless every one holds


def test_write_qcew_refuses_a_frame_of_the_wrong_schema(seeded: Execute) -> None:
    with open_lake("write") as con:
        lf = build_qcew(con, "qcew.annual", 2024).with_columns(
            nw.col("avg_annual_pay").cast(nw.Float64())
        )
        with pytest.raises(ValueError, match=r"qcew_annual_stage has drifted") as e:
            write_qcew(con, "qcew.annual", 2024, lf)
        assert "{'avg_annual_pay': Float64}" in str(e.value)
        assert collect(scan(con, *QCEW_TABLES["qcew.annual"])).is_empty()


def test_write_qcew_replaces_its_year_idempotently_and_keeps_the_others(seeded: Execute) -> None:
    with open_lake("write") as con:
        write_qcew(con, "qcew.quarterly", 2002, build_qcew(con, "qcew.quarterly", 2002))
    seeded(  # 2002 changes in raw.bls.qcew after it was built: only a rebuild of 2002 may show it
        "update lake.raw.bls.qcew.qtrly_singlefile set qtrly_estabs = 181 "
        "where year = 2002 and industry_code = '10'"
    )
    with open_lake("write") as con:
        for _ in range(2):
            write_qcew(con, "qcew.quarterly", 2025, build_qcew(con, "qcew.quarterly", 2025))
        written: pl.DataFrame = collect(scan(con, *QCEW_TABLES["qcew.quarterly"]))
        built: pl.DataFrame = collect(build_qcew(con, "qcew.quarterly", 2025))
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )
    assert written.filter(year=2002).drop(LINEAGE).rows() == (EXPECTED["qcew.quarterly", 2002])
    assert_frame_equal(written.filter(year=2025), built)  # in key order, as built
    assert len(written) == 2 + len(built)


@pytest.mark.parametrize(
    ("break_raw", "offending"),
    [
        (
            "delete from lake.raw.bls.qcew.area_titles where area_fips = 'C1018'",
            '"area_type":"msa","area_code":"C1018","area_name":null',
        ),
        (
            "delete from lake.raw.bls.qcew.industry_titles where industry_code = '236'",
            '"industry_code":"236","industry_name":null,"industry_level":"naics3"',
        ),
        (
            "delete from lake.raw.bls.qcew.ownership_titles where own_code = '0'",
            '"ownership_code":"0","ownership_name":null',
        ),
        (  # a by-size level, which the single files never held: no level to give it
            (
                "update lake.raw.bls.qcew.qtrly_singlefile set agglvl_code = '21' "
                "where area_fips = 'US000'"
            ),
            (
                '"area_type":null,"area_code":"US000","area_name":"U.S. TOTAL",'
                '"ownership_code":"0","ownership_name":"Total Covered","industry_code":"10",'
                '"industry_name":"Total, all industries","industry_level":null,"agglvl_code":"21"'
            ),
        ),
    ],
)
def test_a_missing_label_fails_labels_found_and_keeps_the_previous_rows(
    seeded: Execute, break_raw: str, offending: str
) -> None:
    with open_lake("write") as con:
        write_qcew(con, "qcew.quarterly", 2025, build_qcew(con, "qcew.quarterly", 2025))
    seeded(break_raw)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=r"qcew\.quarterly failed check labels_found") as e:
            write_qcew(con, "qcew.quarterly", 2025, build_qcew(con, "qcew.quarterly", 2025))
        assert offending in str(e.value)
        written: pl.DataFrame = collect(scan(con, *QCEW_TABLES["qcew.quarterly"]))
        assert written.drop(LINEAGE).rows() == (EXPECTED["qcew.quarterly", 2025])
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )


@pytest.mark.parametrize(
    "duplicate",
    [
        (  # DuckLake has no UNIQUE, so nothing stops a title landing twice
            "insert into lake.raw.bls.qcew.ownership_titles "
            "from lake.raw.bls.qcew.ownership_titles where own_code = '0'"
        ),
        (  # nor a cell twice in its yearly file
            "insert into lake.raw.bls.qcew.annual_singlefile "
            "from lake.raw.bls.qcew.annual_singlefile where area_fips = 'US000'"
        ),
    ],
)
def test_a_repeated_row_fails_unique_key(seeded: Execute, duplicate: str) -> None:
    seeded(duplicate)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=r"qcew\.annual failed check unique_key") as e:
            write_qcew(con, "qcew.annual", 2024, build_qcew(con, "qcew.annual", 2024))
        assert str(e.value).endswith(
            '{"year":2024,"area_code":"US000","ownership_code":"0","industry_code":"10","rows":2}\n'
        )
        assert collect(scan(con, *QCEW_TABLES["qcew.annual"])).is_empty()


def test_a_build_that_is_not_its_years_cells_fails_rows_reconcile(seeded: Execute) -> None:
    with open_lake("write") as con:
        built = build_qcew(con, "qcew.quarterly", 2025)
        for wrong, offending in (
            (  # a row lost
                built.filter(nw.col("area_code") != "US000"),
                '{"year":2025,"rows":5,"cells":6,"employment":12,"published":15}\n',
            ),
            (  # a value BLS published, nulled
                built.with_columns(
                    employment_month2=nw.when(nw.col("area_code") != "56000").then(
                        nw.col("employment_month2")
                    )
                ),
                '{"year":2025,"rows":6,"cells":6,"employment":14,"published":15}\n',
            ),
            (  # another year's build
                build_qcew(con, "qcew.quarterly", 2002),
                (
                    '{"year":2002,"rows":2,"cells":0,"employment":3,"published":0}\n'
                    '{"year":2025,"rows":0,"cells":6,"employment":0,"published":15}\n'
                ),
            ),
        ):
            with pytest.raises(
                AssertionError, match=r"qcew\.quarterly failed check rows_reconcile"
            ) as e:
                write_qcew(con, "qcew.quarterly", 2025, wrong)
            assert str(e.value).endswith(f"(up to 5):\n{offending}")
        assert collect(scan(con, *QCEW_TABLES["qcew.quarterly"])).is_empty()


@pytest.mark.parametrize(
    ("table", "year", "restamp", "offending"),
    [
        (  # not the first of the month
            "qcew.quarterly",
            2025,
            "dd_effective_date = date '2025-08-02' where year = 2025 and area_fips = '56000'",
            (
                '{"year":2025,"area_code":"56000","ownership_code":"0","industry_code":"10",'
                '"quarter":1,"dd_effective_date":"2025-08-02"}\n'
            ),
        ),
        (  # Q2 stamped as Q1 is
            "qcew.quarterly",
            2025,
            "dd_effective_date = date '2025-08-01' where year = 2025 and area_fips = 'C1018'",
            (
                '{"year":2025,"area_code":"C1018","ownership_code":"5","industry_code":"10",'
                '"quarter":2,"dd_effective_date":"2025-08-01"}\n'
            ),
        ),
        # Q3 and Q4 are released in the next year: March and June
        ("qcew.quarterly", 2002, "qtr = '3', dd_effective_date = date '2003-03-01'", None),
        ("qcew.quarterly", 2002, "qtr = '4', dd_effective_date = date '2003-06-01'", None),
        (
            "qcew.quarterly",
            2002,
            "qtr = '4', dd_effective_date = date '2003-03-01' where industry_code = '10'",
            (
                '{"year":2002,"area_code":"56045","ownership_code":"5","industry_code":"10",'
                '"quarter":4,"dd_effective_date":"2003-03-01"}\n'
            ),
        ),
        (  # the reference year's own June, not the next
            "qcew.annual",
            2024,
            "dd_effective_date = date '2024-06-01' where year = 2024 and area_fips = 'US000'",
            (
                '{"year":2024,"area_code":"US000","ownership_code":"0","industry_code":"10",'
                '"dd_effective_date":"2024-06-01"}\n'
            ),
        ),
    ],
)
def test_an_effective_date_off_its_release_month_fails_effective_matches_period(
    seeded: Execute, table: QcewTable, year: int, restamp: str, offending: str | None
) -> None:
    seeded(f"update {QCEW_FILES[QCEW_SOURCES[table]].name} set {restamp}")  # noqa: S608
    with open_lake("write") as con:
        if offending is None:
            write_qcew(con, table, year, build_qcew(con, table, year))
            assert len(collect(scan(con, *QCEW_TABLES[table]))) == len(EXPECTED[table, year])
        else:
            with pytest.raises(
                AssertionError, match=f"{table} failed check effective_matches_period"
            ) as e:
                write_qcew(con, table, year, build_qcew(con, table, year))
            assert str(e.value).endswith(f"(up to 5):\n{offending}")
            assert collect(scan(con, *QCEW_TABLES[table])).is_empty()


def test_write_qcew_refuses_an_empty_build(seeded: Execute) -> None:
    with open_lake("write") as con:
        write_qcew(con, "qcew.annual", 2024, build_qcew(con, "qcew.annual", 2024))
        with pytest.raises(
            ValueError, match=r"nothing to write, raw\.bls\.qcew holds no cell of 2025"
        ):
            write_qcew(con, "qcew.annual", 2025, build_qcew(con, "qcew.annual", 2025))
        assert len(collect(scan(con, *QCEW_TABLES["qcew.annual"]))) == 4


def test_describe_accepts_the_raw_qcew_tables(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "describe", *QCEW_FILES], result_action="return_value")
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [line.split()[:3] for line in out] == [
        [QCEW_FILES[file].name, str(len(RAW[file])), "rows"] for file in QCEW_FILES
    ]
    assert out[-1].endswith(
        "own_code String, own_title String, filename String, "
        "dd_effective_date Date, "
        "dd_as_at_date Datetime(time_unit='us', time_zone='UTC'), "
        "dd_sourced_at Datetime(time_unit='us', time_zone='UTC')"
    )
    assert logs == []


def test_build_writes_the_named_qcew_tables_year_by_year(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "build", "qcew.quarterly", "qcew.annual"], result_action="return_value")
    assert logs == []
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        ["lake.data.bls.qcew.quarterly", "2002", "2", "rows"],
        ["lake.data.bls.qcew.quarterly", "2025", "6", "rows"],
        ["lake.data.bls.qcew.annual", "2003", "1", "rows"],
        ["lake.data.bls.qcew.annual", "2004", "6", "rows"],
        ["lake.data.bls.qcew.annual", "2024", "4", "rows"],
    ]
    with open_lake() as con:
        for (table, year), expected in EXPECTED.items():
            written: pl.DataFrame = collect(
                scan(con, *QCEW_TABLES[table]).filter(nw.col("year") == year)
            )
            assert written.drop(LINEAGE).rows() == expected
            assert written[EFFECTIVE_DATE].to_list() == EFFECTIVE[table, year]


def test_a_bare_build_leaves_qcew_alone(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "build"], result_action="return_value")  # QCEW is opt-in, as its fetch is
    assert logs == []
    assert {line.split()[0] for line in capsys.readouterr().out.splitlines()} == {
        *(t.name for t in OEWS_TABLES.values()),
        OEWS_SERIES.name,
        "lake.data.bls.ces.monthly",
        "lake.data.bls.ces.annual",
        "lake.data.bls.ces.diffusion",
        "lake.data.bls.ces.collection_rates",
        *(t.name for t in SAE_TABLES.values()),
    }
    with open_lake() as con:
        assert collect(scan(con, *QCEW_TABLES["qcew.quarterly"])).is_empty()


def test_build_logs_a_failed_year_builds_the_others_and_exits_1(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    seeded("delete from lake.raw.bls.qcew.area_titles where area_fips = 'US000'")  # 2025 only
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: qcew\.quarterly$"):
        cli.app(["bls", "build", "qcew.quarterly", "oews.national_occupation"])
    year, table = logs  # the year that failed, then its table: the log, and only they
    assert year.startswith(
        "qcew.quarterly 2025: AssertionError: lake.data.bls.qcew.quarterly failed check "
        "labels_found: "
    )
    assert '"area_code":"US000","area_name":null' in year
    assert table == "qcew.quarterly: ValueError: 1 of 2 years failed: 2025"
    assert [line.split()[:2] for line in capsys.readouterr().out.splitlines()] == [
        ["lake.data.bls.qcew.quarterly", "2002"],
        *(
            ["lake.data.bls.oews.national_occupation", str(year)]
            for year in (2011, 2012, 2017, 2025)
        ),
    ]


def test_build_of_a_qcew_table_never_fetched_exits_1(lake: Execute, logs: list[str]) -> None:
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: qcew\.annual$"):
        cli.app(["bls", "build", "qcew.annual"])
    (failure,) = logs
    assert failure.startswith(
        "qcew.annual: ValueError: lake.data.bls.qcew.annual: nothing to build"
    )
