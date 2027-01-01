"""``dd-clean senate build gift_travel``: every filing ever listed, and its PDF."""

from collections.abc import Callable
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
        ("2023/second", True, 12, 2, 2),
        ("2023/clerk", True, 12, 1, 2),
        ("2023/member", True, 12, 1, 2),
    ]


@pytest.mark.usefixtures("lake")
def test_filings_of_one_trip_are_numbered_in_the_order_of_receipt() -> None:
    assert built(
        "select document_id, trip_filing_no, trip_filing_count from filings "
        "order by date_received, document_id"
    ) == [
        ("2023/first", 1, 2),
        ("2023/second", 2, 2),
        ("2023/clerk", 1, 1),
        ("2023/member", 1, 1),
    ]


@pytest.mark.usefixtures("lake")
def test_a_filing_names_its_senator_and_leads_to_its_pages() -> None:
    assert built(
        "select filer_role, senator_bioguide_id, pdf_held, text_status, page_no, page_text "
        "from filings left join documents using (document_id) left join pages using (document_id) "
        "order by date_received, document_id, page_no"
    ) == [
        ("employee", "B001320", True, "none", 1, ""),
        ("employee", "B001320", True, "none", 2, ""),
        ("employee", "B001320", False, None, None, None),
        ("employee", None, False, None, None, None),
        ("member", "B001305", True, "text", 1, "Paris"),
        ("member", "B001305", True, "text", 2, "\n".join(RE_3)),
    ]


@pytest.mark.usefixtures("lake")
def test_a_pdf_says_whether_a_form_of_it_has_text() -> None:
    assert built(
        "select document_id, parse_status, form_page_nos, text_page_nos from trip_documents "
        "order by document_id"
    ) == [
        ("2023/first", "unparsed_scan", [], []),
        ("2023/member", "unparsed_form", [2], [1, 2]),
    ]


@pytest.mark.parametrize(
    ("change", "check"),
    [
        ("office_name = 'NEW, ANN' where last_name = 'DOE'", "offices_known"),
        ("report_title = 'Family Travel'", "titles_known"),
        ("last_name = 'ROE' where last_name = 'BUDD'", "members_in_their_own_office"),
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
