"""``dd-clean senate build gift_travel``: every filing ever listed, and its PDF."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Final

import pytest
from seed_senate_gift_travel import RE_3

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]

RAW: Final = "lake.raw.senate.gift_travel.filings"


def built(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in the clean tables once they are built."""
    cli.app(["senate", "build", "gift_travel"], result_action="return_value")
    with open_lake() as con:
        con.execute("use lake.data.senate.gift_travel")
        return con.sql(sql).fetchall()


@pytest.mark.usefixtures("lake")
def test_a_filing_is_as_last_listed_even_once_the_senate_has_dropped_it() -> None:
    assert built(
        "select document_id, in_index, page_count, index_version_count, day(dd_sourced_at) "
        "from filings order by date_received, document_id"
    ) == [
        ("2023/first", False, 11, 1, 1),
        ("2023/next", True, 12, 1, 2),
        ("2023/second", True, 12, 2, 2),
        ("2023/clerk", True, 12, 1, 2),
        ("2023/member", True, 12, 1, 2),
    ]


@pytest.mark.usefixtures("lake")
def test_filings_of_overlapping_dates_are_one_trip_and_those_that_only_meet_are_two() -> None:
    assert built(
        "select document_id, trip_id, trip_filing_no, trip_filing_count from filings "
        "order by date_received, document_id"
    ) == [
        ("2023/first", "2023/first", 1, 2),
        ("2023/next", "2023/next", 1, 1),
        ("2023/second", "2023/first", 2, 2),
        ("2023/clerk", "2023/clerk", 1, 1),
        ("2023/member", "2023/member", 1, 1),
    ]


def test_an_amendment_known_by_its_cover_comes_after_a_filing_of_the_same_day(
    lake: Execute, monkeypatch: pytest.MonkeyPatch
) -> None:
    lake(f"update {RAW} set date_received = '2023-01-03' where document_id = '2023/first'")  # noqa: S608
    module = "dd_clean.senate.gift_travel"
    monkeypatch.setattr(f"{module}.FIRST_PAGES_READ", datetime(2027, 1, 2, tzinfo=UTC))
    monkeypatch.setattr(f"{module}.AMENDMENT_COVERS", frozenset({"2023/first"}))
    assert built(
        "select document_id, opens_with_amendment_cover, trip_filing_no from filings "
        "where trip_filing_count = 2 or filer_role = 'member' order by document_id"
    ) == [("2023/first", True, 2), ("2023/member", False, 1), ("2023/second", None, 1)]


@pytest.mark.usefixtures("name_keys")
def test_a_filing_names_its_senator_and_leads_to_its_pages() -> None:
    assert built(
        "select filer_role, member_bioguide_id, pdf_held, text_status, page_no, page_text "
        "from filings left join documents using (document_id) left join pages using (document_id) "
        "order by date_received, document_id, page_no"
    ) == [
        ("employee", "B001320", True, "none", 1, ""),
        ("employee", "B001320", True, "none", 2, ""),
        ("employee", "B001320", False, None, None, None),
        ("employee", "B001320", False, None, None, None),
        ("employee", None, False, None, None, None),
        ("member", "B001305", True, "text", 1, "Paris"),
        ("member", "B001305", True, "text", 2, "\n".join(RE_3)),
    ]


def test_an_office_nobody_knows_yet_has_no_id_and_is_named(
    name_keys: Execute, logs: list[str]
) -> None:
    name_keys(f"update {RAW} set office_name = 'NEW, ANN'")  # noqa: S608
    assert built("select distinct member_last_name, member_bioguide_id from filings") == [
        ("NEW", None)
    ]
    assert any("NEW, ANN" in line for line in logs)


@pytest.mark.usefixtures("lake")
def test_a_pdf_says_whether_a_form_of_it_has_text() -> None:
    assert built(
        "select document_id, parse_status, form_page_nos, text_page_nos from trip_documents "
        "order by document_id"
    ) == [
        ("2023/first", "unparsed_scan", [], []),
        ("2023/member", "unparsed_layout", [2], [1, 2]),
    ]


@pytest.mark.usefixtures("lake")
def test_a_pdf_with_text_but_no_known_form_is_not_called_a_scan(
    monkeypatch: pytest.MonkeyPatch, logs: list[str]
) -> None:
    monkeypatch.setattr("dd_clean.senate.gift_travel.FORM_TITLES", "RE-9")
    assert built(
        "select document_id, form_page_nos from trip_documents "
        "where parse_status = 'unparsed_layout'"
    ) == [("2023/member", [])]
    assert any("1 PDFs have a form with text to parse" in line for line in logs)


@pytest.mark.parametrize(
    ("change", "check"),
    [
        ("report_title = 'Family Travel'", "titles_known"),
        ("document_id = '2023/one'", "unique_key"),
        ("document_id = '2023/one' where document_id = '2023/member'", "documents_listed"),
    ],
)
def test_an_index_that_says_something_new_is_refused(
    lake: Execute, logs: list[str], change: str, check: str
) -> None:
    lake(f"update {RAW} set {change}")  # noqa: S608
    with pytest.raises(SystemExit, match=r"failed: gift_travel$"):
        cli.app(["senate", "build", "gift_travel"])
    assert f"failed check {check}" in logs[-1]
