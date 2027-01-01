"""Rows of the raw tables of ``senate.disbursements``, as its scraper lands them.

A report GPO has whole, in two parts and again in the congressional series, a scan whose title does
not say what period it covers, and the two scans of a report in two volumes.
"""

from collections.abc import Mapping
from datetime import UTC, date, datetime
from hashlib import sha256
from io import BytesIO
from typing import Final

import polars as pl
from pdfs import pdf
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from duckdata.registry import table

_READ: Final = datetime(2027, 1, 1, 4, 39, 28, tzinfo=UTC)
_CONTENT: Final = "https://www.govinfo.gov/content/pkg/"
SIGNED, SERIES, SCAN, VOLUME_1, VOLUME_2 = PACKAGES = (
    "GPO-CDOC-119sdoc8",
    "CDOC-119sdoc8",
    "SERIALSET-00494_00_00-026-0028-0000",
    "SERIALSET-14087_00_00-002-0019-0001",
    "SERIALSET-14088_00_00-002-0019-0002",
)


def _mods(title: str, citation: str, about: Mapping[str, str]) -> str:
    fields: str = "".join(f"<{k}>{v}</{k}>" for k, v in about.items())
    return (
        '<mods xmlns="http://www.loc.gov/mods/v3" version="3.3"><extension>'
        "<collectionCode>SENATE</collectionCode></extension>"
        f"<extension>{fields}</extension><titleInfo><title>{title}</title></titleInfo>"
        f'<identifier type="preferred citation">{citation}</identifier></mods>'
    )


def _volume(part: int) -> str:
    return _mods(
        f"Report of the Secretary of the Senate, October 1, 1991, to March 31, 1992. Part {part}",
        "S. Doc. 102-19",
        {"docClass": "SDOC", "documentNumber": "19", "documentPart": f"{part}", "congress": "102",
         "session": "2", "serialSetNumber": f"1408{6 + part}"},
    )  # fmt: skip


_RECORDS: Final[Mapping[str, tuple[date, str]]] = {
    SIGNED: (
        date(2026, 11, 24),
        _mods(
            "Report of the Secretary of the Senate: April 1, 2026 to September 30, 2026",
            "S. Doc. 119-8",
            {"docClass": "SDOC", "number": "8", "congress": "119", "session": "2"},
        ),
    ),
    SERIES: (
        date(2026, 9, 30),
        _mods(
            "REPORT OF THE SECRETARY OF THE SENATE PART I",
            "S. Doc. 119-8",
            {"docClass": "SDOC", "number": "8", "congress": "119", "session": "2"},
        ),
    ),
    SCAN: (
        date(1847, 1, 4),
        _mods(
            "Report of the Secretary of the Senate of expenditures from the contingent fund",
            "S. Doc. 29-28",
            {"docClass": "SDOC", "documentNumber": "28", "congress": "29", "session": "2",
             "serialSetNumber": "494", "browseSerial": "00494_00_00;Serial No. 494;1-71"},
        ),
    ),
    VOLUME_1: (date(1992, 3, 31), _volume(1)),
    VOLUME_2: (date(1992, 3, 31), _volume(2)),
}  # fmt: skip
"""The date of issue and the catalogue record of each package."""
ALTO: Final = b"""<alto xmlns="http://www.loc.gov/standards/alto/ns-v2#"><Description>
<MeasurementUnit>pixel</MeasurementUnit><OCRProcessing ID="O"><ocrProcessingStep>
<processingDateTime>2014-05-01</processingDateTime><processingSoftware>
<softwareName>FineReader</softwareName><softwareVersion>11</softwareVersion></processingSoftware>
</ocrProcessingStep></OCRProcessing></Description><Layout><Page ID="P" HEIGHT="90" WIDTH="60">
<PrintSpace HPOS="0" VPOS="0" WIDTH="60" HEIGHT="90">
<TextBlock ID="B1" HPOS="1" VPOS="2" WIDTH="50" HEIGHT="20" language="en-US">
<Shape><Polygon POINTS="1,2 51,22"/></Shape>
<TextLine HPOS="1" VPOS="2" WIDTH="50" HEIGHT="8">
<String CONTENT="expended" HPOS="1" VPOS="2" WIDTH="20" HEIGHT="8" WC="0.9"/><SP WIDTH="1"/>
<String CONTENT="during" HPOS="22" VPOS="2" WIDTH="9" HEIGHT="8" WC="0.7"/><SP/>
<String CONTENT="the" HPOS="32" VPOS="2" WIDTH="9" HEIGHT="8" WC="0.8"/><SP/>
<String CONTENT="year" HPOS="42" VPOS="2" WIDTH="5" HEIGHT="8" WC="0.8"/><SP/>
<String CONTENT="end" HPOS="48" VPOS="2" WIDTH="3" HEIGHT="8" WC="0.8" SUBS_TYPE="HypPart1"
 SUBS_CONTENT="ending"/><HYP CONTENT="&#173;"/></TextLine>
<TextLine HPOS="1" VPOS="12" WIDTH="50" HEIGHT="8">
<String CONTENT="ing" HPOS="1" VPOS="12" WIDTH="9" HEIGHT="8" WC="0.8" SUBS_TYPE="HypPart2"
 SUBS_CONTENT="ending"/><SP/>
<String CONTENT="on" HPOS="12" VPOS="12" WIDTH="5" HEIGHT="8" WC="0.8"/><SP/>
<String CONTENT="the" HPOS="18" VPOS="12" WIDTH="5" HEIGHT="8" WC="0.8"/><SP/>
<String CONTENT="5th" HPOS="24" VPOS="12" WIDTH="5" HEIGHT="8" WC="0.8"/><SP/>
<String CONTENT="December," HPOS="30" VPOS="12" WIDTH="12" HEIGHT="8" WC="0.8"/><SP/>
<String CONTENT="1846" HPOS="44" VPOS="12" WIDTH="5" HEIGHT="8" WC="0.8" STYLE="superscript"/>
</TextLine></TextBlock>
<GraphicalElement HPOS="0" VPOS="40" WIDTH="60" HEIGHT="1"/></PrintSpace></Page></Layout></alto>"""
_KINDS: Final[Mapping[str, tuple[str, str, str]]] = {
    "pdf": ("pdf", "application/pdf", "fmt/276"),
    "htm": ("html", "text/html", "fmt/96"),
    "xml": ("alto", "text/xml", "fmt/101"),
    "gif": ("thumbnails", "image/gif", "fmt/4"),
}
_COVER: Final = (
    b"<html><body><pre>\n\n\n 119th\tCongress  R&amp;E\n\n\n\nPart I </pre></body></html>"
)
_SUMMARY: Final = """
50 30 APPROPRIATION TITLE
50 540 BALANCE AS OF
70 30 0130
78 30 SENATORS OFFICIAL PERSONNEL
86 120 2026
86 180 1,000.00
86 240 0.00
86 300 0.00
86 360 0.00
86 420 -760.50
86 540 239.50
94 120 Totals
94 180 1,000.00
94 240 0.00
94 300 0.00
94 360 0.00
94 420 -760.50
94 540 239.50"""
_SHEET: Final = """
50 30 DETAILED AND SUMMARY STATEMENT OF EXPENDITURES|b
70 40 SENATOR JANE ROE|b
70 40 SENATOR|b
70 250 DESCRIPTION|b
70 350 NET FUNDS|b
70 440 NET EXPENDITURES FOR|b
70 540 TOTAL FUNDING|b
78 450 THE PERIOD OF|b
86 450 04/01/2026 THRU|b
94 450 09/30/2026|b
86 40 Funding Year 2026|b
102 40 SENATORS OFFICIAL PERSONNEL AND OFFICE EXPENSE ACCOUNT|b
102 240 Authorization
102 380 1,000.00
110 240 Supplementals
110 380 0.00
118 240 Transfers
118 380 0.00
126 240 Resc / Withdrawals
126 380 0.00
134 240 Net Payroll Expenses
134 480 -700.00
134 550 -700.00
142 240 Travel and Transportation of Persons
142 480 -60.50
142 550 -60.50
150 240 ORGANIZATION TOTALS|b
150 380 1,000.00
150 480 -760.50
150 550 -760.50
158 240 UNEXPENDED BALANCE AS OF 09/30/2026|b
158 550 239.50
180 40 DOCUMENT NO.|b
180 120 DATE|b
180 190 PAYEE NAME|b
180 290 OBLIGATION/SERVICE|b
180 420 DESCRIPTION|b
180 540 AMOUNT|b
188 120 POSTED|b
196 290 START|b
196 330 END|b
220 40 DV1
220 120 05/06/2026
220 190 CITIBANK
220 290 04/01/2026
220 330 04/02/2026
220 420 TRAIN
220 550 40.00
228 420 WASHINGTON TO DOVER
236 420 TAXI
236 550 20.00
244 300 TRAVEL AND TRANSPORTATION OF PERSONS|b
244 550 60.50|b
252 40 DV2
252 120 05/07/2026
252 190 THE SERGEANT
252 420 TAXI
252 550 5.00
260 420 TAXI
260 550 -5.00
268 190 DOE, JOHN Q
268 420 CLERK FROM JUL. 1
268 550 700.00
276 300 PERSONNEL COMP. FULL-TIME PERMANENT
276 550 700.00
284 300 NET PAYROLL EXPENSES|b
284 550 700.00|b"""
_MAIL: Final = """
50 200 OFFICIAL MAIL ALLOCATIONS AND MASS MAIL VOLUMES AND COSTS FOR THE QUARTER ENDING 6/30/25
70 30 OFFICE
70 180 FY 2026
90 30 ROE
90 180 $41,000.00
90 380 0.010000
90 480 20.50
90 550 0.002500
92 280 1,200
100 30 RULES COMMITTEE
100 280 0
100 480 0.00"""
"""The pages of a report: how far down and across each text is, and whether it is bold. The sum for
travel is half a dollar more than its lines, and the heading for mail has the wrong year."""


def _report() -> bytes:
    writer = PdfWriter()
    fonts = DictionaryObject()
    for name, base in (("/R", "/Helvetica"), ("/B", "/Helvetica-Bold")):
        fonts[NameObject(name)] = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject(base),
                NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
            }
        )
    for placed in (_SUMMARY, _SHEET, _MAIL):
        page = writer.add_blank_page(612, 792)
        shown: str = ""
        for line in placed.strip().splitlines():
            top, left, text = line.split(" ", 2)
            font: str = "B" if text.endswith("|b") else "R"
            at: str = f"{left} {792 - int(top)}"
            shown += f"BT /{font} 6 Tf {at} Td ({text.removesuffix('|b')}) Tj ET\n"
        content = DecodedStreamObject()
        content.set_data(shown.encode())
        page[NameObject("/Contents")] = content
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
    sent = BytesIO()
    writer.write(sent)
    return sent.getvalue()


_FILES: Final[list[tuple[str, str, bytes]]] = [
    (SIGNED, f"{SIGNED}.pdf", _report()),
    (SIGNED, f"{SIGNED}-1.pdf", pdf(["Part I"])),
    (SIGNED, f"{SIGNED}-2.pdf", pdf(["Part II"], ["Section D"])),
    (SERIES, f"{SERIES}-pt1.pdf", pdf(["Part I of the series"])),
    (SERIES, f"{SERIES}-pt1.htm", _COVER),
    (SCAN, f"{SCAN}.pdf", pdf(["Expenditures"])),
    (SCAN, f"{SCAN}-0551.xml", ALTO),
    (SCAN, f"{SCAN}-0551.gif", b"a thumbnail"),
    *((p, f"{p}{end}", sent)
      for p in (VOLUME_1, VOLUME_2)
      for end, sent in ((".pdf", pdf([p])), ("-0003.xml", p.encode()))),
]  # fmt: skip
LACKING: Final = (
    f"{SCAN}-0551.gif",
    f"{VOLUME_1}-0003.xml",
    f"{VOLUME_2}-0003.xml",
    f"{VOLUME_2}.pdf",
)
"""Files GPO has which have not landed."""


def _lineage(rows: pl.DataFrame) -> pl.DataFrame:
    return rows.with_columns(
        dd_effective_date=pl.col("package_id").replace_strict(
            {p: issued for p, (issued, _) in _RECORDS.items()}, return_dtype=pl.Date()
        ),
        dd_as_at_date=pl.lit(_READ),
        dd_sourced_at=pl.lit(_READ),
    )


_PACKAGE_FILES: Final = pl.DataFrame(
    [
        (
            package, name, f"{_CONTENT}{package}/{_KINDS[name[-3:]][0]}/{name}",
            _KINDS[name[-3:]][1], len(sent), sha256(sent).hexdigest(), _KINDS[name[-3:]][2],
            "a format", None, f"D{n}",
        )
        for n, (package, name, sent) in enumerate(_FILES)
    ],
    {
        **dict.fromkeys(("package_id", "file_name", "url", "media_type"), pl.String()),
        "bytes": pl.Int64(),
        **dict.fromkeys(("sha256", "format_key", "format_note"), pl.String()),
        **dict.fromkeys(("signer", "object_id"), pl.String()),
    },
    orient="row",
)  # fmt: skip
RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "senate.disbursements", "report_files"): _lineage(
        pl.DataFrame(
            {
                "package_id": [SIGNED] * 3,
                "period": ["April 1, 2026 to September 30, 2026"] * 3,
                "details_url": [f"https://www.govinfo.gov/app/details/{SIGNED}/context"] * 3,
                "file_label": ["Full Report", "Part I", "Part II"],
                "url": [f"{_CONTENT}{SIGNED}/pdf/{SIGNED}{n}.pdf" for n in ("", "-1", "-2")],
                "file_size": ["12 MB", "6.3 MB", "6.6 MB"],
            }
        )
    ),
    table("raw", "senate.disbursements", "senate_documents"): _lineage(
        pl.DataFrame(
            {
                "browse_path": ["029th Congress (1845-1847)/SDOC/[0 - 99]"],
                "row_no": pl.Series([28], dtype=pl.Int32()),
                "package_id": [SCAN],
                "title": [
                    "Report :;of expenditures;U.S. Congressional Serial Set No. 494 - Documents"
                ],
                "document": ["S. Doc. 29-28 - Report :: of expend..."],
                "publish_date": ["January 4, 1847"],
                "pdf_file": [f"{SCAN}/pdf/{SCAN}.pdf"],
                "pdf_size": ["512.0 KB"],
            }
        )
    ),
    table("raw", "senate.disbursements", "packages"): _lineage(
        pl.DataFrame(
            [(p, f"https://www.govinfo.gov/metadata/pkg/{p}/mods.xml", mods)
             for p, (_, mods) in _RECORDS.items()],
            ("package_id", "url", "mods"),
            orient="row",
        )
    ),
    table("raw", "senate.disbursements", "package_files"): _lineage(_PACKAGE_FILES),
    table("raw", "senate.disbursements", "documents"): _lineage(
        _PACKAGE_FILES.select(
            "package_id", "url", "media_type", "bytes", "sha256", document_id="file_name"
        )
        .with_columns(
            part_no=pl.lit(1, pl.Int32()),
            parts=pl.lit(1, pl.Int32()),
            content=pl.Series([sent for *_, sent in _FILES], dtype=pl.Binary()),
        )
        .filter(~pl.col("document_id").is_in(LACKING))
    ).drop("package_id"),
}  # fmt: skip
