"""The HMDA file kinds and their columns: the 99 public LAR columns and the 10 TS columns, 2018+.

Imports only ``dd_scrape._lineage`` from ``dd_scrape``, so every other ``ffiec.hmda`` module can
import it without a cycle.
The names are the file headers (``docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md``), not
the documentation's hyphenated anchors.
"""

from collections.abc import Mapping
from typing import Final, Literal

import polars as pl

from dd_scrape._lineage import LINEAGE_SCHEMA

type Product = Literal["snapshot", "dynamic"]
"""Both, as each captures the same filings at its own time: yearly and then frozen, or weekly."""
type Kind = Literal["lar", "ts"]
"""The loan/application register, a row per application, or the transmittal sheet, one per filer."""

LAR_COLUMNS: Final[tuple[str, ...]] = (
    "activity_year",
    "lei",
    "derived_msa_md",
    "state_code",
    "county_code",
    "census_tract",
    "conforming_loan_limit",
    "derived_loan_product_type",
    "derived_dwelling_category",
    "derived_ethnicity",
    "derived_race",
    "derived_sex",
    "action_taken",
    "purchaser_type",
    "preapproval",
    "loan_type",
    "loan_purpose",
    "lien_status",
    "reverse_mortgage",
    "open_end_line_of_credit",
    "business_or_commercial_purpose",
    "loan_amount",
    "combined_loan_to_value_ratio",
    "interest_rate",
    "rate_spread",
    "hoepa_status",
    "total_loan_costs",
    "total_points_and_fees",
    "origination_charges",
    "discount_points",
    "lender_credits",
    "loan_term",
    "prepayment_penalty_term",
    "intro_rate_period",
    "negative_amortization",
    "interest_only_payment",
    "balloon_payment",
    "other_nonamortizing_features",
    "property_value",
    "construction_method",
    "occupancy_type",
    "manufactured_home_secured_property_type",
    "manufactured_home_land_property_interest",
    "total_units",
    "multifamily_affordable_units",
    "income",
    "debt_to_income_ratio",
    "applicant_credit_score_type",
    "co_applicant_credit_score_type",
    *(f"applicant_ethnicity_{i}" for i in range(1, 6)),
    *(f"co_applicant_ethnicity_{i}" for i in range(1, 6)),
    "applicant_ethnicity_observed",
    "co_applicant_ethnicity_observed",
    *(f"applicant_race_{i}" for i in range(1, 6)),
    *(f"co_applicant_race_{i}" for i in range(1, 6)),
    "applicant_race_observed",
    "co_applicant_race_observed",
    "applicant_sex",
    "co_applicant_sex",
    "applicant_sex_observed",
    "co_applicant_sex_observed",
    "applicant_age",
    "co_applicant_age",
    "applicant_age_above_62",
    "co_applicant_age_above_62",
    "submission_of_application",
    "initially_payable_to_institution",
    *(f"aus_{i}" for i in range(1, 6)),
    *(f"denial_reason_{i}" for i in range(1, 5)),
    "tract_population",
    "tract_minority_population_percent",
    "ffiec_msa_md_median_family_income",
    "tract_to_msa_income_percentage",
    "tract_owner_occupied_units",
    "tract_one_to_four_family_homes",
    "tract_median_age_of_housing_units",
)

TS_COLUMNS: Final[tuple[str, ...]] = (
    "activity_year",
    "calendar_quarter",
    "lei",
    "tax_id",
    "agency_code",
    "respondent_name",
    "respondent_state",
    "respondent_city",
    "respondent_zip_code",
    "lar_count",
)
COLUMNS: Final[Mapping[Kind, tuple[str, ...]]] = {"lar": LAR_COLUMNS, "ts": TS_COLUMNS}
SCHEMAS: Final[Mapping[Kind, pl.Schema]] = {
    kind: pl.Schema(
        # every other column is a code, a range or a sentinel: text, for dd_clean to type
        {c: {"activity_year": pl.Int16, "lar_count": pl.Int64}.get(c, pl.String) for c in columns}
        | {"filename": pl.String}
        | LINEAGE_SCHEMA
    )
    for kind, columns in COLUMNS.items()
}
"""Spares ``dd_clean`` a read of the lake, whose tables have exactly these columns."""
