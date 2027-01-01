"""``dd-clean senate build lobbying_disclosures``: each filing and what it lists, once, typed."""

from collections.abc import Callable
from datetime import date
from typing import Final

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]

SENATE: Final = "senate.lobbying_disclosures"


def found(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in the clean tables."""
    with open_lake() as con:
        return con.sql(sql.replace("from ", f"from lake.data.{SENATE}.")).fetchall()


def built(sql: str) -> list[tuple[object, ...]]:
    """``found``, all of it built."""
    cli.app(["senate", "build", "lobbying_disclosures"], result_action="return_value")
    return found(sql)


def test_the_last_filing_of_a_period_counts(lake: Execute) -> None:
    assert built(
        "select right(filing_uuid, 1), income_usd, is_amendment, posted_at::varchar, is_latest, "
        "right(replaced_by_filing_uuid, 1) from filings where report_year = 2026 order by 1"
    ) == [
        ("1", None, False, "2026-07-01 09:00:00", True, None),
        ("2", 4e4, False, "2026-10-19 16:05:06", False, "3"),
        ("3", 5e4, True, "2026-10-20 16:05:06", True, None),
    ]


def test_an_impossible_day_is_null_beside_its_text_and_leaves_the_order_open(lake: Execute) -> None:
    assert built(
        "select right(filing_uuid, 1), filing_date, left(posted_at_text, 10), is_latest, "
        "is_version_order_known from filings where report_year = 1999 order by 1"
    ) == [
        ("4", None, "1905-06-24", False, False),
        ("5", date(2000, 2, 14), "2000-02-14", True, False),
    ]


def test_who_is_named_by_a_filing_alone_is_in_the_directories(lake: Execute) -> None:
    assert built(
        "select registrant_id, registrant_house_id, registrant_name, is_in_list "
        "from registrants order by 1"
    ) == [(101, "03001", "SMITH & LEE LLP", True), (102, None, "OLD GUILD", False)]
    assert found(
        "select client_id, client_senate_id, effective_date, effective_date_text, unlisted_date "
        "from clients order by 1"
    ) == [
        (201, "12", None, "1899-12-30", date(2026, 10, 21)),
        (202, None, None, None, None),
    ]


def test_coverage_says_what_is_whole(lake: Execute) -> None:
    assert built(
        "select report_year, is_complete, records_stated, records_here "
        "from coverage where endpoint = 'filings' and report_year in (1999, 2026) order by 1"
    ) == [(1999, False, None, 2), (2026, True, 4, 3)]


def test_a_part_read_to_its_end_with_a_record_missing_is_not_whole(lake: Execute) -> None:
    lake(f"update lake.raw.{SENATE}.listings set records = 3")  # noqa: S608
    assert built(
        "select is_complete, records_missing from coverage where part = 'filings_2026'"
    ) == [(False, 1)]


def test_a_crawl_that_has_only_landed_the_codes_builds(lake: Execute) -> None:
    for leaf in ("filings", "contributions", "registrants", "clients", "lobbyists", "listings"):
        lake(f"delete from lake.raw.{SENATE}.{leaf}")  # noqa: S608
    assert built("select bool_or(is_complete), sum(records_here) from coverage") == [(False, 0)]


def test_a_type_that_its_letters_do_not_say_is_warned_of(lake: Execute, logs: list[str]) -> None:
    lake(f"update lake.raw.{SENATE}.filings set filing_type_display = 'Recall'")  # noqa: S608
    assert built("select distinct filing_type_name from filings") == [("Recall",)]
    assert "do not say what its name does" in "".join(logs)
