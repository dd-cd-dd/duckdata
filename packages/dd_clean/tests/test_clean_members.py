"""``house.members`` and ``senate.members``: who a person is, found by name, and when they sat."""

from collections.abc import Callable
from datetime import date

import pytest

from dd_clean import cli
from dd_clean._polars import CheckError
from dd_clean.house import members
from duckdata import open_lake

type Execute = Callable[[str], object]


def _built(source: str, sql: str) -> list[tuple[object, ...]]:
    cli.app([source, "build", "members"], result_action="return_value")
    with open_lake() as con:
        return con.sql(sql).fetchall()


def test_a_biography_gets_the_id_of_who_sat_for_the_state_then(lake: Execute) -> None:
    assert _built(
        "house",
        "select last_name, bioguide_id, born_date, died_date "
        "from lake.data.house.members.biographies order by 1",
    ) == [
        ("ADAMS", None, date(1850, 5, 1), date(1902, 6, 2)),
        ("BISHOP", "B000490", date(1947, 2, 4), None),
    ]


def test_a_member_is_found_by_surname_state_and_day(lake: Execute) -> None:
    found = """
    select bioguide_id from lake.data.house.members.name_keys
    where last_name_key = '{}' and state = '{}' and date '{}' >= valid_from
        and date '{}' < valid_to
    """
    day = "2025-02-01"
    assert _built("house", found.format("grijalva", "AZ", day, day)) == [("G000551",)]
    with open_lake() as con:
        day = "2025-12-01"
        late = con.sql(found.format("grijalva", "AZ", day, day)).fetchall()
        votes = con.sql(
            "select bioguide_id, bioguide_id_from from lake.data.house.members.roll_call_votes"
        ).fetchall()
    assert late == [("G000606",)]
    assert votes == [("B000490", "name")]


def test_a_new_congress_without_committees_or_vacancies_builds(lake: Execute) -> None:
    lake("""
    delete from lake.raw.house.members.committees;
    delete from lake.raw.house.members.subcommittees;
    delete from lake.raw.house.members.committee_assignments;
    update lake.raw.house.members.member_files set congress_num = '120',
        publish_date = 'January  6, 2027' where filename = 'MemberData.xml';
    delete from lake.raw.house.members.members where statedistrict <> 'GA02';
    update lake.raw.house.members.members set sworn_date = '', sworn_date_text = '';
    """)
    assert _built(
        "house",
        "select congress, is_current from lake.data.house.members.terms "
        "where bioguide_id = 'B000490' and congress > 118 order by 1",
    ) == [(119, False), (120, True)]


def test_a_roll_call_that_does_not_add_up_leaves_the_tables_as_they_were(lake: Execute) -> None:
    lake("update lake.raw.house.members.roll_calls set yea_total = '2'")
    with open_lake("write") as con:
        with pytest.raises(CheckError, match="votes_add_up"):
            members.build(con)
        assert con.sql("from lake.data.house.members.persons").fetchall() == []


def test_the_senates_list_of_service_gets_ids_from_its_other_pages(lake: Execute) -> None:
    assert _built(
        "senate",
        "select last_name, bioguide_id, start_date, end_date, is_serving "
        "from lake.data.senate.members.service_periods order by service_no",
    ) == [
        ("Grayson", "G000403", date(1789, 3, 4), date(1790, 3, 12), False),
        ("Stewart", "S000922", date(1864, 2, 1), date(1875, 3, 3), False),
        ("Rockefeller", "R000361", date(1985, 1, 15), date(2015, 1, 3), False),
        ("Reed", "R000122", date(1997, 1, 7), None, True),
    ]


def test_a_committee_may_name_who_has_left_the_lists_and_who_is_not_yet_in_them(
    lake: Execute,
) -> None:
    lake("""
    insert into lake.raw.senate.members.committee_members by name
        select * replace (2 as row_no, 'Sam' as first, 'Newman' as last)
        from lake.raw.senate.members.committee_members
        union all select * replace (3 as row_no, 'Will M.' as first, 'Stewart' as last,
            'NV' as state, date '1875-04-01' as dd_effective_date)
        from lake.raw.senate.members.committee_members;
    """)
    assert _built(
        "senate",
        "select last_name, bioguide_id from lake.data.senate.members.committee_assignments "
        "order by list_position",
    ) == [("Reed", "R000122"), ("Newman", None), ("Stewart", "S000922")]


def test_the_senates_system_may_have_a_seat_before_the_committee_has(lake: Execute) -> None:
    lake("""
    insert into lake.raw.senate.members.senators_lis_committees by name
        select * replace (2 as row_no, 'SLIN00' as code, 'Intelligence' as name)
        from lake.raw.senate.members.senators_lis_committees
    """)
    assert _built(
        "senate",
        "select position, lis_position, list_position, in_committee_list "
        "from lake.data.senate.members.committee_assignments order by committee_code",
    ) == [(None, "Ranking", None, False), ("Ranking", "Ranking", 1, True)]
