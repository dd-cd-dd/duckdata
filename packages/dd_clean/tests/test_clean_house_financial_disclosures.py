"""``dd-clean house build financial_disclosures``: three lists of filings and their PDFs as one."""

from collections.abc import Callable
from datetime import date
from typing import Final

import pytest

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]

RAW: Final = "lake.raw.house.financial_disclosures"


def built(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in the clean tables once they are built."""
    cli.app(["house", "build", "financial_disclosures"], result_action="return_value")
    with open_lake() as con:
        con.execute("use lake.data.house.financial_disclosures")
        return con.sql(sql).fetchall()


def test_a_filing_is_one_row_whichever_lists_name_it(lake: Execute) -> None:
    assert built(
        "select doc_id, filing_type_code, is_amendment, filing_date, filer_role, "
        "index_rows, member_search_rows, candidate_search_rows from filings order by document_id"
    ) == [
        ("8135597", "O", False, date(2008, 5, 15), "member", 2, 1, 0),
        ("10000001", "C", False, date(2024, 7, 1), "candidate", 1, 0, 1),
        ("8000", "W", False, None, None, 1, 0, 0),
        ("8200001", "P", True, None, "former_member", 0, 1, 0),
        ("20000001", "P", None, date(2024, 6, 1), "member", 1, 1, 0),
    ]


def test_a_filing_only_a_search_names_has_its_name_and_seat_read_there(lake: Execute) -> None:
    assert built(
        "select name_prefix, first_name, last_name, name_suffix, state_name, district, "
        "state_district, filing_year_start, filing_year_end from filings where index_rows = 0"
    ) == [("HONORABLE", "JO B.", "DOE", "JR.", "California", 48, "CA48", 2012, 2013)]


def test_a_filing_says_whether_its_pdf_is_held(lake: Execute) -> None:
    lake(
        f"insert into {RAW}.documents_missing select 'financial-pdfs/2024/8000', '', 404, "  # noqa: S608
        f"dd_effective_date, dd_as_at_date, dd_sourced_at from {RAW}.asset_type_codes"
    )
    assert built(
        "select doc_id, pdf_status, pdf_missing_status, text_status, page_text "
        "from filings left join documents using (document_id) left join pages using (document_id) "
        "order by document_id"
    ) == [
        ("8135597", "not_fetched", None, None, None),
        ("10000001", "not_fetched", None, None, None),
        ("8000", "missing", 404, None, None),
        ("8200001", "held", None, "none", ""),
        ("20000001", "held", None, "text", "Apple [ST]"),
    ]


def test_an_undated_filing_was_there_by_the_day_its_pdf_was_made(lake: Execute) -> None:
    days = " union all ".join(
        f"select dd_effective_date from {name} where document_id = 'ptr-pdfs/2013/8200001'"  # noqa: S608
        for name in ("filings", "documents", "pages")
    )
    assert built(days) == [(date(2013, 3, 20),)] * 3


@pytest.mark.parametrize(
    ("change", "check"),
    [
        ("yearly_index set last = 'ROE' where row_no = 1", "unique_key"),
        ("candidate_search set filing = 'Gift Waiver'", "types_known"),
        ("yearly_index set state_dst = 'ZZ01' where row_no = 5", "offices_known"),
        ("member_search set name = 'Roe' where row_no = 3", "names_parsed"),
        ("member_search set filing_year = 'soon' where row_no = 1", "years_read"),
    ],
)
def test_a_list_that_says_something_new_is_refused(
    lake: Execute, logs: list[str], change: str, check: str
) -> None:
    lake(f"update {RAW}.{change}")
    with pytest.raises(SystemExit, match=r"failed: financial_disclosures$"):
        cli.app(["house", "build", "financial_disclosures"])
    assert f"failed check {check}" in logs[-1]
