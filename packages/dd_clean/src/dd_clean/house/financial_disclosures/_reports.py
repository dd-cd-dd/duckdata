"""``schedule_reports`` and a table per schedule: the annual, candidate and like reports held.

A build reads the PDFs that are new (``_reading``). There is a row in ``schedule_reports`` for every
such report held, whatever came of reading it, and the lines of its schedules are in the others.
"""

from annotationlib import get_annotations
from collections.abc import Mapping
from datetime import date
from types import NoneType
from typing import Final, get_args

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._lake import LINEAGE_COLUMNS, Table
from dd_clean._polars import read, replace_together, unique_key
from dd_clean.house.financial_disclosures._filings import ASSET_TYPES, DATASET, FILINGS
from dd_clean.house.financial_disclosures._reading import frame, newly_read
from dd_clean.house.financial_disclosures._schedules import (
    Agreement,
    Asset,
    CharityPayment,
    Client,
    EarnedIncome,
    Gift,
    Liability,
    Listed,
    ListedLine,
    Position,
    ScheduleReport,
    Transaction,
    Trip,
    Vehicle,
    parse,
)
from dd_clean.house.financial_disclosures._trades import OWNERS, TRANSACTION_TYPES
from duckdata import LINEAGE
from duckdata.registry import table

PARSER_VERSION: Final = 1
"""Goes up with any change of ``_forms``, ``_trades`` or ``_schedules`` that reads a PDF
otherwise."""
DTYPES: Final[Mapping[type, nw.dtypes.DType]] = {
    str: nw.String(),
    int: nw.Int64(),
    float: nw.Float64(),
    bool: nw.Boolean(),
    date: nw.Date(),
}
NAMES: Final[Mapping[str, str]] = {
    "owner_code": "owner_name",
    "asset_type_code": "asset_type_name",
    "transaction_type_code": "transaction_type_name",
}
"""The column that has a code in words, which follows it in every table."""
OF_REPORT: Final = ("filer_name", "filer_status", "state_district", "report_type", "filing_year")
"""What each line of a schedule repeats of its report."""


def _columns(of: type[ScheduleReport | ListedLine]) -> dict[str, nw.dtypes.DType]:
    """The columns that hold the fields of ``of``, by what these are if they are not None."""
    said: dict[str, nw.dtypes.DType] = {}
    for field, annotation in get_annotations(of).items():
        match [kind for kind in get_args(annotation) or (annotation,) if kind is not NoneType]:
            case [kind] if kind in DTYPES:
                said[field] = DTYPES[kind]
            case _:  # the lines and the problems, which are no columns
                continue
        if field in NAMES:
            said[NAMES[field]] = nw.String()
    return said


def _lines_table(name: str, of: type[ListedLine]) -> Table:
    """The table of the lines of one schedule, whose fields are all null if they are not read."""
    about: Mapping[str, nw.dtypes.DType] = _columns(ScheduleReport)
    listed: dict[str, nw.dtypes.DType] = _columns(of)
    return Table(
        table("data", DATASET, name),
        nw.Schema(
            {
                "document_id": nw.String(),
                "line_no": nw.Int64(),
                "page_no": listed.pop("page_no"),
                **{column: about[column] for column in OF_REPORT},
                **listed,
                **LINEAGE_COLUMNS,
            }
        ),
        ("document_id", "line_no"),
        nullable=frozenset({*OF_REPORT, *listed}),
    )


LINES: Final[Mapping[Listed, Table]] = {
    "A": _lines_table("schedule_a_assets", Asset),
    "B": _lines_table("schedule_b_transactions", Transaction),
    "C": _lines_table("schedule_c_earned_income", EarnedIncome),
    "D": _lines_table("schedule_d_liabilities", Liability),
    "E": _lines_table("schedule_e_positions", Position),
    "F": _lines_table("schedule_f_agreements", Agreement),
    "G": _lines_table("schedule_g_gifts", Gift),
    "H": _lines_table("schedule_h_travel", Trip),
    "I": _lines_table("schedule_i_charity_payments", CharityPayment),
    "J": _lines_table("schedule_j_compensation", Client),
    "vehicles": _lines_table("investment_vehicles", Vehicle),
}
COUNTS: Final[Mapping[Listed, str]] = {
    listed: "investment_vehicle_rows" if listed == "vehicles" else f"schedule_{listed.lower()}_rows"
    for listed in LINES
}
SCHEDULE_REPORTS: Final = Table(
    table("data", DATASET, "schedule_reports"),
    nw.Schema(
        {
            "document_id": nw.String(),
            "parse_status": nw.String(),
            "parse_problems": nw.String(),
            **_columns(ScheduleReport),
            **dict.fromkeys(COUNTS.values(), nw.Int64()),
            "sha256": nw.String(),
            "parser_version": nw.Int64(),
            **LINEAGE_COLUMNS,
        }
    ),
    ("document_id",),
    nullable=frozenset({"parse_problems", *_columns(ScheduleReport), *COUNTS.values()}),
)


def write_reports(con: duckdb.DuckDBPyConnection, version: int, workers: int) -> dict[str, int]:
    """Read the reports in ``documents`` not read yet, by this parser; the rows of each table.

    ``version`` is the lake's snapshot to take ``documents`` and the PDFs of it from. Which of them
    are reports with schedules, ``filings`` knows.
    """
    kinds: pl.DataFrame = read(
        con, ASSET_TYPES, columns=["asset_type_code", "asset_type_name"], version=version
    ).collect()
    unread: dict[str, None] = dict.fromkeys(
        field for field in ScheduleReport._fields if field not in {"lines", "problems"}
    )
    for some, came_of in newly_read(
        con,
        SCHEDULE_REPORTS,
        parse,
        empty=ScheduleReport(**unread, lines={}, problems=()),
        where=f"document_id in (select document_id from {FILINGS.name} "  # noqa: S608
        "where filing_type_code in ('O', 'A', 'T', 'H', 'C'))",
        parser_version=PARSER_VERSION,
        version=version,
        workers=workers,
    ):
        reports: pl.DataFrame = (
            frame(
                [
                    {
                        **report._asdict(),
                        **{
                            count: len(report.lines[listed]) if listed in report.lines else None
                            for listed, count in COUNTS.items()
                        },
                        "document_id": document_id,
                        "parse_status": status,
                        "parse_problems": "\n".join(problems) or None,
                    }
                    for document_id, (status, problems, report) in came_of.items()
                ],
                SCHEDULE_REPORTS.schema.to_polars(),
            )
            .join(some.lazy(), on="document_id")
            .select(SCHEDULE_REPORTS.schema.names())
            .collect()
        )
        staged: list[tuple[Table, pl.DataFrame]] = [(SCHEDULE_REPORTS, reports)]
        for listed, of in LINES.items():
            lines: pl.LazyFrame = (
                frame(
                    [
                        {**line._asdict(), "document_id": document_id, "line_no": no}
                        for document_id, (_, _, report) in came_of.items()
                        for no, line in enumerate(report.lines.get(listed, ()), 1)
                    ],
                    of.schema.to_polars(),
                )
                .drop(*OF_REPORT, *NAMES.values(), *LINEAGE, strict=False)
                .join(some.lazy(), on="document_id")
                .join(reports.lazy().select("document_id", *OF_REPORT), on="document_id")
            )
            if "owner_code" in of.schema:
                lines = lines.with_columns(
                    owner_name=pl.col("owner_code").replace_strict(OWNERS, default=None)
                )
            if "transaction_type_code" in of.schema:
                lines = lines.with_columns(
                    transaction_type_name=pl.col("transaction_type_code").replace_strict(
                        TRANSACTION_TYPES, default=None
                    )
                )
            if "asset_type_code" in of.schema:
                lines = lines.join(kinds.lazy(), on="asset_type_code", how="left")
            rows: pl.DataFrame = lines.select(of.schema.names()).sort(of.key).collect()
            unique_key(of.name, of.key, rows.lazy())
            staged.append((of, rows))
        ids: str = ", ".join(f"'{i}'" for i in some["document_id"])
        replace_together(con, staged, where=f"document_id in ({ids})", may_be_empty=True)
        logger.info(
            f"{SCHEDULE_REPORTS.name}: {sum(rows.height for _, rows in staged[1:]):,} lines of "
            f"{some.height:,} reports, "
            f"{dict(reports['parse_status'].value_counts().sort('parse_status').iter_rows())}"
        )
    return {
        of.name: con.sql(f"select count(*) from {of.name}").fetchall()[0][0]  # noqa: S608
        for of in (SCHEDULE_REPORTS, *LINES.values())
    }
