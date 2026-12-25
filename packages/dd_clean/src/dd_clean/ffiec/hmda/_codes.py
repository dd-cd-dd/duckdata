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
from typing import Final, Literal, NamedTuple

type Role = Literal["applicant", "co_applicant"]
"""``applicants.applicant_role``: whose fields a row decodes."""

NA: Final = "NA"
EXEMPT: Final = "Exempt"
"""What a partially exempt filer has in place of a free value."""
EXEMPT_CODE: Final = "1111"
"""``EXEMPT`` in a coded column."""
TOKENS: Final = (NA, EXEMPT)
TOP_CODED: Final = 2147483647
"""The publisher's 32-bit overflow, so neither a ``property_value`` nor a ``loan_amount``."""

TRACT_VINTAGES: Final[Mapping[int, int]] = {
    **dict.fromkeys(range(2018, 2022), 2010),
    **dict.fromkeys(range(2022, 2026), 2020),
}
"""Hand-kept: an activity year not here fails the build until a person checks its census file."""
ACS_VINTAGES: Final[Mapping[int, str]] = {
    **dict.fromkeys(range(2018, 2022), "2011-2015"),
    **dict.fromkeys(range(2022, 2026), "2016-2020"),
}
"""Hand-kept as ``TRACT_VINTAGES``: the FFIEC's next census data is due in 2027."""

YES_NO: Final[Mapping[str, bool]] = {"1": True, "2": False}
"""Without ``1111`` (exempt), the one other code: a flag's null then has one meaning."""
AGE_62: Final[Mapping[str, bool | None]] = {"Yes": True, "No": False, "NA": None}
"""True from 62, despite the raw name ``*_age_above_62``; ``NA`` where there is no age."""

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
"""The only records with fees, or that can be ``not_sold_in_year``."""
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
"""Without ``0``, whose label depends on ``action_taken``."""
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
"""The CFPB's own labels for a record, which the clean table keeps verbatim."""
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
AGE_BANDS: Final = ("<25", "25-34", "35-44", "45-54", "55-64", "65-74", ">74")


class Person(NamedTuple):
    """The code tables of one role's fields: a co-applicant's can also say there is none."""

    ethnicity_states: Mapping[str, str]
    """``ethnicity_status`` where no slot holds a selection, by the first slot."""
    race_states: Mapping[str, str]
    observed: Mapping[str, bool | None]
    """Whether the filer noted it by sight or surname."""
    sex: Mapping[str, str]
    age: Mapping[str, str]
    credit_score_model: Mapping[str, str]


_APPLICANT: Final = Person(
    ethnicity_states={
        "": "free_form_only",
        "3": "not_provided",
        "4": "not_applicable",
        "5": "invalid",  # the applicant's own field cannot say "no co-applicant": 2018, 2019
        "24": "invalid",  # a race code in the ethnicity field: 2020
    },
    race_states={
        "": "free_form_only",
        "6": "not_provided",
        "7": "not_applicable",
        "-1": "invalid",  # 2018
    },
    observed={"1": True, "2": False, "3": None},  # 3: not applicable
    sex={
        "1": "male",
        "2": "female",
        "6": "both",
        "3": "not_provided",
        "4": "not_applicable",
    },
    age={
        **{b: b for b in AGE_BANDS},
        "8888": "not_applicable",
        "9999": "invalid",  # the applicant's own age cannot say "no co-applicant": 2018-2021
    },
    credit_score_model={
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
    },
)
PEOPLE: Final[Mapping[Role, Person]] = {
    "applicant": _APPLICANT,
    "co_applicant": Person(
        ethnicity_states={
            "": "free_form_only",
            "3": "not_provided",
            "4": "not_applicable",
            "5": "no_co_applicant",
            "8": "invalid",  # race's "no co-applicant" code in the ethnicity field: 2023
        },
        race_states={
            "": "free_form_only",
            "6": "not_provided",
            "7": "not_applicable",
            "8": "no_co_applicant",
        },
        observed={**_APPLICANT.observed, "4": None},  # 4: no co-applicant
        sex={**_APPLICANT.sex, "5": "no_co_applicant"},
        age={**_APPLICANT.age, "9999": "no_co_applicant"},
        credit_score_model={**_APPLICANT.credit_score_model, "10": "no_co_applicant"},
    ),
}
NO_CO_APPLICANT: Final[Mapping[str, str]] = {
    "co_applicant_ethnicity_1": "5",
    "co_applicant_race_1": "8",
    "co_applicant_sex": "5",
}
"""The only combination the FIG itself calls no co-applicant (edits V680, V705)."""

DEBT_TO_INCOME_PERCENTS: Final = tuple(str(p) for p in range(36, 50))
"""The public file gives these as whole percents, any other ratio as a band."""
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
AUS: Final[Mapping[str, str]] = {
    "1": "desktop_underwriter",
    "2": "loan_prospector_or_product_advisor",
    "3": "total_scorecard",
    "4": "guaranteed_underwriting_system",
    "5": "other",
    "7": "internal_proprietary_system",
}
AUS_STATES: Final[Mapping[str, str]] = {"6": "not_applicable", EXEMPT_CODE: "exempt"}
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
DENIAL_STATES: Final[Mapping[str, str]] = {"10": "not_applicable", EXEMPT_CODE: "exempt"}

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

CODES_FROM: Final[Mapping[str, Mapping[str, int]]] = {
    **{
        f"{p}_credit_score_type": {"11": 2022, **dict.fromkeys(("12", "13", "14", "15"), 2024)}
        for p in PEOPLE
    },
    **{f"aus_{i}": {"7": 2021} for i in range(1, 6)},
}
"""Code -> first year, for those the FIG added later: before it, such a code is an error."""
