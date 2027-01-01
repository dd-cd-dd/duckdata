"""The tables of ``lake.raw.house.foreign_travel`` and ``lake.data.house.foreign_travel``.

Both without the documents and their pages, which ``dd_clean._documents`` declares.

What each means: ``foreign_travel_clean_data_dictionary.md`` in
``docs/knowledge-base/house/foreign_travel``.
"""

from collections.abc import Mapping
from typing import Final

import narwhals as nw

from dd_clean._lake import LINEAGE_COLUMNS, Table

_TEXT: Final = nw.String()
_TEXTS: Final = nw.List(nw.String())
_INT: Final = nw.Int32()
_LONG: Final = nw.Int64()
_DATE: Final = nw.Date()
_FLAG: Final = nw.Boolean()
_MONEY: Final = nw.Float64()


def _table(
    name: str,
    key: tuple[str, ...],
    nullable: frozenset[str],
    columns: Mapping[str, nw.dtypes.DType],
) -> Table:
    """``name`` with ``columns``, then the lineage."""
    schema = nw.Schema({**columns, **LINEAGE_COLUMNS})
    return Table(f"lake.data.house.foreign_travel.{name}", schema, key, nullable)


def _raw(name: str, ints: tuple[str, ...], texts: tuple[str, ...]) -> Table:
    """The raw table ``name`` as the scraper lands it, its columns in order of ``texts``."""
    schema = nw.Schema({c: _INT if c in ints else _LONG if c == "bytes" else _TEXT for c in texts})
    return Table(f"lake.raw.house.foreign_travel.{name}", nw.Schema({**schema, **LINEAGE_COLUMNS}))


SEARCHES: Final = _raw(
    "searches", ("reports",), ("year", "quarter", "quarter_name", "message", "reports")
)
SEARCH_RESULTS: Final = _raw(
    "search_results",
    ("row_no",),
    ("year", "quarter", "row_no", "report_date", "pdf_href", "txt_href"),
)
SECTIONS: Final = _raw(
    "record_sections",
    (),
    (
        *("search", "year", "title", "package_id", "granule_id", "collection_code"),
        *("line1", "line2", "url", "pdf_file", "pdf_size", "html_file", "html_size"),
    ),
)
REPORT_TEXTS: Final = _raw(
    "report_texts",
    (),
    ("filename", "url", "media_type", "encoding", "bytes", "sha256", "content"),
)

_AMOUNTS: Final = frozenset(
    f"{cost}_{money}"
    for cost in ("per_diem", "transportation", "other_purposes", "total")
    for money in ("foreign", "usd")
)

QUARTERS: Final = _table(
    "quarters",
    ("year", "quarter"),
    frozenset({"message"}),
    {
        "year": _INT,
        "quarter": _INT,
        "quarter_name": _TEXT,
        "days_listed": _INT,
        "message": _TEXT,
    },
)

CLERK_LISTINGS: Final = _table(
    "clerk_listings",
    ("year", "quarter", "row_no"),
    frozenset({"pdf_href", "txt_href", "document_id", "text_filename"}),
    {
        "year": _INT,
        "quarter": _INT,
        "row_no": _INT,
        "printed_date": _DATE,
        "report_date": _TEXT,
        "pdf_href": _TEXT,
        "txt_href": _TEXT,
        "document_id": _TEXT,
        "text_filename": _TEXT,
    },
)

RECORD_SECTIONS: Final = _table(
    "record_sections",
    ("section_id",),
    frozenset(
        {
            *("proceedings_date", "granule_id", "document_id", "text_filename"),
            *("pdf_file", "pdf_size", "html_file", "html_size"),
        }
    ),
    {
        "section_id": _TEXT,
        "edition": _TEXT,
        "year": _INT,
        "title": _TEXT,
        "proceedings_date": _DATE,
        "issue_date": _DATE,
        "package_id": _TEXT,
        "granule_id": _TEXT,
        "collection_code": _TEXT,
        "citation": _TEXT,
        "issue": _TEXT,
        "url": _TEXT,
        "pdf_file": _TEXT,
        "pdf_size": _TEXT,
        "html_file": _TEXT,
        "html_size": _TEXT,
        "document_id": _TEXT,
        "text_filename": _TEXT,
    },
)

TEXT_FILES: Final = _table(
    "text_files",
    ("text_filename",),
    frozenset({"record_issue", "record_pages"}),
    {
        "text_filename": _TEXT,
        "publisher": _TEXT,
        "printed_date": _DATE,
        "url": _TEXT,
        "media_type": _TEXT,
        "encoding": _TEXT,
        "bytes": _LONG,
        "sha256": _TEXT,
        "record_issue": _TEXT,
        "record_pages": _TEXT,
        "line_ending": _TEXT,
        "line_count": _INT,
        "report_count": _INT,
        "unread_headings": _INT,
    },
)

TEXT_LINES: Final = _table(
    "text_lines",
    ("text_filename", "line_no"),
    frozenset({"report_id"}),
    {
        "text_filename": _TEXT,
        "line_no": _INT,
        "kind": _TEXT,
        "report_id": _TEXT,
        "line_text": _TEXT,
    },
)

PRINTINGS: Final = _table(
    "printings",
    ("text_filename", "printing_no"),
    frozenset(),
    {
        "text_filename": _TEXT,
        "printing_no": _INT,
        "first_line": _INT,
        "last_line": _INT,
        "heading": _TEXT,
        "report_id": _TEXT,
        "agreement": _TEXT,
    },
)

REPORTS: Final = _table(
    "reports",
    ("report_id",),
    frozenset(
        {
            *("body", "committee_code", "period_printed", "period_start", "period_end"),
            *("earlier_report_id", "earlier_relation", "replaced_by_report_id"),
            *("signer_name", "signer_title", "signer_bioguide_id", "signed_date", "signature"),
            "parse_problems",
            *("printed_total_usd", "spent_difference_usd", "document_id", "pdf_url"),
        }
    ),
    {
        "report_id": _TEXT,
        "printed_date": _DATE,
        "report_no": _INT,
        "heading": _TEXT,
        "body": _TEXT,
        "body_kind": _TEXT,
        "committee_code": _TEXT,
        "period_printed": _TEXT,
        "period_start": _DATE,
        "period_end": _DATE,
        "is_period_corrected": _FLAG,
        "is_amended": _FLAG,
        "earlier_report_id": _TEXT,
        "earlier_relation": _TEXT,
        "replaced_by_report_id": _TEXT,
        "is_current": _FLAG,
        "signer_name": _TEXT,
        "signer_title": _TEXT,
        "signer_bioguide_id": _TEXT,
        "signed_date": _DATE,
        "signature": _TEXT,
        "parse_status": _TEXT,
        "parse_problems": _TEXT,
        "totals_status": _TEXT,
        "line_count": _INT,
        "traveler_count": _INT,
        "per_diem_usd": _MONEY,
        "transportation_usd": _MONEY,
        "other_purposes_usd": _MONEY,
        "spent_usd": _MONEY,
        "printed_total_usd": _MONEY,
        "spent_difference_usd": _MONEY,
        "text_filename": _TEXT,
        "first_line": _INT,
        "last_line": _INT,
        "text_url": _TEXT,
        "document_id": _TEXT,
        "pdf_url": _TEXT,
    },
)

TRAVEL_LINES: Final = _table(
    "travel_lines",
    ("report_id", "line_no"),
    _AMOUNTS
    | {
        *(
            "body",
            "committee_code",
            "visit",
            "traveler",
            "traveler_name",
            "bioguide_id",
            "cost_item",
        ),
        *("arrival_printed", "departure_printed", "arrival_date", "departure_date", "country"),
        *("spent_usd", "foreign_currency", "remark", "unread_amounts"),
        *("also_in_report_id", "also_in_usd"),
    },
    {
        "report_id": _TEXT,
        "line_no": _INT,
        "kind": _TEXT,
        "printed_date": _DATE,
        "body": _TEXT,
        "committee_code": _TEXT,
        "visit": _TEXT,
        "traveler": _TEXT,
        "traveler_name": _TEXT,
        "is_honorable": _FLAG,
        "bioguide_id": _TEXT,
        "cost_item": _TEXT,
        "arrival_printed": _TEXT,
        "departure_printed": _TEXT,
        "arrival_date": _DATE,
        "departure_date": _DATE,
        "country": _TEXT,
        "per_diem_foreign": _MONEY,
        "per_diem_usd": _MONEY,
        "transportation_foreign": _MONEY,
        "transportation_usd": _MONEY,
        "other_purposes_foreign": _MONEY,
        "other_purposes_usd": _MONEY,
        "total_foreign": _MONEY,
        "total_usd": _MONEY,
        "spent_usd": _MONEY,
        "spent_basis": _TEXT,
        "foreign_currency": _TEXT,
        "remark": _TEXT,
        "unread_amounts": _TEXT,
        "is_military_transport": _FLAG,
        "note_marks": _TEXTS,
        "notes": _TEXTS,
        "is_current": _FLAG,
        "is_counted": _FLAG,
        "also_in_report_id": _TEXT,
        "also_in_usd": _MONEY,
        "first_line": _INT,
        "last_line": _INT,
    },
)

REPORT_TOTALS: Final = _table(
    "report_totals",
    ("report_id", "total_no"),
    frozenset(f"printed_{amount}" for amount in _AMOUNTS)
    | {"first_travel_line", "last_travel_line", "unread_amounts"},
    {
        "report_id": _TEXT,
        "total_no": _INT,
        "label": _TEXT,
        "covers": _TEXT,
        "first_travel_line": _INT,
        "last_travel_line": _INT,
        "status": _TEXT,
        "printed_per_diem_foreign": _MONEY,
        "printed_per_diem_usd": _MONEY,
        "printed_transportation_foreign": _MONEY,
        "printed_transportation_usd": _MONEY,
        "printed_other_purposes_foreign": _MONEY,
        "printed_other_purposes_usd": _MONEY,
        "printed_total_foreign": _MONEY,
        "printed_total_usd": _MONEY,
        "summed_per_diem_usd": _MONEY,
        "summed_transportation_usd": _MONEY,
        "summed_other_purposes_usd": _MONEY,
        "summed_total_usd": _MONEY,
        "unread_amounts": _TEXT,
        "source_line": _INT,
    },
)

REPORT_NOTES: Final = _table(
    "report_notes",
    ("report_id", "note_no"),
    frozenset({"mark"}),
    {
        "report_id": _TEXT,
        "note_no": _INT,
        "mark": _TEXT,
        "note_text": _TEXT,
        "travel_lines_marked": _INT,
    },
)

SCANNED_REPORTS: Final = _table(
    "scanned_reports",
    ("document_id", "page_no", "heading_no"),
    frozenset({"body", "committee_code", "period_printed", "period_start", "period_end"}),
    {
        "document_id": _TEXT,
        "page_no": _INT,
        "heading_no": _INT,
        "printed_date": _DATE,
        "heading": _TEXT,
        "body": _TEXT,
        "body_kind": _TEXT,
        "committee_code": _TEXT,
        "period_printed": _TEXT,
        "period_start": _DATE,
        "period_end": _DATE,
    },
)
