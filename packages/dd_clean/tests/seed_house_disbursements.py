"""Three quarters of ``lake.raw.house.disbursements``: one of each layout of the detail CSV, and one
that has only its book.

The CSVs are cut from the House's, the employee apart, and read by the scraper's own ``read``.
"""

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Final

import polars as pl
from pdfs import pdf

from dd_scrape._lineage import stamp
from dd_scrape.house.disbursements import COLUMNS, HOST, Csv, File, Pdf, read

SOURCED: Final = datetime(2026, 12, 31, 23, 27, 47, tzinfo=UTC)
AS_AT: Final = datetime(2025, 2, 27, 18, 0, 5, tzinfo=UTC)
CSVS: Final[Mapping[tuple[str, Csv], str]] = {
    # a comma has split the second payee; the other office has the name of its program and class
    ("2022Q3", "detail"): """\
ORGANIZATION,PROGRAM,SORT SUBTOTAL DESCRIPTION,SORT SEQUENCE,TRANSACTION DATE,DATA SOURCE,DOCUMENT,VENDOR NAME,PERFORM START DT,PERFORM END DT,DESCRIPTION,AMOUNT   ,
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,PERSONNEL COMPENSATION,DETAIL,   ,   ,   ,DOE JANE,1-Jul-22,30-Sep-22,STAFF ASSISTANT,12000,
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,PERSONNEL COMPENSATION,SUBTOTAL,   ,   ,   ,   ,   ,   ,PERSONNEL COMPENSATION TOTALS:,12000,
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,SUPPLIES AND MATERIALS,DETAIL,8-Aug-22,AP,1584640,CITI PCARD-CNDTL CR,GOOGLE GOOGLE ST,1-Jul-22,1-Jul-22,SOFTWARE  LESS THAN  $500,-3.17
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,SUPPLIES AND MATERIALS,SUBTOTAL,   ,   ,   ,   ,   ,   ,SUPPLIES AND MATERIALS TOTALS:,-3.17,
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,SUPPLIES AND MATERIALS,SUBTOTAL,   ,   ,   ,   ,   ,   ,OFFICIAL EXPENSES OF MEMBERS TOTALS:,11996.83,
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,SUPPLIES AND MATERIALS,GRAND TOTAL FOR ORGANIZATION,   ,   ,   ,   ,   ,   ,OFFICE TOTALS:,11996.83,
FISCAL YEAR 2022 SUPPLIES AND MATERIALS,SUPPLIES AND MATERIALS,SUPPLIES AND MATERIALS,DETAIL,31-Aug-22,GL,RMS0120870,   ,1-Aug-22,31-Aug-22,OFFICE SUPPLY (TRANSFER),10.5,
FISCAL YEAR 2022 SUPPLIES AND MATERIALS,SUPPLIES AND MATERIALS,SUPPLIES AND MATERIALS,SUBTOTAL,   ,   ,   ,   ,   ,   ,SUPPLIES AND MATERIALS TOTALS:,10.5,
FISCAL YEAR 2022 SUPPLIES AND MATERIALS,SUPPLIES AND MATERIALS,SUPPLIES AND MATERIALS,SUBTOTAL,   ,   ,   ,   ,   ,   ,SUPPLIES AND MATERIALS TOTALS:,10.5,
FISCAL YEAR 2022 SUPPLIES AND MATERIALS,SUPPLIES AND MATERIALS,SUPPLIES AND MATERIALS,GRAND TOTAL FOR ORGANIZATION,   ,   ,   ,   ,   ,   ,OFFICE TOTALS:,10.5,
""",  # noqa: E501
    ("2022Q3", "summary"): """\
ORGANIZATION,PROGRAM,DESCRIPTION,YTD AMOUNT,QTD AMOUNT
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,PERSONNEL COMPENSATION,36000,12000
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,SUPPLIES AND MATERIALS,96.83,-3.17
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,OFFICIAL EXPENSES OF MEMBERS TOTALS:,36096.83,11996.83
2022 HON. JODY B. HICE,OFFICIAL EXPENSES OF MEMBERS,OFFICE TOTALS:,36096.83,11996.83
""",  # noqa: E501
    # the one quarter that pads VENDOR ID; the start year is mistyped as in 2026 Q2
    ("2024Q4", "detail"): """\
ORGANIZATION,FISCAL YEAR OR LEGISLATIVE YEAR,ORGANIZATION CODE,PROGRAM,PROGRAM CODE,SORT SUBTOTAL DESCRIPTION,BUDGET OBJECT CLASS,SORT SEQUENCE,TRANSACTION DATE,DATA SOURCE,DOCUMENT,VENDOR NAME,VENDOR ID,PERFORM START DT,PERFORM END DT,DESCRIPTION,BUDGET OBJECT CODE,AMOUNT   
2024 HON. MIKE JOHNSON,LY2024,LA04JOM,OFFICIAL EXPENSES OF MEMBERS,OTHER,RENT  COMMUNICATION  UTILITIES,23,DETAIL,7-Nov-24,AP,X0213211,CITI PCARD-COMCAST,0000033707,14-OCT-0024,13-Nov-24,UTILITIES,2360,120.45
2024 HON. MIKE JOHNSON,LY2024,LA04JOM,OFFICIAL EXPENSES OF MEMBERS,OTHER,RENT  COMMUNICATION  UTILITIES,   ,SUBTOTAL,   ,   ,   ,   ,   ,   ,   ,RENT  COMMUNICATION  UTILITIES TOTALS:,   ,120.45
2024 HON. MIKE JOHNSON,LY2024,LA04JOM,OFFICIAL EXPENSES OF MEMBERS,OTHER,RENT  COMMUNICATION  UTILITIES,   ,SUBTOTAL,   ,   ,   ,   ,   ,   ,   ,OFFICIAL EXPENSES OF MEMBERS TOTALS:,   ,120.45
2024 HON. MIKE JOHNSON,LY2024,LA04JOM,OFFICIAL EXPENSES OF MEMBERS,   ,RENT  COMMUNICATION  UTILITIES,   ,GRAND TOTAL FOR ORGANIZATION,   ,   ,   ,   ,   ,   ,   ,OFFICE TOTALS:,   ,120.45
""",  # noqa: E501, W291
    ("2024Q4", "summary"): """\
ORGANIZATION,PROGRAM,DESCRIPTION,YTD AMOUNT,QTD AMOUNT
2024 HON. MIKE JOHNSON,OFFICIAL EXPENSES OF MEMBERS,RENT  COMMUNICATION  UTILITIES,480.45,120.45
2024 HON. MIKE JOHNSON,OFFICIAL EXPENSES OF MEMBERS,OFFICIAL EXPENSES OF MEMBERS TOTALS:,480.45,120.45
2024 HON. MIKE JOHNSON,OFFICIAL EXPENSES OF MEMBERS,OFFICE TOTALS:,480.45,120.45
""",  # noqa: E501
}
BOOKS: Final[Mapping[str, bytes]] = {
    "2022Q3": pdf(
        ["2022 HON. JODY B. HICE", "DOE, JANE ..... 07/01/22 09/30/22 STAFF ASSISTANT 12,000.00"],
        ["OFFICE TOTALS: 11,996.83", "FISCAL YEAR 2022 SUPPLIES AND MATERIALS"],
        ["FISCAL YEAR 2022 SUPPLIES AND MATERIALS—Con.", "OFFICE TOTALS: 10.50"],
    ),
    "2024Q4": pdf(
        ["2024 HON. MIKE JOHNSON", "OFFICE TOTALS: 120.45"],
        [
            "Listing of Excluded Information",
            "From Previous Statement of Disbursements",
            "July 1, 2024 \N{EN DASH} September 30, 2024",
            "a complete history of specific transactions.",
            "Doe, Richard",
        ],
    ),
    "2010Q3": pdf(
        [
            "FROM JULY 1, 2010 TO SEPTEMBER 30, 2010",
            "STATEMENT OF ACCOUNTABILITY FOR APPROPRIATIONS AND OTHER",
            "Unexpended balance, July 1, 2010 $ 20,000.00",
            "Appropriations $ 0.00",
            "the Treasury 48.00",
            "48.00",
            "Total funds available 20,048.00",
            "Disbursements for salaries and expenses",
            "and canceled checks 12,075.50",
            "General fund of the Treasury 100.00",
            "Deposited in general fund of the Treasury 48.00",
            "Total funds disbursed 12,223.50",
            "Unexpended balance, September 30, 2010 $ 7,824.50",
            "SUMMARY OF TRANSACTIONS BY APPROPRIATIONS",
            "Funds available Net disbursements Transfers Unexpended balance Sep. 30, 2010",
            "Members' Representational Allowance:",
            "2008 100.00 100.00 0.00",
            "2010 19,900.00 12,075.50 7,824.50",
            "General fund receipts: 0.00 (48.00) 48.00 0.00",
            "Total: $ 20,000.00 $ 12,027.50 $ 148.00 $ 7,824.50",
            "SUMMARY OF GENERAL FUND RECEIPTS AND GIFTS TO THE",
            "Miscellaneous receipts ........ $48.00",
            "Total general fund receipts $48.00",
        ],
        [
            "DATE VOUCHER NO. PAYEE SERVICE DATES DESCRIPTION YTD AMOUNT QUARTERLY AMOUNT",
            "MEMBERS REPRESENTATION ALLOW",
            "2010 HON. JANE Q. ROE, JR.",
            "OFFICIAL EXPENSES OF MEMBERS",
            "PERSONNEL COMPENSATION ........ 36,000.00 12,000.00",
            "RENT, COMMUNICATION, UTILITIES ........ 300.00 75.50",
            "OFFICIAL EXPENSES OF MEMBERS TOTALS: 36,300.00 12,075.50",
            "OFFICE TOTALS: 36,300.00 12,075.50",
            "OFFICIAL EXPENSES OF MEMBERS",
            "PERSONNEL COMPENSATION",
            "DOE, JOHN ........ 07/01/10 09/30/10 DISTRICT OFFICE MANAGER.. ........ 12,000.00",
            "PERSONNEL COMPENSATION TOTALS: 12,000.00",
            "RENT, COMMUNICATION, UTILITIES",
            "08\N{EN DASH}02 P1 10M00100 ACME, INC ........ 07/01/10 07/31/10 TOLLS ........ 90.00",
            "VerDate Nov 24 2008 10:00",
        ],
        [
            "MEMBERS REPRESENTATION ALLOW—Con.",
            "2010 HON. JANE Q. ROE, JR.—Con.",
            "08\N{EN DASH}09 P1 10M00101 DO ........ 08/01/10 08/31/10 TOLLS .... \N{EN DASH}15.50",
            "01\N{EN DASH}05 S5 DY1008 ........ 08/01/10 08/31/10 TOLLS ........ 1.00",
            "RENT, COMMUNICATION, UTILITIES TOTALS: 75.50",
            "OFFICIAL EXPENSES OF MEMBERS TOTALS: 12,075.50",
            "OFFICE TOTALS: 12,075.50",
            "VerDate Nov 24 2008 10:00",
        ],
        [
            "Summary Tabulation of Mass Mailings and Communications",
            "July 01, 2010 \N{EN DASH} September 30, 2010",
            "U.S. Representative Pieces Address Cost Address",
            "Honorable Roe, Jane Q. 1,000 0.0030 500.00 0.0015",
        ],
        [
            "2010 Members\N{RIGHT SINGLE QUOTATION MARK} Representational Allowance",
            "Roe, Jane Q., Jr. AQ 00 $1,400,000",
        ],
        ["NAME PAGE NAME PAGE", "DOE, JOHN ........ 1"],
    ),
}
"""A page that goes on with an office says so only on the left-hand side."""


def _file(quarter: str, kind: Csv | Pdf, size: int) -> File:
    media_type: str = "text/csv" if kind in COLUMNS else "application/pdf"
    name: str = f"{quarter}%20{kind}.{media_type[-3:]}"
    url: str = f"{HOST}/sites/default/files/{name}"
    return File("archive", quarter, kind, f"SOD {kind}", "", url, media_type, size, AS_AT)


_FILES: Final = [
    *(_file(quarter, "single_volume", len(body)) for quarter, body in BOOKS.items()),
    *(_file(quarter, kind, len(text)) for (quarter, kind), text in CSVS.items()),
]


def _landed(rows: pl.DataFrame, quarter: pl.Expr) -> pl.DataFrame:
    """``rows`` with the lineage the scrape gives them."""
    ends: pl.Expr = pl.date(
        quarter.str.slice(0, 4).cast(pl.Int32), quarter.str.slice(5, 1).cast(pl.Int32) * 3, 1
    ).dt.month_end()
    return stamp(
        rows.lazy(), effective_date=ends.dt.offset_by("60d"), as_at=AS_AT, sourced_at=SOURCED
    ).collect()


def _csv(kind: Csv) -> pl.DataFrame:
    frames = [
        read(kind, file, CSVS[file.quarter, kind].encode()) for file in _FILES if file.kind == kind
    ]
    return _landed(pl.concat(frames), pl.col("quarter"))


RAW: Final[Mapping[str, pl.DataFrame]] = {
    "lake.raw.house.disbursements.files": _landed(
        pl.DataFrame(_FILES, orient="row").select(
            pl.int_range(1, pl.len() + 1, dtype=pl.Int32()).alias("row_no"),
            pl.all().exclude("last_modified"),
            pl.col("last_modified").cast(pl.Datetime("us", "UTC")),
        ),
        pl.col("quarter"),
    ),
    "lake.raw.house.disbursements.detail": _csv("detail"),
    "lake.raw.house.disbursements.summary": _csv("summary"),
    "lake.raw.house.disbursements.documents": _landed(
        pl.DataFrame(
            {
                "document_id": [file.document_id for file in _FILES[: len(BOOKS)]],
                "url": [file.url for file in _FILES[: len(BOOKS)]],
                "media_type": "application/pdf",
                "bytes": [len(body) for body in BOOKS.values()],
                "sha256": [hashlib.sha256(body).hexdigest() for body in BOOKS.values()],
                "part_no": 1,
                "parts": 1,
                "content": [*BOOKS.values()],
            },
            schema_overrides={"part_no": pl.Int32(), "parts": pl.Int32()},
        ),
        pl.col("document_id"),
    ),
}
