"""House: the printed volumes of Members' financial disclosure reports, 1982 to 1991, GPO's scans.

``lake.raw.house.printed_financial_disclosures`` into ``lake.data.<the same>``: ``volumes``, a row
per bound volume, and the tables ``dd_clean.house._govinfo_scans`` makes of any such scans.
Which Member a page is of, and what it reports, is not read out of it.
The columns: ``incubator/V87__data_house_printed_financial_disclosures.sql``; the rules:
``docs/knowledge-base/house/printed_financial_disclosures/clean_tables.md``.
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
    volume_no: nw.Int32
    volume_count: nw.Int32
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

NAME: Final = "house.printed_financial_disclosures"
VOLUMES: Final[Table[LakeFrame, VolumesRows]] = Table(
    table("data", NAME, "volumes"),
    columns(Volumes),
    ("package_id",),
    frozenset(
        {
            "volume_no",
            "volume_count",
            "committee_name",
            "title_date",
            "pdf_page_count",
            "text_page_share",
            "garbled_word_share",
            "mean_confidence",
        }
    ),
)
_OF: Final = (
    pl.col("title")
    .str.extract_groups(r"(?i)\bvol(?:ume|\.) (?<no>\d+)(?: of (?<count>\d+))?")
    .struct
)


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Bring the tables up to what has landed; the rows each then has."""
    return _govinfo_scans.build(
        con,
        NAME,
        VOLUMES,
        {
            "volume_no": _OF.field("no").cast(pl.Int32),
            "volume_count": _OF.field("count").cast(pl.Int32),
        },
    )
