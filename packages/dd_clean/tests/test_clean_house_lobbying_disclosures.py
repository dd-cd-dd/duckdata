"""``dd-clean house build lobbying_disclosures``: each filing, and what it lists, once and typed."""

from collections.abc import Callable
from datetime import date
from typing import Final

import pytest

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]

HOUSE: Final = "house.lobbying_disclosures"


def found(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in the clean tables."""
    with open_lake() as con:
        return con.sql(sql.replace("from ", f"from lake.data.{HOUSE}.")).fetchall()


def built(sql: str) -> list[tuple[object, ...]]:
    """``found``, all of it built."""
    cli.app(["house", "build", "lobbying_disclosures"], result_action="return_value")
    return found(sql)


def test_the_last_filing_of_a_period_counts_though_its_file_is_broken(lake: Execute) -> None:
    assert built(
        "select house_document_id, filing_type_name, income_usd, is_latest, replaced_by_filing_id, "
        "client_senate_id, xml_error is null, signed_at::varchar "
        "from reports where report_year = 2026 order by house_document_id"
    ) == [
        (
            300000002,
            "3rd Quarter - Report",
            4e4,
            False,
            "2026_3rdQuarter/300000003",
            "12",
            True,
            "2026-10-19 16:05:06",
        ),
        (300000003, "3rd Quarter - Amendment", 5e4, True, None, "12", False, "2026-10-20 16:05:06"),
    ]


def test_a_half_year_is_a_period_beside_the_quarters(lake: Execute) -> None:
    assert built(
        "select report_period, report_quarter, period_start, period_end, filing_date, "
        "signed_at::varchar "
        "from reports where not is_amendment order by report_year"
    ) == [
        ("H1", None, date(2007, 1, 1), date(2007, 6, 30), date(2007, 8, 14), None),
        ("Q3", 3, date(2026, 7, 1), date(2026, 9, 30), date(2026, 10, 19), "2026-10-19 16:05:06"),
    ]


def test_a_blank_line_of_the_form_is_no_row(lake: Execute) -> None:
    assert built(
        "select lobbyist_no, lobbyist_name, covered_position from registration_lobbyists "
        "order by lobbyist_no"
    ) == [(1, "Ann Lee", "Aide, Sen. Doe"), (3, "Bo", None)]
    assert found("select issue_area_codes, issue_area_names from registrations") == [
        (["TAX", "HCR"], ["Taxation/Internal Revenue Code", "Health Issues"])
    ]
    assert found(
        "select activity_no, lobbyists, specific_issues, specific_issues_texts "
        "from activities order by all"
    ) == [
        (1, 1, "H.R. 1", []),
        (1, 1, "H.R. 1\n\nS. 2", ["H.R. 1", "S. 2"]),
        (2, 1, "H.R. 1", []),
    ]


def test_each_body_contacted_is_a_row(lake: Execute) -> None:
    assert built(
        "select split_part(filing_id, '/', 2)::int, entity_no, entity_code, entity_name, "
        "entity_name_as_published "
        "from activity_government_entities "
        "order by all"
    ) == [
        (200000001, 1, "2", "HOUSE OF REPRESENTATIVES", "U.S. HOUSE OF REPRESENTATIVES"),
        (200000001, 2, None, "Labor, and its regions", "Labor, and its regions"),
        (300000002, 1, "1", "SENATE", "U.S. SENATE"),
        (300000002, 2, "33", "Energy, Dept of", "Energy - Dept of"),
        (300000003, 1, "1", "SENATE", "U.S. SENATE"),
    ]


def test_what_is_typed_as_no_number_or_day_is_kept_as_text(lake: Execute) -> None:
    assert built(
        "select lobbyist_name, amount_usd, amount_text, contribution_date, contribution_date_text "
        "from contributions order by contribution_no"
    ) == [
        ("Ann B. Lee", 1000.0, "$1,000 .00", date(2026, 5, 1), "5-1-26"),
        ("Ann B. Lee", None, "50.00a", None, "5/1/2026a"),
    ]


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ("update {}.unreadable set content = '<a>'::blob", "300000003.xml"),
        ("update {}.archives set files = files + 1", "landings_whole"),
    ],
)
def test_filings_that_are_lost_leave_the_tables_as_they_were(
    lake: Execute, logs: list[str], change: str, says: str
) -> None:
    before = built("select filing_id, income_usd from reports order by all")
    lake(change.format(f"lake.raw.{HOUSE}"))
    with pytest.raises((SystemExit, ValueError)) as stopped:
        cli.app(["house", "build", "lobbying_disclosures"])
    assert says in "".join([*logs, str(stopped.value)])
    assert found("select filing_id, income_usd from reports order by all") == before


def test_a_contact_the_house_withholds_is_told_from_one_not_given(lake: Execute) -> None:
    contacts = (
        "select contact_phone, contact_email, absent_fields from reports "
        "where house_document_id = 300000002"
    )
    assert built(contacts) == [(None, "ann@smithlee.example", ["contact_phone"])]
    lake(
        "update lake.raw.house.lobbying_disclosures.reports set contact_email = null"
    )  # the only one there was
    assert built(contacts) == [(None, None, ["contact_phone", "contact_email"])]


def test_some_of_the_zips_are_built_alone(lake: Execute) -> None:
    lake("delete from lake.raw.house.lobbying_disclosures.archives where filename like 'LD/%'")
    assert built("select count(*) from contribution_reports") == [(2,)]
    assert found("select count(*) from reports") == [(0,)]


def test_a_zip_says_which_filings_it_has_lost(lake: Execute) -> None:
    assert built(
        "select source_file, files, repaired_files, lost_filing_ids from source_files "
        "where files is null or files > 1 order by all"
    ) == [
        ("LC/2026_MidYear_XML.zip", 3, 0, ["2026_MidYear/700000003"]),
        ("LC/2026_YearEnd_XML.zip", None, None, None),
        ("LD/2026_3rdQuarter_XML.zip", 3, 1, []),
    ]
