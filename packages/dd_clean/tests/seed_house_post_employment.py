"""Rows of the raw tables of ``house.post_employment``, as its scraper lands them."""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Final

import polars as pl

from duckdata.registry import table

_LIST: Final = pl.DataFrame(
    [
        (1, "MILLER,GEORGE", "MILLER, GEORGE", "01/02/2015", "01/02/2016"),
        (2, "MILLER,THE HONORABLE GEORGE", "MILLER, GEORGE", "01/02/2015", "01/02/2016"),
        (3, "LYNCH,FRANCIS, M", "LYNCH, STEPHEN F.", "3/31/2016", "3/31/2017"),
        (4, 'Duncan, Jr.,The Honorable John "Jimmy" J.', "OFC 02 CONGRESS DIST TN", "01/03/2019",
         "01/03/2020"),
        (5, "DAN,BURTON", "BURTON, DAN", "01/02/2013", "01/02/2014"),
        (6, "Doe,Jane", "COMMITTEE ON  APPROPRIATIONS", "09/30/2026", "09/30/2027"),
    ],
    ("row_no", "employee_name", "office_name", "termination_date", "lobbying_eligibility_date"),
    orient="row",
).with_columns(
    dd_effective_date=pl.col("termination_date").str.to_date("%m/%d/%Y"),
    dd_as_at_date=pl.lit(datetime(2026, 11, 6, 9, tzinfo=UTC)),
    dd_sourced_at=pl.lit(datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)),
)  # fmt: skip
RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "house.post_employment", "notifications_txt"): _LIST,
    table("raw", "house.post_employment", "notifications_xml"): _LIST.with_columns(
        pl.col("employee_name").str.replace(",", ", ", literal=True)
    ),
}
