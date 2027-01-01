"""What two runs landed of the Senate's gift travel: five filings, one of them dropped since."""

import hashlib
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Final

import polars as pl
from pdfs import pdf

from dd_scrape._documents import COLUMNS
from dd_scrape._lineage import LINEAGE_SCHEMA
from duckdata.registry import table

RE_3: Final = ("RE-3 Senators and Officers Post Travel Disclosure of", "Travel Expenses")
"""The title of a Senator's form, on two lines as the Ethics Committee prints it."""
MEDIA: Final = "https://giftrule-disclosure.senate.gov/media"


def _filing(run: int, filing: tuple[str, date, str, str, str, int, int]) -> tuple[object, ...]:
    """A filing of a trip in December 2022, as the run of a day of January 2027 landed it."""
    document_id, received, last_name, office_name, title, begin, end = filing
    trip = (date(2022, 12, begin), date(2022, 12, end))
    said = (document_id, last_name, "JO", office_name, 2023, *trip, received, received, 10 + run)
    at = datetime(2027, 1, run, tzinfo=UTC)
    return (*said, f"{title} Reimbursed Travel", f"{MEDIA}/{document_id}.pdf", received, at, at)


def _pdf(document_id: str, received: date, body: bytes) -> tuple[object, ...]:
    sha256: str = hashlib.sha256(body).hexdigest()
    about = (f"{MEDIA}/{document_id}.pdf", "application/pdf", len(body), sha256, 1, 1, body)
    at = datetime(2027, 1, 2, tzinfo=UTC)
    return (document_id, *about, received, at, at)


_FIRST: Final = ("2023/first", date(2023, 1, 2), "DOE", "BUTLER., LAPHONZA", "Employee", 1, 4)
_SECOND: Final = ("2023/second", date(2023, 1, 3), "DOE", "BUTLER, LAPHONZA", "Employee", 2, 5)
_NEXT: Final = ("2023/next", date(2023, 1, 3), "DOE", "BUTLER, LAPHONZA", "Employee", 5, 7)
_CLERK: Final = ("2023/clerk", date(2023, 1, 4), "DOE", "BERRY, SONCERIA", "Employee", 1, 4)
_MEMBER: Final = ("2023/member", date(2023, 1, 4), "BUDD", "BUDD,TED", "Member", 1, 4)
RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "senate.gift_travel", "filings"): pl.DataFrame(
        [
            _filing(1, _FIRST),  # four years old on the next day
            _filing(1, _SECOND),
            *(_filing(2, filing) for filing in (_SECOND, _NEXT, _CLERK, _MEMBER)),
        ],
        {
            **dict.fromkeys(("document_id", "last_name", "first_name", "office_name"), pl.String()),
            "reporting_year": pl.Int32(),
            **dict.fromkeys(
                ("begin_travel_date", "end_travel_date", "date_received", "transaction_date"),
                pl.Date(),
            ),
            "pages": pl.Int32(),
            **dict.fromkeys(("report_title", "doc_url"), pl.String()),
            **LINEAGE_SCHEMA,
        },
        orient="row",
    ),
    table("raw", "senate.gift_travel", "documents"): pl.DataFrame(
        [
            _pdf("2023/first", date(2023, 1, 2), pdf([], [])),
            _pdf("2023/member", date(2023, 1, 4), pdf(["Paris"], RE_3)),
        ],
        {**COLUMNS, **LINEAGE_SCHEMA},
        orient="row",
    ),
}
"""By table path. The second filing had 11 pages in the first run's index and 12 in the second's."""
