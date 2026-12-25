"""The HMDA code lists the ``lake.data.ffiec.hmda`` builds decode, and their year maps.

Each list maps a raw value of the public LAR or TS to the label the clean table stores: the snake
case of the FIG's wording (``docs/knowledge-base/ffiec/hmda/clean_tables.md`` gives the FIG code of
every label). A list is also the column's whole domain: ``labels_found`` refuses a raw value that
is in none of the lists a column is decoded by, so a code the FIG adds, or a new malformed value,
fails the build instead of becoming a null. The only out-of-list values tolerated are the six
strays the 2018-2025 snapshots hold, each decoded to ``invalid`` in the list that holds it. Codes
the FIG added later are listed with the first activity year they may occur in (``CODES_FROM``),
which ``codes_in_force`` asserts.
"""

from collections.abc import Mapping
from datetime import date
from typing import Final, Literal

type Status = Literal["reported", "not_applicable", "exempt"]
"""Why a free value is or is not a number: ``reported`` (a number, or for ``discount_points`` and
``lender_credits`` the blank the FIG asks for when none), ``not_applicable`` (``NA``: the data
point does not apply to the record) or ``exempt`` (``Exempt``: a partially exempt filer left it
out). ``property_value_status`` adds ``top_coded``."""
STATUSES: Final[tuple[Status, ...]] = ("reported", "not_applicable", "exempt")
NA: Final = "NA"
"""The token of a free value, and of some bands, that does not apply to the record."""
EXEMPT: Final = "Exempt"
"""The token of a free value a partially exempt filer did not report."""
EXEMPT_CODE: Final = "1111"
"""The code of a coded column a partially exempt filer did not report."""
TOKENS: Final = (NA, EXEMPT)
"""The two non-value tokens of a free-value column."""
TOP_CODED: Final = 2147483647
"""``property_value`` and ``loan_amount`` at the 32-bit maximum: the publisher's overflow, not a
value."""
OVERFLOW_LAST_YEAR: Final = 2020
"""The last activity year whose ``loan_amount`` may hold the publisher's 32-bit overflows (negative,
or ``TOP_CODED``): 5 rows of 2018-2020; the publisher fixed it in May 2021."""
ISLAND_STATES: Final = ("60", "66", "69", "78")
"""The state FIPS of American Samoa, Guam, the Northern Mariana Islands and the Virgin Islands,
where the publisher zero-fills the tract fields its census source leaves empty."""


def effective_date(year: int) -> date:
    """March 1 of ``year`` + 1, the LAR filing deadline: every row's ``dd_effective_date``."""
    return date(year + 1, 3, 1)


TRACT_VINTAGES: Final[Mapping[int, int]] = {
    **dict.fromkeys(range(2018, 2022), 2010),
    **dict.fromkeys(range(2022, 2026), 2020),
}
"""Activity year -> the decennial census whose tract boundaries its tract codes use. Hand-kept: a
year that is not here leaves ``tract_vintage`` null, which ``labels_found`` refuses, until a person
checks the FFIEC census file of the year and adds it."""
ACS_VINTAGES: Final[Mapping[int, str]] = {
    **dict.fromkeys(range(2018, 2022), "2011-2015"),
    **dict.fromkeys(range(2022, 2026), "2016-2020"),
}
"""Activity year -> the ACS sample of the FFIEC census file the CFPB appended (its next one is
due in 2027). Hand-kept as ``TRACT_VINTAGES``."""

YES_NO: Final[Mapping[str, bool]] = {"1": True, "2": False}
"""A yes/no code; ``1111`` (exempt) is the only other code a nullable flag accepts."""
OBSERVED: Final[Mapping[str, bool | None]] = {"1": True, "2": False, "3": None}
"""``*_observed``: collected by visual observation or surname; ``3`` is not applicable."""
CO_OBSERVED: Final[Mapping[str, bool | None]] = {**OBSERVED, "4": None}
"""As ``OBSERVED`` on a co-applicant field, where ``4`` says there is no co-applicant."""
AGE_62: Final[Mapping[str, bool | None]] = {"Yes": True, "No": False, "NA": None}
"""``*_age_above_62``: true from 62, despite the name; ``NA`` where there is no age."""

ACTION_TAKEN: Final[Mapping[str, str]] = {
    "1": "originated",
    "2": "approved_not_accepted",
    "3": "denied",
    "4": "withdrawn",
    "5": "closed_incomplete",
    "6": "purchased",
    "7": "preapproval_denied",
    "8": "preapproval_approved_not_accepted",
}
ORIGINATED_OR_PURCHASED: Final = ("1", "6")
"""The ``action_taken`` codes of a loan: the only records with fees or ``not_sold_in_year``."""
DENIED: Final = ("3", "7")
"""The ``action_taken`` codes of a denial: the only records with denial reasons."""
PURCHASER_TYPE: Final[Mapping[str, str]] = {
    "1": "fannie_mae",
    "2": "ginnie_mae",
    "3": "freddie_mac",
    "4": "farmer_mac",
    "5": "private_securitizer",
    "6": "commercial_or_savings_bank",
    "71": "credit_union_mortgage_or_finance_company",
    "72": "life_insurance_company",
    "8": "affiliate",
    "9": "other",
}
"""``purchaser_type`` but ``0``, which is ``not_sold_in_year`` on a loan and ``not_applicable``
on any other record."""
LOAN_TYPE: Final[Mapping[str, str]] = {
    "1": "conventional",
    "2": "fha",
    "3": "va",
    "4": "rhs_or_fsa",
}
LOAN_PURPOSE: Final[Mapping[str, str]] = {
    "1": "home_purchase",
    "2": "home_improvement",
    "31": "refinancing",
    "32": "cash_out_refinancing",
    "4": "other_purpose",
    "5": "not_applicable",
}
LIEN_STATUS: Final[Mapping[str, str]] = {"1": "first_lien", "2": "subordinate_lien"}
CONFORMING_LOAN_LIMIT: Final[Mapping[str, str]] = {
    "C": "conforming",
    "NC": "nonconforming",
    "U": "undetermined",
    "NA": "not_applicable",
}
HOEPA_STATUS: Final[Mapping[str, str]] = {
    "1": "high_cost",
    "2": "not_high_cost",
    "3": "not_applicable",
}
SUBMISSION_OF_APPLICATION: Final[Mapping[str, str]] = {
    "1": "direct",
    "2": "not_direct",
    "3": "not_applicable",
    EXEMPT_CODE: "exempt",
}
INITIALLY_PAYABLE: Final[Mapping[str, str]] = {
    "1": "yes",
    "2": "no",
    "3": "not_applicable",
    EXEMPT_CODE: "exempt",
}
DERIVED_ETHNICITY: Final = (
    "Hispanic or Latino",
    "Not Hispanic or Latino",
    "Joint",
    "Ethnicity Not Available",
    "Free Form Text Only",
)
"""The CFPB's record-level ethnicity labels, kept verbatim."""
DERIVED_RACE: Final = (
    "American Indian or Alaska Native",
    "Asian",
    "Black or African American",
    "Native Hawaiian or Other Pacific Islander",
    "White",
    "2 or more minority races",
    "Joint",
    "Free Form Text Only",
    "Race Not Available",
)
DERIVED_SEX: Final = ("Male", "Female", "Joint", "Sex Not Available")

ETHNICITY: Final[Mapping[str, str]] = {
    "1": "hispanic_or_latino",
    "11": "mexican",
    "12": "puerto_rican",
    "13": "cuban",
    "14": "other_hispanic_or_latino",
    "2": "not_hispanic_or_latino",
}
"""The selection codes of an ethnicity slot: the elements of ``ethnicities``."""
ETHNICITY_STATES: Final[Mapping[str, str]] = {
    "": "free_form_only",
    "3": "not_provided",
    "4": "not_applicable",
    "5": "invalid",  # the applicant's own field cannot say "no co-applicant": 2018, 2019
    "24": "invalid",  # a race code in the ethnicity field: 2020
}
"""``ethnicity_status`` of an applicant row with no selection, by its first slot."""
CO_ETHNICITY_STATES: Final[Mapping[str, str]] = {
    "": "free_form_only",
    "3": "not_provided",
    "4": "not_applicable",
    "5": "no_co_applicant",
    "8": "invalid",  # race's "no co-applicant" code in the ethnicity field: 2023
}
RACE: Final[Mapping[str, str]] = {
    "1": "american_indian_or_alaska_native",
    "2": "asian",
    "21": "asian_indian",
    "22": "chinese",
    "23": "filipino",
    "24": "japanese",
    "25": "korean",
    "26": "vietnamese",
    "27": "other_asian",
    "3": "black_or_african_american",
    "4": "native_hawaiian_or_other_pacific_islander",
    "41": "native_hawaiian",
    "42": "guamanian_or_chamorro",
    "43": "samoan",
    "44": "other_pacific_islander",
    "5": "white",
}
RACE_STATES: Final[Mapping[str, str]] = {
    "": "free_form_only",
    "6": "not_provided",
    "7": "not_applicable",
    "-1": "invalid",  # 2018
}
CO_RACE_STATES: Final[Mapping[str, str]] = {
    "": "free_form_only",
    "6": "not_provided",
    "7": "not_applicable",
    "8": "no_co_applicant",
}
SEX: Final[Mapping[str, str]] = {
    "1": "male",
    "2": "female",
    "6": "both",
    "3": "not_provided",
    "4": "not_applicable",
}
CO_SEX: Final[Mapping[str, str]] = {**SEX, "5": "no_co_applicant"}
AGE_BANDS: Final = ("<25", "25-34", "35-44", "45-54", "55-64", "65-74", ">74")
"""The public age bands, kept verbatim, in order."""
AGE: Final[Mapping[str, str]] = {
    **{b: b for b in AGE_BANDS},
    "8888": "not_applicable",
    "9999": "invalid",  # the applicant's own age cannot say "no co-applicant": 2018-2021
}
CO_AGE: Final[Mapping[str, str]] = {**AGE, "9999": "no_co_applicant"}
CREDIT_SCORE_MODEL: Final[Mapping[str, str]] = {
    "1": "equifax_beacon_5",
    "2": "experian_fair_isaac_v2",
    "3": "transunion_fico_classic_04",
    "4": "transunion_fico_classic_98",
    "5": "vantagescore_2",
    "6": "vantagescore_3",
    "7": "more_than_one",
    "8": "other",
    "11": "fico_9",
    "12": "fico_8",
    "13": "fico_10",
    "14": "fico_10t",
    "15": "vantagescore_4",
    "9": "not_applicable",
    EXEMPT_CODE: "exempt",
}
CO_CREDIT_SCORE_MODEL: Final[Mapping[str, str]] = {**CREDIT_SCORE_MODEL, "10": "no_co_applicant"}
NO_CO_APPLICANT: Final[Mapping[str, str]] = {
    "co_applicant_ethnicity_1": "5",
    "co_applicant_race_1": "8",
    "co_applicant_sex": "5",
}
"""The one combination the FIG calls "no co-applicant" (edits V680, V705): a record has no
co-applicant row exactly when all three fields hold their code."""

DEBT_TO_INCOME_PERCENTS: Final = tuple(str(p) for p in range(36, 50))
"""The ``debt_to_income_ratio`` values that are a whole percent, each its own band."""
DEBT_TO_INCOME: Final[Mapping[str, str]] = {
    "<20%": "<20%",
    "20%-<30%": "20%-<30%",
    "30%-<36%": "30%-<36%",
    **{p: p for p in DEBT_TO_INCOME_PERCENTS},
    "50%-60%": "50%-60%",
    ">60%": ">60%",
    NA: "not_applicable",
    EXEMPT: "exempt",
}
"""``debt_to_income_ratio``: the band verbatim (whole percents 36 to 49 are their own band)."""
AUS: Final[Mapping[str, str]] = {
    "1": "desktop_underwriter",
    "2": "loan_prospector_or_product_advisor",
    "3": "total_scorecard",
    "4": "guaranteed_underwriting_system",
    "5": "other",
    "7": "internal_proprietary_system",
}
AUS_STATES: Final[Mapping[str, Status]] = {"6": "not_applicable", EXEMPT_CODE: "exempt"}
"""The first AUS slot's non-values, alone in the record's slots (``states_alone``)."""
DENIAL_REASON: Final[Mapping[str, str]] = {
    "1": "debt_to_income_ratio",
    "2": "employment_history",
    "3": "credit_history",
    "4": "collateral",
    "5": "insufficient_cash",
    "6": "unverifiable_information",
    "7": "credit_application_incomplete",
    "8": "mortgage_insurance_denied",
    "9": "other",
}
DENIAL_STATES: Final[Mapping[str, Status]] = {"10": "not_applicable", EXEMPT_CODE: "exempt"}

CONSTRUCTION_METHOD: Final[Mapping[str, str]] = {"1": "site_built", "2": "manufactured"}
OCCUPANCY_TYPE: Final[Mapping[str, str]] = {
    "1": "principal_residence",
    "2": "second_residence",
    "3": "investment_property",
}
TOTAL_UNITS_EXACT: Final = ("1", "2", "3", "4")
TOTAL_UNITS: Final[Mapping[str, str]] = {
    **{b: b for b in (*TOTAL_UNITS_EXACT, "5-24", "25-49", "50-99", "100-149", ">149")},
    "0": "invalid",  # 2019
}
MANUFACTURED_SECURED: Final[Mapping[str, str]] = {
    "1": "home_and_land",
    "2": "home_only",
    "3": "not_applicable",
    EXEMPT_CODE: "exempt",
}
MANUFACTURED_INTEREST: Final[Mapping[str, str]] = {
    "1": "direct_ownership",
    "2": "indirect_ownership",
    "3": "paid_leasehold",
    "4": "unpaid_leasehold",
    "5": "not_applicable",
    EXEMPT_CODE: "exempt",
}

AGENCY: Final[Mapping[str, str]] = {
    "1": "occ",
    "2": "frb",
    "3": "fdic",
    "5": "ncua",
    "7": "hud",
    "9": "cfpb",
}
TAX_ID_PLACEHOLDER: Final = "99-9999999"
"""The FIG's format example, filed as a tax id by one 2025 filer: no tax id."""
ZIP_PLACEHOLDER: Final = "00000"
"""An all-zero ZIP, filed by one 2025 filer whose ZIP is 25414 in every other year: no ZIP."""

CODES_FROM: Final[Mapping[str, Mapping[str, int]]] = {
    **{
        f"{p}_credit_score_type": {"11": 2022, **dict.fromkeys(("12", "13", "14", "15"), 2024)}
        for p in ("applicant", "co_applicant")
    },
    **{f"aus_{i}": {"7": 2021} for i in range(1, 6)},
}
"""Raw column -> its codes the FIG added later -> the first activity year it allows them in."""
