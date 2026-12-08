"""The checks of ``lake.data.hmda.mortgages``: on raw, on each built band, after the write.

``raw_checks`` asserts, as DuckDB predicates on the year's snapshot partition (so only offending
rows cross), every assumption about raw a table's schema bakes in. ``band_checks`` asserts what a
built band must hold before it is written: every raw code in its list (``labels_found``), one row
per key, numbers null exactly where their status says so, the lineage rule. ``written_checks``
asserts the year's rows are exactly raw's under the table's row rule (``rows_reconcile``, the rule
restated as a DuckDB predicate) and ``loans`` holds exactly this load of raw (``keys_in_loans``):
in the write's transaction after the insert for a loan-grain table, on the built frame just before
the ``replace`` for ``census_tracts`` and ``filers``. Each raises ``AssertionError`` naming the
check, with up to five offending rows; being ``assert``s, they need a Python that is not run with
``-O``.
"""

from collections.abc import Mapping, Sequence
from typing import Final, NamedTuple

import duckdb
import polars as pl

from dd_clean._polars import read, refuse
from dd_clean.hmda._codes import (
    ACS_VINTAGES,
    AGE_BANDS,
    AUS_STATES,
    CO_ETHNICITY_STATES,
    CO_RACE_STATES,
    CODES_FROM,
    DENIAL_STATES,
    DENIED,
    ETHNICITY_STATES,
    EXEMPT,
    EXEMPT_CODE,
    NA,
    NO_CO_APPLICANT,
    ORIGINATED_OR_PURCHASED,
    OVERFLOW_LAST_YEAR,
    RACE_STATES,
    TOKENS,
    TOP_CODED,
    effective_date,
)
from dd_clean.hmda._tables import (
    LAR,
    LOAN_ID,
    NUMBERS,
    TABLES,
    TRACT_COLUMNS,
    TS,
    HmdaTable,
    MortgagesTable,
    Source,
    number,
)
from dd_scrape.ffiec.hmda import SCHEMAS
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT

_TOKENS: Final = ", ".join(f"'{t}'" for t in TOKENS)
"""The free values' tokens as a DuckDB list."""
ROW_RULES: Final[Mapping[HmdaTable, Mapping[str, str]]] = {
    "mortgages.loans": {"": "true"},
    "mortgages.applicants": {
        "applicant": "true",
        "co_applicant": "not ("
        + " and ".join(f"{c} = '{v}'" for c, v in NO_CO_APPLICANT.items())
        + ")",
    },
    "mortgages.underwriting": {"": "true"},
    "mortgages.repayment_terms": {"": "true"},
    "mortgages.origination_fees": {
        "": "action_taken in (" + ", ".join(f"'{a}'" for a in ORIGINATED_OR_PURCHASED) + ")"
    },
    "mortgages.subject_properties": {"": "true"},
}
"""Each loan-grain table's row rule restated as DuckDB predicates on the raw LAR, one per
``applicant_role`` (``''`` for a table without one): a second formulation of ``_tables.rows``'s
polars, for ``rows_reconcile``."""
_STATES_ALONE: Final[Mapping[HmdaTable, Mapping[str, tuple[int, tuple[str, ...]]]]] = {
    "mortgages.applicants": {
        prefix: (5, tuple(c for c in states if c))
        for prefix, states in (
            ("applicant_ethnicity", ETHNICITY_STATES),
            ("co_applicant_ethnicity", CO_ETHNICITY_STATES),
            ("applicant_race", RACE_STATES),
            ("co_applicant_race", CO_RACE_STATES),
        )
    },
    "mortgages.underwriting": {
        "aus": (5, tuple(AUS_STATES)),
        "denial_reason": (4, tuple(DENIAL_STATES)),
    },
}
"""The slot fields whose first slot may hold a code that says there is no selection (every code of
its states list, the strays included), with their slot count: that code leaves the other slots
empty, so a list's status is the first slot's."""
_HOUSING_AGES: Final[Mapping[str, tuple[int, int]]] = {"2011-2015": (0, 76), "2016-2020": (6, 80)}
"""ACS vintage -> the range of ``tract_median_age_of_housing_units`` besides ``-1`` (and ``0`` in
2016-2020): 0 to 76 (76 = top coded), then 6 (bottom coded) to 80, measured in all 8 snapshots."""
_DERIVED: Final[Mapping[HmdaTable, tuple[str, str]]] = {
    "mortgages.loans": (
        "derived_loan_product_type",
        (
            "case loan_type when '1' then 'Conventional' when '2' then 'FHA' when '3' then 'VA' "
            "when '4' then 'FSA/RHS' end || ':' || case lien_status when '1' then 'First Lien' "
            "when '2' then 'Subordinate Lien' end"
        ),
    ),
    "mortgages.subject_properties": (
        "derived_dwelling_category",
        (
            "case when total_units in ('1', '2', '3', '4') then 'Single Family (1-4 Units)' "
            "when total_units <> '0' then 'Multifamily' end || ':' || case construction_method "
            "when '1' then 'Site-Built' when '2' then 'Manufactured' end"
        ),
    ),
}
"""The raw ``derived_`` column a table leaves out as recomputable -> its recomputation in DuckDB
SQL from the columns the table keeps (``total_units`` ``0`` recomputes to nothing)."""


def partition(source: Source, year: int) -> str:
    """The ``filename`` of ``year``'s snapshot file of ``source``: ``hmda.snapshot_2024_lar``."""
    return f"hmda.snapshot_{year:d}_{source}"


class _Partition(NamedTuple):
    """One year's snapshot partition of a raw table, at a pinned lake snapshot."""

    con: duckdb.DuckDBPyConnection
    source: Source
    year: int
    version: int

    @property
    def at(self) -> str:
        """``<raw table> at (version => n) where filename = '<partition>'``, to extend in SQL."""
        return (
            f"{LAR if self.source == 'lar' else TS} at (version => {self.version:d}) "
            f"where filename = '{partition(self.source, self.year)}'"
        )

    def rows(self, columns: Sequence[str], where: str) -> pl.LazyFrame:
        """The ``columns`` of the partition's rows that pass ``where``, LAR rows with ``loan_id``.

        ``where`` is DuckDB SQL written from literals only. Filter and projection run in the
        lake's scan, so only offending rows cross.
        """
        return read(
            self.con,
            LAR if self.source == "lar" else TS,
            SCHEMAS[self.source],
            columns=columns,
            where=f"filename = '{partition(self.source, self.year)}' and ({where})",
            version=self.version,
            rowid=LOAN_ID if self.source == "lar" else None,
        )

    def sql(self, query: str) -> pl.LazyFrame:
        """The rows of ``query`` (DuckDB SQL written from literals only), as a lazy frame."""
        return pl.DataFrame(self.con.sql(query)).lazy()


def raw_checks(con: duckdb.DuckDBPyConnection, name: HmdaTable, year: int, version: int) -> None:
    """Assert what ``name``'s rules assume of raw, on ``year``'s snapshot partition at ``version``.

    Every table: ``one_load`` (the partition holds one ``dd_as_at_date`` and one
    ``dd_sourced_at``: one upload, so the lineage of a year is one value everywhere). Then by
    table: ``values_numeric`` (every free value but its tokens parses as a finite number to the
    build's own cast, and is whole where the column is an integer; DuckDB passes over the plain
    decimals, the build's polars judges the rest), ``codes_formed`` (the identifiers kept verbatim
    have their documented form; the TS's text is not blank or padded, its ``lar_count`` above 0),
    ``filer_found``, ``channel_exempt_together`` and ``hoepa_only_on_loans`` (``loans``),
    ``states_alone``, ``observed_follows_code`` and ``codes_in_force`` (``applicants``),
    ``denials_have_reasons`` (``underwriting``), ``flags_exempt_together`` (``repayment_terms``),
    ``fees_only_on_loans``, ``fee_total_one_basis`` and ``fees_not_negative``
    (``origination_fees``), ``midpoints_formed`` (``loans``, ``subject_properties``),
    ``census_record_consistent`` (``subject_properties``), ``one_value_per_tract``
    (``census_tracts``) and ``derived_recompute`` (the two ``derived_`` columns left out equal
    their recomputation).
    """
    target: MortgagesTable = TABLES[name]
    p: _Partition = _Partition(con, target.source, year, version)
    source: Source = target.source
    refuse(
        target.name,
        "one_load",
        f"{partition(source, year)} holds one {AS_AT_DATE} and one {SOURCED_AT}: one upload "
        "(two would mix the rows, and the loan_ids, of two loads).",
        p.sql(f"select distinct {AS_AT_DATE}, {SOURCED_AT} from {p.at}")  # noqa: S608
        .with_columns(loads=pl.len())
        .filter(pl.col("loads") > 1),
    )
    for column, (tokens, whole) in NUMBERS[name].items():
        # DuckDB passes plain numbers short enough to be exact in a float; polars judges the rest
        plain: str = r"-?[0-9]{1,15}(\.0+)?" if whole else r"-?[0-9]{1,15}(\.[0-9]+)?"
        parsed: pl.Expr = number(column, ())
        listed: str = ", ".join(f"'{t}'" for t in tokens)
        refuse(
            target.name,
            "values_numeric",
            f"every {column} but {list(tokens)} parses as a finite number"
            + (" and is whole" if whole else "")
            + " (another form would be a null here, read as not applicable).",
            p.rows(
                [column],
                (f"{column} not in ({listed}) and " if tokens else "")
                + f"not regexp_full_match({column}, '{plain}')",
            ).filter(
                parsed.is_null()
                | ~parsed.is_finite()
                | (pl.lit(value=whole) & ((parsed != parsed.floor()) | (parsed.abs() >= 2**53)))
            ),
        )
    formed: Mapping[str, str] = {
        "mortgages.filers": "not regexp_full_match(upper(lei), '[A-Z0-9]{20}') "
        "or not regexp_full_match(respondent_state, '[A-Z]{2}') "
        "or not regexp_full_match(tax_id, '[0-9]{2}-[0-9]{7}') "
        "or not regexp_full_match(respondent_zip_code, '[0-9]{5}(-[0-9]{4})?|[0-9]{3,4}') "
        "or respondent_name = '' or respondent_name <> trim(respondent_name) "
        "or respondent_city = '' or respondent_city <> trim(respondent_city) or lar_count < 1",
        "mortgages.loans": "not regexp_full_match(lei, '[A-Z0-9]{20}')",
        "mortgages.subject_properties": f"(state_code <> '{NA}' and "
        "not regexp_full_match(state_code, '[A-Z]{2}')) "
        "or (derived_msa_md <> '0' and not regexp_full_match(derived_msa_md, '[0-9]{5}')) "
        "or (upper(county_code) not in ('NA', '', 'N/AN/') "
        "and not regexp_full_match(county_code, '[0-9]{5}')) "
        "or (upper(census_tract) not in ('NA', '') "
        "and not regexp_full_match(census_tract, '[0-9]{11}'))",
    }
    if name in formed:
        refuse(
            target.name,
            "codes_formed",
            "lei is 20 capitals or digits (after upper() in the TS), a state two capitals or NA, "
            "an MSA/MD 5 digits or 0, a county 5 digits and a tract 11 or a form of NA or blank; "
            "a tax id NN-NNNNNNN, a ZIP NNNNN, NNNNN-NNNN or 3-4 digits, a name and city neither "
            "blank nor padded, a lar_count above 0.",
            p.rows(
                [
                    c
                    for c in (
                        "lei",
                        "respondent_name",
                        "respondent_state",
                        "respondent_city",
                        "respondent_zip_code",
                        "tax_id",
                        "lar_count",
                        "state_code",
                        "county_code",
                        "census_tract",
                        "derived_msa_md",
                    )
                    if c in target.reads
                ],
                formed[name],
            ),
        )
    if name in _DERIVED:
        derived, recomputed = _DERIVED[name]
        refuse(
            target.name,
            "derived_recompute",
            f"{derived} equals its recomputation from the columns kept, so leaving it out loses "
            "nothing.",
            p.rows(
                [derived],
                f"{derived} is distinct from ({recomputed}) and ({recomputed}) is not null",
            ),
        )
    for prefix, (slots, alone) in _STATES_ALONE.get(name, {}).items():
        listed = ", ".join(f"'{c}'" for c in alone)
        refuse(
            target.name,
            "states_alone",
            f"a non-value code ({list(alone)}) in {prefix}_1 leaves the other slots empty, so "
            "an empty list's status is the first slot's.",
            p.rows(
                [f"{prefix}_{i}" for i in range(1, slots + 1)],
                f"{prefix}_1 in ({listed}) and "
                f"{' || '.join(f'{prefix}_{i}' for i in range(2, slots + 1))} <> ''",
            ),
        )
    for column, codes in CODES_FROM.items():
        if column in target.reads:
            refuse(
                target.name,
                "codes_in_force",
                f"a {column} code the FIG added later ({dict(codes)}: code -> first year) "
                "occurs only from its first year.",
                p.rows(
                    [column],
                    " or ".join(f"({column} = '{c}' and {year} < {y})" for c, y in codes.items()),
                ),
            )
    _table_checks(p, name)


def _table_checks(p: _Partition, name: HmdaTable) -> None:
    """``raw_checks``' assumptions that only one or two tables rest on."""
    target: MortgagesTable = TABLES[name]
    year, version = p.year, p.version
    match name:
        case "mortgages.loans":
            # the dynamic files' placeholder rows (lei '', action_taken -1) fail codes_formed and
            # labels_found
            refuse(
                target.name,
                "filer_found",
                f"every lei has its row in {partition('ts', year)} after upper(), so filers "
                "names every record's filer.",
                p.sql(
                    f"select distinct lei from {p.at} and lei not in (select upper(lei) from "  # noqa: S608
                    f"{TS} at (version => {version:d}) where filename = '{partition('ts', year)}')",
                ),
            )
            refuse(
                target.name,
                "midpoints_formed",
                "every loan_amount but the publisher's overflows (negative, or "
                f"{TOP_CODED}, to {OVERFLOW_LAST_YEAR}) is above 0 and ends in 5000: the center of "
                "a $10,000 band.",
                p.rows(
                    ["loan_amount"],
                    f"({year:d} > {OVERFLOW_LAST_YEAR:d} or (loan_amount::double >= 0 and "
                    f"loan_amount::double <> {TOP_CODED})) and not "
                    "(loan_amount::double > 0 and loan_amount::double % 10000 = 5000)",
                ),
            )
            refuse(
                target.name,
                "channel_exempt_together",
                f"submission_of_application and initially_payable_to_institution are {EXEMPT_CODE} "
                "together or not at all: one data point.",
                p.rows(
                    ["submission_of_application", "initially_payable_to_institution"],
                    f"(submission_of_application = '{EXEMPT_CODE}') <> "
                    f"(initially_payable_to_institution = '{EXEMPT_CODE}')",
                ),
            )
            refuse(
                target.name,
                "hoepa_only_on_loans",
                f"a record whose action_taken is not {list(ORIGINATED_OR_PURCHASED)} has "
                "hoepa_status 3 (not applicable).",
                p.rows(
                    ["action_taken", "hoepa_status"],
                    f"action_taken not in ({', '.join(f"'{a}'" for a in ORIGINATED_OR_PURCHASED)}) "
                    "and hoepa_status <> '3'",
                ),
            )
        case "mortgages.applicants":
            # the applicant's flags have no 4 (labels_found), and age_62_or_older's null is
            # value_matches_status's
            observed: Mapping[str, str] = {
                f"co_applicant_{c.removeprefix('co_applicant_').removesuffix('_1')}_observed": c
                for c in NO_CO_APPLICANT
            }
            refuse(
                target.name,
                "observed_follows_code",
                "a co-applicant _observed flag is 4 exactly when its field says there is no "
                "co-applicant.",
                p.rows(
                    [*NO_CO_APPLICANT, *observed],
                    " or ".join(
                        f"(({o} = '4') <> ({c} = '{NO_CO_APPLICANT[c]}'))"
                        for o, c in observed.items()
                    ),
                ),
            )
        case "mortgages.underwriting":
            # slot 1 suffices: states_alone empties slots 2-4 beside 10 and 1111, labels_found
            # refuses a blank slot 1
            denied: str = ", ".join(f"'{a}'" for a in DENIED)
            refuse(
                target.name,
                "denials_have_reasons",
                f"denial reasons 1-9 occur only on action_taken {list(DENIED)}, and 10 (not "
                "applicable) never does.",
                p.rows(
                    ["action_taken", *(f"denial_reason_{i}" for i in range(1, 5))],
                    f"(action_taken not in ({denied}) and denial_reason_1 not in "
                    f"('10', '{EXEMPT_CODE}')) or "
                    f"(action_taken in ({denied}) and denial_reason_1 = '10')",
                ),
            )
        case "mortgages.repayment_terms":
            flags: tuple[str, ...] = tuple(target.domains)  # the four flags, all coded alike
            exempt: str = " + ".join(f"({f} = '{EXEMPT_CODE}')::int" for f in flags)
            refuse(
                target.name,
                "flags_exempt_together",
                f"the four non-amortizing flags are {EXEMPT_CODE} together or not at all: one "
                "data point.",
                p.rows(list(flags), f"{exempt} between 1 and 3"),
            )
        case "mortgages.origination_fees":
            fees: tuple[str, ...] = tuple(NUMBERS[name])
            refuse(
                target.name,
                "fees_only_on_loans",
                f"a record whose action_taken is not {list(ORIGINATED_OR_PURCHASED)} has NA or "
                "Exempt in all five fee columns (edits V672-V676), so the table loses no fee.",
                p.rows(
                    ["action_taken", *fees],
                    f"not ({ROW_RULES[name]['']}) and ("
                    + " or ".join(f"{f} not in ({_TOKENS})" for f in fees)
                    + ")",
                ),
            )
            refuse(
                target.name,
                "fees_not_negative",
                "no fee amount is below 0 (edits V672-V676): a credit filed with its "
                "Closing Disclosure sign would read as a negative fee.",
                p.rows(list(fees), " or ".join(f"try_cast({f} as double) < 0" for f in fees)),
            )
            refuse(
                target.name,
                "fee_total_one_basis",
                "total_loan_costs and total_points_and_fees are both Exempt, both NA, or one a "
                "number and the other NA: one data point under two laws.",
                p.rows(
                    ["total_loan_costs", "total_points_and_fees"],
                    f"not ((total_loan_costs = '{EXEMPT}' and total_points_and_fees = '{EXEMPT}') "
                    f"or (total_loan_costs = '{NA}' and total_points_and_fees = '{NA}') "
                    f"or (total_loan_costs not in ({_TOKENS}) and total_points_and_fees = '{NA}') "
                    f"or (total_loan_costs = '{NA}' and total_points_and_fees not in ({_TOKENS})))",
                ),
            )
        case "mortgages.subject_properties":
            refuse(
                target.name,
                "midpoints_formed",
                f"every property_value number but {TOP_CODED} (top-coded) is above 0 and ends "
                "in 5000: the center of a $10,000 band.",
                p.rows(
                    ["property_value"],
                    f"property_value not in ({_TOKENS}) and property_value::double <> {TOP_CODED} "
                    "and not (property_value::double > 0 "
                    "and property_value::double % 10000 = 5000)",
                ),
            )
            refuse(
                target.name,
                "values_numeric",
                "multifamily_affordable_units is a percent, 0 to 100, and the area income is not "
                "negative (0 is the publisher's no census record).",
                p.rows(
                    ["multifamily_affordable_units", "ffiec_msa_md_median_family_income"],
                    f"(multifamily_affordable_units not in ({_TOKENS}) and "
                    "multifamily_affordable_units::double not between 0 and 100) "
                    "or ffiec_msa_md_median_family_income::double < 0",
                ),
            )
            refuse(
                target.name,
                "census_record_consistent",
                "derived_msa_md is 0 only where ffiec_msa_md_median_family_income is 0 (no "
                "census record), so msa_md_code null has one meaning.",
                p.rows(
                    ["derived_msa_md", "ffiec_msa_md_median_family_income"],
                    "derived_msa_md = '0' and ffiec_msa_md_median_family_income::double <> 0",
                ),
            )
        case "mortgages.census_tracts":
            age: str = "tract_median_age_of_housing_units::double"
            low, high = _HOUSING_AGES.get(ACS_VINTAGES.get(year, ""), (-1, -1))
            refuse(
                target.name,
                "values_numeric",
                f"a tract's housing age is -1, 0 or {low} to {high} (the ACS vintage's range), its "
                "minority share 0 to 100 and no count or income ratio negative: a value outside "
                "would be a new sentinel, published as a number.",
                p.rows(
                    list(TRACT_COLUMNS[2:]),
                    f"({age} not in (-1, 0) and {age} not between {low} and {high}) "
                    "or tract_minority_population_percent::double not between 0 and 100 "
                    "or least(tract_population::double, tract_owner_occupied_units::double, "
                    "tract_one_to_four_family_homes::double, "
                    "tract_to_msa_income_percentage::double) < 0",
                ),
            )
            tract: str = ", ".join(TRACT_COLUMNS[2:])
            refuse(
                target.name,
                "one_value_per_tract",
                "a tract has one value of each tract_ column in the partition: one row per tract.",
                p.sql(
                    f"select census_tract, count(distinct ({tract})) as values from {p.at} "  # noqa: S608
                    "and regexp_full_match(census_tract, '[0-9]{11}') "
                    "group by census_tract having count(distinct (" + tract + ")) > 1",
                ),
            )
        case _:
            pass


def _unreported(status: str) -> pl.Expr:
    """``status`` says the value beside it is not a number."""
    return pl.col(status) != "reported"


def _numbers(*columns: str) -> dict[str, tuple[pl.Expr, pl.Expr]]:
    """Each ``<name>_months`` or ``<name>`` null exactly when ``<name>_status`` is not reported."""
    return {
        c: (pl.col(c).is_null(), _unreported(c.removesuffix("_months") + "_status"))
        for c in columns
    }


_MATCHES: Final[Mapping[HmdaTable, Mapping[str, tuple[pl.Expr, pl.Expr]]]] = {
    "mortgages.filers": {},
    "mortgages.loans": {},
    "mortgages.applicants": {
        "age_62_or_older": (
            pl.col("age_62_or_older").is_null(),
            ~pl.col("age_band").is_in(AGE_BANDS),
        ),
    },
    "mortgages.underwriting": {
        "combined_loan_to_value_ratio": (
            pl.col("combined_loan_to_value_ratio").is_null(),
            _unreported("combined_loan_to_value_status"),
        ),
    },
    "mortgages.repayment_terms": _numbers(
        "interest_rate",
        "rate_spread",
        "loan_term_months",
        "intro_rate_period_months",
        "prepayment_penalty_term_months",
    ),
    "mortgages.origination_fees": {
        "fee_total": (
            pl.sum_horizontal(
                pl.col("total_loan_costs").is_not_null(),
                pl.col("total_points_and_fees").is_not_null(),
            )
            != 1,
            _unreported("fee_total_status"),
        ),
        **_numbers("origination_charges", "discount_points", "lender_credits"),
    },
    "mortgages.subject_properties": {
        "property_value_midpoint": (
            pl.col("property_value_midpoint").is_null(),
            _unreported("property_value_status"),
        ),
        "multifamily_affordable_units_percent": (
            pl.col("multifamily_affordable_units_percent").is_null(),
            _unreported("multifamily_affordable_units_status"),
        ),
    },
    "mortgages.census_tracts": {
        "median_housing_age_years": (
            pl.col("median_housing_age_years").is_null(),
            _unreported("median_housing_age_status"),
        ),
    },
}
"""Each table's values -> (the value is null; when it must be): the two agree on every row
(``value_matches_status``). Mostly the status beside a number, which holds its parse to its
tokens; ``age_62_or_older`` against ``age_band``, two raw columns; ``fee_total`` is the two fee
totals, exactly one of which is a number when reported. A value whose emptiness is computed from
the column it would be checked against (a list and its status, ``debt_to_income_percent``,
``total_units``) is left out: the pair holds by construction. ``msa_md_code`` is
``census_record_consistent``'s, on raw."""


def band_checks(name: HmdaTable, year: int, raw: pl.DataFrame | None, built: pl.DataFrame) -> None:
    """Assert what ``built``, ``name``'s rows of a band of ``year``'s ``raw`` rows, must hold.

    ``labels_found``: every coded raw value is one its rules decode (``domains``; a code the FIG
    adds, or a stray not listed, fails here instead of becoming a null), only the nullable
    columns are null and no list holds a null. ``unique_key``: one row per key (a band is a range
    of ``loan_id``, so per band is per year). ``value_matches_status``: a number is null
    exactly when its status is not ``reported`` (``_MATCHES``). ``effective_matches_period``:
    every row is of ``year``, ``dd_effective_date`` March 1 after it. ``raw`` is ``None`` where
    the rows were merged from several bands (``census_tracts``), which has no coded column.
    """
    target: MortgagesTable = TABLES[name]
    if raw is not None and target.domains:
        unknown: dict[str, pl.Expr] = {
            c: ~pl.col(c).is_in(sorted(d)) for c, d in target.domains.items()
        }
        stray: pl.DataFrame = raw.filter(pl.any_horizontal(unknown.values()))
        ids: list[str] = [c for c in (LOAN_ID, "lei") if c in raw.columns][:1]
        for column, outside in unknown.items():
            refuse(
                target.name,
                "labels_found",
                f"every {column} is in its code list {sorted(target.domains[column])} (a new "
                "code or stray must be added by a person, never become a null).",
                stray.lazy().filter(outside).select(*ids, column),
            )
    required: list[str] = [c for c in target.schema if c not in target.nullable]
    lists: list[str] = [c for c, d in target.schema.items() if isinstance(d, pl.List)]
    refuse(
        target.name,
        "labels_found",
        f"only {sorted(target.nullable)} are ever null, and no list holds a null.",
        built.lazy().filter(
            pl.any_horizontal(pl.col(required).is_null())
            | pl.any_horizontal(
                [pl.col(c).list.eval(pl.element().is_null()).list.any() for c in lists]
                or [pl.lit(value=False)]
            )
        ),
    )
    refuse(
        target.name,
        "unique_key",
        f"one row per {target.key}.",
        built.lazy().group_by(target.key).agg(rows=pl.len()).filter(pl.col("rows") > 1),
    )
    for value, (empty, held) in _MATCHES[name].items():
        refuse(
            target.name,
            "value_matches_status",
            f"{value} is empty exactly when {held.meta.root_names()} says it has no value.",
            built.lazy()
            .filter(empty != held)
            .select(*target.key, *dict.fromkeys(empty.meta.root_names() + held.meta.root_names())),
        )
    refuse(
        target.name,
        "effective_matches_period",
        f"every row is of activity_year {year} and its {EFFECTIVE_DATE} is "
        f"{effective_date(year)}, March 1 after it (the LAR filing deadline).",
        built.lazy()
        .filter(
            (pl.col("activity_year") != year)
            | (pl.col(EFFECTIVE_DATE) != pl.lit(effective_date(year)))
        )
        .select(*target.key, EFFECTIVE_DATE),
    )


def _stats(con: duckdb.DuckDBPyConnection, query: str) -> tuple[int, int, int, int]:
    """``(count, min, max, sum)`` of the ids ``query`` aggregates; 0s for no row."""
    match con.sql(query).fetchall():
        case [(int() as n, int() as lo, int() as hi, int() as total)]:
            return n, lo, hi, total
        case [(0, None, None, None)]:
            return 0, 0, 0, 0
        case other:
            raise ValueError(f"{query} returned {other}")


def written_checks(
    con: duckdb.DuckDBPyConnection, name: HmdaTable, year: int, version: int, rows: int
) -> None:
    r"""Assert that ``name``'s ``year`` holds exactly raw's rows of ``year`` at ``version``.

    Run on ``con`` after the year is written, inside its transaction, or before a frame of
    ``rows`` rows is (``census_tracts``, ``filers``).

    ``rows_reconcile``: for a loan-grain table, the count, min, max and sum of ``loan_id`` (per
    ``applicant_role``) equal raw's ``rowid``\\s under the row rule restated in DuckDB SQL
    (``ROW_RULES``); for ``census_tracts`` the row count equals raw's distinct tracts with a
    census record; for ``filers`` the TS partition's rows. ``keys_in_loans`` (every table but
    ``loans`` and ``filers``): ``loans`` holds exactly the partition's ``rowid``\\s for the year,
    with its ``dd_as_at_date`` and ``dd_sourced_at``, so every key here joins this load's row
    (a ``loans`` built from an earlier load of raw fails here and names the fix).
    """
    target: MortgagesTable = TABLES[name]
    raw: str = (
        f"{LAR if target.source == 'lar' else TS} at (version => {version:d}) "
        f"where filename = '{partition(target.source, year)}'"
    )
    found: list[tuple[str, tuple[int, ...], tuple[int, ...]]] = []
    match name:
        case "mortgages.filers":
            ((held,),) = con.sql(f"select count(*) from {raw}").fetchall()  # noqa: S608
            found.append(("rows", (rows,), (int(str(held)),)))
        case "mortgages.census_tracts":
            ((held,),) = con.sql(
                f"select count(distinct census_tract) from {raw} "  # noqa: S608
                "and regexp_full_match(census_tract, '[0-9]{11}') "
                "and ffiec_msa_md_median_family_income::double <> 0"
            ).fetchall()
            found.append(("tracts", (rows,), (int(str(held)),)))
        case _:
            for role, rule in ROW_RULES[name].items():
                found.append(
                    (
                        role or "rows",
                        _stats(
                            con,
                            f"select count(*), min({LOAN_ID}), max({LOAN_ID}), sum({LOAN_ID}) "  # noqa: S608
                            f"from {target.name} where activity_year = {year:d}"
                            + (f" and applicant_role = '{role}'" if role else ""),
                        ),
                        _stats(
                            con,
                            "select count(*), min(rowid), max(rowid), sum(rowid) "  # noqa: S608
                            f"from {raw} and ({rule})",
                        ),
                    )
                )
    refuse(
        target.name,
        "rows_reconcile",
        f"{year} holds exactly raw's rows under the table's row rule, restated in DuckDB SQL "
        "(count, then min, max and sum of loan_id; a row lost or extra, or a frame that is not "
        "this year's build).",
        pl.LazyFrame(
            [(what, str(built), str(restated)) for what, built, restated in found],
            schema={"rows": pl.String, "built": pl.String, "raw": pl.String},
            orient="row",
        ).filter(pl.col("built") != pl.col("raw")),
    )
    if name in ("mortgages.loans", "mortgages.filers"):
        return
    loans: str = TABLES["mortgages.loans"].name
    lineage: str = f"string_agg(distinct {AS_AT_DATE} || ' ' || {SOURCED_AT}, ', ')"
    match (
        con.sql(
            f"select count(*), min({LOAN_ID}), max({LOAN_ID}), sum({LOAN_ID}), {lineage} "  # noqa: S608
            f"from {loans} where activity_year = {year:d}"
        ).fetchall(),
        con.sql(
            f"select count(*), min(rowid), max(rowid), sum(rowid), {lineage} from {raw}"  # noqa: S608
        ).fetchall(),
    ):
        case [held], [restated] if held == restated:
            pass
        case [held], [restated]:
            refuse(
                target.name,
                "keys_in_loans",
                f"{loans} holds exactly {partition('lar', year)}'s rows (count, min, max, sum "
                "of loan_id, lineage) as raw holds it now: it was built from another load of "
                f"raw, so rebuild mortgages.loans for {year} first.",
                pl.LazyFrame(
                    [("loans", str(held)), ("raw", str(restated))],
                    schema={"table": pl.String, "keys": pl.String},
                    orient="row",
                ),
            )
        case other:
            raise ValueError(f"keys_in_loans: unexpected {other}")
