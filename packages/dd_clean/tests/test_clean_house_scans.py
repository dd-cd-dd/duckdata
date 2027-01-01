"""``dd-clean house build`` of the two datasets of GPO's scans: what has landed, and what it is."""

from collections.abc import Callable
from datetime import date

import pytest
from seed_house_disbursement_scans import LETTER, PRINT, VOLUME

from dd_clean import cli
from dd_clean._polars import CheckError
from dd_clean.house._govinfo_scans import Period, period
from dd_clean.house.disbursement_scans import build
from duckdata import open_lake
from duckdata.registry import KnownDatasetName

type Execute = Callable[[str], object]


def built(
    sql: str, dataset: KnownDatasetName = "house.disbursement_scans"
) -> list[tuple[object, ...]]:
    cli.app(["house", "build", dataset.partition(".")[2]], result_action="return_value")
    with open_lake() as con:
        return con.sql(sql.replace("from ", f"from lake.data.{dataset}.")).fetchall()


def test_a_volume_says_what_of_it_has_landed(lake: Execute) -> None:
    assert built(
        "select package_id, is_pdf_landed, page_texts_landed, are_page_texts_landed from volumes "
        "order by issue_date"
    ) == [(LETTER, False, 0, False), (PRINT, True, 0, False), (VOLUME, True, 2, True)]


def test_a_volume_says_how_well_it_was_read(lake: Execute) -> None:
    assert built(
        "select text_page_share, garbled_word_share, round(mean_confidence, 2) from volumes "
        "where are_page_texts_landed"
    ) == [(0.5, 0.25, 0.7)]


def test_a_print_is_a_report_without_a_number(lake: Execute) -> None:
    assert built(
        "select report_kind, period_end, citation, document_no, jacket_no from volumes "
        "where document_kind_code = 'HPRT'"
    ) == [("clerk", date(1969, 6, 30), None, None, "32-075")]


def test_a_page_has_its_lines_words_and_boxes(lake: Execute) -> None:
    assert built(
        "select page_no, page_text, word, whole_word, has_hyphen, box_kind, is_corrected "
        "from scanned_pages join lake.data.house.disbursement_scans.scanned_words "
        "using (document_id, page_no) join lake.data.house.disbursement_scans.scanned_layout "
        "using (document_id, page_no) where word_no = 2 and box_no = line_box_no and page_no = 1"
    ) == [(1, "Salary sta-\ntionery", "sta", "stationery", True, "TextLine", True)]


def test_a_page_gpo_has_no_more_goes(lake: Execute) -> None:
    built("select 1 from volumes")
    for name in ("files", "packages", "listing"):
        lake(f"delete from lake.raw.house.disbursement_scans.{name} where package_id = '{VOLUME}'")  # noqa: S608
    assert built("select count(*) from scanned_words") == [(0,)]


@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        ("update {} set page_extent = '3 p.'", "as many page texts"),
        ("delete from {} where title like 'Detailed%'", "has a catalogue record"),
    ],
)
def test_a_record_that_does_not_fit_the_files_is_refused(
    lake: Execute, change: str, refusal: str
) -> None:
    lake(change.format("lake.raw.house.disbursement_scans.packages"))
    with open_lake("write") as con, pytest.raises(CheckError, match=refusal):
        build(con)


def test_a_pdf_of_other_pages_than_the_record_says_is_shown(lake: Execute) -> None:
    assert built("select package_id from volumes where pdf_page_count <> page_count") == [(PRINT,)]


def test_a_title_says_when_the_house_took_the_report_up(lake: Execute) -> None:
    assert built(
        "select title_date, issue_date_basis from volumes where not is_pdf_landed or "
        "are_page_texts_landed order by issue_date"
    ) == [(date(1854, 1, 4), "day"), (date(1971, 9, 8), "day")]


def test_a_volume_of_disclosures_has_its_number(lake: Execute) -> None:
    assert built(
        "select volume_no, volume_count, period_start, congress from volumes",
        "house.printed_financial_disclosures",
    ) == [(2, 2, date(1985, 1, 1), 91)]


@pytest.mark.parametrize(
    ("title", "found"),
    [
        ("April 1-June 31, 1989", Period(date(1989, 4, 1), date(1989, 6, 30), "dates")),
        (
            (
                "from the 1st day of December, 1889, to the 30th day of June, 1890. "
                "December 2, 1890. -- Referred"
            ),
            Period(date(1889, 12, 1), date(1890, 6, 30), "dates"),
        ),
        (
            "for the year ending June 30, 1903",
            Period(date(1902, 7, 1), date(1903, 6, 30), "year ending"),
        ),
        ("of his office to December 1, 1894", Period(None, date(1894, 12, 1), "to a day")),
        ("session employes after the 6th of July, 1892. July 18, 1892. -- Referred", None),
    ],
)
def test_a_title_states_its_period(title: str, found: Period | None) -> None:
    assert period(title) == found
