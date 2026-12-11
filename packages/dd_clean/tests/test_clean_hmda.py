"""``lake.data.ffiec.hmda`` over a real seeded lake: every clean column pinned to its raw column
on hand-computed rows, the band stream, and each check refusing the raw quirk it guards against."""

from collections.abc import Callable, Mapping
from datetime import date
from typing import Final

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import cli
from dd_clean._polars import snapshot
from dd_clean.ffiec import hmda
from dd_clean.ffiec.hmda import _codes
from duckdata import EFFECTIVE_DATE, LINEAGE, open_lake, table

type Execute = Callable[[str], None]
type Cell = str | int | float | bool | list[str] | None
type Seeds = Mapping[str, tuple[tuple[str, Mapping[str, str]], ...]]

LAR: Final = table("raw", "ffiec.hmda", "lar")
TS: Final = table("raw", "ffiec.hmda", "ts")
_NA, _EX = "not_applicable", "exempt"
_PLAIN_LOAN: Final[Mapping[str, Cell]] = {
    "lei": "5493001KJTIIGC8Y1R12", "action_taken": "originated", "purchaser_type": "fannie_mae",
    "preapproval_requested": False, "loan_type": "conventional", "loan_purpose": "home_purchase",
    "lien_status": "first_lien", "reverse_mortgage": False, "open_end_line_of_credit": False,
    "business_or_commercial_purpose": False, "loan_amount_midpoint": 305000,
    "conforming_loan_limit": "conforming", "hoepa_status": "not_high_cost",
    "submission_of_application": "direct", "initially_payable_to_institution": "yes",
    "derived_ethnicity": "Not Hispanic or Latino", "derived_race": "White", "derived_sex": "Male",
}  # fmt: skip
_ALONE: Final[Mapping[str, Cell]] = {
    "ethnicities": ["not_hispanic_or_latino"], "ethnicity_status": "reported",
    "ethnicity_observed": False, "races": ["white"], "race_status": "reported",
    "race_observed": False, "sex": "male", "sex_observed": False, "age_band": "35-44",
    "age_62_or_older": False, "credit_score_model": "equifax_beacon_5",
}  # fmt: skip
_NOBODY: Final[Mapping[str, Cell]] = {
    "ethnicities": [], "ethnicity_status": _NA, "ethnicity_observed": None, "races": [],
    "race_status": _NA, "race_observed": None, "sex": _NA, "sex_observed": None, "age_band": _NA,
    "age_62_or_older": None, "credit_score_model": _NA,
}  # fmt: skip
_PLAIN_UNDERWRITING: Final[Mapping[str, Cell]] = {
    "income_dollars": 120000, "debt_to_income_band": "36", "debt_to_income_percent": 36,
    "combined_loan_to_value_ratio": 80.0, "combined_loan_to_value_status": "reported",
    "aus_systems": ["desktop_underwriter"], "aus_status": "reported", "denial_reasons": [],
    "denial_reasons_status": _NA,
}  # fmt: skip
_PLAIN_TERMS: Final[Mapping[str, Cell]] = {
    "interest_rate": 6.875, "interest_rate_status": "reported", "rate_spread": 0.412,
    "rate_spread_status": "reported", "loan_term_months": 360, "loan_term_status": "reported",
    "intro_rate_period_months": None, "intro_rate_period_status": _NA,
    "prepayment_penalty_term_months": None, "prepayment_penalty_term_status": _NA,
    "negative_amortization": False, "interest_only_payment": False, "balloon_payment": False,
    "other_nonamortizing_features": False,
}  # fmt: skip
_PLAIN_FEES: Final[Mapping[str, Cell]] = {
    "total_loan_costs": 4500.5, "total_points_and_fees": None, "fee_total_status": "reported",
    "origination_charges": 1200.0, "origination_charges_status": "reported",
    "discount_points": 0.0, "discount_points_status": "reported", "lender_credits": 0.0,
    "lender_credits_status": "reported",
}  # fmt: skip
_NO_FEES: Final[Mapping[str, Cell]] = {
    **{c: None for c in _PLAIN_FEES if not c.endswith("_status")},
    **{c: _NA for c in _PLAIN_FEES if c.endswith("_status")},
}
_PLAIN_PROPERTY: Final[Mapping[str, Cell]] = {
    "state_code": "CA", "county_code": "06001", "census_tract": "06001400100",
    "tract_vintage": 2020, "msa_md_code": "41860", "msa_md_median_family_income": 149600,
    "construction_method": "site_built", "occupancy_type": "principal_residence",
    "total_units_band": "1", "total_units": 1, "property_value_midpoint": 405000,
    "property_value_status": "reported", "manufactured_home_secured_property_type": _NA,
    "manufactured_home_land_property_interest": _NA,
    "multifamily_affordable_units_percent": None, "multifamily_affordable_units_status": _NA,
}  # fmt: skip
_UNREMARKABLE: Final = (
    "plain", "duplicate", "co_applicant_disagrees", "strays", "overflow", "no_census_record",
    "island", "strays_2018", "unavailable_2018", "no_tract_2018", "young_tract_2018",
)  # fmt: skip
"""The seeded originations each table's own entries below start from, before their quirks."""
_NEW_YORK: Final[Mapping[str, Cell]] = {
    "state_code": "NY", "county_code": "36061", "tract_vintage": 2010, "msa_md_code": "35614",
    "msa_md_median_family_income": 71300,
}  # fmt: skip
PEOPLE: Final[Mapping[str, Mapping[str, Mapping[str, Cell]]]] = {
        **{s: {"applicant": _ALONE} for s in (
            "plain", "duplicate", "preapproval_denied", "no_census_record", "unavailable_2018",
            "no_tract_2018", "young_tract_2018")},
        "overflow": {"applicant": {
            **_ALONE, "ethnicities": ["hispanic_or_latino", "mexican", "puerto_rican", "cuban",
                                      "other_hispanic_or_latino"],
            "races": ["american_indian_or_alaska_native", "asian", "asian_indian", "filipino",
                      "japanese"],
            "sex": "both", "age_band": "55-64", "age_62_or_older": True,
            "credit_score_model": "experian_fair_isaac_v2"}},
        "island": {"applicant": {
            **_ALONE, "races": ["korean", "vietnamese", "other_asian",
                                "native_hawaiian_or_other_pacific_islander", "native_hawaiian"],
            "sex": "not_provided", "age_band": ">74", "age_62_or_older": True,
            "credit_score_model": "transunion_fico_classic_04"}},
        "multifamily": {"applicant": {
            **_ALONE, "ethnicities": [], "ethnicity_status": "not_provided", "races": [],
            "race_status": "not_provided", "age_band": "<25",
            "credit_score_model": "transunion_fico_classic_98"}},
        "line_of_credit": {"applicant": {
            **_ALONE, "races": ["guamanian_or_chamorro", "samoan", "other_pacific_islander"],
            "age_band": "45-54", "credit_score_model": "vantagescore_2"}},
        "withdrawn": {"applicant": {
            **_ALONE, "age_band": "65-74", "age_62_or_older": True,
            "credit_score_model": "vantagescore_3"}},
        "joint": {
            "applicant": {**_ALONE, "races": ["white", "black_or_african_american"]},
            "co_applicant": {
                "ethnicities": ["hispanic_or_latino", "mexican"], "ethnicity_status": "reported",
                "ethnicity_observed": True, "races": ["chinese"], "race_status": "reported",
                "race_observed": True, "sex": "female", "sex_observed": True,
                "age_band": "25-34", "age_62_or_older": False, "credit_score_model": "fico_9",
            },
        },
        "purchased": {"applicant": _NOBODY, "co_applicant": _NOBODY},
        "exempt": {"applicant": {**_ALONE, "credit_score_model": _EX}},
        "co_applicant_disagrees": {
            "applicant": _ALONE,
            "co_applicant": {
                "ethnicities": [], "ethnicity_status": "no_co_applicant",
                "ethnicity_observed": None, "races": [], "race_status": "no_co_applicant",
                "race_observed": None, "sex": "female", "sex_observed": False,
                "age_band": "no_co_applicant", "age_62_or_older": None,
                "credit_score_model": "fico_8",
            },
        },
        "strays": {
            "applicant": {**_ALONE, "ethnicities": [], "ethnicity_status": "free_form_only",
                          "races": [], "race_status": "free_form_only"},
            "co_applicant": {
                "ethnicities": [], "ethnicity_status": "invalid", "ethnicity_observed": False,
                "races": [], "race_status": "no_co_applicant", "race_observed": None,
                "sex": "no_co_applicant", "sex_observed": None, "age_band": "no_co_applicant",
                "age_62_or_older": None, "credit_score_model": "no_co_applicant",
            },
        },
        "strays_2018": {
            "applicant": {**_ALONE, "ethnicities": [], "ethnicity_status": "invalid",
                          "races": [], "race_status": "invalid", "age_band": "invalid",
                          "age_62_or_older": None},
        },

}  # fmt: skip
"""Each seeded record -> its ``applicants`` rows by ``applicant_role``, worked out by hand."""
EXPECTED: Final[Mapping[hmda.HmdaTable, Mapping[str, Mapping[str, Cell]]]] = {
    "hmda.loans": {
        "plain": _PLAIN_LOAN,
        "duplicate": _PLAIN_LOAN,
        "joint": {**_PLAIN_LOAN, "loan_amount_midpoint": 145000, "derived_ethnicity": "Joint",
                  "derived_race": "Joint", "derived_sex": "Joint"},
        "purchased": {**_PLAIN_LOAN, "action_taken": "purchased",
                      "purchaser_type": "not_sold_in_year", "hoepa_status": _NA,
                      "submission_of_application": _NA, "initially_payable_to_institution": _NA,
                      "derived_ethnicity": "Ethnicity Not Available",
                      "derived_race": "Race Not Available", "derived_sex": "Sex Not Available"},
        "preapproval_denied": {**_PLAIN_LOAN, "action_taken": "preapproval_denied",
                               "purchaser_type": _NA, "preapproval_requested": True,
                               "hoepa_status": _NA},
        "exempt": {**_PLAIN_LOAN, "lei": "254900ZZTOP0000BANK1", "purchaser_type": "freddie_mac",
                   "reverse_mortgage": None, "open_end_line_of_credit": None,
                   "business_or_commercial_purpose": None, "submission_of_application": _EX,
                   "initially_payable_to_institution": _EX},
        "co_applicant_disagrees": {**_PLAIN_LOAN, "derived_sex": "Joint"},
        "strays": {**_PLAIN_LOAN, "derived_ethnicity": "Free Form Text Only",
                   "derived_race": "Free Form Text Only"},
        "overflow": _PLAIN_LOAN,
        "no_census_record": _PLAIN_LOAN,
        "island": _PLAIN_LOAN,
        "multifamily": {**_PLAIN_LOAN, "business_or_commercial_purpose": True,
                        "loan_amount_midpoint": 1205000},
        "line_of_credit": {**_PLAIN_LOAN, "purchaser_type": "not_sold_in_year",
                           "lien_status": "subordinate_lien", "open_end_line_of_credit": True},
        "withdrawn": {**_PLAIN_LOAN, "action_taken": "withdrawn", "purchaser_type": _NA,
                      "loan_type": "fha", "reverse_mortgage": True, "hoepa_status": _NA},
        "strays_2018": {**_PLAIN_LOAN, "lei": "B4TYDEB6GKMZO031MB27"},
        # the publisher's overflows, null only to 2020 (midpoints_formed)
        "unavailable_2018": {**_PLAIN_LOAN, "lei": "B4TYDEB6GKMZO031MB27",
                             "loan_amount_midpoint": None},
        "no_tract_2018": {**_PLAIN_LOAN, "lei": "B4TYDEB6GKMZO031MB27",
                          "loan_amount_midpoint": None},
        "young_tract_2018": {**_PLAIN_LOAN, "lei": "B4TYDEB6GKMZO031MB27"},
    },
    "hmda.underwriting": {
        **dict.fromkeys(_UNREMARKABLE, _PLAIN_UNDERWRITING),
        "joint": {**_PLAIN_UNDERWRITING, "debt_to_income_band": "50%-60%",
                  "debt_to_income_percent": None, "combined_loan_to_value_ratio": 1.000000005e11,
                  "aus_systems": ["desktop_underwriter", "loan_prospector_or_product_advisor",
                                  "desktop_underwriter"]},
        "purchased": {**_PLAIN_UNDERWRITING, "income_dollars": None,
                      "debt_to_income_band": _NA, "debt_to_income_percent": None,
                      "combined_loan_to_value_ratio": None, "combined_loan_to_value_status": _NA,
                      "aus_systems": [], "aus_status": _NA},
        # a gap in the slots is closed up
        "preapproval_denied": {**_PLAIN_UNDERWRITING, "debt_to_income_band": ">60%",
                               "debt_to_income_percent": None,
                               "combined_loan_to_value_ratio": 95.5,
                               "denial_reasons": ["debt_to_income_ratio", "collateral",
                                                  "credit_history"],
                               "denial_reasons_status": "reported"},
        "co_applicant_disagrees": {**_PLAIN_UNDERWRITING, "income_dollars": 1111000,
                                   "debt_to_income_band": "49", "debt_to_income_percent": 49,
                                   "aus_systems": ["internal_proprietary_system", "other"]},
        "strays": {**_PLAIN_UNDERWRITING, "income_dollars": 0},
        "exempt": {**_PLAIN_UNDERWRITING, "debt_to_income_band": _EX,
                   "debt_to_income_percent": None, "combined_loan_to_value_ratio": None,
                   "combined_loan_to_value_status": _EX, "aus_systems": [], "aus_status": _EX,
                   "denial_reasons_status": _EX},
        "multifamily": {**_PLAIN_UNDERWRITING, "income_dollars": None,
                        "debt_to_income_band": _NA, "debt_to_income_percent": None},
        "line_of_credit": {**_PLAIN_UNDERWRITING, "aus_systems": [], "aus_status": _NA},
        "withdrawn": {**_PLAIN_UNDERWRITING, "income_dollars": -5000},
    },
    "hmda.repayment_terms": {
        **dict.fromkeys(_UNREMARKABLE, _PLAIN_TERMS),
        "joint": {**_PLAIN_TERMS, "interest_rate": 6.5, "rate_spread": -0.0001,
                  "negative_amortization": True},
        "purchased": {**_PLAIN_TERMS, "rate_spread": None, "rate_spread_status": _NA,
                      "other_nonamortizing_features": True},
        "strays": {**_PLAIN_TERMS, "interest_rate": 6.8754321,
                   "prepayment_penalty_term_months": 0,
                   "prepayment_penalty_term_status": "reported"},
        "preapproval_denied": {**_PLAIN_TERMS, "interest_rate": None,
                               "interest_rate_status": _NA, "rate_spread": None,
                               "rate_spread_status": _NA},
        "exempt": {
            **{c: None for c in _PLAIN_TERMS if not c.endswith("_status")},
            **{c: _EX for c in _PLAIN_TERMS if c.endswith("_status")},
        },
        "multifamily": {**_PLAIN_TERMS, "rate_spread": None, "rate_spread_status": _NA,
                        "balloon_payment": True},
        "line_of_credit": {**_PLAIN_TERMS, "interest_rate": 0.0, "rate_spread": None,
                           "rate_spread_status": _NA, "loan_term_months": 8888,
                           "intro_rate_period_months": 12, "intro_rate_period_status": "reported",
                           "prepayment_penalty_term_months": 36,
                           "prepayment_penalty_term_status": "reported",
                           "interest_only_payment": True},
        "withdrawn": {**_PLAIN_TERMS, "interest_rate": None, "interest_rate_status": _NA,
                      "rate_spread": None, "rate_spread_status": _NA, "loan_term_months": None,
                      "loan_term_status": _NA},
    },
    "hmda.origination_fees": {  # applications have no row: preapproval_denied, withdrawn
        **dict.fromkeys(_UNREMARKABLE, _PLAIN_FEES),
        "joint": {**_PLAIN_FEES, "discount_points": 2000.0},
        # each fee in a state of its own: a filed 0, not applicable, exempt, a number
        "island": {**_PLAIN_FEES, "total_loan_costs": 0.0, "origination_charges": None,
                   "origination_charges_status": _NA, "discount_points": None,
                   "discount_points_status": _EX, "lender_credits": 1500.0},
        "purchased": _NO_FEES,
        "exempt": {
            **{c: None for c in _PLAIN_FEES if not c.endswith("_status")},
            **{c: _EX for c in _PLAIN_FEES if c.endswith("_status")},
        },
        "multifamily": _NO_FEES,
        "line_of_credit": {**_NO_FEES, "total_points_and_fees": 3500.0,
                           "fee_total_status": "reported"},
    },
    "hmda.subject_properties": {
        **dict.fromkeys(("plain", "duplicate", "purchased"), _PLAIN_PROPERTY),
        # a well-formed tract kept, with no census record
        "co_applicant_disagrees": {**_PLAIN_PROPERTY, "census_tract": "06001400900",
                                   "msa_md_code": None, "msa_md_median_family_income": None},
        "line_of_credit": {**_PLAIN_PROPERTY, "census_tract": "06001400500",
                           "occupancy_type": "second_residence", "total_units_band": "3",
                           "total_units": 3},
        "joint": {**_PLAIN_PROPERTY, "census_tract": "06001400200"},
        "preapproval_denied": {**_PLAIN_PROPERTY, "property_value_midpoint": None,
                               "property_value_status": _NA},
        "exempt": {**_PLAIN_PROPERTY, "property_value_midpoint": None,
                   "property_value_status": _EX, "manufactured_home_secured_property_type": _EX,
                   "manufactured_home_land_property_interest": _EX,
                   "multifamily_affordable_units_status": _EX},
        "strays": {**_PLAIN_PROPERTY, "state_code": "VI", "county_code": "78010",
                   "census_tract": "78010990000", "msa_md_code": "99999",
                   "msa_md_median_family_income": 61300, "total_units_band": "invalid",
                   "total_units": None},
        "overflow": {**_PLAIN_PROPERTY, "property_value_midpoint": None,
                     "property_value_status": "top_coded"},
        "no_census_record": {**_PLAIN_PROPERTY, "state_code": None, "county_code": None,
                             "census_tract": None, "msa_md_code": None,
                             "msa_md_median_family_income": None},
        "island": {**_PLAIN_PROPERTY, "state_code": "GU", "county_code": "66010",
                   "census_tract": "66010950100", "msa_md_code": "99999",
                   "msa_md_median_family_income": 61300},
        "multifamily": {**_PLAIN_PROPERTY, "census_tract": "06001400400",
                        "occupancy_type": "investment_property",
                        "total_units_band": "5-24", "total_units": None,
                        "property_value_midpoint": 2505000,
                        "multifamily_affordable_units_percent": 50,
                        "multifamily_affordable_units_status": "reported"},
        "withdrawn": {**_PLAIN_PROPERTY, "census_tract": "06001400300",
                      "construction_method": "manufactured",
                      "manufactured_home_secured_property_type": "home_only",
                      "manufactured_home_land_property_interest": "paid_leasehold"},
        "strays_2018": {**_PLAIN_PROPERTY, **_NEW_YORK, "census_tract": "36061000100"},
        "unavailable_2018": {**_PLAIN_PROPERTY, **_NEW_YORK, "census_tract": "36061000200"},
        # 2018's form of no census record: the county kept, no tract
        "no_tract_2018": {**_PLAIN_PROPERTY, **_NEW_YORK, "census_tract": None,
                          "msa_md_code": None, "msa_md_median_family_income": None},
        "young_tract_2018": {**_PLAIN_PROPERTY, **_NEW_YORK, "census_tract": "36061000300"},
    },
}  # fmt: skip
"""Each loan-grain table but ``applicants`` -> each seeded record (``conftest.HMDA_LAR``) -> its
row but the key and the lineage, worked out by hand from the FIG codes. A record not listed has no
row (``origination_fees`` of an application, the dynamic file's placeholder)."""
CENSUS_TRACTS: Final[tuple[tuple[Cell, ...], ...]] = (
    # activity_year, census_tract, tract_vintage, acs_vintage, population, minority share, tract
    # to MSA income, owner-occupied units, 1-4 family homes, median housing age, its status
    (2018, "36061000100", 2010, "2011-2015", 4512, 35.12, 112.0, 1200, 1500, None, "top_coded"),
    (2018, "36061000200", 2010, "2011-2015", 2000, 35.12, 112.0, 1200, 1500, None, "unavailable"),
    # 6 years is a reported age in the 2011-2015 ACS
    (2018, "36061000300", 2010, "2011-2015", 4512, 35.12, 112.0, 1200, 1500, 6, "reported"),
    (2024, "06001400100", 2020, "2016-2020", 4512, 35.12, 112.0, 1200, 1500, 45, "reported"),
    # a real 0 owner-occupied units off the islands; 6 years is the 2016-2020 floor
    (2024, "06001400200", 2020, "2016-2020", 3000, 50.0, 98.0, 0, 800, None, "bottom_coded"),
    # a 0 age with population: built 1939 or earlier, or not computable
    (
        2024,
        "06001400300",
        2020,
        "2016-2020",
        2500,
        35.12,
        112.0,
        1200,
        1500,
        None,
        "oldest_or_unavailable",
    ),
    # off the islands a 0 count is real; no population, so no minority share and no age
    (2024, "06001400400", 2020, "2016-2020", 0, None, 87.0, 0, 0, None, "unavailable"),
    # 76 is top coded only in the 2011-2015 ACS
    (2024, "06001400500", 2020, "2016-2020", 4512, 35.12, 112.0, 1200, 1500, 76, "reported"),
    # Guam: a population, every 0 the publisher's empty field, -1 no age
    (2024, "66010950100", 2020, "2016-2020", 1347, None, 74.0, None, None, None, "unavailable"),
    # the Virgin Islands: every census field empty
    (2024, "78010990000", 2020, "2016-2020", None, None, None, None, None, None, "unavailable"),
)
"""``census_tracts``, worked out by hand; ``06001400900`` (co_applicant_disagrees) has no census
record and no row."""
FILERS: Final[tuple[tuple[Cell, ...], ...]] = (
    # a 3-digit ZIP restored to 5; a filer with no record this year keeps its row
    (2018, "549300PRHOUSING00007", "Banco Hipotecario", "hud", "66-0123456", "PR", "San Juan",
     "00601", 40),
    # the lowercase LEI uppercased, the ZIP's lost leading zero restored
    (2018, "B4TYDEB6GKMZO031MB27", "Old Bank NA", "occ", "13-1234567", "NJ", "Newark", "07102", 2),
    # the FIG's example tax id is no tax id
    (2024, "254900ZZTOP0000BANK1", "Small Town Bank", "fdic", None, "IA", "Ames", "50010", 1),
    # ZIP+4 cut to the ZIP
    (2024, "5493001KJTIIGC8Y1R12", "Big Mortgage Co", "cfpb", "94-1234567", "CA", "San Francisco",
     "94105", 12),
    (2024, "549300ABCDEFGHIJ0K99", "Credit Union", "ncua", "12-3456789", "ME", "Bangor", "04401",
     3),
    # an all-zero ZIP is no ZIP
    (2024, "549300FEDMEMBERBANK2", "Member Bank", "frb", "31-7654321", "WV", "Charles Town", None,
     25),
)  # fmt: skip


def _loan_ids(seeds: Seeds) -> dict[str, int]:
    """Each seeded snapshot record -> its ``loan_id``: the raw row's ``rowid``, in file order."""
    with open_lake() as con:
        held: list[tuple[object, ...]] = con.sql(
            f"select filename, rowid from {LAR} order by rowid"  # noqa: S608
        ).fetchall()
    ids: dict[str, int] = {}
    for filename, rows in seeds.items():
        rowids: list[int] = [r for f, r in held if f == filename and isinstance(r, int)]
        assert len(rowids) == len(rows)
        ids |= {name: rowid for (name, _), rowid in zip(rows, rowids, strict=True)}
    return ids


def _lineage(raw_hmda: Mapping[str, pl.DataFrame], filename: str) -> tuple[Cell | date, ...]:
    """The lineage a row of ``filename`` carries: its raw rows' one value of each column."""
    return tuple(raw_hmda[filename][c].unique().item() for c in LINEAGE)


def test_build_pins_every_column_to_its_raw_column(
    read_built: Mapping[str, list[list[str]]],
    raw_hmda: Mapping[str, pl.DataFrame],
    hmda_seeds: Seeds,
) -> None:
    # built with 2024's 14 records in four bands: every table, every snapshot year, in build
    # order, then filers' two years merged into one file; the dynamic files left in raw
    assert read_built["ffiec"] == [
        *(
            [t.name, str(y), f"{n:,}", "rows"]
            for t, counts in zip(
                hmda.TABLES.values(),
                ((2, 4), (4, 14), (4, 18), (4, 14), (4, 14), (4, 12), (4, 14), (3, 7)),
                strict=True,
            )
            for y, n in zip((2018, 2024), counts, strict=True)
        ),
        [hmda.TABLES["hmda.filers"].name, "compacted", "2", "files"],
    ]
    ids: dict[str, int] = _loan_ids(hmda_seeds)
    year_of: dict[str, str] = {n: f for f, rows in hmda_seeds.items() for n, _ in rows}
    with open_lake() as con:
        tables: list[tuple[hmda.HmdaTable, Mapping[str, Mapping[str, Cell]]]] = [
            *EXPECTED.items(),
            (
                "hmda.applicants",
                {
                    f"{seed}:{role}": cells
                    for seed, by in PEOPLE.items()
                    for role, cells in by.items()
                },
            ),
        ]
        for name, rows in tables:
            target: hmda.Target = hmda.TABLES[name]
            expected: list[tuple[Cell | date, ...]] = [
                (
                    ids[seed],
                    int(year_of[seed].split("_")[1]),
                    *([role] if role else []),
                    *(cells[c] for c in target.schema if c in cells),
                    *_lineage(raw_hmda, year_of[seed]),
                )
                for key, cells in rows.items()
                for seed, _, role in [key.partition(":")]
            ]
            assert_frame_equal(
                pl.DataFrame(con.sql(f"from {target.name}")).sort(target.key),
                pl.DataFrame(expected, schema=target.schema, orient="row").sort(target.key),
                check_exact=True,
            )
        tracts: hmda.Target = hmda.TABLES["hmda.census_tracts"]
        assert_frame_equal(
            pl.DataFrame(con.sql(f"from {tracts.name} order by all")),
            pl.DataFrame(
                [
                    (*row, *_lineage(raw_hmda, f"hmda.snapshot_{row[0]}_lar"))
                    for row in CENSUS_TRACTS
                ],
                schema=tracts.schema,
                orient="row",
            ),
        )
        filers: hmda.Target = hmda.TABLES["hmda.filers"]
        assert_frame_equal(
            pl.DataFrame(con.sql(f"from {filers.name} order by all")),
            pl.DataFrame(
                [(*row, *_lineage(raw_hmda, f"hmda.snapshot_{row[0]}_ts")) for row in FILERS],
                schema=filers.schema,
                orient="row",
            ),
        )
        # the key leads back to raw: rowid = loan_id is the raw row, columns left out included
        assert con.sql(
            f"select count(*) from {hmda.TABLES['hmda.loans'].name} l "  # noqa: S608
            f"join {LAR} r on r.rowid = l.loan_id and r.lei = l.lei "
            "and r.filename = 'hmda.snapshot_' || l.activity_year || '_lar'"
        ).fetchall() == [(18,)]
        # lineage is the raw file's, never the build's clock: March 1 after the year
        assert con.sql(
            f"select distinct activity_year, {EFFECTIVE_DATE} from "  # noqa: S608
            f"{hmda.TABLES['hmda.applicants'].name} order by all"
        ).fetchall() == [(2018, date(2019, 3, 1)), (2024, date(2025, 3, 1))]


def test_a_rebuild_replaces_the_year_and_keeps_the_others(
    lake: Execute, monkeypatch: pytest.MonkeyPatch
) -> None:
    loans: str = hmda.TABLES["hmda.loans"].name
    with open_lake("write") as con:
        assert [hmda.write(con, "hmda.loans", y) for y in (2018, 2024)] == [4, 14]
        assert hmda.write(con, "hmda.loans", 2024) == 14  # idempotent
        # a year that fails a check keeps its previous rows, and 2018 is untouched: the bad
        # record is in the last band, so three bands were already handed to the insert
        monkeypatch.setattr("dd_clean.ffiec.hmda._write.BAND", 4)
        held: str = (
            f"select activity_year, count(*), sum(loan_id) from {loans} group by all order by all"  # noqa: S608
        )
        before: list[tuple[object, ...]] = con.sql(held).fetchall()
        con.execute(f"update {LAR} set action_taken = '9' where action_taken = '4'")  # noqa: S608
        with pytest.raises(AssertionError, match="check labels_found:"):
            hmda.write(con, "hmda.loans", 2024)
        assert con.sql(held).fetchall() == before
        assert [n for _, n, _ in before] == [4, 14]
        with pytest.raises(ValueError, match=r"raw holds no hmda\.snapshot_2025_lar"):
            hmda.write(con, "hmda.loans", 2025)


def test_a_child_built_after_raw_reloaded_fails_keys_in_loans(lake: Execute) -> None:
    with open_lake("write") as con:
        hmda.write(con, "hmda.loans", 2024)
        # a refetch of the partition: the same rows under new rowids
        con.execute(
            f"create temp table reload as from {LAR} where filename = 'hmda.snapshot_2024_lar'"
        )
        con.execute(f"delete from {LAR} where filename = 'hmda.snapshot_2024_lar'")  # noqa: S608
        con.execute(f"insert into {LAR} from reload")
        with pytest.raises(AssertionError, match=r"check keys_in_loans:.*rebuild hmda\.loans"):
            hmda.write(con, "hmda.applicants", 2024)
        assert hmda.write(con, "hmda.loans", 2024) == 14
        assert hmda.write(con, "hmda.applicants", 2024) == 18


def test_the_cli_builds_named_tables_in_order_and_reports_failed_years(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake(f"update {LAR} set applicant_credit_score_type = '12' where activity_year = 2018")  # noqa: S608
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: hmda\.applicants$"):
        cli.app(["ffiec", "build", "hmda.applicants", "hmda.loans"])
    assert [line.split()[:3] for line in capsys.readouterr().out.splitlines()] == [
        [hmda.TABLES["hmda.loans"].name, "2018", "4"],
        [hmda.TABLES["hmda.loans"].name, "2024", "14"],
        [hmda.TABLES["hmda.applicants"].name, "2024", "18"],
    ]
    first, last = logs
    assert first.startswith("hmda.applicants 2018: AssertionError: ")
    assert "check codes_in_force:" in first
    assert last == "hmda.applicants: ValueError: 1 of 2 years failed: 2018"
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: hmda\.filers$"):
        cli.app(["ffiec", "build", "hmda.filers", "--year", "2019"])
    assert logs[-1] == (
        "hmda.filers: ValueError: no snapshot file of 2019 to build: raw holds 2018, 2024"
    )


def test_the_cli_compacts_filers_into_one_file_after_its_years(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    for _ in range(2):  # the rebuild replaces both years out of the one merged file
        cli.app(["ffiec", "build", "hmda.filers"], result_action="return_value")
        assert [line.split()[1:] for line in capsys.readouterr().out.splitlines()][-1] == [
            "compacted",
            "2",
            "files",
        ]
    assert logs == []
    with open_lake() as con:
        assert con.sql(
            "select count(*), count(delete_file) from "
            "ducklake_list_files('lake', 'filers', schema => 'data.ffiec.hmda')"
        ).fetchall() == [(1, 0)]


@pytest.mark.parametrize(
    ("table", "year", "check", "broken"),
    [
        pytest.param("hmda.loans", 2024, "one_load",
         "update {lar} set dd_sourced_at = now() where {w}",
         id="loans-one-load"),
        pytest.param("hmda.loans", 2024, "values_numeric",
         "update {lar} set loan_amount = '305,000' where income = 'NA'",
         id="loans-comma-in-loan-amount"),
        pytest.param("hmda.loans", 2024, "codes_formed",
         "update {lar} set lei = lower(lei) where {w}",
         id="loans-lowercase-lei"),
        # the dynamic files' placeholder row
        pytest.param("hmda.loans", 2024, "codes_formed",
         "update {lar} set lei = '', action_taken = '-1' where {w}",
         id="loans-dynamic-placeholder-row"),
        pytest.param("hmda.loans", 2024, "filer_found",
         "delete from {ts} where lei = '254900ZZTOP0000BANK1'", id="loans-filer-missing-from-ts"),
        pytest.param("hmda.loans", 2024, "midpoints_formed",
         "update {lar} set loan_amount = '305001' where {w}", id="loans-loan-amount-off-midpoint"),
        # an overflow's form after the publisher fixed it
        pytest.param("hmda.loans", 2024, "midpoints_formed",
         "update {lar} set loan_amount = '-5000' where {w}", id="loans-negative-loan-amount"),
        pytest.param("hmda.loans", 2024, "channel_exempt_together",
         "update {lar} set submission_of_application = '1111' where {w}",
         id="loans-channel-exempt-alone"),
        pytest.param("hmda.loans", 2024, "hoepa_only_on_loans",
         "update {lar} set hoepa_status = '2' where {w}", id="loans-hoepa-on-non-loan"),
        pytest.param("hmda.loans", 2024, "derived_recompute",
         "update {lar} set derived_loan_product_type = 'VA:First Lien' where {w}",
         id="loans-derived-product-type-disagrees"),
        pytest.param("hmda.loans", 2024, "labels_found",
         "update {lar} set preapproval = '3' where {w}",
         id="loans-unknown-preapproval-code"),
        pytest.param("hmda.loans", 2024, "effective_matches_period",
         "update {lar} set dd_effective_date = '2025-04-01' where activity_year = 2024",
         id="loans-effective-date-off-period"),
        # a sex code only a co-applicant may hold
        pytest.param("hmda.applicants", 2024, "labels_found",
         "update {lar} set applicant_sex = '5' where {w}",
         id="applicants-sex-code-only-a-co-applicant-holds"),
        pytest.param("hmda.applicants", 2024, "observed_follows_code",
         "update {lar} set co_applicant_sex_observed = '2' where {w}",
         id="applicants-observed-disagrees-with-code"),
        pytest.param("hmda.applicants", 2024, "states_alone",
         "update {lar} set applicant_race_2 = '2' where applicant_race_1 = '7'",
         id="applicants-race-state-beside-a-race"),
        pytest.param("hmda.applicants", 2018, "codes_in_force",
         "update {lar} set co_applicant_credit_score_type = '15' where activity_year = 2018",
         id="applicants-2018-credit-score-not-in-force"),
        pytest.param("hmda.underwriting", 2024, "values_numeric",
         "update {lar} set income = '85.5' where {w}", id="underwriting-fractional-income"),
        pytest.param("hmda.underwriting", 2024, "states_alone",
         "update {lar} set aus_2 = '1' where aus_1 = '6'",
         id="underwriting-aus-state-beside-an-aus"),
        pytest.param("hmda.underwriting", 2024, "values_numeric",
         "update {lar} set income = 'Exempt' where {w}", id="underwriting-income-exempt-text"),
        pytest.param("hmda.underwriting", 2024, "states_alone",
         "update {lar} set denial_reason_2 = '3' where denial_reason_1 = '1111'",
         id="underwriting-denial-state-beside-a-reason"),
        pytest.param("hmda.underwriting", 2024, "denials_have_reasons",
         "update {lar} set denial_reason_1 = '9' where {w}",
         id="underwriting-reason-on-a-withdrawal"),
        pytest.param("hmda.underwriting", 2024, "denials_have_reasons",
         ("update {lar} set denial_reason_1 = '10', denial_reason_3 = '', denial_reason_4 = '' "
          "where action_taken = '7'"), id="underwriting-denial-without-a-reason"),
        # the per-slot domain is the only guard against a value _list would drop
        pytest.param("hmda.underwriting", 2024, "labels_found",
         "update {lar} set aus_2 = '6' where {w}",
         id="underwriting-aus-slot-domain"),
        pytest.param("hmda.underwriting", 2024, "labels_found",
         "update {lar} set debt_to_income_ratio = '36.0' where {w}",
         id="underwriting-debt-to-income-form"),
        pytest.param("hmda.underwriting", 2018, "codes_in_force",
         "update {lar} set aus_1 = '7' where activity_year = 2018",
         id="underwriting-2018-aus-not-in-force"),
        pytest.param("hmda.repayment_terms", 2024, "values_numeric",
         "update {lar} set rate_spread = 'inf' where {w}", id="terms-infinite-rate-spread"),
        pytest.param("hmda.repayment_terms", 2024, "values_numeric",
         "update {lar} set loan_term = '360.5' where {w}", id="terms-fractional-loan-term"),
        # plain digits too long for a float: inf, or an integer it cannot hold
        pytest.param("hmda.repayment_terms", 2024, "values_numeric",
         "update {lar} set rate_spread = repeat('9', 400) where {w}",
         id="terms-rate-spread-too-long-for-float"),
        pytest.param("hmda.repayment_terms", 2024, "values_numeric",
         "update {lar} set loan_term = '99999999999999999999' where {w}",
         id="terms-loan-term-too-long-for-integer"),
        pytest.param("hmda.repayment_terms", 2024, "flags_exempt_together",
         "update {lar} set balloon_payment = '1111' where {w}", id="terms-flag-exempt-alone"),
        pytest.param("hmda.origination_fees", 2024, "fees_only_on_loans",
         "update {lar} set lender_credits = '' where {w}", id="fees-on-a-non-origination"),
        pytest.param("hmda.origination_fees", 2024, "fee_total_one_basis",
         "update {lar} set total_points_and_fees = '100' where total_loan_costs = '4500.5'",
         id="fees-both-totals"),
        pytest.param("hmda.origination_fees", 2024, "values_numeric",
         "update {lar} set total_loan_costs = '' where total_points_and_fees = '3500'",
         id="fees-blank-loan-costs"),
        # a credit with its Closing Disclosure sign
        pytest.param("hmda.origination_fees", 2024, "fees_not_negative",
         "update {lar} set lender_credits = '-250.5' where total_loan_costs = '4500.5'",
         id="fees-negative-credit"),
        pytest.param("hmda.subject_properties", 2024, "midpoints_formed",
         "update {lar} set property_value = '400000' where {w}",
         id="properties-value-off-midpoint"),
        pytest.param("hmda.subject_properties", 2024, "census_record_consistent",
         "update {lar} set derived_msa_md = '0' where {w}",
         id="properties-msa-without-census-record"),
        pytest.param("hmda.subject_properties", 2024, "values_numeric",
         "update {lar} set multifamily_affordable_units = '101' where total_units = '5-24'",
         id="properties-affordable-units-over-100"),
        pytest.param("hmda.subject_properties", 2024, "derived_recompute",
         "update {lar} set construction_method = '1' where {w}",
         id="properties-construction-method-disagrees"),
        pytest.param("hmda.subject_properties", 2024, "codes_formed",
         "update {lar} set state_code = 'ca' where {w}", id="properties-lowercase-state"),
        # a tract that lost its leading zero would become a null
        pytest.param("hmda.subject_properties", 2024, "codes_formed",
         "update {lar} set census_tract = '6001400100' where {w}",
         id="properties-tract-lost-leading-zero"),
        pytest.param("hmda.subject_properties", 2024, "values_numeric",
         "update {lar} set ffiec_msa_md_median_family_income = '-1' where {w}",
         id="properties-negative-median-income"),
        pytest.param("hmda.census_tracts", 2024, "one_value_per_tract",
         "update {lar} set tract_population = '1' where action_taken = '7'",
         id="tracts-two-values-in-one-tract"),
        pytest.param("hmda.census_tracts", 2024, "values_numeric",
         "update {lar} set tract_population = 'NA' where census_tract = '06001400200'",
         id="tracts-population-na"),
        # the raw FFIEC year the CFPB rewrote to 6 in 2024: a sentinel published as an age
        pytest.param("hmda.census_tracts", 2024, "values_numeric",
         "update {lar} set tract_median_age_of_housing_units = '2002' where action_taken = '7'",
         id="tracts-housing-age-as-a-year"),
        pytest.param("hmda.filers", 2024, "labels_found",
         "update {ts} set agency_code = '4' where lar_count = 1", id="filers-unknown-agency"),
        pytest.param("hmda.filers", 2024, "codes_formed",
         "update {ts} set respondent_zip_code = 'ABCDE' where lar_count = 1",
         id="filers-malformed-zip"),
        pytest.param("hmda.filers", 2024, "codes_formed",
         "update {ts} set tax_id = '123456789' where lar_count = 1", id="filers-malformed-tax-id"),
        pytest.param("hmda.filers", 2024, "codes_formed",
         "update {ts} set respondent_state = 'ia' where lar_count = 1",
         id="filers-lowercase-state"),
        pytest.param("hmda.filers", 2024, "codes_formed",
         "update {ts} set respondent_name = 'Small Town Bank ' where lar_count = 1",
         id="filers-name-trailing-space"),
        pytest.param("hmda.filers", 2024, "codes_formed",
         "update {ts} set respondent_city = '' where lar_count = 1", id="filers-empty-city"),
        pytest.param("hmda.filers", 2024, "codes_formed",
         "update {ts} set lar_count = 0 where lar_count = 1", id="filers-zero-lar-count"),
        # two rows of one filer once the lei is uppercased
        pytest.param("hmda.filers", 2024, "unique_key",
         "insert into {ts} select * replace (lower(lei) as lei) from {ts} where lar_count = 1",
         id="filers-duplicate-lei-once-uppercased"),
    ],
)  # fmt: skip
def test_a_broken_raw_partition_fails_its_check(
    built_lake: Execute, table: hmda.HmdaTable, year: int, check: str, broken: str
) -> None:
    with open_lake("write") as con:  # every table built, so loans holds the keys the others check
        con.execute(broken.format(lar=LAR, ts=TS, w="income = '-5'"))  # w: the withdrawn record
        with pytest.raises(AssertionError, match=f"check {check}:"):
            hmda.write(con, table, year)


@pytest.mark.parametrize(
    ("table", "check", "extra_row", "broken"),
    [
        pytest.param("hmda.loans", "unique_key", True, {}, id="loans-duplicate-key"),
        pytest.param("hmda.loans", "labels_found", False, {"loan_type": pl.lit(None, pl.String)},
         id="loans-null-label"),
        # a list holding a null
        pytest.param("hmda.applicants", "labels_found", False,
         {"races": pl.concat_list("races", pl.lit(None, pl.String))},
         id="applicants-null-in-a-list"),
        pytest.param("hmda.repayment_terms", "value_matches_status", False,
         {"interest_rate_status": pl.lit("exempt")}, id="terms-value-beside-exempt-status"),
        # both fee totals, though they are one data point under two laws
        pytest.param("hmda.origination_fees", "value_matches_status", False,
         {"total_points_and_fees": pl.col("total_loan_costs")}, id="fees-both-totals"),
        pytest.param("hmda.applicants", "value_matches_status", False,
         {"age_62_or_older": pl.lit(None, pl.Boolean)}, id="applicants-null-flag-with-status"),
        pytest.param("hmda.subject_properties", "value_matches_status", False,
         {"property_value_status": pl.lit("exempt")}, id="properties-value-beside-exempt-status"),
        pytest.param("hmda.underwriting", "value_matches_status", False,
         {"combined_loan_to_value_status": pl.lit("exempt")},
         id="underwriting-value-beside-exempt-status"),
        # a tract with two values of one census column
        pytest.param("hmda.census_tracts", "unique_key", True, {"population": pl.lit(7, pl.Int64)},
         id="tracts-two-values-in-one-tract"),
        pytest.param("hmda.underwriting", "effective_matches_period", False,
         {"activity_year": pl.lit(2023, pl.Int16)}, id="underwriting-activity-year-off-period"),
    ],
)  # fmt: skip
@pytest.mark.usefixtures("read_lake")
def test_a_broken_build_fails_its_check(
    table: hmda.HmdaTable,
    check: str,
    extra_row: bool,
    broken: Mapping[str, pl.Expr],
) -> None:
    with open_lake() as con:
        raw: pl.LazyFrame = pl.DataFrame(
            con.sql(
                f"select rowid as loan_id, * from {LAR} where filename = 'hmda.snapshot_2024_lar'"  # noqa: S608
            )
        ).lazy()
    built: pl.DataFrame = hmda.rows(
        table, hmda.tract_rows(raw) if table == "hmda.census_tracts" else raw
    ).collect()
    hmda.band_checks(table, 2024, None, built)  # as built, it passes
    with pytest.raises(AssertionError, match=f"check {check}:"):
        hmda.band_checks(
            table,
            2024,
            None,
            pl.concat([built, built.head(1).with_columns(**broken)])
            if extra_row
            else built.with_columns(**broken),
        )


def test_a_written_year_short_of_raw_fails_rows_reconcile(built_lake: Execute) -> None:
    loans: str = hmda.TABLES["hmda.loans"].name
    applicants: str = hmda.TABLES["hmda.applicants"].name
    with open_lake("write") as con:
        version: int = snapshot(con)
        hmda.written_checks(con, "hmda.loans", 2024, version, 14)
        hmda.written_checks(con, "hmda.applicants", 2024, version, 18)
        con.execute(f"delete from {loans} where loan_id = (select max(loan_id) from {loans})")  # noqa: S608
        with pytest.raises(AssertionError, match="check rows_reconcile:"):
            hmda.written_checks(con, "hmda.loans", 2024, version, 13)
        # per applicant_role: one co-applicant lost
        con.execute(
            f"delete from {applicants} where applicant_role = 'co_applicant' and loan_id = "  # noqa: S608
            f"(select min(loan_id) from {applicants} where applicant_role = 'co_applicant')"
        )
        with pytest.raises(AssertionError, match=r"(?s)check rows_reconcile:.*co_applicant"):
            hmda.written_checks(con, "hmda.applicants", 2024, version, 17)
        with pytest.raises(AssertionError, match="check rows_reconcile:"):  # one tract too few
            hmda.written_checks(con, "hmda.census_tracts", 2024, version, 6)
        # filers: a frame one row short of the TS partition
        hmda.written_checks(con, "hmda.filers", 2024, version, 4)
        with pytest.raises(AssertionError, match="check rows_reconcile:"):
            hmda.written_checks(con, "hmda.filers", 2024, version, 3)


@pytest.mark.parametrize(
    ("codes", "fig"),
    [
        pytest.param(_codes.ACTION_TAKEN, {
            "1": "originated", "2": "approved_not_accepted", "3": "denied", "4": "withdrawn",
            "5": "closed_incomplete", "6": "purchased", "7": "preapproval_denied",
            "8": "preapproval_approved_not_accepted"}, id="action_taken"),
        pytest.param(_codes.PURCHASER_TYPE, {
            "1": "fannie_mae", "2": "ginnie_mae", "3": "freddie_mac", "4": "farmer_mac",
            "5": "private_securitizer", "6": "commercial_or_savings_bank",
            "71": "credit_union_mortgage_or_finance_company", "72": "life_insurance_company",
            "8": "affiliate", "9": "other"}, id="purchaser_type"),
        pytest.param(_codes.LOAN_TYPE,
         {"1": "conventional", "2": "fha", "3": "va", "4": "rhs_or_fsa"},
         id="loan_type"),
        pytest.param(_codes.LOAN_PURPOSE, {
            "1": "home_purchase", "2": "home_improvement", "31": "refinancing",
            "32": "cash_out_refinancing", "4": "other_purpose", "5": "not_applicable"},
         id="loan_purpose"),
        pytest.param(_codes.LIEN_STATUS, {"1": "first_lien", "2": "subordinate_lien"},
         id="lien_status"),
        pytest.param(_codes.CONFORMING_LOAN_LIMIT, {
            "C": "conforming", "NC": "nonconforming", "U": "undetermined", "NA": "not_applicable"},
         id="conforming_loan_limit"),
        pytest.param(_codes.HOEPA_STATUS,
         {"1": "high_cost", "2": "not_high_cost", "3": "not_applicable"},
         id="hoepa_status"),
        pytest.param(_codes.SUBMISSION_OF_APPLICATION, {
            "1": "direct", "2": "not_direct", "3": "not_applicable", "1111": "exempt"},
         id="submission_of_application"),
        pytest.param(_codes.INITIALLY_PAYABLE, {
            "1": "yes", "2": "no", "3": "not_applicable", "1111": "exempt"},
         id="initially_payable"),
        pytest.param(_codes.ETHNICITY, {
            "1": "hispanic_or_latino", "11": "mexican", "12": "puerto_rican", "13": "cuban",
            "14": "other_hispanic_or_latino", "2": "not_hispanic_or_latino"}, id="ethnicity"),
        pytest.param(_codes.CO_ETHNICITY_STATES, {
            "": "free_form_only", "3": "not_provided", "4": "not_applicable",
            "5": "no_co_applicant", "8": "invalid"}, id="co_ethnicity_states"),
        pytest.param(_codes.RACE, {
            "1": "american_indian_or_alaska_native", "2": "asian", "21": "asian_indian",
            "22": "chinese", "23": "filipino", "24": "japanese", "25": "korean",
            "26": "vietnamese", "27": "other_asian", "3": "black_or_african_american",
            "4": "native_hawaiian_or_other_pacific_islander", "41": "native_hawaiian",
            "42": "guamanian_or_chamorro", "43": "samoan", "44": "other_pacific_islander",
            "5": "white"}, id="race"),
        pytest.param(_codes.CO_RACE_STATES, {
            "": "free_form_only", "6": "not_provided", "7": "not_applicable",
            "8": "no_co_applicant"}, id="co_race_states"),
        pytest.param(_codes.CO_SEX, {
            "1": "male", "2": "female", "6": "both", "3": "not_provided", "4": "not_applicable",
            "5": "no_co_applicant"}, id="co_sex"),
        pytest.param(_codes.CO_AGE, {
            "<25": "<25", "25-34": "25-34", "35-44": "35-44", "45-54": "45-54", "55-64": "55-64",
            "65-74": "65-74", ">74": ">74", "8888": "not_applicable", "9999": "no_co_applicant"},
         id="co_age"),
        pytest.param(_codes.AGE_62, {"Yes": True, "No": False, "NA": None}, id="age_62"),
        pytest.param(_codes.CO_CREDIT_SCORE_MODEL, {
            "1": "equifax_beacon_5", "2": "experian_fair_isaac_v2",
            "3": "transunion_fico_classic_04", "4": "transunion_fico_classic_98",
            "5": "vantagescore_2", "6": "vantagescore_3", "7": "more_than_one", "8": "other",
            "11": "fico_9", "12": "fico_8", "13": "fico_10", "14": "fico_10t",
            "15": "vantagescore_4", "9": "not_applicable", "1111": "exempt",
            "10": "no_co_applicant"}, id="co_credit_score_model"),
        pytest.param(_codes.AUS, {
            "1": "desktop_underwriter", "2": "loan_prospector_or_product_advisor",
            "3": "total_scorecard", "4": "guaranteed_underwriting_system", "5": "other",
            "7": "internal_proprietary_system"}, id="aus"),
        pytest.param(_codes.DENIAL_REASON, {
            "1": "debt_to_income_ratio", "2": "employment_history", "3": "credit_history",
            "4": "collateral", "5": "insufficient_cash", "6": "unverifiable_information",
            "7": "credit_application_incomplete", "8": "mortgage_insurance_denied",
            "9": "other"}, id="denial_reason"),
        pytest.param(_codes.CONSTRUCTION_METHOD, {"1": "site_built", "2": "manufactured"},
         id="construction_method"),
        pytest.param(_codes.OCCUPANCY_TYPE, {
            "1": "principal_residence", "2": "second_residence", "3": "investment_property"},
         id="occupancy_type"),
        pytest.param(_codes.MANUFACTURED_SECURED, {
            "1": "home_and_land", "2": "home_only", "3": "not_applicable", "1111": "exempt"},
         id="manufactured_secured"),
        pytest.param(_codes.MANUFACTURED_INTEREST, {
            "1": "direct_ownership", "2": "indirect_ownership", "3": "paid_leasehold",
            "4": "unpaid_leasehold", "5": "not_applicable", "1111": "exempt"},
         id="manufactured_interest"),
        pytest.param(_codes.AGENCY, {
            "1": "occ", "2": "frb", "3": "fdic", "5": "ncua", "7": "hud", "9": "cfpb"},
         id="agency"),
    ],
)  # fmt: skip
def test_every_code_has_the_figs_label(
    codes: Mapping[str, str | bool | None], fig: Mapping[str, str | bool | None]
) -> None:
    """Each code list, typed again from the FIG's wording: the seeded records carry only some codes,
    so a mistyped or swapped label (``31`` and ``32``, ``frb`` and ``hud``) would build unnoticed.
    The applicant's lists are the co-applicant's but for the "no co-applicant" codes."""
    assert dict(codes) == fig
