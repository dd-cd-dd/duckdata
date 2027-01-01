"""Rows of the raw tables of ``senate.post_employment``, as its scraper lands them."""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Final

import polars as pl

from duckdata.registry import table

_SITE: Final = "https://www.senate.gov/legislative/termination_disclosure/"
_READ: Final = datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)
_ARCHIVED: Final = datetime(2026, 9, 2, 12, tzinfo=UTC)
"""The archive is the last changed of the reports of 2025, and that of 2026 of all."""
_REPORTS: Final = pl.DataFrame(
    [
        (1, "report2026.xml", "2026", True, datetime(2026, 11, 2, tzinfo=UTC), 2, ""),
        (2, "2025/report2025.xml", "2025", True, _ARCHIVED, 2, "* Not required by statute."),
        (3, "report2025.xml", "2025", True, datetime(2026, 2, 4, tzinfo=UTC), 3, ""),
        (4, "report2014.xml", "2014", False, None, None, ""),
    ],
    ("row_no", "filename", "label", "served", "last_modified", "people", "note"),
    orient="row",
)
_SEPARATIONS: Final = pl.DataFrame(
    [
        ("report2026.xml", 1, "Rey Anthony", None, "Lastre", "SENATOR MOODY", "02/02/2026",
         "02/01/2027", ""),
        ("report2026.xml", 2, "JANE", "Q", "DOE", "ARMED SERVICES (R) ", "09/01/2026",
         "08/31/2027", ""),
        ("2025/report2025.xml", 1, "Marco", " ", "Rubio", "SENATOR RUBIO", "01/20/2025",
         "01/19/2027", ""),
        ("2025/report2025.xml", 2, "Ann", "B", "Roe Jr.", "SENATOR SMITH (OR)", "03/01/2025",
         "02/29/2026", "*"),
        ("report2025.xml", 1, "MARCO", " ", "RUBIO", "SENATOR RUBIO", "01/20/2025", "01/19/2027",
         ""),
        ("report2025.xml", 2, "Ann", "B", "Roe Jr.", "SENATOR SMITH (OR)", "03/01/2025",
         "02/29/2026", ""),
        ("report2025.xml", 3, "Rey Anthony", None, "Lastre", "SENATOR MOODY", "01/30/2026",
         "01/29/2027", ""),
    ],
    ("filename", "row_no", "first", "middle", "last", "office_name", "begin_date", "end_date",
     "mark"),
    orient="row",
)  # fmt: skip
_PAGES: Final = ("post-employment.htm", "report2026.htm", "2025/report2025.htm", "report2025.htm")
_HTML: Final = (
    "<html><head><title>Post Employment</title><script>token</script></head>"
    "<body><table><tr><td>Doe,\n JANE Q</td><td>R&amp;D</td></tr></table><p>*&nbsp;Note</p></body>"
)
_LINEAGE: Final[Mapping[str, pl.Expr]] = {
    "dd_effective_date": pl.lit(_READ.date()),
    "dd_as_at_date": pl.lit(_READ),
    "dd_sourced_at": pl.lit(_READ),
}
RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "senate.post_employment", "reports"): _REPORTS.with_columns(
        linked_from=pl.lit("/legislative/termination_disclosure/post-employment.htm"),
        bytes=pl.when("served").then(pl.lit(1000, pl.Int64())),
        sha256=pl.when("served").then(pl.lit("ab")),
        **_LINEAGE,
    ),
    table("raw", "senate.post_employment", "separations"): _SEPARATIONS.join(
        _REPORTS.select("filename", dd_as_at_date="last_modified"), on="filename"
    ).with_columns(
        dd_effective_date=pl.col("begin_date").str.to_date("%m/%d/%Y"), dd_sourced_at=pl.lit(_READ)
    ),
    table("raw", "senate.post_employment", "pages"): pl.DataFrame(
        {"filename": _PAGES}
    ).with_columns(
        url=_SITE + pl.col("filename"),
        bytes=pl.lit(len(_HTML), pl.Int64()),
        sha256=pl.lit("cd"),
        content=pl.lit(_HTML),
        **_LINEAGE,
    ),
}
