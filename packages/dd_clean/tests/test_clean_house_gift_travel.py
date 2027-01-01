"""``dd-clean house build gift_travel``: every filing ever listed, where it went, and its PDF."""

from collections.abc import Callable
from typing import Final

import pytest

from dd_clean import cli
from dd_clean.house import gift_travel
from dd_clean.house._places import place
from dd_clean.house._trip_forms import amounts
from duckdata import open_lake

type Execute = Callable[[str], object]

INDEX: Final = "lake.raw.house.gift_travel.yearly_index"
SEARCH: Final = "lake.raw.house.gift_travel.search_results"


def built(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in the clean tables once they are built."""
    cli.app(["house", "build", "gift_travel"], result_action="return_value")
    with open_lake() as con:
        con.execute("use lake.data.house.gift_travel")
        return con.sql(sql).fetchall()


@pytest.mark.usefixtures("name_keys")
def test_a_filing_dropped_or_withdrawn_keeps_what_was_last_said_of_it() -> None:
    assert built(
        "select document_id, in_index, in_search, is_withdrawn, filing_year, filer_name, "
        "member_name, member_bioguide_id, state_district, day(dd_sourced_at) "
        "from filings order by document_id"
    ) == [
        ("500000001", True, False, True, 2019, "Ann Lee", "Kemp, Eva", None, "GA05", 2),
        (
            "500000002",
            False,
            False,
            False,
            2020,
            "Taylor Nkollo",
            "Lewis, John",
            "L000287",
            "GA05",
            1,
        ),
        (
            "600000001",
            True,
            True,
            False,
            2020,
            "Taylor Nkollo",
            "Lewis, John",
            "L000287",
            "GA05",
            2,
        ),
        (
            "600000002",
            True,
            True,
            False,
            2020,
            "Taylor Nkollo",
            "Lewis, John",
            "L000287",
            "GA05",
            2,
        ),
    ]


@pytest.mark.usefixtures("lake")
def test_filings_of_one_trip_are_numbered_the_amended_last() -> None:
    assert built(
        "select document_id, is_amendment, trip_filing_no, trip_filing_count from filings "
        "order by document_id"
    ) == [
        ("500000001", False, None, None),
        ("500000002", False, 1, 3),
        ("600000001", False, 2, 3),
        ("600000002", True, 3, 3),
    ]


@pytest.mark.usefixtures("lake")
def test_a_destination_has_a_row_whichever_way_the_filing_was_listed() -> None:
    assert built(
        "select document_id, destination, country, us_state_code from destinations "
        "where document_id in ('500000001', '600000001') order by document_id, destination_no"
    ) == [
        ("500000001", "Queenstown, MD", "United States", "MD"),
        ("500000001", "Tokyo, Japan", "Japan", None),
        ("600000001", "Tokyo, Japan", "Japan", None),
        ("600000001", "Queenstown, MD", "United States", "MD"),
    ]


@pytest.mark.usefixtures("lake")
def test_a_filing_leads_to_its_sponsors_and_its_pages() -> None:
    assert built(
        "select sponsor, sponsor_lines, pdf_held, text_status, page_no, left(page_text, 7) "
        "from filings left join documents using (document_id) left join pages using (document_id) "
        "where document_id >= '6' and coalesce(page_no, 1) = 1 order by document_id"
    ) == [
        (
            "Aspen Institute Democracy Fund",
            ["Aspen Institute", "Democracy Fund"],
            *((True, "text", 1, "SPONSOR") if first else (False, None, None, None)),
        )
        for first in (True, False)
    ]


@pytest.mark.usefixtures("lake")
def test_a_form_is_read_by_where_its_answers_stand() -> None:
    assert built(
        "select document_id, form_version, sponsors, destination, departure_date::varchar, "
        "return_date::varchar, travelers, unread_answers from sponsor_forms"
    ) == [
        ("600000001", "3/2021", "Aspen Institute", "Queenstown, MD", "2019-12-13", "2019-12-15",
         "Taylor Nkollo", ["expenses", "signed_date"])
    ]  # fmt: skip


@pytest.mark.usefixtures("lake")
def test_the_traveler_and_the_committee_tell_of_the_same_trip() -> None:
    assert built(
        "select traveler_name, f.destination, a.destination, f.sponsors, a.sponsors, "
        "f.return_date::varchar, a.return_date::varchar, addressee, conditions "
        "from traveler_forms f join trip_approvals a using (document_id)"
    ) == [
        ("Taylor Nkollo", "Queenstown, MD", "Queenstown, Maryland", "Aspen Institute",
         "Aspen Institute", "2019-12-15", "2019-12-15", "Mr. Taylor Nkollo",
         "We note that you will pay for a day.")
    ]  # fmt: skip


@pytest.mark.usefixtures("lake")
def test_what_a_sponsor_paid_has_a_row_per_amount_without_the_total() -> None:
    assert built(
        "select expense_type, item_no, amount_status, amount_usd, description from trip_expenses "
        "order by all"
    ) == [
        ("lodging", 1, "stated", 300.5, None),
        ("meals", 1, "none", None, None),
        ("other", 1, "unread", None, None),
        ("transportation", 1, "stated", 67.0, "train"),
        ("transportation", 2, "stated", 89.0, "bus"),
    ]


@pytest.mark.usefixtures("lake")
def test_every_pdf_says_how_far_its_forms_were_read() -> None:
    assert built(
        "select document_id, parse_status, traveler_form_status, sponsor_form_status, "
        "sponsor_form_page_no from trip_documents order by document_id"
    ) == [
        ("500000002", "unparsed_scan", None, None, None),
        ("600000001", "parsed_with_gaps", "parsed", "parsed_with_gaps", 1),
    ]


@pytest.mark.parametrize(
    ("cell", "read"),
    [
        ("1500", [(1500, None)]),
        ("$735 ($245/night)", [(735, "$245/night")]),
        ("$2,099 (flights)\n$228 (taxis)", [(2099, "flights"), (228, "taxis")]),
        ("Taxi - $40.00\nFlight - $207.81", [(40, "Taxi"), (207.81, "Flight")]),
        ("$250.00\n100 fee - $150.00 bus", [(100, "fee"), (150, "bus")]),
        ("239.00 Train\nGround $133.12\ntotal 372.12", [(239, "Train"), (133.12, "Ground")]),
        ("See Attachment 2", [(None, None)]),
        ("$1,502.98 total = $963.10 airfare $106.06 taxi", [(None, None)]),
    ],
)
def test_a_cell_gives_its_amounts_or_none(
    cell: str, read: list[tuple[float | None, str | None]]
) -> None:
    assert amounts(cell)[1] == read


@pytest.mark.parametrize(
    ("destination", "names"),
    [
        ("Cambridge. MD", ("United States", "MD")),
        ("Fargo, ND,", ("United States", "ND")),
        ("Austin, Texas", ("United States", "TX")),
        ("Juba, South Sudan", ("South Sudan", None)),
        ("London, UK", ("United Kingdom", None)),
        ("Tbilisi, Georgia", ("Georgia", None)),
        ("Atlanta, Georgia", (None, None)),
        ("Japan and South Korea", (None, None)),
        ("London UK, Dublin Ireland", (None, None)),
        ("Tel Aviv", (None, None)),
    ],
)
def test_a_place_is_where_its_own_words_say(
    destination: str, names: tuple[str | None, str | None]
) -> None:
    assert place(destination) == names


@pytest.mark.parametrize(
    ("change", "check"),
    [
        (f"{SEARCH} set filer_name = 'Bo Ek' where doc_id = '600000001'", "lists_agree"),
        (f"{INDEX} set state = 'XX' where state <> ''", "codes_known"),
        (f"{INDEX} set departure_date = '1/1/2019' where row_no = 1", "one_row_per_destination"),
        (f"{SEARCH} set doc_id = '700000001' where doc_id = '500000002'", "documents_listed"),
    ],
)
def test_lists_that_say_something_new_are_refused(
    lake: Execute, logs: list[str], monkeypatch: pytest.MonkeyPatch, change: str, check: str
) -> None:
    monkeypatch.setattr(gift_travel, "GAP", 0)
    lake(f"update {change}")
    with pytest.raises(SystemExit, match=r"failed: gift_travel$"):
        cli.app(["house", "build", "gift_travel"])
    assert f"failed check {check}" in logs[-1]
