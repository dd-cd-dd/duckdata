"""``lake.data.hmda.mortgages`` over a real seeded lake: every clean column pinned to its raw column
on hand-computed rows, the band stream, and each check refusing the raw quirk it guards against."""

from collections.abc import Callable, Mapping
from datetime import date
from typing import Final

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import cli, hmda
from dd_clean._polars import snapshot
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
    "island", "strays_2018", "unavailable_2018",
)  # fmt: skip
"""The seeded records whose quirk is in no column of underwriting, repayment_terms or fees."""
_NEW_YORK: Final[Mapping[str, Cell]] = {
    "state_code": "NY", "county_code": "36061", "tract_vintage": 2010, "msa_md_code": "35614",
    "msa_md_median_family_income": 71300,
}  # fmt: skip
PEOPLE: Final[Mapping[str, Mapping[str, Mapping[str, Cell]]]] = {
        **{s: {"applicant": _ALONE} for s in (
            "plain", "duplicate", "preapproval_denied", "overflow", "no_census_record",
            "island", "multifamily", "line_of_credit", "withdrawn", "unavailable_2018")},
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
                "credit_score_model": "no_co_applicant",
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
    "mortgages.loans": {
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
        "overflow": {**_PLAIN_LOAN, "loan_amount_midpoint": None},
        "no_census_record": {**_PLAIN_LOAN, "loan_amount_midpoint": None},
        "island": _PLAIN_LOAN,
        "multifamily": {**_PLAIN_LOAN, "business_or_commercial_purpose": True,
                        "loan_amount_midpoint": 1205000},
        "line_of_credit": {**_PLAIN_LOAN, "purchaser_type": "not_sold_in_year",
                           "lien_status": "subordinate_lien", "open_end_line_of_credit": True},
        "withdrawn": {**_PLAIN_LOAN, "action_taken": "withdrawn", "purchaser_type": _NA,
                      "loan_type": "fha", "reverse_mortgage": True, "hoepa_status": _NA},
        "strays_2018": {**_PLAIN_LOAN, "lei": "B4TYDEB6GKMZO031MB27"},
        "unavailable_2018": {**_PLAIN_LOAN, "lei": "B4TYDEB6GKMZO031MB27"},
    },
    "mortgages.underwriting": {
        **dict.fromkeys(_UNREMARKABLE, _PLAIN_UNDERWRITING),
        "joint": {**_PLAIN_UNDERWRITING, "debt_to_income_band": "50%-60%",
                  "debt_to_income_percent": None, "combined_loan_to_value_ratio": 1.000000005e11,
                  "aus_systems": ["desktop_underwriter", "loan_prospector_or_product_advisor",
                                  "desktop_underwriter"]},
        "purchased": {**_PLAIN_UNDERWRITING, "income_dollars": None,
                      "debt_to_income_band": _NA, "debt_to_income_percent": None,
                      "combined_loan_to_value_ratio": None, "combined_loan_to_value_status": _NA,
                      "aus_systems": [], "aus_status": _NA},
        "preapproval_denied": {**_PLAIN_UNDERWRITING, "debt_to_income_band": ">60%",
                               "debt_to_income_percent": None,
                               "combined_loan_to_value_ratio": 95.5,
                               "denial_reasons": ["debt_to_income_ratio", "credit_history",
                                                  "collateral"],
                               "denial_reasons_status": "reported"},
        "exempt": {**_PLAIN_UNDERWRITING, "debt_to_income_band": _EX,
                   "debt_to_income_percent": None, "combined_loan_to_value_ratio": None,
                   "combined_loan_to_value_status": _EX, "aus_systems": [], "aus_status": _EX,
                   "denial_reasons_status": _EX},
        "multifamily": {**_PLAIN_UNDERWRITING, "income_dollars": None,
                        "debt_to_income_band": _NA, "debt_to_income_percent": None},
        "line_of_credit": {**_PLAIN_UNDERWRITING, "aus_systems": [], "aus_status": _NA},
        "withdrawn": {**_PLAIN_UNDERWRITING, "income_dollars": -5000},
    },
    "mortgages.repayment_terms": {
        **dict.fromkeys(_UNREMARKABLE, _PLAIN_TERMS),
        "joint": {**_PLAIN_TERMS, "interest_rate": 6.5, "rate_spread": -0.0001},
        "purchased": {**_PLAIN_TERMS, "rate_spread": None, "rate_spread_status": _NA},
        "preapproval_denied": {**_PLAIN_TERMS, "interest_rate": None,
                               "interest_rate_status": _NA, "rate_spread": None,
                               "rate_spread_status": _NA},
        "exempt": {
            **{c: None for c in _PLAIN_TERMS if not c.endswith("_status")},
            **{c: _EX for c in _PLAIN_TERMS if c.endswith("_status")},
        },
        "multifamily": {**_PLAIN_TERMS, "rate_spread": None, "rate_spread_status": _NA},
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
    "mortgages.origination_fees": {  # applications have no row: preapproval_denied, withdrawn
        **dict.fromkeys(_UNREMARKABLE, _PLAIN_FEES),
        "joint": {**_PLAIN_FEES, "discount_points": 2000.0, "lender_credits": 1500.0},
        "purchased": _NO_FEES,
        "exempt": {
            **{c: None for c in _PLAIN_FEES if not c.endswith("_status")},
            **{c: _EX for c in _PLAIN_FEES if c.endswith("_status")},
        },
        "multifamily": _NO_FEES,
        "line_of_credit": {**_NO_FEES, "total_points_and_fees": 3500.0,
                           "fee_total_status": "reported"},
    },
    "mortgages.subject_properties": {
        **dict.fromkeys(
            ("plain", "duplicate", "purchased", "co_applicant_disagrees", "line_of_credit"),
            _PLAIN_PROPERTY,
        ),
        "joint": {**_PLAIN_PROPERTY, "census_tract": "06001400200"},
        "preapproval_denied": {**_PLAIN_PROPERTY, "property_value_midpoint": None,
                               "property_value_status": _NA},
        "exempt": {**_PLAIN_PROPERTY, "property_value_midpoint": None,
                   "property_value_status": _EX, "manufactured_home_secured_property_type": _EX,
                   "manufactured_home_land_property_interest": _EX,
                   "multifamily_affordable_units_status": _EX},
        "strays": {**_PLAIN_PROPERTY, "total_units_band": "invalid", "total_units": None},
        "overflow": {**_PLAIN_PROPERTY, "property_value_midpoint": None,
                     "property_value_status": "top_coded"},
        "no_census_record": {**_PLAIN_PROPERTY, "state_code": None, "county_code": None,
                             "census_tract": None, "msa_md_code": None,
                             "msa_md_median_family_income": None},
        "island": {**_PLAIN_PROPERTY, "state_code": "GU", "county_code": "66010",
                   "census_tract": "66010950100", "msa_md_code": "99999",
                   "msa_md_median_family_income": 61300},
        "multifamily": {**_PLAIN_PROPERTY, "occupancy_type": "investment_property",
                        "total_units_band": "5-24", "total_units": None,
                        "property_value_midpoint": 2505000,
                        "multifamily_affordable_units_percent": 0,
                        "multifamily_affordable_units_status": "reported"},
        "withdrawn": {**_PLAIN_PROPERTY, "construction_method": "manufactured",
                      "manufactured_home_secured_property_type": "home_and_land",
                      "manufactured_home_land_property_interest": "direct_ownership"},
        "strays_2018": {**_PLAIN_PROPERTY, **_NEW_YORK, "census_tract": "36061000100"},
        "unavailable_2018": {**_PLAIN_PROPERTY, **_NEW_YORK, "census_tract": "36061000200"},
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
    (2024, "06001400100", 2020, "2016-2020", 4512, 35.12, 112.0, 1200, 1500, 45, "reported"),
    # a real 0 owner-occupied units off the islands; 6 years is the 2016-2020 floor
    (2024, "06001400200", 2020, "2016-2020", 3000, 50.0, 98.0, 0, 800, None, "bottom_coded"),
    # Guam: every 0 is the publisher's empty field; no population, so no housing age
    (2024, "66010950100", 2020, "2016-2020", None, None, None, None, None, None, "unavailable"),
)
FILERS: Final[tuple[tuple[Cell, ...], ...]] = (
    # the lowercase LEI uppercased, the ZIP's lost leading zero restored
    (2018, "B4TYDEB6GKMZO031MB27", "Old Bank NA", "occ", "13-1234567", "NJ", "Newark", "07102", 2),
    # the FIG's example tax id is no tax id
    (2024, "254900ZZTOP0000BANK1", "Small Town Bank", "fdic", None, "IA", "Ames", "50010", 1),
    # ZIP+4 cut to the ZIP
    (2024, "5493001KJTIIGC8Y1R12", "Big Mortgage Co", "cfpb", "94-1234567", "CA", "San Francisco",
     "94105", 12),
    # a filer with no record this year keeps its row
    (2024, "549300ABCDEFGHIJ0K99", "Credit Union", "ncua", "12-3456789", "ME", "Bangor", "04401",
     0),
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
    lake: Execute,
    raw_hmda: Mapping[str, pl.DataFrame],
    hmda_seeds: Seeds,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("dd_clean.hmda._write.BAND", 4)  # 14 records of 2024 in four bands
    cli.app(["hmda", "build"], result_action="return_value")
    # every table, every snapshot year, in build order; the dynamic files left in raw
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        [t.name, str(y), f"{n:,}", "rows"]
        for t, counts in zip(
            hmda.TABLES.values(),
            ((1, 3), (2, 14), (2, 18), (2, 14), (2, 14), (2, 12), (2, 14), (2, 3)),
            strict=True,
        )
        for y, n in zip((2018, 2024), counts, strict=True)
    ]
    ids: dict[str, int] = _loan_ids(hmda_seeds)
    year_of: dict[str, str] = {n: f for f, rows in hmda_seeds.items() for n, _ in rows}
    with open_lake() as con:
        tables: list[tuple[hmda.HmdaTable, Mapping[str, Mapping[str, Cell]]]] = [
            *EXPECTED.items(),
            (
                "mortgages.applicants",
                {
                    f"{seed}:{role}": cells
                    for seed, by in PEOPLE.items()
                    for role, cells in by.items()
                },
            ),
        ]
        for name, rows in tables:
            target: hmda.MortgagesTable = hmda.TABLES[name]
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
        tracts: hmda.MortgagesTable = hmda.TABLES["mortgages.census_tracts"]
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
        filers: hmda.MortgagesTable = hmda.TABLES["mortgages.filers"]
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
            f"select count(*) from {hmda.TABLES['mortgages.loans'].name} l "  # noqa: S608
            f"join {LAR} r on r.rowid = l.loan_id and r.lei = l.lei "
            "and r.filename = 'hmda.snapshot_' || l.activity_year || '_lar'"
        ).fetchall() == [(16,)]
        # lineage is the raw file's, never the build's clock: March 1 after the year
        assert con.sql(
            f"select distinct activity_year, {EFFECTIVE_DATE} from "  # noqa: S608
            f"{hmda.TABLES['mortgages.applicants'].name} order by all"
        ).fetchall() == [(2018, date(2019, 3, 1)), (2024, date(2025, 3, 1))]


def test_a_rebuild_replaces_the_year_and_keeps_the_others(lake: Execute) -> None:
    loans: str = hmda.TABLES["mortgages.loans"].name
    with open_lake("write") as con:
        assert [hmda.write(con, "mortgages.loans", y) for y in (2018, 2024)] == [2, 14]
        assert hmda.write(con, "mortgages.loans", 2024) == 14  # idempotent
        # a year that fails a check keeps its previous rows, and 2018 is untouched
        con.execute(f"update {LAR} set action_taken = '9' where action_taken = '4'")  # noqa: S608
        with pytest.raises(AssertionError, match="check labels_found:"):
            hmda.write(con, "mortgages.loans", 2024)
        assert con.sql(
            f"select activity_year, count(*) from {loans} group by all order by all"  # noqa: S608
        ).fetchall() == [(2018, 2), (2024, 14)]
        with pytest.raises(ValueError, match=r"raw holds no hmda\.snapshot_2025_lar"):
            hmda.write(con, "mortgages.loans", 2025)


def test_a_child_built_after_raw_reloaded_fails_keys_in_loans(lake: Execute) -> None:
    with open_lake("write") as con:
        hmda.write(con, "mortgages.loans", 2024)
        # a refetch of the partition: the same rows under new rowids
        con.execute(
            f"create temp table reload as from {LAR} where filename = 'hmda.snapshot_2024_lar'"
        )
        con.execute(f"delete from {LAR} where filename = 'hmda.snapshot_2024_lar'")  # noqa: S608
        con.execute(f"insert into {LAR} from reload")
        with pytest.raises(AssertionError, match=r"check keys_in_loans:.*rebuild mortgages\.loans"):
            hmda.write(con, "mortgages.applicants", 2024)
        assert hmda.write(con, "mortgages.loans", 2024) == 14
        assert hmda.write(con, "mortgages.applicants", 2024) == 18


def test_the_cli_builds_named_tables_in_order_and_reports_failed_years(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake(f"update {LAR} set applicant_credit_score_type = '12' where activity_year = 2018")  # noqa: S608
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: mortgages\.applicants$"):
        cli.app(["hmda", "build", "mortgages.applicants", "mortgages.loans"])
    assert [line.split()[:3] for line in capsys.readouterr().out.splitlines()] == [
        [hmda.TABLES["mortgages.loans"].name, "2018", "2"],
        [hmda.TABLES["mortgages.loans"].name, "2024", "14"],
        [hmda.TABLES["mortgages.applicants"].name, "2024", "18"],
    ]
    first, last = logs
    assert first.startswith("mortgages.applicants 2018: AssertionError: ")
    assert "check codes_in_force:" in first
    assert last == "mortgages.applicants: ValueError: 1 of 2 years failed: 2018"
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: mortgages\.filers$"):
        cli.app(["hmda", "build", "mortgages.filers", "--year", "2019"])
    assert logs[-1] == (
        "mortgages.filers: ValueError: no snapshot file of 2019 to build: raw holds 2018, 2024"
    )


@pytest.mark.parametrize(
    ("table", "year", "check", "broken"),
    [
        ("mortgages.loans", 2024, "one_load", "update {lar} set dd_sourced_at = now() where {w}"),
        ("mortgages.loans", 2024, "values_numeric",
         "update {lar} set loan_amount = '305,000' where income = 'NA'"),
        ("mortgages.loans", 2024, "codes_formed", "update {lar} set lei = lower(lei) where {w}"),
        ("mortgages.loans", 2024, "no_placeholders",
         "update {lar} set action_taken = '-1' where {w}"),
        ("mortgages.loans", 2024, "filer_found",
         "delete from {ts} where lei = '254900ZZTOP0000BANK1'"),
        ("mortgages.loans", 2024, "midpoints_formed",
         "update {lar} set loan_amount = '305001' where {w}"),
        ("mortgages.loans", 2024, "derived_recompute",
         "update {lar} set derived_loan_product_type = 'VA:First Lien' where {w}"),
        ("mortgages.loans", 2024, "labels_found", "update {lar} set preapproval = '3' where {w}"),
        ("mortgages.loans", 2024, "effective_matches_period",
         "update {lar} set dd_effective_date = '2025-04-01' where activity_year = 2024"),
        # a sex code only a co-applicant may hold
        ("mortgages.applicants", 2024, "labels_found",
         "update {lar} set applicant_sex = '5' where {w}"),
        ("mortgages.applicants", 2024, "observed_follows_code",
         "update {lar} set co_applicant_sex_observed = '2' where {w}"),
        ("mortgages.applicants", 2024, "states_alone",
         "update {lar} set applicant_race_2 = '2' where applicant_race_1 = '7'"),
        ("mortgages.applicants", 2018, "codes_in_force",
         "update {lar} set co_applicant_credit_score_type = '15' where activity_year = 2018"),
        ("mortgages.underwriting", 2024, "values_numeric",
         "update {lar} set income = '85.5' where {w}"),
        ("mortgages.underwriting", 2024, "states_alone",
         "update {lar} set aus_2 = '1' where aus_1 = '6'"),
        ("mortgages.underwriting", 2024, "denials_have_reasons",
         "update {lar} set denial_reason_1 = '9' where {w}"),
        ("mortgages.underwriting", 2018, "codes_in_force",
         "update {lar} set aus_1 = '7' where activity_year = 2018"),
        ("mortgages.repayment_terms", 2024, "values_numeric",
         "update {lar} set rate_spread = 'inf' where {w}"),
        ("mortgages.repayment_terms", 2024, "values_numeric",
         "update {lar} set loan_term = '360.5' where {w}"),
        ("mortgages.repayment_terms", 2024, "flags_exempt_together",
         "update {lar} set balloon_payment = '1111' where {w}"),
        ("mortgages.origination_fees", 2024, "fees_only_on_loans",
         "update {lar} set lender_credits = '' where {w}"),
        ("mortgages.origination_fees", 2024, "fee_total_one_basis",
         "update {lar} set total_points_and_fees = '100' where total_loan_costs = '4500.5'"),
        ("mortgages.subject_properties", 2024, "midpoints_formed",
         "update {lar} set property_value = '400000' where {w}"),
        ("mortgages.subject_properties", 2024, "census_record_consistent",
         "update {lar} set derived_msa_md = '0' where {w}"),
        ("mortgages.subject_properties", 2024, "values_numeric",
         "update {lar} set multifamily_affordable_units = '101' where total_units = '5-24'"),
        ("mortgages.subject_properties", 2024, "derived_recompute",
         "update {lar} set construction_method = '1' where {w}"),
        ("mortgages.census_tracts", 2024, "one_value_per_tract",
         "update {lar} set tract_population = '1' where {w}"),
        ("mortgages.census_tracts", 2024, "values_numeric",
         "update {lar} set tract_population = 'NA' where census_tract = '06001400200'"),
        ("mortgages.filers", 2024, "labels_found",
         "update {ts} set agency_code = '4' where lar_count = 1"),
        ("mortgages.filers", 2024, "labels_found",
         "update {ts} set respondent_zip_code = 'ABCDE' where lar_count = 1"),
        ("mortgages.filers", 2024, "codes_formed",
         "update {ts} set tax_id = '123456789' where lar_count = 1"),
    ],
)  # fmt: skip
def test_a_broken_raw_partition_fails_its_check(
    lake: Execute, table: hmda.HmdaTable, year: int, check: str, broken: str
) -> None:
    with open_lake("write") as con:
        if table not in ("mortgages.loans", "mortgages.filers"):  # the keys the others check
            hmda.write(con, "mortgages.loans", year)
        con.execute(broken.format(lar=LAR, ts=TS, w="income = '-5'"))  # w: the withdrawn record
        with pytest.raises(AssertionError, match=f"check {check}:"):
            hmda.write(con, table, year)


@pytest.mark.parametrize(
    ("table", "check", "extra_row", "broken"),
    [
        ("mortgages.loans", "unique_key", True, {}),
        ("mortgages.loans", "labels_found", False, {"loan_type": pl.lit(None, pl.String)}),
        # a list holding a null
        ("mortgages.applicants", "labels_found", False,
         {"races": pl.concat_list("races", pl.lit(None, pl.String))}),
        ("mortgages.repayment_terms", "value_matches_status", False,
         {"interest_rate_status": pl.lit("exempt")}),
        # both fee totals, though they are one data point under two laws
        ("mortgages.origination_fees", "value_matches_status", False,
         {"total_points_and_fees": pl.col("total_loan_costs")}),
        ("mortgages.applicants", "value_matches_status", False,
         {"ethnicity_status": pl.lit("reported")}),
        ("mortgages.subject_properties", "value_matches_status", False,
         {"msa_md_median_family_income": pl.lit(None, pl.Int64)}),
        # a tract with two values of one census column
        ("mortgages.census_tracts", "unique_key", True, {"population": pl.lit(7, pl.Int64)}),
        ("mortgages.underwriting", "effective_matches_period", False,
         {"activity_year": pl.lit(2023, pl.Int16)}),
    ],
)  # fmt: skip
def test_a_broken_build_fails_its_check(
    lake: Execute,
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
        table, hmda.tract_rows(raw) if table == "mortgages.census_tracts" else raw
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


def test_a_written_year_short_of_raw_fails_rows_reconcile(lake: Execute) -> None:
    loans: str = hmda.TABLES["mortgages.loans"].name
    with open_lake("write") as con:
        hmda.write(con, "mortgages.loans", 2024)
        version: int = snapshot(con)
        hmda.written_checks(con, "mortgages.loans", 2024, version, 14)
        con.execute(f"delete from {loans} where loan_id = 16")  # noqa: S608 the seeds' last
        with pytest.raises(AssertionError, match="check rows_reconcile:"):
            hmda.written_checks(con, "mortgages.loans", 2024, version, 13)
        with pytest.raises(AssertionError, match="check rows_reconcile:"):  # one tract too few
            hmda.written_checks(con, "mortgages.census_tracts", 2024, version, 2)
