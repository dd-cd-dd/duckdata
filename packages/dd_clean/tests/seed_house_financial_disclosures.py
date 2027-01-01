"""What a run landed of the House's financial disclosures: six filings, five of their PDFs."""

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


def _text(top: float, left: float, size: float, said: str, *, bold: bool = False) -> bytes:
    """What draws a run of text. The arrow goes as the double dagger, as in the font."""
    escaped: str = said.replace("(", "\\(").replace(")", "\\)").replace("⇒", "‡")
    return f"BT /F{1 + bold} {size} Tf 1 0 0 1 {left} {842 - top} Tm ({escaped}) Tj ET".encode(
        "cp1252"
    )


def _capitals(words: str) -> str:
    """Words in small capitals as they are read since 2022: a NUL for all letters but the first."""
    return " ".join(word[0] + "\0" * (len(word) - 1) for word in words.split())


def _box(middle: float, left: float, *, ticked: bool) -> bytes:
    """What draws a check box of 9 points, or the tick in one."""
    y: float = 842 - middle
    return (
        f"{left + 1} {y} m {left + 4} {y - 2} l {left + 7} {y + 3} l S"
        if ticked
        else f"{left} {y - 4} m {left + 9} {y - 4} l "
        f"{left + 9} {y + 5} {left + 9} {y + 5} {left} {y + 5} c h S"
    ).encode()


def trade_report(doc_id: str, *rows: Row) -> bytes:
    """A Periodic Transaction Report of Neal Dunn, with the small capitals lost as since 2022."""
    drawing: list[bytes] = []

    def text(top: float, left: float, size: float, said: str, *, bold: bool = False) -> None:
        drawing.append(_text(top, left, size, said, bold=bold))

    lefts: tuple[int, ...] = (25, 65, 104, 262, 326, 381, 446, 524)
    text(80, 483, 9, f"Filing ID #{doc_id}")
    text(180, 21, 12, _capitals("Filer Information"), bold=True)
    for n, (name, value) in enumerate(
        (("Name:", "Hon. Neal P. Dunn"), ("Status:", "Member"), ("State/District:", "FL02"))
    ):
        text(198 + 16 * n, 21, 9.75, name, bold=True)
        text(198 + 16 * n, 99, 9.75, value)
    text(265, 21, 12, _capitals("Transactions"), bold=True)
    heads: str = "ID Owner Asset Transaction Date Notification Amount Cap."
    for left, head in zip(lefts, heads.split(), strict=True):
        text(288, left, 9.45, head, bold=True)
    top: float = 333
    for row in rows:
        for left, cell in zip(lefts, row.cells, strict=False):
            for n, part in enumerate(cell.split("\n") if cell else ()):
                text(top + 10 * n, left, 9, part)
        drawing.append(_box(top, 545, ticked=row.gain))
        top += 16
        for detail in row.details:
            label, _, value = detail.partition(": ")
            first, *more = value.split("\n")
            top += 12
            text(top, 104, 8.55, f"{_capitals(label)}: ")
            text(top, 180, 8.55, first)
            for part in more:
                top += 12
                text(top, 104, 8.55, part)
        top += 20
    text(600, 21, 12, _capitals("Investment Vehicle Details"), bold=True)
    drawing.append(b"q 0.9333 0.9333 0.9333 rg 21 182 550 50 re f Q")
    text(625, 43, 9, "Trust (33% Interest) (Owner: SP)")
    text(635.5, 43, 9, f"{_capitals('Location')}: US")
    text(700, 21, 12, _capitals("Initial Public Offerings"), bold=True)
    text(716, 37, 9, " Yes ")
    text(716, 71, 9, " No")
    drawing.append(b"61 126 m 67 126 l 67 132 67 132 61 132 c h f")  # the dot before No
    text(740, 21, 12, _capitals("Certification and Signature"), bold=True)
    text(756, 21, 9, "Digitally Signed: ", bold=True)
    text(756, 100, 9, "Hon. Neal P. Dunn , 06/01/2024")
    return drawn(b"\n".join(drawing))


def extension(doc_id: str) -> bytes:
    """Ed Poe asking for ten days more, with the small capitals lost as since 2022."""
    fields: tuple[tuple[int, str, str], ...] = (
        (278, "Name:", "Mr. Ed Poe"),
        (294, "Status:", "Congressional Candidate"),
        (310, "State/District:", "KS01"),
        (364, "Request Date:", "06/28/2024"),
        (379, "Extension Length:", "10 days"),
        (395, "New Due Date:", "07/11/2024"),
        (419, "Report Type Due:", "Candidate Report"),
        (435, "Filing Year:", "2024"),
        (451, "Original Due Date:", "07/1/2024"),
    )
    return drawn(
        b"\n".join(
            (
                _text(80, 483, 9, f"Filing ID #{doc_id}"),
                _text(187, 22, 9, "Filers may request an extension of up to 90 days."),
                _text(262, 22, 12, _capitals("Filer Information"), bold=True),
                _text(340, 22, 12, _capitals("Extension Request Details"), bold=True),
                *(
                    drawing
                    for top, label, value in fields
                    for drawing in (
                        _text(top, 22, 9.75, label, bold=True),
                        _text(top, 127, 9.75, value),
                    )
                ),
            )
        )
    )


class Listing(NamedTuple):
    """A schedule as the e-filing system draws it: a cell goes on after a line feed."""

    heading: str
    heads: tuple[str, ...]
    """One that ends in a question mark is over boxes: ``x`` is a ticked one."""
    rows: tuple[tuple[str, ...], ...] = ()
    """As many cells as heads; one more is the details below them, a line each."""


def schedule_report(doc_id: str, kind: str, year: int, *listings: Listing) -> bytes:
    """A report with schedules, a page for each section, as drawn since 2021."""
    pages: list[list[bytes]] = []

    def section(heading: str) -> list[bytes]:
        pages.append([_text(100, 21, 12, _capitals(heading), bold=True)])
        return pages[-1]

    def shaded(grey: float, top: float, left: float, wide: float, high: float) -> bytes:
        return f"q {grey} {grey} {grey} rg {left} {842 - top - high} {wide} {high} re f Q".encode()

    about: tuple[tuple[str, str, str], ...] = (
        ("Filer Information", "Name:", "Hon. Mark Pocan"),
        ("Filer Information", "Status:", "Member"),
        ("Filer Information", "State/District:", "WI02"),
        ("Filing Information", "Filing Type:", kind),
        ("Filing Information", "Filing Year:", f"{year}"),
        ("Filing Information", "Filing Date:", f"05/15/{year + 1}"),
    )
    for heading, label, value in about:
        section(heading).extend(
            (_text(120, 21, 9.75, label, bold=True), _text(120, 99, 9.75, value))
        )
    pages[0].append(_text(80, 483, 9, f"Filing ID #{doc_id}"))
    for heading, heads, rows in listings:
        drawing: list[bytes] = section(heading)
        if not rows:
            drawing.append(_text(120, 21, 9, "None disclosed."))
        wide: float = 550 / len(heads)
        lefts: tuple[float, ...] = tuple(21 + n * wide for n in range(len(heads)))
        for left, head in zip(lefts, heads, strict=True):
            if rows:
                drawing += [
                    shaded(0.9333, 110, left, wide, 24),
                    _text(124, left + 4, 9.45, head, bold=True),
                ]
        for no, (*cells, details) in enumerate(rows):
            top: float = 134 + 90 * no
            if no % 2:
                drawing.append(shaded(0.9608, top, 21, 550, 90))
            for left, head, cell in zip(lefts, heads, cells, strict=True):
                if head.endswith("?"):
                    drawing.append(_box(top + 15, left + 20, ticked=cell == "x"))
                    continue
                for n, part in enumerate(cell.split("\n") if cell else ()):
                    drawing.append(_text(top + 15 + 11.25 * n, left + 4, 9, part))
            below: float = top + 22 + 11.25 * max(cell.count("\n") for cell in cells)
            for n, detail in enumerate(details.split("\n") if details else ()):
                label, _, value = detail.partition(": ")
                drawing += [
                    _text(below + 12 * (n + 1), 25, 8.55, f"{_capitals(label)}: "),
                    _text(below + 12 * (n + 1), 90, 8.55, value),
                ]
    section("Schedule A and B Investment Vehicle Details").extend(
        (
            shaded(0.9333, 110, 21, 550, 60),
            _text(124, 43, 9, "My IRA (100% Interest) (Owner: SP)"),
            _text(134.5, 43, 9, f"{_capitals('Location')}: US"),
        )
    )
    questions: tuple[str, ...] = ("IPO", "Trusts", "Exemption")
    pages += [
        [
            _text(100, 21, 12, _capitals(EXCLUSIONS), bold=True),
            _text(120, 21, 9, question, bold=True),
            _text(120, 60, 9, ": Have you?"),
            _text(140, 37, 9, " Yes "),
            _text(140, 71, 9, " No"),
            b"61 702 m 67 702 l 67 708 67 708 61 708 c h f",  # the dot before No
        ]
        for question in (questions if kind == "Annual Report" else questions[1:])
    ]
    section("Certification and Signature").extend(
        (
            _box(120, 21, ticked=True),
            _text(120, 35, 9, "I CERTIFY that it is true."),
            _text(140, 21, 9, "Digitally Signed: ", bold=True),
            _text(140, 100, 9, f"Hon. Mark Pocan , 05/15/{year + 1}"),
        )
    )
    return drawn(*(b"\n".join(page) for page in pages))


EXCLUSIONS: Final = "Exclusions of Spouse, Dependent, or Trust Information"
_ASSET: Final = ("Asset", "Owner", "Value of Asset", "Income Type(s)")
ANNUAL: Final[tuple[Listing, ...]] = (
    Listing(
        'Schedule A: Assets and "Unearned" Income',
        (*_ASSET, "Income", "Tx. > $1,000?"),
        (
            ("My IRA ⇒\nApple Inc.\n(AAPL) [ST]", "SP", "$1,001 -\n$15,000", "Tax-\nDeferred", "",
             "x", "Description: Kept since 1999\nComments: See B"),
            ("A farm [FA]", "", "Over\n$50,000,000", "Rent", "None", "", "Location: Pratt, KS, US"),
            ("A loan [OT]", "JT", "Undetermined", "Interest", "$.30", "", ""),
        ),
    ),
    Listing(
        "Schedule B: Transactions",
        ("Asset", "Owner", "Date", "Tx. Type", "Amount", "Cap. Gains > $200?"),
        (("My IRA ⇒\nApple Inc.\n(AAPL) [ST]", "SP", "05/7/2007", "S\n(partial)",
          "$1,001 -\n$15,000", "x", ""),),
    ),
    Listing(
        "Schedule C: Earned Income",
        ("Source", "Type", "Amount"),
        (("Pratt College", "Spouse Salary", "N/A", ""),),
    ),
    Listing(
        "Schedule D: Liabilities",
        ("Owner", "Creditor", "Date Incurred", "Type", "Amount of Liability"),
        (("JT", "A bank", "May 2001", "Mortgage", "$250,001 -\n$500,000", ""),),
    ),
    Listing(
        "Schedule E: Positions",
        ("Position", "Name of Organization"),
        (("Trustee", "Pratt College", ""),),
    ),
    Listing(
        "Schedule F: Agreements",
        ("Date", "Parties To", "Terms of Agreement"),
        (("May 2001", "Me and the State", "A pension", ""),),
    ),
    Listing(
        "Schedule G: Gifts",
        ("Source", "Description", "Value"),
        (("A museum", "A print", "$2,400", ""),),
    ),
    Listing(
        "Schedule H: Travel Payments and Reimbursements",
        ("Source", "Start Date", "End Date", "Itinerary", "Days at Own Exp.",
         "Lodging?", "Food?", "Family?"),
        (("A college", "03/3/2007", "03/5/2007", "DC - Rome\n- DC", "1", "x", "x", "", ""),),
    ),
    Listing(
        "Schedule I: Payments Made to Charity in Lieu of Honoraria",
        ("Source", "Activity", "Date", "Amount", "Charity Name"),
        (("A club", "Speech", "03/3/2007", "$500", "Red Cross", ""),),
    ),
)  # fmt: skip
CANDIDATE: Final[tuple[Listing, ...]] = (
    ANNUAL[0]._replace(
        heads=(*_ASSET, "Income Current Year to Filing", "Income Preceding Year"), rows=()
    ),
    ANNUAL[2]._replace(rows=()),
    ANNUAL[3]._replace(rows=()),
    ANNUAL[4]._replace(rows=()),
    ANNUAL[5]._replace(rows=()),
    Listing(
        "Schedule J: Compensation in Excess of $5,000 Paid by One Source",
        ("Source (Name and Address)", "Brief Description of Duties"),
        (("Pratt College (Pratt, KS, US)", "Teaching", ""),),
    ),
)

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
            ("2024FD.txt", "Mr.", "Poe", "Ed", "", "X", "KS01", "2024", "6/30/2024", "30000001"),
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
            ("asset_code", "asset_name"),
            ("ST", "Stocks (including ADRs)"),
            ("FA", "Farms"),
            ("OT", "Other"),
        ),
        "documents": pl.DataFrame(
            [
                _pdf("ptr-pdfs/2024/20000001", trade_report("20000001", APPLE), date(2024, 6, 1),
                     datetime(2024, 6, 2, tzinfo=UTC)),
                _pdf("ptr-pdfs/2013/8200001", pdf([]), date(2013, 12, 31),
                     datetime(2013, 3, 20, tzinfo=UTC)),
                _pdf("financial-pdfs/2008/8135597",
                     schedule_report("8135597", "Annual Report", 2007, *ANNUAL),
                     date(2008, 5, 15), datetime(2008, 5, 16, tzinfo=UTC)),
                _pdf("financial-pdfs/2024/10000001",
                     schedule_report("10000001", "Candidate Report", 2024, *CANDIDATE),
                     date(2024, 7, 1), datetime(2024, 7, 2, tzinfo=UTC)),
                _pdf("financial-pdfs/2024/30000001", extension("30000001"), date(2024, 6, 30),
                     datetime(2024, 7, 1, tzinfo=UTC)),
            ],
            {**COLUMNS, **LINEAGE_SCHEMA},
            orient="row",
        ),
    }.items()
}  # fmt: skip
"""By table path. ``documents_missing`` has none: the day of its landing is a fact, and moves."""
