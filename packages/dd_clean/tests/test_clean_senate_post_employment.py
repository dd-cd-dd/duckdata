"""``dd-clean senate build post_employment``: one row for a person, however many reports."""

from collections.abc import Callable
from datetime import date

import pytest

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]


def built(sql: str) -> list[tuple[object, ...]]:
    cli.app(["senate", "build", "post_employment"], result_action="return_value")
    return found(sql)


def found(sql: str) -> list[tuple[object, ...]]:
    with open_lake() as con:
        return con.sql(sql.replace("from ", "from lake.data.senate.post_employment.")).fetchall()


def test_reports_that_repeat_a_person_are_one_row(lake: Execute) -> None:
    assert built(
        "select person_name, person_kind, source_filename from notifications order by last_name_key"
    ) == [
        ("JANE Q DOE", "officer or employee", "report2026.xml"),
        ("Rey Anthony Lastre", "officer or employee", "report2026.xml"),
        ("Ann B Roe Jr.", "officer or employee", "2025/report2025.xml"),
        ("Marco Rubio", "member", "2025/report2025.xml"),
    ]


@pytest.mark.usefixtures("name_keys")
def test_a_senator_and_the_senator_of_an_office_have_their_ids() -> None:
    assert built(
        "select bioguide_id, office_member_bioguide_id from notifications order by last_name_key"
    ) == [(None, None), (None, "M001244"), (None, None), ("R000595", "R000595")]


def test_a_later_report_corrects_the_day_of_an_earlier(lake: Execute) -> None:
    assert built(
        "select filename, begin_date, is_source, is_corrected from report_entries "
        "where last_name = 'Lastre' order by filename"
    ) == [
        ("report2025.xml", date(2026, 1, 30), False, True),
        ("report2026.xml", date(2026, 2, 2), True, False),
    ]


def test_an_end_that_is_no_day_is_kept_as_text(lake: Execute) -> None:
    assert built(
        "select restriction_end_date, eligibility_date, is_in_force, end_date_as_published "
        "from notifications where office_state = 'OR'"
    ) == [(None, None, None, "02/29/2026")]


def test_two_years_to_an_end_that_is_no_day_are_a_senators(lake: Execute) -> None:
    lake(
        "update lake.raw.senate.post_employment.separations set end_date = '02/30/2027' "
        "where last ilike 'rubio'"
    )
    assert built(
        "select person_kind, eligibility_date from notifications where first_name = 'Marco'"
    ) == [("member", None)]


def test_a_senator_may_be_listed_under_another_office(lake: Execute) -> None:
    lake(
        "update lake.raw.senate.post_employment.separations set office_name = 'EXECUTIVE OFFICE' "
        "where last ilike 'rubio'"
    )
    assert built(
        "select person_kind, member_known_by, office_kind from notifications "
        "where first_name = 'Marco'"
    ) == [("member", "two years", "administration")]


def test_a_mark_has_the_note_of_its_page(lake: Execute) -> None:
    assert built("select filename, mark_note from report_entries where mark = '*'") == [
        ("2025/report2025.xml", "Not required by statute.")
    ]


def test_a_dead_link_has_no_page(lake: Execute) -> None:
    assert built("select filename from reports where not is_served") == [("report2014.xml",)]


def test_a_page_has_the_text_it_shows(lake: Execute) -> None:
    assert built("select page_text from web_pages where page_kind = 'front page'") == [
        ("Post Employment\nDoe, JANE Q | R&D\n* Note",)
    ]


def test_a_report_short_of_people_replaces_nothing(lake: Execute) -> None:
    ids = "select notification_id from notifications order by all"
    rows = built(ids)
    lake(
        "delete from lake.raw.senate.post_employment.separations "
        "where filename = 'report2026.xml' and row_no = 2"
    )
    with pytest.raises(SystemExit):
        cli.app(["senate", "build", "post_employment"])
    assert found(ids) == rows
