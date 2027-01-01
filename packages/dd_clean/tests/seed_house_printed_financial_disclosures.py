"""Rows of the raw tables of ``house.printed_financial_disclosures``: a volume of two."""

from collections.abc import Mapping
from datetime import date
from typing import Final

import polars as pl
from pdfs import pdf
from seed_house_disbursement_scans import ALTO, Package, raw

RAW: Final[Mapping[str, pl.DataFrame]] = raw(
    "house.printed_financial_disclosures",
    [
        Package(
            "SERIALSET-13693_00_00-002-0236-0000",
            "HDOC",
            "Financial disclosure reports of Members of the U.S. House of Representatives of the "
            "99th Congress from January 1, 1985, to December 31, 1985 (Volume 2 of 2). June 18, "
            "1986. -- Referred to the Committee on Standards of Official Conduct",
            date(1986, 6, 18),
            1,
            {
                "citation": "H. Doc. 99-236",
                "documentNumber": "236",
                "serialSetNumber": "13693",
                "browseSerial": "13693_00_00;Serial No. 13693 - House Documents;",
            },
            {".pdf": pdf(["Form A"]), "-0003.xml": ALTO, "-0003.gif": b"a thumbnail"},
            (".pdf", "-0003.xml"),
        )
    ],
)
