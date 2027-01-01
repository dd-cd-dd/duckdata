"""What two runs landed of the House's gift travel: five filings, one withdrawn, one dropped."""

import hashlib
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Final

import polars as pl
from pdfs import pdf

from dd_scrape._documents import COLUMNS
from dd_scrape._lineage import LINEAGE_SCHEMA
from dd_scrape.house.gift_travel import INDEX, INDEX_ROWS, SEARCH, SEARCH_ROWS, SITE
from duckdata.registry import table

_TRIP: Final = ("12/13/2019", "12/15/2019", "Aspen Institute\n Democracy  Fund")
_DUE: Final = date(2019, 12, 30)
_PLACES: Final = ("Queenstown, MD", "Tokyo, Japan")
_NEW: Final = {"600000001": ("", "", "Original"), "600000002": ("GA", "05", "Amendment")}


def _entry(run: int, file: str, row_no: int, *said: str) -> tuple[object, ...]:
    """A row of a yearly file: due 15 days after the trip, or as old as the file where blank."""
    at = datetime(2027, 1, run, tzinfo=UTC)
    return (f"{file}Travel.zip", row_no, *said, _DUE if said[-1] else at.date(), at, at)


def _listed(run: int, doc_id: str, *, amendment: bool = False) -> tuple[object, ...]:
    """A row of the search: a trip of Taylor Nkollo, of John Lewis's office."""
    path = f"gtimages/ST/2020/{doc_id}.pdf"
    about = ("Lewis, John", amendment, "Taylor Nkollo", [*reversed(_PLACES)])
    at = datetime(2027, 1, run, tzinfo=UTC)
    return (doc_id, path, *about, " - ".join(_TRIP[:2]), "2019/12/13", _TRIP[2], _DUE, at, at)


def _pdf(doc_id: str, body: bytes) -> tuple[object, ...]:
    sha256: str = hashlib.sha256(body).hexdigest()
    about = (f"{SITE}/gtimages/ST/2020/{doc_id}.pdf", "application/pdf", len(body), sha256)
    at = datetime(2027, 1, 2, tzinfo=UTC)
    return (doc_id, *about, 1, 1, body, _DUE, at, at)


def _filing() -> bytes:
    """A sponsor's form, its first answers among the page's text and what was paid in fields; a
    traveler's form; the Committee's letter. The forms are those of 3/2021."""
    pages: list[list[tuple[float, float, str]]] = [
        [
            (210, 640, "SPONSOR POST-TRAVEL DISCLOSURE FORM"),
            *(
                (35.8, y, f"{n}.")
                for n, y in enumerate((528, 509.4, 490.8, 472.2, 438.6, 291.6), 1)
            ),
            (53.8, 472.2, "Name(s) of Traveler(s):"),
            (53.8, 438.6, "Actual amount of expenses, each individual and family member"),
            (203, 530, "Aspen Institute"),
            (153, 512, "Queenstown, MD"),
            (142, 494, "12/13/2019"),
            (379, 494, "Sunday, December 15, 2019"),
            (159, 475, "Taylor Nkollo"),
        ],
        [
            (210, 640, "EMPLOYEE POST-TRAVEL DISCLOSURE FORM"),
            *((35.8, y, f"{n}.") for n, y in enumerate((549.6, 529.2, 492, 454.8, 434.4, 414), 1)),
            (53.8, 549.6, "Name of Traveler:"),
            (53.8, 414, "Describe Meetings and Events Attended:"),
            (35.8, 78, "Name of Supervising Member:"),
            (142, 552, "Taylor Nkollo"),
            (159, 494, "12/13/2019"),
            (384, 494, "12/15/2019"),
            (318, 457, "Queenstown, MD"),
            (214, 436, "Aspen Institute"),
        ],
        [
            (72, 640, "December 2, 2019 Mr. Taylor Nkollo Office of John Lewis Dear Colleague:"),
            (72, 600, "The Committee on Ethics hereby approves your proposed trip to Queenstown, "),
            (
                72,
                580,
                "Maryland, scheduled for December 13 to 15, 2019, sponsored by Aspen Institute. ",
            ),
            (72, 560, "We note that you will pay for a day."),
        ],
    ]
    cells = {(138, 253): "$156\xa0($67 train; $89 bus)", (255, 341): "$300.50", (344, 424): "N/A",
             (427, 570): "See attached"}  # fmt: skip
    fields: str = " ".join(  # each a place of its parent, with a value of an earlier use left in it
        f"<< /Subtype /Widget /V ($1) /Rect [{left} 348 {right} 384] /Parent "
        f"<< /FT /Tx /T (Cell) /V <{f'\ufeff{said}'.encode('utf-16-be').hex()}> >> >>"
        for (left, right), said in cells.items()
    )
    objects: str = ""
    for n, printed in enumerate(pages):
        content: str = " ".join(
            f"BT /F 9 Tf {x} {y} Td <{t.encode().hex()}> Tj ET" for x, y, t in printed
        )
        objects += (
            f"{4 + 2 * n} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {5 + 2 * n} 0 R /Resources << /Font << /F 3 0 R >> >> "
            f"/Annots [{'' if n else fields}] >> endobj\n"
            f"{5 + 2 * n} 0 obj << /Length {len(content)} >>\nstream\n{content}\nendstream endobj\n"
        )
    return (
        "%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        "2 0 obj << /Type /Pages /Kids [4 0 R 6 0 R 8 0 R] /Count 3 >> endobj\n"
        "3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
        f"{objects}trailer << /Size 10 /Root 1 0 R >>\nstartxref\n0\n%%EOF\n"
    ).encode()


RAW: Final[Mapping[str, pl.DataFrame]] = {
    INDEX: pl.DataFrame(
        [
            *(  # the file of 2019 has a row per destination, and the state
                _entry(1, "2019", n, doc_id, filer, member, "GA", "5", year, to, "Original", *_TRIP)
                for n, (doc_id, filer, member, year, to) in enumerate(
                    [
                        *(("500000001", "Ann Lee", "Kemp, Eva B.", "2019", to) for to in _PLACES),
                        ("600000001", "Taylor Nkollo", "Lewis, John", "2020", _PLACES[0]),
                        ("600000001", "Taylor Nkollo", "Lewis, John", "2020", _PLACES[1]),
                    ],
                    1,
                )
            ),
            *(
                _entry(
                    run, "2020", n, doc_id, "Taylor Nkollo", "Lewis, John", state, district, "2020",
                    ", ".join(_PLACES), kind, *_TRIP,
                )
                for run, filings in (
                    (1, _NEW | {"500000002": ("GA", "05", "Original")}),
                    (2, _NEW),  # that one is six years old by now
                )
                for n, (doc_id, (state, district, kind)) in enumerate(filings.items(), 2)
            ),
            *(
                _entry(run, "2020", 1, "500000001", "", "Kemp, Eva", "GA", "05", "2020", "",
                       "Original", "", "", "")
                for run in (1, 2)
            ),
        ],
        {**INDEX_ROWS, **LINEAGE_SCHEMA},
        orient="row",
    ),
    SEARCH: pl.DataFrame(
        [
            _listed(1, "500000002"),
            *(
                _listed(run, doc_id, amendment=kind == "Amendment")
                for run in (1, 2)
                for doc_id, (*_, kind) in _NEW.items()
            ),
        ],
        {**SEARCH_ROWS, **LINEAGE_SCHEMA},
        orient="row",
    ),
    table("raw", "house.gift_travel", "documents"): pl.DataFrame(
        [_pdf("500000002", pdf([], [])), _pdf("600000001", _filing())],
        {**COLUMNS, **LINEAGE_SCHEMA},
        orient="row",
    ),
}  # fmt: skip
"""By table path. 500000001 is withdrawn, 500000002 dropped after the first run, and 600000002
amends 600000001."""
