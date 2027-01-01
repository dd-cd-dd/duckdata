"""``schedule_reports`` and a table per schedule: the annual, candidate and like reports held.

A build reads the PDFs that are new (``_reading``). There is a row in ``schedule_reports`` for every
such report held, whatever came of reading it, and the lines of its schedules are in the others.
"""

from collections.abc import Mapping, Sequence
from typing import Final

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._financial_disclosures import (
    HOUSE_OWNERS,
    HOUSE_PRINTED_KINDS,
    HOUSE_TRANSACTION_TYPES,
)
from dd_clean._lake import LINEAGE_COLUMNS, Table
from dd_clean._polars import read, replace_together, unique_key
from dd_clean.house.financial_disclosures._filings import ASSET_TYPES, DATASET
from dd_clean.house.financial_disclosures._reading import (
    TOLD,
    columns_of,
    frame,
    newly_read,
)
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
from duckdata import LINEAGE
from duckdata.registry import table

PARSER_VERSION: Final = 3
"""Goes up with any change of ``_forms``, ``_trades`` or ``_schedules`` that reads a PDF
otherwise."""
TYPES: Final = ("O", "A", "T", "H", "C")
"""The letters of ``filings`` whose reports have schedules."""
OF_REPORT: Final = (
    "printed_name",
    "filer_status",
    "state_district",
    "report_kind",
    "report_type",
    "report_year",
)
"""What each line of a schedule repeats of its report."""


def _lines_table(name: str, of: type[ListedLine]) -> Table:
    """The table of the lines of one schedule, whose fields are all null if they are not read."""
    about: Mapping[str, nw.dtypes.DType] = columns_of(ScheduleReport)
    listed: dict[str, nw.dtypes.DType] = columns_of(of)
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
            **columns_of(ScheduleReport),
            **dict.fromkeys(COUNTS.values(), nw.Int64()),
            "sha256": nw.String(),
            "parser_version": nw.Int64(),
            **LINEAGE_COLUMNS,
        }
    ),
    ("document_id",),
    nullable=frozenset({"parse_problems", *columns_of(ScheduleReport), *COUNTS.values()}),
)


def kinds_of_asset(con: duckdb.DuckDBPyConnection, version: int) -> pl.DataFrame:
    """What each code of an asset means, to join to the lines that have it."""
    return (
        read(
            con,
            ASSET_TYPES,
            columns=["asset_type", "asset_type_code", "asset_type_name"],
            version=version,
        )
        .rename({"asset_type_code": "asset_type_as_published"})
        .collect()
    )


def line_rows(
    of: Table,
    lines: Mapping[str, Sequence[ListedLine]],
    reports: pl.DataFrame,
    kinds: pl.DataFrame,
) -> pl.DataFrame:
    """The rows of ``of`` for the ``lines`` of some reports, by ``document_id``.

    ``reports`` has the lineage of each and of ``OF_REPORT`` what its form prints, ``kinds`` what
    ``kinds_of_asset`` says.
    """
    rows: pl.LazyFrame = (
        frame(
            [
                {**line._asdict(), "document_id": document_id, "line_no": no}
                for document_id, listed in lines.items()
                for no, line in enumerate(listed, 1)
            ],
            of.schema.to_polars(),
        )
        .drop(*OF_REPORT, *TOLD.values(), "asset_type_name", *LINEAGE, strict=False)
        .join(
            reports.lazy().select(
                "document_id",
                *(c if c in reports.columns else pl.lit(None).alias(c) for c in OF_REPORT),
                *LINEAGE,
            ),
            on="document_id",
        )
    )
    if "owner" in of.schema:
        rows = rows.with_columns(
            owner=pl.col("owner_as_published").replace_strict(HOUSE_OWNERS, default=None)
        )
    if "transaction_type" in of.schema:
        rows = rows.with_columns(
            transaction_type=pl.col("transaction_type_as_published").replace_strict(
                HOUSE_TRANSACTION_TYPES, default=None
            )
        )
    if "asset_type" in of.schema:
        rows = rows.join(kinds.lazy(), on="asset_type_as_published", how="left")
    built: pl.DataFrame = (
        rows.select(of.schema.names())
        .cast({c: d for c, d in of.schema.to_polars().items() if c in OF_REPORT})
        .sort(of.key)
        .collect()
    )
    unique_key(of.name, of.key, built.lazy())
    return built


def write_reports(con: duckdb.DuckDBPyConnection, version: int, workers: int) -> dict[str, int]:
    """Read the reports in ``documents`` not read yet, by this parser; the rows of each table.

    ``version`` is the lake's snapshot to take ``documents`` and the PDFs of it from.
    """
    kinds: pl.DataFrame = kinds_of_asset(con, version)
    unread: dict[str, None] = dict.fromkeys(
        field for field in ScheduleReport._fields if field not in {"lines", "problems"}
    )
    for some, came_of in newly_read(
        con,
        SCHEDULE_REPORTS,
        parse,
        empty=ScheduleReport(**unread, lines={}, problems=()),
        types=TYPES,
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
            .with_columns(
                report_kind=pl.col("report_type").replace_strict(HOUSE_PRINTED_KINDS, default=None)
            )
            .join(some.lazy(), on="document_id")
            .select(SCHEDULE_REPORTS.schema.names())
            .collect()
        )
        staged: list[tuple[Table, pl.DataFrame]] = [(SCHEDULE_REPORTS, reports)]
        for listed, of in LINES.items():
            listed_by: dict[str, Sequence[ListedLine]] = {
                document_id: report.lines.get(listed, ())
                for document_id, (_, _, report) in came_of.items()
            }
            staged.append((of, line_rows(of, listed_by, reports, kinds)))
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
