"""Rows of the raw tables of ``house.disbursement_scans``, as its scraper lands them.

A volume landed whole, whose images GPO numbers from 551 on; a committee print, which has no
thumbnails and of which the PDF alone has landed, with a page more than it should have; and a letter
of which nothing has.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Final, NamedTuple

import polars as pl
from pdfs import pdf

from duckdata.registry import KnownDatasetName, table

_READ: Final = datetime(2027, 1, 1, 4, 39, 28, tzinfo=UTC)
_CONTENT: Final = "https://www.govinfo.gov/content/pkg/"
VOLUME, PRINT, LETTER = (
    "SERIALSET-12948_02_00-002-0155-0000",
    "CPRT-91HPRT32075",
    "SERIALSET-00741_00_00-016-0021-0000",
)
ALTO: Final = b"""<alto xmlns="http://www.loc.gov/standards/alto/ns-v2#"><Description xmlns="">
<MeasurementUnit>pixel</MeasurementUnit><sourceImageInformation><fileName>551.jp2</fileName>
</sourceImageInformation><OCRProcessing ID="O"><ocrProcessingStep><processingSoftware>
<softwareName>tesseract 5.1.0</softwareName></processingSoftware></ocrProcessingStep>
</OCRProcessing></Description><Layout xmlns=""><Page ID="P" HEIGHT="90" WIDTH="60">
<PrintSpace HPOS="0" VPOS="0" WIDTH="60" HEIGHT="90">
<TextBlock ID="B1" HPOS="1" VPOS="2" WIDTH="50" HEIGHT="20">
<Shape><Polygon POINTS="1,2 51,22"/></Shape>
<TextLine HPOS="1" VPOS="2" WIDTH="50" HEIGHT="8" CS="1">
<String CONTENT="Salary" HPOS="1" VPOS="2" WIDTH="20" HEIGHT="8" WC="0.9"/><SP WIDTH="1"/>
<String CONTENT="sta" HPOS="48" VPOS="2" WIDTH="3" HEIGHT="8" WC="0.5" SUBS_TYPE="HypPart1"
 SUBS_CONTENT="stationery"/><HYP CONTENT="&#173;"/></TextLine>
<TextLine HPOS="1" VPOS="12" WIDTH="50" HEIGHT="8">
<String CONTENT="tionery" HPOS="1" VPOS="12" WIDTH="9" HEIGHT="8" WC="0.7" SUBS_TYPE="HypPart2"
 SUBS_CONTENT="stationery" STYLE="superscript"/></TextLine></TextBlock>
<GraphicalElement HPOS="0" VPOS="40" WIDTH="60" HEIGHT="1"/></PrintSpace></Page></Layout></alto>"""


class Package(NamedTuple):
    """A package as GPO has it."""

    package_id: str
    kind: str
    title: str
    issued: date
    pages: int
    about: Mapping[str, str]
    """Of the record's own extension, beside kind and Congress."""
    files: Mapping[str, bytes]
    """All there are, by what the name has after the package's id."""
    landed: Sequence[str]
    """Those of ``files`` the lake has."""


def raw(dataset: KnownDatasetName, packages: Sequence[Package]) -> dict[str, pl.DataFrame]:
    """The raw tables of ``dataset`` with ``packages``, by table path."""
    media: dict[str, tuple[str, str]] = {
        "pdf": ("pdf", "application/pdf"),
        "xml": ("alto", "text/xml"),
        "gif": ("thumbnails", "image/gif"),
    }
    files = pl.DataFrame(
        [
            (p.package_id, p.package_id + end, media[end[-3:]][1], len(sent),
             sha256(sent).hexdigest(),
             f"{_CONTENT}{p.package_id}/{media[end[-3:]][0]}/{p.package_id}{end}",
             sent, end in p.landed)
            for p in packages
            for end, sent in p.files.items()
        ],
        ["package_id", "file_name", "media_type", "bytes", "sha256", "url", "content", "landed"],
        orient="row",
    )  # fmt: skip
    issued: dict[str, date] = {p.package_id: p.issued for p in packages}
    return {
        table("raw", dataset, name): rows.with_columns(
            dd_effective_date=pl.lit(_READ.date())
            if name == "listing"
            else pl.col("package_id").replace_strict(issued, return_dtype=pl.Date()),
            dd_as_at_date=pl.lit(_READ),
            dd_sourced_at=pl.lit(_READ),
        ).drop("package_id" if name == "documents" else ())
        for name, rows in {
            "listing": pl.DataFrame(
                [
                    ("091st Congress (1969-1971)", n, p.package_id, f"{p.title};The volume",
                     f"H. Doc. - {p.title}", "The volume. Committee.", f"{p.issued:%B %-d, %Y}",
                     f"{p.package_id}/pdf/{p.package_id}.pdf", "D512.0 MB")
                    for n, p in enumerate(packages, 1)
                ],
                ["browse_path", "row_no", "package_id", "title", "browse_line1", "browse_line2",
                 "publish_date", "pdf_file", "pdf_size"],
                orient="row",
            ).with_columns(pl.col("row_no").cast(pl.Int32)),
            "packages": pl.DataFrame(
                [
                    (p.package_id, p.package_id.partition("-")[0], p.kind, p.title, p.issued,
                     f"{p.pages} p.", date(2026, 3, 3), date(2026, 4, 4),
                     '<mods xmlns="http://www.loc.gov/mods/v3"><extension>'
                     f"<docClass>{p.kind}</docClass><congress>91</congress><session>1</session>"
                     + "".join(f"<{k}>{v}</{k}>" for k, v in p.about.items())
                     + f'</extension><titleInfo type="main"><title>{p.title}</title></titleInfo>'
                     "</mods>")
                    for p in packages
                ],
                ["package_id", "collection_code", "doc_class", "title", "date_issued",
                 "page_extent", "date_ingested", "record_change_date", "mods"],
                orient="row",
            ),
            "files": files.drop("content", "landed"),
            "documents": files.filter("landed").select(
                "package_id", "url", "media_type", "bytes", "sha256", "content",
                document_id="file_name", part_no=pl.lit(1, pl.Int32()), parts=pl.lit(1, pl.Int32()),
            ),
        }.items()
    }  # fmt: skip


RAW: Final[Mapping[str, pl.DataFrame]] = raw(
    "house.disbursement_scans",
    [
        Package(
            VOLUME,
            "HDOC",
            "Report of the Clerk of the House from January 1, 1971, to June 30, 1971. "
            "September 8, 1971. -- Referred to the Committee on House Administration",
            date(1971, 9, 8),
            2,
            {
                "citation": "H. Doc. 92-155",
                "documentNumber": "155",
                "serialSetNumber": "12948-2",
                "browseSerial": "12948_02_00;Serial No. 12948-2 - House Documents, Vol. 5-2;",
            },
            {
                ".pdf": pdf(["Salary of ccccsccecscccs clerks"], []),
                "-0551.xml": ALTO,
                "-0552.xml": ALTO.replace(b"Salary", b"Pay"),
                "-0551.gif": b"a thumbnail",
                "-0552.gif": b"another",
            },
            (".pdf", "-0551.xml", "-0552.xml"),
        ),
        Package(
            PRINT,
            "HPRT",
            "Detailed statement of disbursements.January 1 to June 30, 1969.",
            date(1969, 1, 1),
            1,
            {"jacketId": "32-075"},
            {".pdf": pdf(["Statement"], []), "-0001.xml": ALTO},
            (".pdf",),
        ),
        Package(
            LETTER,
            "HMDOC",
            "Contingent expenses. Letter from the Clerk, transmitting a statement. "
            "January 4, 1854. -- Laid on the table",
            date(1854, 1, 4),
            1,
            {"citation": "H. Misc. Doc. 33-21", "documentNumber": "21", "serialSetNumber": "741"},
            {".pdf": pdf(["A letter"]), "-0023.xml": ALTO, "-0023.gif": b"a third"},
            (),
        ),
    ],
)
