"""Raw rows of the House's foreign travel reports: two days of the Record, and the Clerk's files.

The tables are cut down from those of September 11, 2013, with the columns where the Record sets
them. ``AMENDED`` prints the first day's report again with another airfare.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Final

import polars as pl
from pdfs import pdf

from duckdata.registry import table

type Cells = tuple[str, str, str, str, str, str, str, str]
"""A row: name, arrival, departure, country, then per diem, transportation, other and total."""

SOURCED: Final = datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)
AS_AT: Final = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
RULE: Final = "-" * 192


def report(committee: str, rows: Sequence[Cells], *, amended: bool = False) -> str:
    """A report as the Record sets it, with dots where a figure is missing."""
    lines: list[str] = [] if rows else ["Please Note: If no expenditures, check here. x"]
    for name, arrival, departure, country, *dollars in rows:
        cells: str = "  ".join(f"{'.' * 11}  {cell or '.' * 11:>11}" for cell in dollars)
        total: bool = "total" in name
        days: str = f"{arrival or '.' * 8:>8}  {departure or '.' * 10:>10}"
        place: str = "." * 25 if total else f"{country:.<25}" if country else "." * 25
        lines.append(f"{f'{name:.<39}' if name else ' ' * 39}  {days}  {place}  {cells}")
    return "\n".join(
        (
            (
                f"{'AMENDED ' if amended else ''}REPORT OF EXPENDITURES FOR OFFICIAL FOREIGN "
                f"TRAVEL, {committee}, HOUSE OF REPRESENTATIVES, EXPENDED "
                "BETWEEN APR. 1 AND JUNE 30, 2013"
            ),
            RULE,
            f"{'Date':>53}{'Per diem':>50}{'Transportation':>26}",
            "       Name of Member or employee",
            RULE,
            *lines,
            RULE,
            "\\1\\ Per diem constitutes lodging and meals.",
            "\\3\\ Military air transportation.",
            "HON. HAROLD ROGERS, Chairman, July 30,",
            " 2013.",
            "",
        )
    )


def document(issue: str, *reports: str) -> str:
    """A text of the Record with ``reports``."""
    top: str = f"[Congressional Record Volume 159, {issue}]\n[House]\n[Pages H5506-H5511]"
    return "\n\n".join((top, *reports))


APPROPRIATIONS: Final[Sequence[Cells]] = [
    ("Hon. Kay Granger", "5/24", "5/27", "Jordan", "1,141.71", "(\\3\\)", "", "1,141.71"),
    ("", "5/27", "5/28", "Israel & Gaza", "200.00", "", "", "200.00"),
    ("    Commercial airfare", "", "", "", "", "8,506.40", "", "8,506.40"),
    ("Tim Morrison", "5/24", "5/27", "Jordan", "(Lodging)", "", "", ""),
    ("      Committee total", "", "", "", "1,341.71", "8,506.40", "", "9,848.11"),
]
AGAIN: Final[Sequence[Cells]] = [
    *APPROPRIATIONS[:2],
    ("    Commercial airfare", "", "", "", "", "9,000.00", "", "9,000.00"),
    ("      Committee total", "", "", "", "1,341.71", "9,000.00", "", "10,341.71"),
]
IRELAND: Final[Sequence[Cells]] = [("Tim Reif", "5/27", "5/30", "Ireland", "", "", "", "")]
FIRST: Final = document(
    "Number 119 (Wednesday, September 11, 2013)",
    report("COMMITTEE ON APPROPRIATIONS", APPROPRIATIONS),
    report("COMMITTEE ON RULES", []),
)
AMENDED: Final = document(
    "Number 141 (Saturday, October 12, 2013)",
    report("COMMITTEE ON APPROPRIATIONS", AGAIN, amended=True),
)
TEXTS: Final[Mapping[str, tuple[date, str]]] = {
    "CREC-2013-09-11-pt1-PgH5506.htm": (date(2013, 9, 11), FIRST.replace("&", "&amp;")),
    "CREC-2013-10-12-pt1-PgH6610.htm": (date(2013, 10, 12), AMENDED.replace("&", "&amp;")),
    "2013q3sep11.txt": (
        date(2013, 9, 11),
        FIRST.replace("\n", "\r\n").replace("FOREIGN", "<strong>FOREIGN</strong>"),
    ),
    "2013q4nov20.txt": (
        date(2013, 11, 20),
        document(
            "Number 164 (Wednesday, November 20, 2013)",
            report("DELEGATION TO IRELAND", IRELAND),
        ).replace("\n", "\r\n"),
    ),
}
"""By file name: the Clerk's has the first day again, lacks the second and has one of his own."""
SCAN: Final = pdf(
    [
        "REPORT OF EXPENDITURES FOR OFFICIAL FOREIGN TRAVEL, COMMITTEE ON THE",
        "JUDICIARY, U.S. HOUSE OF REPRESENTATIVES, EXPENDED BETWEEN",
        "OCT. 1 AND DEC. 31 , 1987",
    ]
)


def _raw(name: str, rows: Sequence[Mapping[str, object]], days: Sequence[date]) -> pl.DataFrame:
    """``rows`` with the types of the raw table ``name`` and their lineage."""
    return pl.DataFrame(rows, infer_schema_length=None).with_columns(
        pl.col(pl.Int64).exclude("bytes").cast(pl.Int32),
        dd_effective_date=pl.Series(days),
        dd_as_at_date=pl.lit(AS_AT),
        dd_sourced_at=pl.lit(SOURCED),
    )


_DAYS: Final = [date(2026, 11, 7)] * 2
_PDFS: Final = {
    "CREC-2013-09-11-pt1-PgH5506.pdf": (date(2013, 9, 11), pdf(["COMMITTEE ON APPROPRIATIONS"])),
    "GPO-CRECB-1988-pt4-3-1.pdf": (date(1988, 3, 22), SCAN),
}
RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "house.foreign_travel", name): _raw(name, rows, days)
    for name, rows, days in (
        (
            "searches",
            [
                {"year": "2013", "quarter": "q3", "quarter_name": "3rd Quarter"}
                | {"message": "", "reports": 1},
                {"year": "2013", "quarter": "q1", "quarter_name": "1st Quarter"}
                | {"message": "No reports meet your criteria.", "reports": 0},
            ],
            _DAYS,
        ),
        (
            "search_results",
            [
                {"year": "2013", "quarter": "q3", "row_no": 1, "report_date": "September 11"}
                | {"pdf_href": "", "txt_href": "foreign-reports/2013q3sep11.txt"},
            ],
            [date(2013, 9, 11)],
        ),
        (
            "record_sections",
            [
                {"search": "daily", "year": "2013", "title": "EXPENDITURE REPORTS"}
                | {"package_id": "CREC-2013-09-11", "granule_id": "CREC-2013-09-11-pt1-PgH5506"}
                | {"collection_code": "CREC", "line1": "159 Cong. Rec. H5506"}
                | {"line2": "Congressional Record. Wednesday, September 11, 2013."}
                | {"url": "https://gpo.example/html/CREC-2013-09-11-pt1-PgH5506.htm"}
                | {"pdf_file": "pdf/CREC-2013-09-11-pt1-PgH5506.pdf", "pdf_size": "225.5 KB"}
                | {"html_file": "html/CREC-2013-09-11-pt1-PgH5506.htm", "html_size": "7.6 KB"},
                {"search": "bound", "year": "1988", "title": "Volume 134"}
                | {"package_id": "GPO-CRECB-1988-pt4"}
                | {"collection_code": "GPO;CRECB", "line1": "134 Cong. Rec. (Bound)"}
                | {"line2": "Congressional Record (Bound Edition). Tuesday, March 22, 1988."}
                | {"url": "https://gpo.example/GPO-CRECB-1988-pt4"},
            ],
            _DAYS,
        ),
        (
            "report_texts",
            [
                {"filename": name, "url": f"https://clerk.example/{name}"}
                | {"media_type": "text/plain", "encoding": "utf-8", "bytes": len(text.encode())}
                | {"sha256": sha256(text.encode()).hexdigest(), "content": text}
                for name, (_, text) in TEXTS.items()
            ],
            [day for day, _ in TEXTS.values()],
        ),
        (
            "documents",
            [
                {"document_id": name, "url": f"https://gpo.example/{name}"}
                | {"media_type": "application/pdf", "bytes": len(content)}
                | {"sha256": sha256(content).hexdigest(), "part_no": 1, "parts": 1}
                | {"content": content}
                for name, (_, content) in _PDFS.items()
            ],
            [day for day, _ in _PDFS.values()],
        ),
    )
}
