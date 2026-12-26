"""Fannie Mae SFLP into ``lake.raw.fanniemae.sflp``: the table, its streaming sink, the dataset.

``performance`` (``incubator/V25__raw_fanniemae_sflp.sql``) holds every acquisition-quarter file,
one ``filename`` partition each, all 114 source fields as ``varchar`` verbatim; a sink inserts one
upload into one partition in one DuckLake transaction, beside the uploads it holds, and readers take
the current one (``duckdata.current``).
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Final, override

import polars as pl

from dd_flock.staging import transaction
from dd_scrape._dataset import Files
from dd_scrape._lineage import stamp
from dd_scrape._run import Landed, Listed, RawFile, Run, insert, uploads
from dd_scrape.fanniemae.sflp._source import Quarter, download, walk
from duckdata import claim, open_lake
from duckdata.registry import table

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
    "arm_index",  # the glossary's Index: ``index`` is a DuckDB keyword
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
    # to current_classic_fico: from the credit score notice, unverified
    "origination_classic_fico",
    "issuance_classic_fico",
    "current_classic_fico",
    "position_114",  # unnamed
)
"""By position: the files have no header."""
TABLE: Final = table("raw", "fanniemae.sflp", "performance")


class Sflp(Files[Quarter]):
    """A zip per acquisition quarter, found and downloaded by one link request."""

    @override
    def check(self, token: str) -> Quarter:
        return Quarter.parse(token)

    @override
    def published(self) -> Iterator[Listed]:
        """Every published quarter's zip: a link request and a 128 KiB tail GET each, 36 s apart."""
        for quarter in walk(datetime.now(UTC)):
            # None is a quarter not published
            if isinstance(listed := download(quarter, None, held=frozenset()), Listed):
                yield listed

    @override
    def parts(self, subset: tuple[str, ...]) -> dict[str, Quarter]:
        """The quarters named, or every one to the current; offline."""
        return {q.name: q for q in map(Quarter.parse, subset)} or {
            q.name: q for q in walk(datetime.now(UTC))
        }

    @override
    def fetch(self, part: Quarter, run: Run, *, if_changed: bool) -> RawFile | None:
        """Nothing where ``--if-changed`` finds the ``Last-Modified`` of the tail GET held.

        A quarter the API does not list is nothing new while its release may be due, four months
        after it ends, and a ``LookupError`` otherwise.
        """
        held = uploads(TABLE, filename=part.name) if if_changed else frozenset[datetime]()
        match download(part, run, held=held):
            case RawFile() as raw:
                return raw
            case None if part not in walk(run.sourced_at)[-3:]:
                raise LookupError(f"{part.name}: the API lists no file")
            case _:
                return None

    @override
    def sink(self, raw: RawFile) -> list[Landed]:
        """Land ``raw`` in the ``filename = raw.name`` partition of ``TABLE``.

        ``raw`` is the gzip ``download`` wrote. Before the lake is opened, one pass over its
        physical lines (polars streams the gzip, never inflating it to disk) counts the rows and
        refuses, as a ``ValueError``, any file with a row of other than 113 pipes: polars would pad
        a short row with invented ``""``. A corrupt deflate stream or CRC fails that pass too.
        ``stamp`` refuses a naive stamp.

        polars then streams the ``.gz`` (``|``, no header, no quoting, everything ``String``, empty
        kept as ``""``, strict UTF-8, CR of a CRLF stripped) into one transaction, which adds one
        landing (``duckdata.claim``, then ``insert``, which commits only the line count). Every row
        gets ``dd_effective_date`` = the first day of the fourth month after its reporting period's
        quarter (``012000`` -> 2000-07-01), the four-month-lag release (FAQ Q10); ``dd_as_at_date``
        = ``raw.as_at``; ``dd_sourced_at`` = its run's. A reporting period that is not ``MMYYYY``
        fails in the stream as a ``duckdb.Error`` and rolls the insert back. The connection runs
        with 2 threads and a 65,536-row partitioned-write flush, which bound the insert's memory
        (``docs/dev/lake-patterns.md``). The table is never created here.
        """
        name, sourced_at = raw.name, raw.run.sourced_at
        line: pl.Expr = pl.col("line")
        match (
            pl.scan_csv(
                raw.path,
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
                raise ValueError(
                    f"{name}: of {rows:,} rows, {ragged:,} have not {len(COLUMNS)} fields"
                )
            case counted:
                raise ValueError(f"{name}: counting the file's lines gave {counted!r}")
        frame: pl.LazyFrame = stamp(
            pl.scan_csv(
                raw.path,
                separator="|",
                has_header=False,
                new_columns=list(COLUMNS),
                quote_char=None,
                infer_schema=False,
                encoding="utf8",
                empty_string_is_null=False,
                raise_if_empty=True,
            ).select(*COLUMNS, pl.lit(name, pl.String).alias("filename")),
            effective_date=pl.col("monthly_reporting_period")
            .str.to_date("%m%Y", strict=True)
            .dt.truncate("1q")
            .dt.offset_by("6mo"),
            as_at=raw.as_at,
            sourced_at=sourced_at,
        )
        with open_lake("write") as con:
            con.execute("set threads = 2")
            con.execute("set partitioned_write_flush_threshold = 65536")
            with transaction(con):
                claim(con, TABLE, sourced_at, filename=name)
                return [insert(con, TABLE, frame, rows)]


DATASET: Final = Sflp(
    key="fanniemae.sflp",
    about="Single-Family Loan Performance, a file per acquisition quarter from 2000Q1 (106 files, "
    "65 GB zipped; one request per 36 s, so over an hour even with nothing new)",
    grammar="quarters, e.g. 2020Q1",
    clean=False,
    env=("FANNIE_MAE_CLIENT_ID", "FANNIE_MAE_CLIENT_SECRET"),
    stops=True,  # its limits are unknown
)
