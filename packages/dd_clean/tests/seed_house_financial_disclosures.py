"""What a run landed of the House's financial disclosures: five filings, two of their PDFs."""

import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Final, NamedTuple

import polars as pl
from pdfs import drawn, pdf

from dd_scrape._documents import COLUMNS
from dd_scrape._lineage import LINEAGE_SCHEMA
from duckdata.registry import table


class Row(NamedTuple):
    """A trade as the e-filing system draws it: a cell or detail goes on after a line feed."""

    cells: tuple[str, str, str, str, str, str, str]
    """Under ID, Owner, Asset, Transaction Type, Date, Notification Date and Amount."""
    gain: bool
    details: tuple[str, ...]


APPLE: Final = Row(
    ("", "SP", "Apple Inc. - Common Stock\n(AAPL) [ST]", "S (partial)", "05/07/2024", "05/09/2024",
     "$15,001 -\n$50,000"),
    gain=True,
    details=("Filing Status: New", "Subholding Of: Trust > IRA", "Description: Sold to\npay taxes"),
)  # fmt: skip


def trade_report(doc_id: str, *rows: Row) -> bytes:
    """A Periodic Transaction Report of Neal Dunn, with the small capitals lost as since 2022."""
    drawing: list[bytes] = []

    def text(top: float, left: float, size: float, said: str, *, bold: bool = False) -> None:
        escaped: str = said.replace("(", "\\(").replace(")", "\\)").replace("\0", "\\000")
        drawing.append(
            f"BT /F{1 + bold} {size} Tf 1 0 0 1 {left} {842 - top} Tm ({escaped}) Tj ET".encode()
        )

    def capitals(words: str) -> str:
        return " ".join(word[0] + "\0" * (len(word) - 1) for word in words.split())

    lefts: tuple[int, ...] = (25, 65, 104, 262, 326, 381, 446, 524)
    text(80, 483, 9, f"Filing ID #{doc_id}")
    text(180, 21, 12, capitals("Filer Information"), bold=True)
    for n, (name, value) in enumerate(
        (("Name:", "Hon. Neal P. Dunn"), ("Status:", "Member"), ("State/District:", "FL02"))
    ):
        text(198 + 16 * n, 21, 9.75, name, bold=True)
        text(198 + 16 * n, 99, 9.75, value)
    text(265, 21, 12, capitals("Transactions"), bold=True)
    heads: str = "ID Owner Asset Transaction Date Notification Amount Cap."
    for left, head in zip(lefts, heads.split(), strict=True):
        text(288, left, 9.45, head, bold=True)
    top: float = 333
    for row in rows:
        for left, cell in zip(lefts, row.cells, strict=False):
            for n, part in enumerate(cell.split("\n") if cell else ()):
                text(top + 10 * n, left, 9, part)
        y: float = 842 - top
        drawing.append(  # a box, or the tick in one
            f"546 {y} m 549 {y - 2} l 552 {y + 3} l S".encode()
            if row.gain
            else f"545 {y - 4} m 554 {y - 4} l 554 {y + 5} 554 {y + 5} 545 {y + 5} c h S".encode()
        )
        top += 16
        for detail in row.details:
            label, _, value = detail.partition(": ")
            first, *more = value.split("\n")
            top += 12
            text(top, 104, 8.55, f"{capitals(label)}: ")
            text(top, 180, 8.55, first)
            for part in more:
                top += 12
                text(top, 104, 8.55, part)
        top += 20
    text(700, 21, 12, capitals("Initial Public Offerings"), bold=True)
    text(716, 37, 9, " Yes ")
    text(716, 71, 9, " No")
    drawing.append(b"61 126 m 67 126 l 67 132 67 132 61 132 c h f")  # the dot before No
    text(740, 21, 12, capitals("Certification and Signature"), bold=True)
    text(756, 21, 9, "Digitally Signed: ", bold=True)
    text(756, 100, 9, "Hon. Neal P. Dunn , 06/01/2024")
    return drawn(b"\n".join(drawing))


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
                _pdf("ptr-pdfs/2024/20000001", trade_report("20000001", APPLE), date(2024, 6, 1),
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
