"""Fannie Mae SFLP into ``lake.raw.fanniemae.sflp``: the table, its streaming sink, and ``fetch``.

``performance`` (``incubator/V25__raw_fanniemae_sflp.sql``) holds every acquisition-quarter file,
one ``filename`` partition each, all 114 source fields as ``varchar`` verbatim; a sink inserts one
upload into one partition in one DuckLake transaction, beside the uploads it holds, and readers take
the current one (``duckdata.current``). The lake is the baseline: ``fetch`` compares the
``Last-Modified`` a partition's rows carry with the one served now, never an earlier run directory.
The SQL names the table literally (``TABLE``), so no statement is built from a string.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

import polars as pl

from dd_flock.staging import transaction
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import FetchResult, RawFile, Run
from dd_scrape.fanniemae.sflp._source import Served, download
from duckdata import exclusive, open_lake, table

COLUMNS: Final[tuple[str, ...]] = (
    "reference_pool_id",
    "loan_identifier",
    "monthly_reporting_period",
    "channel",
    "seller_name",
    "servicer_name",
    "master_servicer",
    "original_interest_rate",
    "current_interest_rate",
    "original_upb",
    "upb_at_issuance",
    "current_actual_upb",
    "original_loan_term",
    "origination_date",
    "first_payment_date",
    "loan_age",
    "remaining_months_to_legal_maturity",
    "remaining_months_to_maturity",
    "maturity_date",
    "original_loan_to_value_ratio",
    "original_combined_loan_to_value_ratio",
    "number_of_borrowers",
    "debt_to_income",
    "borrower_credit_score_at_origination",
    "co_borrower_credit_score_at_origination",
    "first_time_home_buyer_indicator",
    "loan_purpose",
    "property_type",
    "number_of_units",
    "occupancy_status",
    "property_state",
    "metropolitan_statistical_area",
    "zip_code_short",
    "mortgage_insurance_percentage",
    "amortization_type",
    "prepayment_penalty_indicator",
    "interest_only_loan_indicator",
    "interest_only_first_principal_and_interest_payment_date",
    "months_to_amortization",
    "current_loan_delinquency_status",
    "loan_payment_history",
    "modification_flag",
    "mortgage_insurance_cancellation_indicator",
    "zero_balance_code",
    "zero_balance_effective_date",
    "upb_at_the_time_of_removal",
    "repurchase_date",
    "scheduled_principal_current",
    "total_principal_current",
    "unscheduled_principal_current",
    "last_paid_installment_date",
    "foreclosure_date",
    "disposition_date",
    "foreclosure_costs",
    "property_preservation_and_repair_costs",
    "asset_recovery_costs",
    "miscellaneous_holding_expenses_and_credits",
    "associated_taxes_for_holding_property",
    "net_sales_proceeds",
    "credit_enhancement_proceeds",
    "repurchase_make_whole_proceeds",
    "other_foreclosure_proceeds",
    "modification_related_non_interest_bearing_upb",
    "principal_forgiveness_amount",
    "original_list_start_date",
    "original_list_price",
    "current_list_start_date",
    "current_list_price",
    "borrower_credit_score_at_issuance",
    "co_borrower_credit_score_at_issuance",
    "borrower_credit_score_current",
    "co_borrower_credit_score_current",
    "mortgage_insurance_type",
    "servicing_activity_indicator",
    "current_period_modification_loss_amount",
    "cumulative_modification_loss_amount",
    "current_period_credit_event_net_gain_or_loss",
    "cumulative_credit_event_net_gain_or_loss",
    "special_eligibility_program",
    "foreclosure_principal_write_off_amount",
    "relocation_mortgage_indicator",
    "zero_balance_code_change_date",
    "loan_holdback_indicator",
    "loan_holdback_effective_date",
    "delinquent_accrued_interest",
    "property_valuation_method",
    "high_balance_loan_indicator",
    "arm_initial_fixed_rate_period_le_5_yr_indicator",
    "arm_product_type",
    "initial_fixed_rate_period",
    "interest_rate_adjustment_frequency",
    "next_interest_rate_adjustment_date",
    "next_payment_change_date",
    "arm_index",
    "arm_cap_structure",
    "initial_interest_rate_cap_up_percent",
    "periodic_interest_rate_cap_up_percent",
    "lifetime_interest_rate_cap_up_percent",
    "mortgage_margin",
    "arm_balloon_indicator",
    "arm_plan_number",
    "borrower_assistance_plan",
    "hltv_refinance_option_indicator",
    "deal_name",
    "repurchase_make_whole_proceeds_flag",
    "alternative_delinquency_resolution",
    "alternative_delinquency_resolution_count",
    "total_deferral_amount",
    "payment_deferral_modification_event_indicator",
    "interest_bearing_upb",
    "origination_classic_fico",
    "issuance_classic_fico",
    "current_classic_fico",
    "position_114",
)
"""The 114 pipe-separated fields, in position order: 1-110 the 5/15/2025 glossary's names in
snake_case (94, "Index", is ``arm_index``: ``index`` is a DuckDB keyword), 111-113 from Fannie Mae's
credit score notice (unverified), 114 unnamed and empty but on 723 rows of 2026Q2."""
FILENAME: Final = "filename"
"""The partition column the sink adds to every row: the quarter file's name (``2020Q1``)."""
SCHEMA: Final = pl.Schema(
    {**dict.fromkeys(COLUMNS, pl.String), FILENAME: pl.String, **LINEAGE_SCHEMA}
)
"""What the sink writes: every source field verbatim as text, the partition, the lineage."""
TABLE: Final = table("raw", "fanniemae.sflp", "performance")


def partitions() -> dict[str, frozenset[datetime]]:
    """Each partition's uploads, as their ``dd_as_at_date``, on a read-only attach, in one query.

    One stamp per landing (a sink writes one upload per ``dd_sourced_at``). Read as ``epoch_us``,
    which skips DuckDB's pytz round trip. A lake not migrated through V25 raises
    ``duckdb.CatalogException``.
    """
    with open_lake("read") as con:
        found: list[tuple[object, ...]] = con.execute(
            "select distinct filename, epoch_us(dd_as_at_date) "
            "from lake.raw.fanniemae.sflp.performance"
        ).fetchall()
    held: dict[str, set[datetime]] = {}
    for row in found:
        match row:
            case (str(name), int(us)):
                held.setdefault(name, set()).add(
                    datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us)
                )
            case _:
                raise ValueError(f"the lake answered {row!r} for a partition's dd_as_at_date")
    return {name: frozenset(stamps) for name, stamps in held.items()}


def sink_file(
    name: str, src: Path, *, as_at: datetime, sourced_at: datetime, force: bool = False
) -> int:
    """Insert ``src`` into the ``filename = name`` partition of ``TABLE``; count it.

    ``src`` is the gzip ``download`` wrote. Before the lake is opened, one pass over its physical
    lines (polars streams the gzip, never inflating it to disk) counts the rows and refuses, as a
    ``ValueError``, any file with a row of other than 113 pipes: polars would pad a short row with
    invented ``""``. A corrupt deflate stream or CRC fails that pass too. ``stamp`` refuses a naive
    stamp.

    polars then streams the ``.gz`` (``|``, no header, no quoting, everything ``String``, empty kept
    as ``""``, strict UTF-8, CR of a CRLF stripped) into one transaction: make it exclusive
    (``duckdata.exclusive``: of two landings in the table at once, one fails its commit); land
    nothing and return 0 if the partition holds the upload ``as_at`` already, unless ``force``
    (another run landed it since ``fetch`` looked); refuse (``ValueError``, nothing written) a
    partition holding rows of this run already (``sourced_at``), since one run lands a quarter at
    most once and two landings of one run would read as one; register the batch stream; insert by
    name; and commit only if the insert's count equals the line count. Nothing is
    deleted: the uploads the partition held stay, and readers take the current one
    (``duckdata.current``: the latest ``dd_as_at_date``, then the latest ``dd_sourced_at``). Every
    row gets ``dd_effective_date`` = the first day of the fourth month after its reporting period's
    quarter (``012000`` -> 2000-07-01), the four-month-lag release (FAQ Q10); ``dd_as_at_date`` =
    ``as_at``; ``dd_sourced_at`` = ``sourced_at``. A reporting period that is not ``MMYYYY`` fails
    in the stream as a ``duckdb.Error`` and rolls the insert back. The connection runs with 2
    threads and a 65,536-row partitioned-write flush, which bound the insert's memory
    (``docs/dev/lake-patterns.md``). The table is never created here.
    """
    line: pl.Expr = pl.col("line")
    match (
        pl.scan_csv(
            src,
            separator="\x1f",
            quote_char=None,
            has_header=False,
            infer_schema=False,
            encoding="utf8",
            new_columns=["line"],
        )
        .select(pl.len(), (line.str.count_matches("|", literal=True) != len(COLUMNS) - 1).sum())
        .collect(engine="streaming")
        .rows()
    ):
        case [(int(rows), 0)] if rows > 0:
            pass
        case [(int(rows), int(ragged))]:
            raise ValueError(f"{name}: of {rows:,} rows, {ragged:,} have not {len(COLUMNS)} fields")
        case counted:
            raise ValueError(f"{name}: counting the file's lines gave {counted!r}")
    frame: pl.LazyFrame = stamp(
        pl.scan_csv(
            src,
            separator="|",
            has_header=False,
            new_columns=list(COLUMNS),
            quote_char=None,
            infer_schema=False,
            encoding="utf8",
            empty_string_is_null=False,
            raise_if_empty=True,
        ).select(*COLUMNS, pl.lit(name, pl.String).alias(FILENAME)),
        effective_date=pl.col("monthly_reporting_period")
        .str.to_date("%m%Y", strict=True)
        .dt.truncate("1q")
        .dt.offset_by("6mo"),
        as_at=as_at,
        sourced_at=sourced_at,
    )
    with open_lake("write") as con:
        con.execute("set threads = 2")
        con.execute("set partitioned_write_flush_threshold = 65536")
        with transaction(con):
            exclusive(con, TABLE)
            match con.execute(  # (holds the upload, holds this run's rows); null when empty
                "select bool_or(dd_as_at_date = $as_at), bool_or(dd_sourced_at = $run) "
                "from lake.raw.fanniemae.sflp.performance where filename = $name",
                {"as_at": as_at, "run": sourced_at, "name": name},
            ).fetchall():
                case [(True, _)] if not force:
                    return 0
                case [(_, True)]:
                    raise ValueError(f"{name}: the run of {sourced_at} landed it already")
                case [(bool() | None, False | None)]:
                    pass
                case got:
                    raise ValueError(f"{name}: the lake answered {got!r} for its landings")
            con.register("sflp_src", frame.collect_batches(engine="streaming", lazy=True))
            wrote: list[tuple[object, ...]] = con.execute(
                "insert into lake.raw.fanniemae.sflp.performance by name from sflp_src"
            ).fetchall()
            # raising inside the transaction rolls it back
            if wrote != [(rows,)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, counted {rows}")
    return rows


def fetch(
    run: Run, name: str, *, held: frozenset[datetime], force: bool = False
) -> FetchResult | None:
    """Download quarter ``name`` and land it beside the uploads its partition holds, unless held.

    ``held`` is the stamps of the partition's uploads (``partitions()``), empty if absent. The
    tail GET reads the ``Last-Modified`` served now: one of ``held`` (the latest or an older one)
    is ``unchanged``, nothing downloaded or written; else, or under ``force``, the member is
    downloaded and sunk (under ``force`` a second copy of a held upload, which readers then take);
    ``downloaded`` with 0 rows when another run landed the upload since ``held`` was read.
    ``None`` when the API lists no file for the quarter.
    """
    match download(name, run.dir("fanniemae.sflp"), held=frozenset() if force else held):
        case None:
            return None
        case Served(modified=modified):
            return FetchResult(name, "unchanged", modified, 0, 0, TABLE)
        case RawFile(path=path, as_at=as_at):
            rows: int = sink_file(name, path, as_at=as_at, sourced_at=run.sourced_at, force=force)
            return FetchResult(name, "downloaded", as_at, path.stat().st_size, rows, TABLE)
