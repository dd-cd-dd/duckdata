"""The CES tables: V6 against the schemas, the measure map and the raw files."""

from collections.abc import Callable

import narwhals as nw

from dd_clean.bls import (
    CES_COUNTS,
    CES_FILES,
    CES_MEASURES,
    CES_NULLABLE,
    CES_TABLES,
    scan,
)
from dd_scrape.bls import CE
from duckdata import open_lake

type Execute = Callable[[str], None]


def test_v6_declares_ces_schemas_not_null_on_all_but_the_measures_and_naics(lake: Execute) -> None:
    with open_lake() as con:
        assert con.sql(
            "select table_name from duckdb_tables() where database_name = 'lake' "
            "and schema_name = 'data' and table_name like 'ces%' order by table_name"
        ).fetchall() == [("ces_annual",), ("ces_monthly",)]
        for table in CES_TABLES:
            scan(con, *CES_TABLES[table])  # raises unless names, order and dtypes are its schema's
            nullable: list[tuple[str, bool]] = con.execute(
                "select column_name, is_nullable from duckdb_columns() "
                "where database_name = 'lake' and schema_name = 'data' and table_name = ? "
                "order by column_index",
                [table],
            ).fetchall()
            assert nullable == [(c, c in CES_NULLABLE) for c in CES_TABLES[table].schema]


def test_ces_measures_are_27_distinct_data_types_stored_whole_or_as_published() -> None:
    assert sorted(CES_MEASURES.values()) == [
        *("01", "02", "03", "04", "06", "07", "08", "09", "10", "11", "12", "13", "15", "16"),
        *("17", "30", "31", "32", "33", "34", "35", "56", "57", "58", "81", "82", "83"),
    ]
    assert set(CES_MEASURES) > CES_COUNTS
    assert sorted(CES_MEASURES[c] for c in CES_COUNTS) == [
        *("01", "06", "10"),  # jobs
        *("56", "57", "58", "81", "82", "83"),  # aggregate hours and payrolls
    ]
    for table in CES_TABLES.values():  # both tables: every measure, in CES_MEASURES order
        measures: dict[str, nw.dtypes.DType] = {
            c: d for c, d in table.schema.items() if c in CES_MEASURES
        }
        assert list(measures) == list(CES_MEASURES)
        assert {c for c, d in measures.items() if d == nw.Int64()} == CES_COUNTS
        assert {d for c, d in measures.items() if c not in CES_COUNTS} == {nw.Float64()}
    # the production block is the all-employee block, renamed: same twelve measures, same order
    names: list[str] = list(CES_MEASURES)
    assert [f"production_{c.replace('2007', '2002')}" for c in names[3:15]] == names[15:]


def test_ces_files_are_every_default_file_in_fetch_order() -> None:
    assert list(CES_FILES) == list(CE.defaults)
    assert [t.name for t in CES_FILES.values()][-2:] == [
        "lake.bls.raw.ce_series",
        "lake.bls.raw.ce_data_0_allcesseries",
    ]
