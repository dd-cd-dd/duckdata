"""House: the printed reports of what the House paid and to whom, 1823 to 1994, as scanned by GPO.

``lake.raw.house.disbursement_scans`` into ``lake.data.house.disbursement_scans``: ``volumes``, a
row per printed report, and the tables ``dd_clean.house._govinfo_scans`` makes of any such scans.
The lines of the accounts are not read out of the pages.
The columns: ``incubator/V86__data_house_disbursement_scans.sql``; the rules:
``docs/knowledge-base/house/disbursement_scans/clean_tables.md``.
"""

from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, Table, columns
from dd_clean.house import _govinfo_scans
from duckdata.registry import table


class Volumes(TypedDict, closed=True):
    """The columns of ``volumes``."""

    package_id: nw.String
    collection_code: nw.String
    title: nw.String
    report_kind: nw.String
    period_start: nw.Date
    period_end: nw.Date
    period_basis: nw.String
    period_source: nw.String
    congress: nw.Int32
    session: nw.Int32
    citation: nw.String
    document_kind_code: nw.String
    document_kind_name: nw.String
    document_no: nw.Int32
    jacket_no: nw.String
    serial_set_no: nw.String
    serial_set_title: nw.String
    committee_name: nw.String
    issue_date: nw.Date
    issue_date_basis: nw.String
    title_date: nw.Date
    page_count: nw.Int32
    pdf_page_count: nw.Int32
    is_listed: nw.Boolean
    is_pdf_landed: nw.Boolean
    are_page_texts_landed: nw.Boolean
    page_texts_landed: nw.Int32
    text_page_share: nw.Float64
    garbled_word_share: nw.Float64
    mean_confidence: nw.Float64
    pdf_document_id: nw.String
    pdf_url: nw.String
    pdf_bytes: nw.Int64
    details_url: nw.String
    ingested_date: nw.Date
    record_changed_date: nw.Date
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type VolumesRows = Annotated[pl.DataFrame, Volumes]

NAME: Final = "house.disbursement_scans"
VOLUMES: Final[Table[LakeFrame, VolumesRows]] = Table(
    table("data", NAME, "volumes"),
    columns(Volumes),
    ("package_id",),
    frozenset(
        {
            *("period_start", "period_end", "period_basis", "period_source"),
            *("citation", "document_no", "jacket_no", "serial_set_no", "serial_set_title"),
            *("committee_name", "title_date", "pdf_page_count"),
            *("text_page_share", "garbled_word_share", "mean_confidence"),
        }
    ),
)
_TITLE: Final = pl.col("title").str
REPORT_KIND: Final[pl.Expr] = (
    # H. Doc. 24-74 sums up thirteen years, each of which has its own report
    pl.when(_TITLE.contains(r"from \d{4} to \d{4}"))
    .then(pl.lit("single matter"))
    .when(
        _TITLE.contains(
            r"(?i)^(?:annual report|detailed statement of disbursements"
            r"|\[?report of (?:the )?clerk of (?:the )?house|house document\. no)"
        )
    )
    .then(pl.lit("clerk"))
    .when(
        _TITLE.contains(
            r"(?i)^(?:financial report|receipts and disb|report of sergeant|letter from the serg)"
        )
    )
    .then(pl.lit("sergeant at arms"))
    .when(
        _TITLE.contains(
            r"(?i)condition of the cont|certain amounts|investigation|select committees"
        )
    )
    .then(pl.lit("single matter"))
    .when(
        _TITLE.contains(
            r"(?i)contingent (?:expenses|fund)|disbursements|expenditures?\b|payments and"
        )
        & ~_TITLE.contains(r"(?i)clerk's office -- cl")
    )
    .then(pl.lit("clerk"))
    .when(
        _TITLE.contains(
            r"(?i)list of|names|persons employed|clerks employed|officers, &|others employed"
            r"|clerks of standing"
        )
    )
    .then(pl.lit("staff list"))
    .otherwise(pl.lit("single matter"))
)
"""Whose account it is, by the words of the title: no field of the record says it. A title with none
of the words is a ``single matter``."""


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Bring the tables up to what has landed; the rows each then has."""
    return _govinfo_scans.build(con, NAME, VOLUMES, {"report_kind": REPORT_KIND})
