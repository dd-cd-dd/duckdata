"""``bioguide_ids``: a name of another dataset is a Member where ``name_keys`` has one that fits."""

from collections.abc import Callable
from datetime import date

import polars as pl
import pytest

from dd_clean._bioguide import PEOPLE, bioguide_ids
from dd_clean._polars import snapshot
from duckdata import open_lake

type Execute = Callable[[str], object]


def sought(last: str, first: str | None, state: str | None, day: date, least: int = 0) -> list[str]:
    """The ID of who has the name, if anyone: a surname will do."""
    people = pl.DataFrame([("1", last, first, None, state, day, least)], PEOPLE, orient="row")
    with open_lake("write") as con:
        found = bioguide_ids(con, "here", people, version=snapshot(con), after=70)
        return found["bioguide_id"].to_list()


@pytest.mark.usefixtures("name_keys")
@pytest.mark.parametrize(
    ("last", "first", "state", "day", "found"),
    [
        ("Dunn, MD, FACS", "Neal Patrick", "FL", date(2024, 5, 22), ["D000628"]),
        ("TOOMEY", "Patrick J", "PA", date(2015, 2, 10), ["T000461"]),
        ("Rogers", "Mike", None, date(2011, 10, 7), []),
        ("Rogers", "Mike", "MI", date(2011, 10, 7), ["R000572"]),
        ("Burton", "Dan", "IN", date(2013, 3, 1), ["B001149"]),
        ("Burton", "Dan", "IN", date(2013, 6, 1), []),
    ],
)
def test_a_name_is_the_one_person_who_sat_for_the_state_then(
    last: str, first: str, state: str | None, day: date, found: list[str]
) -> None:
    assert sought(last, first, state, day) == found


@pytest.mark.usefixtures("name_keys")
@pytest.mark.parametrize(
    ("first", "found"),
    [("S. F.", ["L000562"]), ("Steve", ["L000562"]), ("Setphen", ["L000562"]), ("Susan", [])],
)
def test_without_a_state_another_first_name_is_another_person(first: str, found: list[str]) -> None:
    assert sought("Lynch", first, None, date(2020, 1, 6), least=1) == found


@pytest.mark.usefixtures("name_keys")
def test_a_member_newer_than_the_lists_is_not_taken_for_a_namesake(logs: list[str]) -> None:
    assert sought("Dunn", "Ada", "FL", date(2027, 1, 4)) == []
    assert "1 of 1 rows name 1 who are not one person" in logs[-1]


@pytest.mark.usefixtures("lake")
def test_nobody_has_an_id_before_the_members_are_built(logs: list[str]) -> None:
    assert sought("Dunn", "Neal", "FL", date(2024, 5, 22)) == []
    assert "has not been built" in logs[-1]
