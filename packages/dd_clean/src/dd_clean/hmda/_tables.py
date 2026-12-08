r"""The eight tables of ``lake.data.hmda.mortgages``: their schemas, and the per-row rules from raw.

``loans`` holds one row per record of a snapshot LAR, keyed by ``loan_id``, the raw row's DuckLake
``rowid``; ``underwriting``, ``repayment_terms`` and ``subject_properties`` hold one row per
record too, ``applicants`` one or two (``applicant_role``), ``origination_fees`` one per
originated or purchased loan. ``census_tracts`` holds the tract context once per tract and year,
``filers`` the Transmittal Sheet. The design, the rule of every column and the measurements behind
them: ``docs/knowledge-base/ffiec/hmda/clean_tables.md``; the columns:
``incubator/V22__data_hmda_mortgages.sql``.

Every rule of a loan-grain table is a polars expression over one raw row (``rows``), so a build
can take a partition a band of ``rowid``\\s at a time (``dd_clean.hmda._write``). ``number(x)`` is
polars' cast of the raw text to ``Float64``, which reads ``275000.0``, ``0002.875`` and ``1.4E8``
alike; ``values_numeric`` refuses a partition holding a value it would not read, so the cast's
nulls are only the tokens'.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

import polars as pl

from dd_clean.hmda._codes import (
    ACS_VINTAGES,
    ACTION_TAKEN,
    AGE,
    AGE_62,
    AGENCY,
    AUS,
    AUS_STATES,
    CO_AGE,
    CO_CREDIT_SCORE_MODEL,
    CO_ETHNICITY_STATES,
    CO_OBSERVED,
    CO_RACE_STATES,
    CO_SEX,
    CONFORMING_LOAN_LIMIT,
    CONSTRUCTION_METHOD,
    CREDIT_SCORE_MODEL,
    DEBT_TO_INCOME,
    DEBT_TO_INCOME_PERCENTS,
    DENIAL_REASON,
    DENIAL_STATES,
    DERIVED_ETHNICITY,
    DERIVED_RACE,
    DERIVED_SEX,
    ETHNICITY,
    ETHNICITY_STATES,
    EXEMPT,
    EXEMPT_CODE,
    HOEPA_STATUS,
    INITIALLY_PAYABLE,
    ISLAND_STATES,
    LIEN_STATUS,
    LOAN_PURPOSE,
    LOAN_TYPE,
    MANUFACTURED_INTEREST,
    MANUFACTURED_SECURED,
    NA,
    NO_CO_APPLICANT,
    OBSERVED,
    OCCUPANCY_TYPE,
    ORIGINATED_OR_PURCHASED,
    PURCHASER_TYPE,
    RACE,
    RACE_STATES,
    SEX,
    SUBMISSION_OF_APPLICATION,
    TAX_ID_PLACEHOLDER,
    TOKENS,
    TOP_CODED,
    TOTAL_UNITS,
    TOTAL_UNITS_EXACT,
    TRACT_VINTAGES,
    YES_NO,
)
from dd_scrape.ffiec.hmda import SCHEMAS
from duckdata import LINEAGE, table

type HmdaTable = Literal[
    "mortgages.filers",
    "mortgages.loans",
    "mortgages.applicants",
    "mortgages.underwriting",
    "mortgages.repayment_terms",
    "mortgages.origination_fees",
    "mortgages.subject_properties",
    "mortgages.census_tracts",
]
"""A table of ``lake.data.hmda``, as ``<dataset>.<table>``."""
type Role = Literal["applicant", "co_applicant"]
"""``applicants.applicant_role``: whose fields a row decodes."""
type Source = Literal["lar", "ts"]
"""The raw table a clean table is built from."""

LAR: Final = table("raw", "ffiec.hmda", "lar")
TS: Final = table("raw", "ffiec.hmda", "ts")
LOAN_ID: Final = "loan_id"
"""The loan key: the raw row's DuckLake ``rowid``, named so in every read."""


class MortgagesTable(NamedTuple):
    """A table of ``lake.data.hmda.mortgages`` as its build writes it."""

    name: str
    """Qualified: ``lake.data.hmda.mortgages.loans``."""
    schema: pl.Schema
    """Exact, order included: what V22 declares and a build returns."""
    key: tuple[str, ...]
    """Its unique key, in the order a build sorts by; the checks assert it."""
    nullable: frozenset[str]
    """The columns V22 leaves nullable; ``labels_found`` refuses a null anywhere else."""
    source: Source
    reads: tuple[str, ...]
    """The raw columns the build reads, beside ``loan_id`` (LAR only), ``activity_year`` and the
    lineage."""
    domains: Mapping[str, frozenset[str]]
    """Raw column -> every value its rules decode: ``labels_found`` refuses any other."""


def _keys(*, role: bool = False) -> dict[str, pl.DataType]:
    return {
        LOAN_ID: pl.Int64(),
        "activity_year": pl.Int16(),
        **({"applicant_role": pl.String()} if role else {}),
    }


_LINEAGE: Final = {c: SCHEMAS["lar"][c] for c in LINEAGE}
_S, _I, _F, _B = pl.String(), pl.Int64(), pl.Float64(), pl.Boolean()
_L: Final = pl.List(pl.String())


def _slots(prefix: str, n: int) -> tuple[str, ...]:
    return tuple(f"{prefix}_{i}" for i in range(1, n + 1))


def _domain(*codes: Mapping[str, object] | tuple[str, ...]) -> frozenset[str]:
    return frozenset(c for m in codes for c in m)


def _slot_domains(
    prefix: str, n: int, codes: Mapping[str, str], first: Mapping[str, object]
) -> dict[str, frozenset[str]]:
    """The first slot takes the codes and the states that stand alone; the rest codes or ``''``."""
    return {
        s: _domain(codes, first) if i == 0 else _domain(codes, ("",))
        for i, s in enumerate(_slots(prefix, n))
    }


class _Person(NamedTuple):
    """The code lists of one role's fields: a co-applicant field can also say there is none."""

    ethnicity_states: Mapping[str, str]
    race_states: Mapping[str, str]
    observed: Mapping[str, bool | None]
    sex: Mapping[str, str]
    age: Mapping[str, str]
    credit_score_model: Mapping[str, str]


_PEOPLE: Final[Mapping[Role, _Person]] = {
    "applicant": _Person(ETHNICITY_STATES, RACE_STATES, OBSERVED, SEX, AGE, CREDIT_SCORE_MODEL),
    "co_applicant": _Person(
        CO_ETHNICITY_STATES, CO_RACE_STATES, CO_OBSERVED, CO_SEX, CO_AGE, CO_CREDIT_SCORE_MODEL
    ),
}
"""Each role's own code lists."""

TABLES: Final[Mapping[HmdaTable, MortgagesTable]] = {
    "mortgages.filers": MortgagesTable(
        table("data", "hmda.mortgages", "filers"),
        pl.Schema(
            {
                "activity_year": pl.Int16(),
                "lei": _S,
                "respondent_name": _S,
                "agency": _S,
                "tax_id": _S,
                "respondent_state": _S,
                "respondent_city": _S,
                "respondent_zip_code": _S,
                "lar_count": _I,
                **_LINEAGE,
            }
        ),
        ("activity_year", "lei"),
        frozenset({"tax_id"}),
        "ts",
        (
            "lei",
            "respondent_name",
            "agency_code",
            "tax_id",
            "respondent_state",
            "respondent_city",
            "respondent_zip_code",
            "lar_count",
        ),
        {"agency_code": _domain(AGENCY)},
    ),
    "mortgages.loans": MortgagesTable(
        table("data", "hmda.mortgages", "loans"),
        pl.Schema(
            {
                **_keys(),
                "lei": _S,
                "action_taken": _S,
                "purchaser_type": _S,
                "preapproval_requested": _B,
                "loan_type": _S,
                "loan_purpose": _S,
                "lien_status": _S,
                "reverse_mortgage": _B,
                "open_end_line_of_credit": _B,
                "business_or_commercial_purpose": _B,
                "loan_amount_midpoint": _I,
                "conforming_loan_limit": _S,
                "hoepa_status": _S,
                "submission_of_application": _S,
                "initially_payable_to_institution": _S,
                "derived_ethnicity": _S,
                "derived_race": _S,
                "derived_sex": _S,
                **_LINEAGE,
            }
        ),
        (LOAN_ID,),
        frozenset(
            {
                "reverse_mortgage",
                "open_end_line_of_credit",
                "business_or_commercial_purpose",
                "loan_amount_midpoint",
            }
        ),
        "lar",
        (
            "lei",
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
            "conforming_loan_limit",
            "hoepa_status",
            "submission_of_application",
            "initially_payable_to_institution",
            "derived_ethnicity",
            "derived_race",
            "derived_sex",
        ),
        {
            "action_taken": _domain(ACTION_TAKEN),
            "purchaser_type": _domain(PURCHASER_TYPE, ("0",)),
            "preapproval": _domain(YES_NO),
            "loan_type": _domain(LOAN_TYPE),
            "loan_purpose": _domain(LOAN_PURPOSE),
            "lien_status": _domain(LIEN_STATUS),
            **{
                c: _domain(YES_NO, (EXEMPT_CODE,))
                for c in (
                    "reverse_mortgage",
                    "open_end_line_of_credit",
                    "business_or_commercial_purpose",
                )
            },
            "conforming_loan_limit": _domain(CONFORMING_LOAN_LIMIT),
            "hoepa_status": _domain(HOEPA_STATUS),
            "submission_of_application": _domain(SUBMISSION_OF_APPLICATION),
            "initially_payable_to_institution": _domain(INITIALLY_PAYABLE),
            "derived_ethnicity": _domain(DERIVED_ETHNICITY),
            "derived_race": _domain(DERIVED_RACE),
            "derived_sex": _domain(DERIVED_SEX),
        },
    ),
    "mortgages.applicants": MortgagesTable(
        table("data", "hmda.mortgages", "applicants"),
        pl.Schema(
            {
                **_keys(role=True),
                "ethnicities": _L,
                "ethnicity_status": _S,
                "ethnicity_observed": _B,
                "races": _L,
                "race_status": _S,
                "race_observed": _B,
                "sex": _S,
                "sex_observed": _B,
                "age_band": _S,
                "age_62_or_older": _B,
                "credit_score_model": _S,
                **_LINEAGE,
            }
        ),
        (LOAN_ID, "applicant_role"),
        frozenset({"ethnicity_observed", "race_observed", "sex_observed", "age_62_or_older"}),
        "lar",
        tuple(
            c
            for p in ("applicant", "co_applicant")
            for c in (
                *_slots(f"{p}_ethnicity", 5),
                f"{p}_ethnicity_observed",
                *_slots(f"{p}_race", 5),
                f"{p}_race_observed",
                f"{p}_sex",
                f"{p}_sex_observed",
                f"{p}_age",
                f"{p}_age_above_62",
                f"{p}_credit_score_type",
            )
        ),
        {
            c: d
            for role, codes in _PEOPLE.items()
            for c, d in {
                **_slot_domains(f"{role}_ethnicity", 5, ETHNICITY, codes.ethnicity_states),
                **_slot_domains(f"{role}_race", 5, RACE, codes.race_states),
                **{
                    f"{role}_{f}_observed": _domain(codes.observed)
                    for f in ("ethnicity", "race", "sex")
                },
                f"{role}_sex": _domain(codes.sex),
                f"{role}_age": _domain(codes.age),
                f"{role}_age_above_62": _domain(AGE_62),
                f"{role}_credit_score_type": _domain(codes.credit_score_model),
            }.items()
        },
    ),
    "mortgages.underwriting": MortgagesTable(
        table("data", "hmda.mortgages", "underwriting"),
        pl.Schema(
            {
                **_keys(),
                "income_dollars": _I,
                "debt_to_income_band": _S,
                "debt_to_income_percent": _I,
                "combined_loan_to_value_ratio": _F,
                "combined_loan_to_value_status": _S,
                "aus_systems": _L,
                "aus_status": _S,
                "denial_reasons": _L,
                "denial_reasons_status": _S,
                **_LINEAGE,
            }
        ),
        (LOAN_ID,),
        frozenset({"income_dollars", "debt_to_income_percent", "combined_loan_to_value_ratio"}),
        "lar",
        (
            "income",
            "debt_to_income_ratio",
            "combined_loan_to_value_ratio",
            *_slots("aus", 5),
            *_slots("denial_reason", 4),
        ),
        {
            "debt_to_income_ratio": _domain(DEBT_TO_INCOME),
            **_slot_domains("aus", 5, AUS, AUS_STATES),
            **_slot_domains("denial_reason", 4, DENIAL_REASON, DENIAL_STATES),
        },
    ),
    "mortgages.repayment_terms": MortgagesTable(
        table("data", "hmda.mortgages", "repayment_terms"),
        pl.Schema(
            {
                **_keys(),
                "interest_rate": _F,
                "interest_rate_status": _S,
                "rate_spread": _F,
                "rate_spread_status": _S,
                "loan_term_months": _I,
                "loan_term_status": _S,
                "intro_rate_period_months": _I,
                "intro_rate_period_status": _S,
                "prepayment_penalty_term_months": _I,
                "prepayment_penalty_term_status": _S,
                "negative_amortization": _B,
                "interest_only_payment": _B,
                "balloon_payment": _B,
                "other_nonamortizing_features": _B,
                **_LINEAGE,
            }
        ),
        (LOAN_ID,),
        frozenset(
            {
                "interest_rate",
                "rate_spread",
                "loan_term_months",
                "intro_rate_period_months",
                "prepayment_penalty_term_months",
                "negative_amortization",
                "interest_only_payment",
                "balloon_payment",
                "other_nonamortizing_features",
            }
        ),
        "lar",
        (
            "interest_rate",
            "rate_spread",
            "loan_term",
            "intro_rate_period",
            "prepayment_penalty_term",
            "negative_amortization",
            "interest_only_payment",
            "balloon_payment",
            "other_nonamortizing_features",
        ),
        {
            c: _domain(YES_NO, (EXEMPT_CODE,))
            for c in (
                "negative_amortization",
                "interest_only_payment",
                "balloon_payment",
                "other_nonamortizing_features",
            )
        },
    ),
    "mortgages.origination_fees": MortgagesTable(
        table("data", "hmda.mortgages", "origination_fees"),
        pl.Schema(
            {
                **_keys(),
                "total_loan_costs": _F,
                "total_points_and_fees": _F,
                "fee_total_status": _S,
                "origination_charges": _F,
                "origination_charges_status": _S,
                "discount_points": _F,
                "discount_points_status": _S,
                "lender_credits": _F,
                "lender_credits_status": _S,
                **_LINEAGE,
            }
        ),
        (LOAN_ID,),
        frozenset(
            {
                "total_loan_costs",
                "total_points_and_fees",
                "origination_charges",
                "discount_points",
                "lender_credits",
            }
        ),
        "lar",
        (
            "action_taken",
            "total_loan_costs",
            "total_points_and_fees",
            "origination_charges",
            "discount_points",
            "lender_credits",
        ),
        {"action_taken": _domain(ACTION_TAKEN)},
    ),
    "mortgages.subject_properties": MortgagesTable(
        table("data", "hmda.mortgages", "subject_properties"),
        pl.Schema(
            {
                **_keys(),
                "state_code": _S,
                "county_code": _S,
                "census_tract": _S,
                "tract_vintage": pl.Int16(),
                "msa_md_code": _S,
                "msa_md_median_family_income": _I,
                "construction_method": _S,
                "occupancy_type": _S,
                "total_units_band": _S,
                "total_units": _I,
                "property_value_midpoint": _I,
                "property_value_status": _S,
                "manufactured_home_secured_property_type": _S,
                "manufactured_home_land_property_interest": _S,
                "multifamily_affordable_units_percent": _I,
                "multifamily_affordable_units_status": _S,
                **_LINEAGE,
            }
        ),
        (LOAN_ID,),
        frozenset(
            {
                "state_code",
                "county_code",
                "census_tract",
                "msa_md_code",
                "msa_md_median_family_income",
                "total_units",
                "property_value_midpoint",
                "multifamily_affordable_units_percent",
            }
        ),
        "lar",
        (
            "state_code",
            "county_code",
            "census_tract",
            "derived_msa_md",
            "ffiec_msa_md_median_family_income",
            "construction_method",
            "occupancy_type",
            "total_units",
            "property_value",
            "manufactured_home_secured_property_type",
            "manufactured_home_land_property_interest",
            "multifamily_affordable_units",
        ),
        {
            "construction_method": _domain(CONSTRUCTION_METHOD),
            "occupancy_type": _domain(OCCUPANCY_TYPE),
            "total_units": _domain(TOTAL_UNITS),
            "manufactured_home_secured_property_type": _domain(MANUFACTURED_SECURED),
            "manufactured_home_land_property_interest": _domain(MANUFACTURED_INTEREST),
        },
    ),
    "mortgages.census_tracts": MortgagesTable(
        table("data", "hmda.mortgages", "census_tracts"),
        pl.Schema(
            {
                "activity_year": pl.Int16(),
                "census_tract": _S,
                "tract_vintage": pl.Int16(),
                "acs_vintage": _S,
                "population": _I,
                "minority_population_percent": _F,
                "tract_to_msa_income_percent": _F,
                "owner_occupied_units": _I,
                "one_to_four_family_homes": _I,
                "median_housing_age_years": _I,
                "median_housing_age_status": _S,
                **_LINEAGE,
            }
        ),
        ("activity_year", "census_tract"),
        frozenset(
            {
                "population",
                "minority_population_percent",
                "tract_to_msa_income_percent",
                "owner_occupied_units",
                "one_to_four_family_homes",
                "median_housing_age_years",
            }
        ),
        "lar",
        (
            "census_tract",
            "ffiec_msa_md_median_family_income",
            "tract_population",
            "tract_minority_population_percent",
            "tract_to_msa_income_percentage",
            "tract_owner_occupied_units",
            "tract_one_to_four_family_homes",
            "tract_median_age_of_housing_units",
        ),
        {},
    ),
}
"""Every ``HmdaTable``, in build order (``filers`` and ``loans`` first: the others check against
``loans``) -> its table, which ``incubator/V22__data_hmda_mortgages.sql`` must declare as given."""

NUMBERS: Final[Mapping[HmdaTable, Mapping[str, tuple[tuple[str, ...], bool]]]] = {
    "mortgages.filers": {},
    "mortgages.loans": {"loan_amount": ((), True)},
    "mortgages.applicants": {},
    "mortgages.underwriting": {
        "income": ((NA,), True),
        "combined_loan_to_value_ratio": (TOKENS, False),
    },
    "mortgages.repayment_terms": {
        "interest_rate": (TOKENS, False),
        "rate_spread": (TOKENS, False),
        "loan_term": (TOKENS, True),
        "intro_rate_period": (TOKENS, True),
        "prepayment_penalty_term": (TOKENS, True),
    },
    "mortgages.origination_fees": {
        "total_loan_costs": (TOKENS, False),
        "total_points_and_fees": (TOKENS, False),
        "origination_charges": (TOKENS, False),
        "discount_points": ((*TOKENS, ""), False),
        "lender_credits": ((*TOKENS, ""), False),
    },
    "mortgages.subject_properties": {
        "ffiec_msa_md_median_family_income": ((), True),
        "property_value": (TOKENS, True),
        "multifamily_affordable_units": (TOKENS, True),
    },
    "mortgages.census_tracts": {
        "ffiec_msa_md_median_family_income": ((), True),
        "tract_population": ((), True),
        "tract_minority_population_percent": ((), False),
        "tract_to_msa_income_percentage": ((), False),
        "tract_owner_occupied_units": ((), True),
        "tract_one_to_four_family_homes": ((), True),
        "tract_median_age_of_housing_units": ((), True),
    },
}
"""Each table's free-value raw columns -> (the tokens that are not numbers, whether the number
must be whole): every other value must parse as a finite number (``values_numeric``)."""


def number(column: str, tokens: tuple[str, ...] = TOKENS) -> pl.Expr:
    """``number(column)``: the raw text as a ``Float64``, null on its ``tokens``."""
    parsed: pl.Expr = pl.col(column).cast(pl.Float64, strict=False)
    return pl.when(~pl.col(column).is_in(tokens)).then(parsed) if tokens else parsed


def _label(column: str, codes: Mapping[str, str] | tuple[str, ...]) -> pl.Expr:
    """The label of each code of ``column``; null for a value ``codes`` does not list."""
    return pl.col(column).replace_strict(
        codes if isinstance(codes, Mapping) else {c: c for c in codes},
        default=None,
        return_dtype=pl.String,
    )


def _flag(column: str, codes: Mapping[str, bool | None] = YES_NO) -> pl.Expr:
    """A yes/no code as a boolean; null for any other listed code (``1111``, ``3``, ``NA``)."""
    return pl.col(column).replace_strict(codes, default=None, return_dtype=pl.Boolean)


def _status(column: str) -> pl.Expr:
    """``not_applicable`` for ``NA``, ``exempt`` for ``Exempt``, else ``reported``."""
    return (
        pl.when(pl.col(column) == NA)
        .then(pl.lit("not_applicable"))
        .when(pl.col(column) == EXEMPT)
        .then(pl.lit("exempt"))
        .otherwise(pl.lit("reported"))
    )


def _list(
    prefix: str, n: int, codes: Mapping[str, str], states: Mapping[str, str]
) -> tuple[pl.Expr, pl.Expr]:
    """The labels of ``prefix``'s ``n`` slots that hold a code, in slot order, and their status.

    The status says why the list is empty: ``reported`` when it is not, else the ``states``
    label of the first slot.
    """
    selections: pl.Expr = pl.concat_list(
        [_label(s, codes) for s in _slots(prefix, n)]
    ).list.drop_nulls()
    return selections, pl.when(selections.list.len() > 0).then(pl.lit("reported")).otherwise(
        _label(f"{prefix}_1", states)
    )


def _person(role: Role) -> dict[str, pl.Expr]:
    """``applicants``' columns of ``role``, from its own raw fields."""
    codes: _Person = _PEOPLE[role]
    ethnicities, ethnicity_status = _list(f"{role}_ethnicity", 5, ETHNICITY, codes.ethnicity_states)
    races, race_status = _list(f"{role}_race", 5, RACE, codes.race_states)
    return {
        LOAN_ID: pl.col(LOAN_ID),
        "activity_year": pl.col("activity_year"),
        "applicant_role": pl.lit(role),
        "ethnicities": ethnicities,
        "ethnicity_status": ethnicity_status,
        "ethnicity_observed": _flag(f"{role}_ethnicity_observed", codes.observed),
        "races": races,
        "race_status": race_status,
        "race_observed": _flag(f"{role}_race_observed", codes.observed),
        "sex": _label(f"{role}_sex", codes.sex),
        "sex_observed": _flag(f"{role}_sex_observed", codes.observed),
        "age_band": _label(f"{role}_age", codes.age),
        "age_62_or_older": _flag(f"{role}_age_above_62", AGE_62),
        "credit_score_model": _label(f"{role}_credit_score_type", codes.credit_score_model),
        **{c: pl.col(c) for c in LINEAGE},
    }


def has_co_applicant() -> pl.Expr:
    """The ``applicants`` row rule: whether a record has a co-applicant row.

    It does unless its co-applicant ethnicity, race and sex all hold their "no co-applicant" code
    (``NO_CO_APPLICANT``).
    """
    return ~pl.all_horizontal(pl.col(c) == v for c, v in NO_CO_APPLICANT.items())


def rows(name: HmdaTable, raw: pl.LazyFrame) -> pl.LazyFrame:
    """``name``'s rows built from ``raw``, sorted by its key.

    ``raw`` is one partition's raw rows, or a band of them: the ``reads`` of ``TABLES[name]``
    with ``loan_id``, ``activity_year`` and the lineage. Per row only, so any band of a
    partition builds alone; ``census_tracts`` takes the distinct tract rows of a partition
    (``tract_rows``), ``filers`` the TS rows.
    """
    target: MortgagesTable = TABLES[name]
    keys: dict[str, pl.Expr] = {LOAN_ID: pl.col(LOAN_ID), "activity_year": pl.col("activity_year")}
    lineage: dict[str, pl.Expr] = {c: pl.col(c) for c in LINEAGE}
    built: pl.LazyFrame
    match name:
        case "mortgages.filers":
            zip_code: pl.Expr = pl.col("respondent_zip_code")
            built = raw.select(
                activity_year=pl.col("activity_year"),
                lei=pl.col("lei").str.to_uppercase(),
                respondent_name=pl.col("respondent_name"),
                agency=_label("agency_code", AGENCY),
                tax_id=pl.when(pl.col("tax_id") != TAX_ID_PLACEHOLDER).then(pl.col("tax_id")),
                respondent_state=pl.col("respondent_state"),
                respondent_city=pl.col("respondent_city"),
                # 537 rows of the 2018 snapshot lost their leading zeros; +4 is left in raw
                respondent_zip_code=pl.when(zip_code.str.contains(r"^[0-9]{5}(-[0-9]{4})?$"))
                .then(zip_code.str.slice(0, 5))
                .when(zip_code.str.contains(r"^[0-9]{3,4}$"))
                .then(zip_code.str.zfill(5)),
                lar_count=pl.col("lar_count"),
                **lineage,
            )
        case "mortgages.loans":
            amount: pl.Expr = number("loan_amount", ())
            built = raw.select(
                **keys,
                lei=pl.col("lei"),
                action_taken=_label("action_taken", ACTION_TAKEN),
                purchaser_type=pl.when(pl.col("purchaser_type") != "0")
                .then(_label("purchaser_type", PURCHASER_TYPE))
                .when(pl.col("action_taken").is_in(ORIGINATED_OR_PURCHASED))
                .then(pl.lit("not_sold_in_year"))
                .otherwise(pl.lit("not_applicable")),
                preapproval_requested=_flag("preapproval"),
                loan_type=_label("loan_type", LOAN_TYPE),
                loan_purpose=_label("loan_purpose", LOAN_PURPOSE),
                lien_status=_label("lien_status", LIEN_STATUS),
                reverse_mortgage=_flag("reverse_mortgage"),
                open_end_line_of_credit=_flag("open_end_line_of_credit"),
                business_or_commercial_purpose=_flag("business_or_commercial_purpose"),
                # null only on the publisher's 32-bit overflows (midpoints_formed)
                loan_amount_midpoint=pl.when((amount > 0) & (amount % 10000 == 5000))
                .then(amount)
                .cast(pl.Int64),
                conforming_loan_limit=_label("conforming_loan_limit", CONFORMING_LOAN_LIMIT),
                hoepa_status=_label("hoepa_status", HOEPA_STATUS),
                submission_of_application=_label(
                    "submission_of_application", SUBMISSION_OF_APPLICATION
                ),
                initially_payable_to_institution=_label(
                    "initially_payable_to_institution", INITIALLY_PAYABLE
                ),
                derived_ethnicity=_label("derived_ethnicity", DERIVED_ETHNICITY),
                derived_race=_label("derived_race", DERIVED_RACE),
                derived_sex=_label("derived_sex", DERIVED_SEX),
                **lineage,
            )
        case "mortgages.applicants":
            built = pl.concat(
                [
                    raw.select(**_person("applicant")),
                    raw.filter(has_co_applicant()).select(**_person("co_applicant")),
                ]
            )
        case "mortgages.underwriting":
            # a non-value code stands alone in the first slot (states_alone)
            aus, aus_status = _list("aus", 5, AUS, AUS_STATES)
            denials, denials_status = _list("denial_reason", 4, DENIAL_REASON, DENIAL_STATES)
            dti: pl.Expr = pl.col("debt_to_income_ratio")
            built = raw.select(
                **keys,
                # filed in thousands and whole, which values_numeric asserts
                income_dollars=(number("income", (NA,)) * 1000).cast(pl.Int64),
                debt_to_income_band=_label("debt_to_income_ratio", DEBT_TO_INCOME),
                debt_to_income_percent=pl.when(dti.is_in(DEBT_TO_INCOME_PERCENTS)).then(
                    dti.cast(pl.Int64, strict=False)
                ),
                combined_loan_to_value_ratio=number("combined_loan_to_value_ratio"),
                combined_loan_to_value_status=_status("combined_loan_to_value_ratio"),
                aus_systems=aus,
                aus_status=aus_status,
                denial_reasons=denials,
                denial_reasons_status=denials_status,
                **lineage,
            )
        case "mortgages.repayment_terms":
            built = raw.select(
                **keys,
                interest_rate=number("interest_rate"),
                interest_rate_status=_status("interest_rate"),
                rate_spread=number("rate_spread"),
                rate_spread_status=_status("rate_spread"),
                loan_term_months=number("loan_term").cast(pl.Int64),
                loan_term_status=_status("loan_term"),
                intro_rate_period_months=number("intro_rate_period").cast(pl.Int64),
                intro_rate_period_status=_status("intro_rate_period"),
                prepayment_penalty_term_months=number("prepayment_penalty_term").cast(pl.Int64),
                prepayment_penalty_term_status=_status("prepayment_penalty_term"),
                negative_amortization=_flag("negative_amortization"),
                interest_only_payment=_flag("interest_only_payment"),
                balloon_payment=_flag("balloon_payment"),
                other_nonamortizing_features=_flag("other_nonamortizing_features"),
                **lineage,
            )
        case "mortgages.origination_fees":
            costs, points = pl.col("total_loan_costs"), pl.col("total_points_and_fees")
            built = raw.filter(pl.col("action_taken").is_in(ORIGINATED_OR_PURCHASED)).select(
                **keys,
                total_loan_costs=number("total_loan_costs"),
                total_points_and_fees=number("total_points_and_fees"),
                # one data point, exempt together; one of the two is a number (fee_total_one_basis)
                fee_total_status=pl.when((costs == EXEMPT) & (points == EXEMPT))
                .then(pl.lit("exempt"))
                .when((costs == NA) & (points == NA))
                .then(pl.lit("not_applicable"))
                .otherwise(pl.lit("reported")),
                origination_charges=number("origination_charges"),
                origination_charges_status=_status("origination_charges"),
                # the FIG asks for a blank when no points or credits were paid: a reported 0
                discount_points=pl.when(pl.col("discount_points") == "")
                .then(pl.lit(0.0))
                .otherwise(number("discount_points")),
                discount_points_status=_status("discount_points"),
                lender_credits=pl.when(pl.col("lender_credits") == "")
                .then(pl.lit(0.0))
                .otherwise(number("lender_credits")),
                lender_credits_status=_status("lender_credits"),
                **lineage,
            )
        case "mortgages.subject_properties":
            income: pl.Expr = number("ffiec_msa_md_median_family_income", ())
            value: pl.Expr = number("property_value")
            units: pl.Expr = pl.col("total_units")
            built = raw.select(
                **keys,
                state_code=pl.when(pl.col("state_code") != NA).then(pl.col("state_code")),
                county_code=pl.when(pl.col("county_code").str.contains(r"^[0-9]{5}$")).then(
                    pl.col("county_code")
                ),
                census_tract=pl.when(pl.col("census_tract").str.contains(r"^[0-9]{11}$")).then(
                    pl.col("census_tract")
                ),
                tract_vintage=pl.col("activity_year").replace_strict(
                    TRACT_VINTAGES, default=None, return_dtype=pl.Int16
                ),
                # 0, or an area income of 0: the publisher found no census record
                msa_md_code=pl.when((pl.col("derived_msa_md") != "0") & (income != 0)).then(
                    pl.col("derived_msa_md")
                ),
                msa_md_median_family_income=pl.when(income != 0).then(income).cast(pl.Int64),
                construction_method=_label("construction_method", CONSTRUCTION_METHOD),
                occupancy_type=_label("occupancy_type", OCCUPANCY_TYPE),
                total_units_band=_label("total_units", TOTAL_UNITS),
                total_units=pl.when(units.is_in(TOTAL_UNITS_EXACT)).then(
                    units.cast(pl.Int64, strict=False)
                ),
                property_value_midpoint=pl.when(value != TOP_CODED).then(value).cast(pl.Int64),
                property_value_status=pl.when(value == TOP_CODED)
                .then(pl.lit("top_coded"))
                .otherwise(_status("property_value")),
                manufactured_home_secured_property_type=_label(
                    "manufactured_home_secured_property_type", MANUFACTURED_SECURED
                ),
                manufactured_home_land_property_interest=_label(
                    "manufactured_home_land_property_interest", MANUFACTURED_INTEREST
                ),
                multifamily_affordable_units_percent=number("multifamily_affordable_units").cast(
                    pl.Int64
                ),
                multifamily_affordable_units_status=_status("multifamily_affordable_units"),
                **lineage,
            )
        case "mortgages.census_tracts":
            island: pl.Expr = pl.col("census_tract").str.slice(0, 2).is_in(ISLAND_STATES)
            population: pl.Expr = number("tract_population", ())
            age: pl.Expr = number("tract_median_age_of_housing_units", ())
            acs: pl.Expr = pl.col("acs_vintage")
            age_status: pl.Expr = (
                pl.when(age == -1)
                .then(pl.lit("unavailable"))
                .when(acs == "2011-2015")
                .then(
                    pl.when(age == 0)
                    .then(pl.lit("unavailable"))
                    .when(age == 76)
                    .then(pl.lit("top_coded"))
                    .otherwise(pl.lit("reported"))
                )
                .when(acs == "2016-2020")
                .then(
                    pl.when((age == 0) & (population == 0))
                    .then(pl.lit("unavailable"))
                    .when(age == 0)
                    .then(pl.lit("oldest_or_unavailable"))
                    .when(age == 6)
                    .then(pl.lit("bottom_coded"))
                    .otherwise(pl.lit("reported"))
                )
            )

            def count(column: str) -> pl.Expr:
                """A whole tract count; an island tract's 0 is the publisher's empty field."""
                n: pl.Expr = number(column, ())
                return pl.when(~(island & (n == 0))).then(n).cast(pl.Int64)

            minority: pl.Expr = number("tract_minority_population_percent", ())
            ratio: pl.Expr = number("tract_to_msa_income_percentage", ())
            built = (
                raw.with_columns(
                    acs_vintage=pl.col("activity_year").replace_strict(
                        ACS_VINTAGES, default=None, return_dtype=pl.String
                    )
                )
                .with_columns(median_housing_age_status=age_status)
                .select(
                    activity_year=pl.col("activity_year"),
                    census_tract=pl.col("census_tract"),
                    tract_vintage=pl.col("activity_year").replace_strict(
                        TRACT_VINTAGES, default=None, return_dtype=pl.Int16
                    ),
                    acs_vintage=acs,
                    population=count("tract_population"),
                    # 0 / 0 on a tract without population; raw carries float noise
                    minority_population_percent=pl.when(
                        (population != 0) & ~(island & (minority == 0))
                    ).then(minority.round(2)),
                    tract_to_msa_income_percent=pl.when(ratio != 0).then(ratio),
                    owner_occupied_units=count("tract_owner_occupied_units"),
                    one_to_four_family_homes=count("tract_one_to_four_family_homes"),
                    median_housing_age_years=pl.when(
                        pl.col("median_housing_age_status") == "reported"
                    )
                    .then(age)
                    .cast(pl.Int64),
                    median_housing_age_status=pl.col("median_housing_age_status"),
                    **lineage,
                )
            )
    return built.select(target.schema.names()).sort(target.key)


TRACT_COLUMNS: Final = (
    "activity_year",
    "census_tract",
    "tract_population",
    "tract_minority_population_percent",
    "tract_to_msa_income_percentage",
    "tract_owner_occupied_units",
    "tract_one_to_four_family_homes",
    "tract_median_age_of_housing_units",
)
"""A raw tract row of ``census_tracts``: its tract and the values the CFPB appended for it."""


def tract_rows(raw: pl.LazyFrame, *, merge: bool = False) -> pl.LazyFrame:
    """The distinct raw tract rows of ``raw``, with the latest lineage of the rows naming each.

    One row per tract and value of its ``TRACT_COLUMNS``: of LAR rows (a partition or a band of
    one), the rows with a well-formed tract and a census record (an area income that is not 0);
    with ``merge``, of tract rows already taken from several bands. ``rows`` types them; a tract
    with two values keeps two rows, for ``unique_key``.
    """
    named: pl.LazyFrame = (
        raw
        if merge
        else raw.filter(
            pl.col("census_tract").str.contains(r"^[0-9]{11}$"),
            number("ffiec_msa_md_median_family_income", ()) != 0,
        )
    )
    return named.group_by(TRACT_COLUMNS).agg(pl.col(c).max() for c in LINEAGE)
