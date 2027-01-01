"""``dd-clean house build post_employment``: who left the House, and until when."""

from collections.abc import Callable
from datetime import date

import pytest

from dd_clean import cli
from dd_clean._polars import CheckError
from dd_clean._post_employment import Office, Person, given_name_key, house_office
from dd_clean.house.post_employment import build, person
from duckdata import open_lake

type Execute = Callable[[str], object]


def built(columns: str) -> list[tuple[object, ...]]:
    cli.app(["house", "build", "post_employment"], result_action="return_value")
    return found(columns)


def found(columns: str) -> list[tuple[object, ...]]:
    with open_lake() as con:
        return con.sql(
            f"select {columns} from lake.data.house.post_employment.notifications "  # noqa: S608
            "order by source_row_no"
        ).fetchall()


def test_a_member_has_the_title_or_an_office_of_the_same_name(lake: Execute) -> None:
    assert built("person_name, person_kind, member_known_by") == [
        ("GEORGE MILLER", "member", "own office"),
        ("GEORGE MILLER", "member", "title"),
        ("FRANCIS M LYNCH", "officer or employee", None),
        ("John J. Duncan Jr.", "member", "title"),
        ("DAN BURTON", "member", "own office"),
        ("Jane Doe", "officer or employee", None),
    ]


@pytest.mark.usefixtures("name_keys")
def test_a_member_and_the_member_of_an_office_have_their_ids() -> None:
    assert built("bioguide_id, office_member_bioguide_id") == [
        *[("M000725", "M000725")] * 2,
        (None, "L000562"),
        (None, None),
        ("B001149", "B001149"),
        (None, None),
    ]


def test_a_member_listed_twice_points_to_the_later_row(lake: Execute) -> None:
    rows = built("notification_id, repeats_notification_id")
    assert [again for _, again in rows] == [rows[1][0], *[None] * 5]


def test_a_restriction_ends_the_day_before_the_person_may_lobby(lake: Execute) -> None:
    assert built(
        "restriction_start_date, restriction_end_date, eligibility_date, restriction_days, "
        "is_in_force"
    )[3::2] == [
        (date(2019, 1, 4), date(2020, 1, 2), date(2020, 1, 3), 365, False),
        (date(2026, 10, 1), date(2027, 9, 29), date(2027, 9, 30), 365, True),
    ]


def test_a_name_without_its_comma_is_kept_whole(lake: Execute) -> None:
    for raw in ("notifications_txt", "notifications_xml"):
        lake(
            f"update lake.raw.house.post_employment.{raw} "  # noqa: S608
            "set employee_name = 'Jane Doe' where row_no = 6"
        )
    assert built("person_name, first_name, first_name_key, last_name")[5] == (
        "Jane Doe",
        None,
        None,
        "Jane Doe",
    )


def test_two_years_are_refused_in_the_house(lake: Execute) -> None:
    for raw in ("notifications_txt", "notifications_xml"):
        lake(
            f"update lake.raw.house.post_employment.{raw} "  # noqa: S608
            "set lobbying_eligibility_date = '09/30/2028' where row_no = 6"
        )
    with pytest.raises(CheckError, match="a_year_or_two"), open_lake("write") as con:
        build(con)


def test_a_text_that_differs_from_the_xml_replaces_nothing(lake: Execute) -> None:
    rows = built("notification_id")
    lake(
        "update lake.raw.house.post_employment.notifications_xml "
        "set office_name = 'TEST' where row_no = 6"
    )
    with pytest.raises(SystemExit):
        cli.app(["house", "build", "post_employment"])
    assert found("notification_id") == rows


@pytest.mark.parametrize(
    ("name", "parts"),
    [
        ("DOE, JR.,JOHN, Q", Person("JOHN", "Q", "DOE", "JR.", None)),
        ("FREDERICK R.,HILL", Person("FREDERICK", "R.", "HILL", None, None)),
        ("Roe,MiaB.", Person("Mia", "B.", "Roe", None, None)),
        ("The Honorable Mia Roe", Person(None, None, "Mia Roe", None, None)),
    ],
)
def test_a_name_is_read_in_parts(name: str, parts: Person) -> None:
    assert person(name) == parts


@pytest.mark.parametrize(
    ("name", "office"),
    [
        ("COMM ON EDU AND WORKFORCE", Office("committee", "ED00", "Education and Workforce")),
        ("LA-06", Office("member", state="LA", district=6)),
        (
            "116TH MINORITY FLOOR LEADER",
            Office("leadership", leadership_office="Minority Leader"),
        ),
        ("OFFICE OF SOMETHING NEW", Office("unclassified")),
    ],
)
def test_an_office_is_read_from_its_name(name: str, office: Office) -> None:
    assert house_office(name) == office


def test_a_member_has_one_first_name_key_however_written() -> None:
    written = ("K. MICHAEL", "MICHAEL K.", 'MICHAEL "MIKE" K.', "MICHAEL (MIKE)")
    assert {given_name_key(name) for name in written} == {"michael"}
