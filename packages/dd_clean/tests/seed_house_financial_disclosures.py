"""What a run landed of the House's financial disclosures: five filings, two of their PDFs."""

import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Final

import polars as pl
from pdfs import pdf

from dd_scrape._documents import COLUMNS
from dd_scrape._lineage import LINEAGE_SCHEMA
from duckdata.registry import table

RUN: Final = datetime(2026, 12, 31, 22, 23, 30, tzinfo=UTC)


def _rows(columns: Sequence[str], *rows: tuple[object, ...]) -> pl.DataFrame:
    """Rows of text, numbered, of a list read on the day of the run."""
    return pl.DataFrame(
        [(no, *row, RUN.date(), RUN, RUN) for no, row in enumerate(rows, 1)],
        {"row_no": pl.Int64(), **dict.fromkeys(columns, pl.String()), **LINEAGE_SCHEMA},
        orient="row",
    )


def _pdf(document_id: str, body: bytes, effective: date, changed: datetime) -> tuple[object, ...]:
    sha256: str = hashlib.sha256(body).hexdigest()
    url: str = f"https://disclosures-clerk.house.gov/public_disc/{document_id}.pdf"
    about = (document_id, url, "application/pdf", len(body), sha256, 1, 1, body)
    return (*about, effective, changed, RUN)


_INDEX: Final = (
    "filename", "prefix", "last", "first", "suffix",
    "filing_type", "state_dst", "year", "filing_date", "doc_id",
)  # fmt: skip
_ANNUAL: Final = (
    "2008FD.txt", "HONORABLE", "POCAN", "MARK", "", "O", "WI02", "2008", "5/15/2008", "8135597",
)  # fmt: skip
RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "house.financial_disclosures", name): rows
    for name, rows in {
        "yearly_index": _rows(
            _INDEX,
            _ANNUAL,
            _ANNUAL,  # the Clerk repeats some
            ("2024FD.txt", "Hon.", "Dunn, MD", "Neal  P.", "Jr.", "P", "FL02", "2024", "6/1/2024",
             "20000001"),
            ("2024FD.txt", "Mr.", "Poe", "Ed", "", "C", "KS/01", "2024", "7/1/2024", "10000001"),
            ("2024FD.txt", "", "Roe", "Al", "", "W", "", "2024", "", "8000"),
        ),
        "member_search": _rows(
            ("href", "name", "office", "filing_year", "filing"),
            ("public_disc/financial-pdfs/2008/8135597.pdf", "POCAN, HON. MARK ", "WI02", "2007",
             "FD Original"),
            ("public_disc/ptr-pdfs/2024/20000001.pdf", "Dunn, MD, Hon.. Neal  P. Jr..",
             "FL02      ", "2024", "PTR Original"),
            ("public_disc/ptr-pdfs/2013/8200001.pdf", "DOE, HON. JO B. JR.. ",
             "Former Member (CA48      )", "2012 - 2013", "PTR Amendment"),
        ),
        "candidate_search": _rows(
            ("href", "name", "office", "election_year", "filing"),
            ("public_disc/financial-pdfs/2024/10000001.pdf", "Poe, Mr.       . Ed ",
             "Congressional Candidate (KS/01)", "0", "Candidate/Misc"),
        ),
        "asset_type_codes": _rows(
            ("asset_code", "asset_name"), ("ST", "Stocks (including ADRs)")
        ),
        "documents": pl.DataFrame(
            [
                _pdf("ptr-pdfs/2024/20000001", pdf(["Apple [ST]"]), date(2024, 6, 1),
                     datetime(2024, 6, 2, tzinfo=UTC)),
                _pdf("ptr-pdfs/2013/8200001", pdf([]), date(2013, 12, 31),
                     datetime(2013, 3, 20, tzinfo=UTC)),
            ],
            {**COLUMNS, **LINEAGE_SCHEMA},
            orient="row",
        ),
    }.items()
}  # fmt: skip
"""By table path. ``documents_missing`` has none: the day of its landing is a fact, and moves."""
