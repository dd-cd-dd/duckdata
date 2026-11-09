"""The HMDA file kinds and their columns: the 99 public LAR columns and the 10 TS columns, 2018+.

Imports nothing from ``dd_scrape``, so every other ``hmda`` module can import it without a cycle.
The names are the file headers (``docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md``), not
the documentation's hyphenated anchors.
"""

from collections.abc import Mapping
from typing import Final, Literal

import polars as pl

type Product = Literal["snapshot", "dynamic"]
"""The two national products in scope: the frozen yearly ``snapshot`` and the weekly ``dynamic``."""
type Kind = Literal["lar", "ts"]
"""The loan/application register (one row per loan or application) or the transmittal sheet (one
row per filer)."""

FILENAME: Final = "filename"
"""The partition column the sink adds to every row: the file's name (``hmda.snapshot_2025_lar``)."""
EXTRACTED_AT: Final = "dd_extracted_at"
"""Lineage, ``Datetime("us", "UTC")``: the start of the run that wrote the row."""
SRC_MODIFIED_AT: Final = "dd_src_modified_at"
"""Lineage, ``Datetime("us", "UTC")``: the server's ``Last-Modified`` of the row's zip."""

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
"""The 99 columns of every 2018-2025 snapshot and dynamic LAR, in file order: the header line
``"|".join(LAR_COLUMNS) + "\\n"`` has the md5 ``9ff21ad929e77eff917d560c7becce88`` observed in
every one of them but the 2018 snapshot (``LAR_2018_COLUMNS``)."""
LAR_2018_COLUMNS: Final[tuple[str, ...]] = tuple(
    "loan_to_value_ratio" if c == "combined_loan_to_value_ratio" else c for c in LAR_COLUMNS
)
"""The 2018 snapshot's header (md5 ``7d4d025e977167916d2ae6b59b2043fb``): column 23 is named
``loan_to_value_ratio``. The same field (the 2018 dynamic file calls it
``combined_loan_to_value_ratio``), so the sink renames it; any other header is refused."""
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
"""The 10 columns of every 2018-2025 snapshot and dynamic TS, in file order."""
COLUMNS: Final[Mapping[Kind, tuple[str, ...]]] = {"lar": LAR_COLUMNS, "ts": TS_COLUMNS}
"""Each kind's source header, the one the sink checks (after the 2018 rename)."""
TYPED: Final[Mapping[str, type[pl.DataType]]] = {"activity_year": pl.Int16, "lar_count": pl.Int64}
"""The only source columns that are not String: the year (strict, and only the name's year) and
the TS row count. Everything else is a code, a sentinel, a range or an unnormalised number and stays
text: typing it is ``dd_clean``'s job."""
SCHEMAS: Final[Mapping[Kind, pl.Schema]] = {
    kind: pl.Schema(
        {c: TYPED.get(c, pl.String) for c in columns}
        | {
            FILENAME: pl.String,
            EXTRACTED_AT: pl.Datetime("us", "UTC"),
            SRC_MODIFIED_AT: pl.Datetime("us", "UTC"),
        }
    )
    for kind, columns in COLUMNS.items()
}
"""The exact frame the sink writes, and so the exact columns of ``lake.hmda.raw.<kind>``
(``incubator/V5__hmda_raw.sql``): the source columns, then ``filename`` and the two stamps. Every
column is NOT NULL in the lake and never null in the frame."""
