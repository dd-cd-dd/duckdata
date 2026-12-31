"""``dd-clean gleif build code_lists``: names to join by code, each list on its own."""

from collections.abc import Callable

import pytest

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]


def built(sql: str) -> list[tuple[object, ...]]:
    """``found``, all of it built."""
    cli.app(["gleif", "build", "code_lists"], result_action="return_value")
    return found(sql)


def found(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in ``lake.data.gleif.code_lists``."""
    with open_lake() as con:
        return con.sql(sql.replace("from ", "from lake.data.gleif.code_lists.")).fetchall()


def test_the_first_name_of_a_code_is_the_english_one(lake: Execute) -> None:
    assert built(
        "select legal_form_code, name, reason from legal_forms where name_no = 1 order by all"
    ) == [
        ("9999", None, "no separate legal form"),
        ("MVII", "Company limited by shares", None),
        ("XTIQ", "Corporation", None),
    ]


def test_a_region_has_each_name_once(lake: Execute) -> None:
    assert built("select name_no, name, language_code from regions order by name_no") == [
        (1, "New York", "en"),
        (2, "N.Y.", None),
        (3, "Nouvelle York", "fr"),
    ]


def test_a_register_of_two_countries_is_one_row(lake: Execute) -> None:
    assert built(
        "select name, country_codes, comments from registration_authorities order by name"
    ) == [("Sirene", ["FR", "BL"], []), (None, [], ["none"])]


def test_an_accreditation_is_a_row_of_its_issuer(lake: Execute) -> None:
    assert built(
        "select issuer_lei, country_code, accredited_as, accredited_for_funds "
        "from issuer_jurisdictions"
    ) == [("LOU", "US", "FULLY/PARTIALLY CORROBORATED", True)]


def test_issuers_and_their_accreditations_are_replaced_together(lake: Execute) -> None:
    both = "select issuer_lei from issuers union all select issuer_lei from issuer_jurisdictions"
    assert built(both) == [("LOU",), ("LOU",)]
    lake(
        "update lake.raw.gleif.code_lists.issuers set lei = 'NEW', "
        "jurisdictions = replace(jurisdictions::varchar, 'null', '\"2026\"')::json"
    )
    with pytest.raises(SystemExit, match=r"failed: code_lists\.issuers$"):
        cli.app(["gleif", "build", "code_lists"])
    assert found(both) == [("LOU",), ("LOU",)]


def test_a_role_of_a_form_not_listed_is_kept_and_reported(lake: Execute, logs: list[str]) -> None:
    assert built("select legal_form_code from roles order by all") == [("TTB4",), ("XTIQ",)]
    assert [line.endswith("not legal forms listed: TTB4") for line in logs] == [True]


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ("update {} set elf_status = 'GONE'", "GONE"),
        ("insert into {} from {} where elf_code = 'XTIQ'", "unique_key"),
    ],
)
def test_a_list_that_fails_keeps_its_rows_and_holds_back_no_other(
    lake: Execute, logs: list[str], change: str, says: str
) -> None:
    before = built("select * from legal_forms order by all")
    lake("delete from lake.data.gleif.code_lists.countries")
    lake(change.replace("{}", "lake.raw.gleif.code_lists.legal_forms"))
    logs.clear()
    with pytest.raises(SystemExit, match=r"^1 of 7 tables failed: code_lists\.legal_forms$"):
        cli.app(["gleif", "build", "code_lists"])
    assert says in logs[0]
    assert found("select * from legal_forms order by all") == before
    assert found("select * from countries")
