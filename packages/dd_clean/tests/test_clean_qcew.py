"""The QCEW tables: V7 against the python schemas, and the model's own consistency."""

from collections.abc import Callable

from dd_clean.bls import (
    QCEW_FILES,
    QCEW_LEVELS,
    QCEW_MEASURES,
    QCEW_RATIOS,
    QCEW_SOURCES,
    QCEW_TABLES,
    scan,
)
from dd_clean.bls._qcew import _KEYS
from duckdata import open_lake

type Execute = Callable[[str], None]


def test_v7_declares_qcew_schemas_not_null_on_all_but_the_measures(lake: Execute) -> None:
    with open_lake() as con:
        assert con.sql(
            "select table_name from duckdb_tables() "
            "where database_name = 'lake' and schema_name = 'data' "
            "and table_name like 'qcew%' order by table_name"
        ).fetchall() == [("qcew_annual",), ("qcew_quarterly",)]
        for table in QCEW_TABLES:
            scan(con, *QCEW_TABLES[table])  # raises unless names, order and dtypes are its schema's
            nullable: list[tuple[str, bool]] = con.execute(
                "select column_name, is_nullable from duckdb_columns() "
                "where database_name = 'lake' and schema_name = 'data' and table_name = ? "
                "order by column_index",
                [table],
            ).fetchall()
            assert nullable == [(c, c in QCEW_MEASURES[table]) for c in QCEW_TABLES[table].schema]


def test_qcew_files_are_the_raw_tables_v4_declares(lake: Execute) -> None:
    with open_lake() as con:
        for name in QCEW_FILES:
            scan(con, *QCEW_FILES[name])  # raises unless V4's table is exactly dd_scrape's schema


def test_qcew_measures_keys_and_ratios_name_columns_of_their_tables() -> None:
    assert list(QCEW_MEASURES) == list(QCEW_TABLES) == list(QCEW_SOURCES) == list(_KEYS)
    for table, (_, schema) in QCEW_TABLES.items():
        measures = QCEW_MEASURES[table]
        raw = QCEW_FILES[QCEW_SOURCES[table]].schema
        assert [c for c in schema if c in measures] == list(measures)  # in schema order
        assert {schema[c] for c in measures} == {raw[c] for c in measures.values()}  # no cast
        assert len(set(measures.values())) == len(measures)
        assert set(QCEW_RATIOS[table]) < set(measures)
        assert set(_KEYS[table]) <= set(schema) - set(measures)
    assert _KEYS["qcew_quarterly"] == (*_KEYS["qcew_annual"], "quarter")


def test_qcew_levels_cover_the_44_aggregation_levels_of_the_single_files() -> None:
    assert sorted(QCEW_LEVELS) == [
        *(f"{area}{industry}" for area in (1,) for industry in range(9)),
        "30",
        *(f"{area}{industry}" for area in (4, 5, 7) for industry in range(9)),
        "80",
        *(str(code) for code in range(91, 97)),
    ]
    assert len(QCEW_LEVELS) == 44
    assert QCEW_LEVELS["10"] == QCEW_LEVELS["11"] == QCEW_LEVELS["95"] == ("national", "total")
    assert QCEW_LEVELS["44"] == ("msa", "sector")
    assert QCEW_LEVELS["58"] == ("state", "naics6")
    assert QCEW_LEVELS["72"] == ("county", "domain")
    assert QCEW_LEVELS["73"] == ("county", "supersector")
    assert QCEW_LEVELS["75"] == ("county", "naics3")
    assert QCEW_LEVELS["96"] == ("state", "total")
    assert {area for area, _ in QCEW_LEVELS.values()} == {
        "national", "national_subtotal", "state", "county", "msa", "microsa", "csa"
    }  # fmt: skip
    assert [QCEW_LEVELS[f"7{industry}"][1] for industry in range(9)] == [
        "total", "total", "domain", "supersector", "sector", "naics3", "naics4", "naics5", "naics6"
    ]  # fmt: skip
