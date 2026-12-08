"""The checks of ``lake.data.hmda.mortgages``: on raw, on each built band, after the write.

``raw_checks`` asserts, as DuckDB predicates on the year's snapshot partition (so only offending
rows cross), every assumption about raw a table's schema bakes in. ``band_checks`` asserts what a
built band must hold before it is written: every raw code in its list (``labels_found``), one row
per key, numbers null exactly where their status says so, the lineage rule. ``written_checks``
runs in the write's transaction, after the insert: the year's rows are exactly raw's under the
table's row rule (``rows_reconcile``, the rule restated as a DuckDB predicate) and ``loans`` holds
exactly this load of raw (``keys_in_loans``). Each raises ``AssertionError`` naming the check, with
up to five offending rows; being ``assert``s, they need a Python that is not run with ``-O``.
"""

from collections.abc import Mapping, Sequence
from typing import Final, NamedTuple

import duckdb
import polars as pl

from dd_clean._polars import read, refuse
from dd_clean.hmda._codes import (
    AGE_BANDS,
    CODES_FROM,
    DEBT_TO_INCOME_PERCENTS,
    DENIED,
    EXEMPT,
    EXEMPT_CODE,
    NA,
    NO_CO_APPLICANT,
    ORIGINATED_OR_PURCHASED,
    TOKENS,
    TOP_CODED,
    TOTAL_UNITS_EXACT,
    effective_date,
)
from dd_clean.hmda._tables import (
    LAR,
    LOAN_ID,
    NUMBERS,
    TABLES,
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
        "applicant_ethnicity": (5, ("3", "4", "5")),
        "co_applicant_ethnicity": (5, ("3", "4", "5")),
        "applicant_race": (5, ("6", "7", "8")),
        "co_applicant_race": (5, ("6", "7", "8")),
    },
    "mortgages.underwriting": {
        "aus": (5, ("6", EXEMPT_CODE)),
        "denial_reason": (4, ("10", EXEMPT_CODE)),
    },
}
"""The slot fields whose first slot may hold a code that says there is no selection, with their
slot count: that code leaves the other slots empty, so a list's status is the first slot's."""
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
    have their documented form), ``no_placeholders`` and ``filer_found`` (``loans``),
    ``states_alone``, ``observed_follows_code`` and ``codes_in_force`` (``applicants``),
    ``denials_have_reasons`` (``underwriting``), ``flags_exempt_together`` (``repayment_terms``),
    ``fees_only_on_loans`` and ``fee_total_one_basis`` (``origination_fees``),
    ``midpoints_formed`` (``loans``, ``subject_properties``), ``census_record_consistent``
    (``subject_properties``), ``one_value_per_tract`` (``census_tracts``) and
    ``derived_recompute`` (the two ``derived_`` columns left out equal their recomputation).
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
        plain: str = r"-?[0-9]+(\.0+)?" if whole else r"-?[0-9]+(\.[0-9]+)?"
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
                | (pl.lit(value=whole) & (parsed != parsed.floor()))
            ),
        )
    formed: Mapping[str, str] = {
        "mortgages.filers": "not regexp_full_match(upper(lei), '[A-Z0-9]{20}') "
        "or not regexp_full_match(respondent_state, '[A-Z]{2}') "
        "or (tax_id <> '99-9999999' and not regexp_full_match(tax_id, '[0-9]{2}-[0-9]{7}'))",
        "mortgages.loans": "not regexp_full_match(lei, '[A-Z0-9]{20}')",
        "mortgages.subject_properties": f"(state_code <> '{NA}' and "
        "not regexp_full_match(state_code, '[A-Z]{2}')) "
        "or (derived_msa_md <> '0' and not regexp_full_match(derived_msa_md, '[0-9]{5}'))",
    }
    if name in formed:
        refuse(
            target.name,
            "codes_formed",
            "lei is 20 capitals or digits (after upper() in the TS), a state two capitals or NA, "
            "an MSA/MD 5 digits or 0, a tax id NN-NNNNNNN.",
            p.rows(
                [
                    c
                    for c in ("lei", "respondent_state", "tax_id", "state_code", "derived_msa_md")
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
            refuse(
                target.name,
                "no_placeholders",
                "no row has lei '' or action_taken -1 (the dynamic files' placeholders).",
                p.rows(
                    ["lei", "action_taken"],
                    "lei = '' or action_taken = '-1'",
                ),
            )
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
                f"{TOP_CODED}) is above 0 and ends in 5000: the center of a $10,000 band.",
                p.rows(
                    ["loan_amount"],
                    f"loan_amount::double >= 0 and loan_amount::double <> {TOP_CODED} and not "
                    "(loan_amount::double > 0 and loan_amount::double % 10000 = 5000)",
                ),
            )
        case "mortgages.applicants":
            for role in ("applicant", "co_applicant"):
                field: Mapping[str, str] = {
                    "ethnicity": f"{role}_ethnicity_1",
                    "race": f"{role}_race_1",
                    "sex": f"{role}_sex",
                }
                refuse(
                    target.name,
                    "observed_follows_code",
                    f"{role}: an _observed flag is 4 exactly when its field says there is no "
                    "co-applicant, and age_above_62 is NA exactly when the age is 8888 or 9999.",
                    p.rows(
                        [
                            *field.values(),
                            *(f"{role}_{f}_observed" for f in field),
                            f"{role}_age",
                            f"{role}_age_above_62",
                        ],
                        " or ".join(
                            f"(({role}_{f}_observed = '4') <> "
                            + (
                                f"({c} = '{NO_CO_APPLICANT[c]}'))"
                                if c in NO_CO_APPLICANT
                                else "false)"
                            )
                            for f, c in field.items()
                        )
                        + f" or (({role}_age_above_62 = 'NA') <> "
                        f"({role}_age in ('8888', '9999')))",
                    ),
                )
        case "mortgages.underwriting":
            reasons: str = " or ".join(
                f"denial_reason_{i} in ({', '.join(f"'{r}'" for r in map(str, range(1, 10)))})"
                for i in range(1, 5)
            )
            denied: str = ", ".join(f"'{a}'" for a in DENIED)
            refuse(
                target.name,
                "denials_have_reasons",
                f"denial reasons 1-9 occur only on action_taken {list(DENIED)}, and 10 (not "
                "applicable) never does.",
                p.rows(
                    ["action_taken", "denial_reason_1", "denial_reason_2"],
                    f"(action_taken not in ({denied}) and ({reasons})) or "
                    f"(action_taken in ({denied}) and denial_reason_1 = '10')",
                ),
            )
        case "mortgages.repayment_terms":
            flags: tuple[str, ...] = (
                "negative_amortization",
                "interest_only_payment",
                "balloon_payment",
                "other_nonamortizing_features",
            )
            exempt: str = " + ".join(f"({f} = '{EXEMPT_CODE}')::int" for f in flags)
            refuse(
                target.name,
                "flags_exempt_together",
                f"the four non-amortizing flags are {EXEMPT_CODE} together or not at all: one "
                "data point.",
                p.rows(list(flags), f"{exempt} between 1 and 3"),
            )
        case "mortgages.origination_fees":
            fees: tuple[str, ...] = (
                "total_loan_costs",
                "total_points_and_fees",
                "origination_charges",
                "discount_points",
                "lender_credits",
            )
            loans: str = ", ".join(f"'{a}'" for a in ORIGINATED_OR_PURCHASED)
            refuse(
                target.name,
                "fees_only_on_loans",
                f"a record whose action_taken is not {list(ORIGINATED_OR_PURCHASED)} has NA or "
                "Exempt in all five fee columns (edits V672-V676), so the table loses no fee.",
                p.rows(
                    ["action_taken", *fees],
                    f"action_taken not in ({loans}) and ("
                    + " or ".join(f"{f} not in ({_TOKENS})" for f in fees)
                    + ")",
                ),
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
                "multifamily_affordable_units is a percent, 0 to 100.",
                p.rows(
                    ["multifamily_affordable_units"],
                    f"multifamily_affordable_units not in ({_TOKENS}) and "
                    "multifamily_affordable_units::double not between 0 and 100",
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
            tract: str = ", ".join(c for c in TABLES[name].reads if c.startswith("tract_"))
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


def _reported(status: str) -> pl.Expr:
    return pl.col(status) != "reported"


def _numbers(*columns: str) -> dict[str, tuple[pl.Expr, pl.Expr]]:
    """Each ``<name>_months`` or ``<name>`` null exactly when ``<name>_status`` is not reported."""
    return {
        c: (pl.col(c).is_null(), _reported(c.removesuffix("_months") + "_status")) for c in columns
    }


_MATCHES: Final[Mapping[HmdaTable, Mapping[str, tuple[pl.Expr, pl.Expr]]]] = {
    "mortgages.filers": {},
    "mortgages.loans": {},
    "mortgages.applicants": {
        "ethnicities": (pl.col("ethnicities").list.len() == 0, _reported("ethnicity_status")),
        "races": (pl.col("races").list.len() == 0, _reported("race_status")),
        "age_62_or_older": (
            pl.col("age_62_or_older").is_null(),
            ~pl.col("age_band").is_in(AGE_BANDS),
        ),
    },
    "mortgages.underwriting": {
        "combined_loan_to_value_ratio": (
            pl.col("combined_loan_to_value_ratio").is_null(),
            _reported("combined_loan_to_value_status"),
        ),
        "aus_systems": (pl.col("aus_systems").list.len() == 0, _reported("aus_status")),
        "denial_reasons": (
            pl.col("denial_reasons").list.len() == 0,
            _reported("denial_reasons_status"),
        ),
        "debt_to_income_percent": (
            pl.col("debt_to_income_percent").is_null(),
            ~pl.col("debt_to_income_band").is_in(DEBT_TO_INCOME_PERCENTS),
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
            _reported("fee_total_status"),
        ),
        **_numbers("origination_charges", "discount_points", "lender_credits"),
    },
    "mortgages.subject_properties": {
        "property_value_midpoint": (
            pl.col("property_value_midpoint").is_null(),
            _reported("property_value_status"),
        ),
        "multifamily_affordable_units_percent": (
            pl.col("multifamily_affordable_units_percent").is_null(),
            _reported("multifamily_affordable_units_status"),
        ),
        "total_units": (
            pl.col("total_units").is_null(),
            ~pl.col("total_units_band").is_in(TOTAL_UNITS_EXACT),
        ),
        "msa_md_code": (
            pl.col("msa_md_code").is_null(),
            pl.col("msa_md_median_family_income").is_null(),
        ),
    },
    "mortgages.census_tracts": {
        "median_housing_age_years": (
            pl.col("median_housing_age_years").is_null(),
            _reported("median_housing_age_status"),
        ),
    },
}
"""Each table's values -> (the value is empty: null, or an empty list; when it must be): the two
agree on every row (``value_matches_status``). Mostly the status beside the value; where a value
has no status, the column that says when it has none (``age_band``, a band, the area income);
``fee_total`` is the two fee totals, exactly one of which is a number when reported."""


def band_checks(name: HmdaTable, year: int, raw: pl.DataFrame | None, built: pl.DataFrame) -> None:
    """Assert what ``built``, ``name``'s rows of a band of ``year``'s ``raw`` rows, must hold.

    ``labels_found``: every coded raw value is one its rules decode (``domains``; a code the FIG
    adds, or a stray not listed, fails here instead of becoming a null), only the nullable
    columns are null and no list holds a null. ``unique_key``: one row per key (a band is a range
    of ``loan_id``, so per band is per year). ``value_matches_status``: a number or a list is
    empty exactly when its status is not ``reported`` (``_MATCHES``). ``effective_matches_period``:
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
