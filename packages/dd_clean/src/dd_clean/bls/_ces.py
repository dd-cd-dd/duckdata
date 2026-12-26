"""The national CES tables of ``lake.data.bls.ces``: schemas, lazy polars builds, checks, writes.

Four tables, each one question, all built from ``lake.raw.bls.ces.data_0_allcesseries`` and
labelled from ``ce.industry``: ``ces.monthly`` (an industry's jobs, hours and earnings, month by
month, both adjustments), ``ces.annual`` (BLS's annual averages), ``ces.diffusion`` (how
broad-based job growth is) and ``ces.collection_rates`` (how complete the sample behind a month
was). Each BLS upload restates every series, so every table is replaced whole from the current
landing of that file.
The design: ``docs/knowledge-base/bls/ces/clean_tables.md``; the columns:
``incubator/V12__data_bls_ces_by_question.sql``.

A ``series_id`` is ``CE`` + seasonal (``S`` / ``U``) + industry (8) + data type (2), so an
observation carries its own key and ``ce.series`` is never read. DuckDB is only the lake's IO
(``dd_clean._polars``): every rule here is a polars expression over a ``pl.LazyFrame``. A label
column (an industry's name, level, ``seasonally_adjusted``) is left null for a code no rule knows,
never guessed, and ``labels_found`` then refuses the build; a data type no table takes fails
``known_data_types``. ``supersector_industry_code`` and ``naics_code`` are derived, null by design
where no single value exists. Every read of one build, its checks' included, is of one lake
snapshot.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple, get_args

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, Columns, Table, landed, verified
from dd_clean._polars import read, refuse, replace, snapshot, unique_key
from dd_scrape.bls import CE, bls_table
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT
from duckdata.registry import table

type CesFile = Literal[
    "ce.datatype",
    "ce.footnote",
    "ce.industry",
    "ce.period",
    "ce.seasonal",
    "ce.supersector",
    "ce.series",
    "ce.data.0.AllCESSeries",
]
"""In landing order, less the other 54 ``ce.data.*`` files: each is a subset of the last."""
type CesTable = Literal["ces.monthly", "ces.annual", "ces.diffusion", "ces.collection_rates"]
CES_FILES: Final[Mapping[CesFile, Table]] = {
    name: landed(bls_table(CE.facts.key, name), CE.schema(name))
    for name in get_args(CesFile.__value__)
}
CES_MEASURES: Final[Mapping[str, str]] = {
    # jobs
    "employment": "01",
    "women_employment": "10",
    "production_employment": "06",
    # all employees: hours and earnings (private sector, from 2006)
    "avg_weekly_hours": "02",
    "avg_weekly_overtime_hours": "04",
    "avg_hourly_earnings": "03",
    "avg_hourly_earnings_excl_overtime": "15",
    "avg_weekly_earnings": "11",
    "real_avg_hourly_earnings": "13",
    "real_avg_weekly_earnings": "12",
    "aggregate_weekly_hours": "56",
    "aggregate_weekly_overtime_hours": "58",
    "aggregate_weekly_payrolls": "57",
    "aggregate_weekly_hours_index_2007": "16",
    "aggregate_weekly_payrolls_index_2007": "17",
    # production and nonsupervisory employees: the same twelve
    "production_avg_weekly_hours": "07",
    "production_avg_weekly_overtime_hours": "09",
    "production_avg_hourly_earnings": "08",
    "production_avg_hourly_earnings_excl_overtime": "33",
    "production_avg_weekly_earnings": "30",
    "production_real_avg_hourly_earnings": "32",
    "production_real_avg_weekly_earnings": "31",
    "production_aggregate_weekly_hours": "81",
    "production_aggregate_weekly_overtime_hours": "83",
    "production_aggregate_weekly_payrolls": "82",
    "production_aggregate_weekly_hours_index_2002": "34",
    "production_aggregate_weekly_payrolls_index_2002": "35",
}
"""Not here: the types with a table of their own, and those that recompute from these."""
CES_COUNTS: Final[frozenset[str]] = frozenset(
    {
        "employment",
        "women_employment",
        "production_employment",
        "aggregate_weekly_hours",
        "aggregate_weekly_overtime_hours",
        "aggregate_weekly_payrolls",
        "production_aggregate_weekly_hours",
        "production_aggregate_weekly_overtime_hours",
        "production_aggregate_weekly_payrolls",
    }
)
"""Published in thousands, stored whole: exact, as no value has more than one decimal."""
CES_REAL_EARNINGS: Final[frozenset[str]] = frozenset({"12", "13", "31", "32"})
"""The only data types footnote ``B`` may mark: they need the CPI, which October 2025 lacks."""
CES_DIFFUSION: Final[Mapping[str, tuple[str, Literal["S", "U"]]]] = {
    "diffusion_index_1_month": ("21", "S"),
    "diffusion_index_3_month": ("22", "S"),
    "diffusion_index_6_month": ("23", "S"),
    "diffusion_index_12_month": ("24", "U"),
}
"""With the seasonal code: BLS publishes each in one only, so the table has no such column."""
CES_RATES: Final[Mapping[str, str]] = {
    "collection_rate_first_closing_pct": "CEU00000000C1",
    "collection_rate_second_closing_pct": "CEU00000000C2",
    "collection_rate_third_closing_pct": "CEU00000000C3",
    "private_response_rate_third_closing_pct": "CEU05000000RR",
}
"""Whole series: the rates describe the survey, not the industry they are filed under."""
_INDUSTRY: Final[Columns] = {
    "industry_code": nw.String(),
    "industry_name": nw.String(),
    "display_level": nw.Int8(),
    "supersector_industry_code": nw.String(),
    "supersector_industry_name": nw.String(),
    "naics_code": nw.String(),
    "naics_text": nw.String(),
}
_MEASURES: Final[Columns] = {
    measure: nw.Int64() if measure in CES_COUNTS else nw.Float64() for measure in CES_MEASURES
}
_NULLABLE: Final[frozenset[str]] = frozenset(
    {
        *CES_MEASURES,
        "supersector_industry_code",
        "supersector_industry_name",
        "naics_code",
        "naics_text",
    }
    - {"employment"}
)
"""Not ``employment``: BLS has published it for every row it published anything for."""
_PER_TYPE: Final[Mapping[str, pl.Expr]] = {
    m: pl.when(pl.col("data_type_code") == c).then(pl.col("value")) for m, c in CES_MEASURES.items()
}
_FOOTNOTE_B: Final = (
    pl.col("footnote_codes").str.split(",").list.contains("B").fill_null(value=False)
)
"""A real-earnings average that omits October 2025. Split, as an observation can have several."""
_FOOTNOTE_P: Final = (
    pl.col("footnote_codes").str.split(",").list.contains("P").fill_null(value=False)
)


class CesDataTable(NamedTuple):
    """A table of ``lake.data.bls.ces``, and how ``data_0_allcesseries`` is merged into its rows."""

    name: str
    schema: nw.Schema
    key: tuple[str, ...]
    nullable: frozenset[str]
    """Its only nullable columns: ``labels_found`` refuses a null in any other."""
    data_types: tuple[str, ...]
    """The data types (``series_id`` characters 12-13) of the observations it is built from."""
    periods: str
    """The DuckDB predicate on ``period`` of the observations it is built from."""
    bands: tuple[str, ...]
    """The DuckDB predicates on ``year`` its observations are read and merged in, one at a time,
    covering every year once, so that no row (and no group a check reads) spans two."""
    group: tuple[str, ...]
    """The observation columns one of its rows merges on: its key, before ``date`` is parsed."""
    measures: Mapping[str, pl.Expr]
    """Measure column, in column order -> an observation's ``value`` where the observation is of
    that measure, else null: the ``max`` over a row's observations is the measure."""
    flags: Mapping[str, pl.Expr]
    """Flag column -> whether an observation sets it: the ``max`` over a row's is the flag."""

    @property
    def where(self) -> str:
        """The DuckDB predicate of the observations it is built from, in every band."""
        types: str = ", ".join(f"'{t}'" for t in self.data_types)
        return f"substr(series_id, 12, 2) in ({types}) and {self.periods}"


CES_TABLES: Final[Mapping[CesTable, CesDataTable]] = {
    "ces.monthly": CesDataTable(
        name=table("data", "bls.ces", "monthly"),
        schema=nw.Schema(
            {
                "year": nw.Int16(),
                "date": nw.Date(),
                **_INDUSTRY,
                "seasonally_adjusted": nw.Boolean(),
                **_MEASURES,
                "preliminary": nw.Boolean(),
                **LINEAGE_COLUMNS,
            }
        ),
        key=("date", "industry_code", "seasonally_adjusted"),
        nullable=_NULLABLE,
        data_types=tuple(CES_MEASURES.values()),
        periods="period <> 'M13'",
        # one read of its 8,069,884 observations peaked at 4.0 GB RSS, these four at 2.2 GB
        bands=(
            "year < 1990",
            "year between 1990 and 2005",
            "year between 2006 and 2015",
            "year >= 2016",
        ),
        group=("year", "period", "industry_code", "seasonally_adjusted"),
        measures=_PER_TYPE,
        flags={"preliminary": _FOOTNOTE_P},
    ),
    "ces.annual": CesDataTable(
        name=table("data", "bls.ces", "annual"),
        schema=nw.Schema(
            {
                "year": nw.Int16(),
                **_INDUSTRY,
                "seasonally_adjusted": nw.Boolean(),
                **_MEASURES,
                "real_earnings_omit_october": nw.Boolean(),
                **LINEAGE_COLUMNS,
            }
        ),
        key=("year", "industry_code"),
        nullable=_NULLABLE,
        data_types=tuple(CES_MEASURES.values()),
        periods="period = 'M13'",
        bands=("true",),
        # period is always M13 and seasonally_adjusted false (annual_unadjusted)
        group=("year", "period", "industry_code", "seasonally_adjusted"),
        measures=_PER_TYPE,
        flags={
            "real_earnings_omit_october": _FOOTNOTE_B
            & pl.col("data_type_code").is_in(CES_REAL_EARNINGS)
        },
    ),
    "ces.diffusion": CesDataTable(
        name=table("data", "bls.ces", "diffusion"),
        schema=nw.Schema(
            {
                "year": nw.Int16(),
                "date": nw.Date(),
                "industry_code": nw.String(),
                "industry_name": nw.String(),
                **dict.fromkeys(CES_DIFFUSION, nw.Float64()),
                "preliminary": nw.Boolean(),
                **LINEAGE_COLUMNS,
            }
        ),
        key=("date", "industry_code"),
        nullable=frozenset(),
        data_types=tuple(code for code, _ in CES_DIFFUSION.values()),
        periods="true",  # monthly only: an M13 would fail the date parse
        bands=("true",),
        group=("year", "period", "industry_code"),
        measures={
            m: pl.when((pl.col("data_type_code") == c) & (pl.col("seasonal") == s)).then(
                pl.col("value")
            )
            for m, (c, s) in CES_DIFFUSION.items()
        },
        flags={"preliminary": _FOOTNOTE_P},
    ),
    "ces.collection_rates": CesDataTable(
        name=table("data", "bls.ces", "collection_rates"),
        schema=nw.Schema(
            {
                "year": nw.Int16(),
                "date": nw.Date(),
                **dict.fromkeys(CES_RATES, nw.Float64()),
                **LINEAGE_COLUMNS,
            }
        ),
        key=("date",),
        nullable=frozenset(CES_RATES),
        data_types=tuple(series[-2:] for series in CES_RATES.values()),
        periods="period <> 'M13'",  # their annual averages stay in raw
        bands=("true",),
        group=("year", "period"),
        measures={
            m: pl.when(pl.col("series_id") == s).then(pl.col("value")) for m, s in CES_RATES.items()
        },
        flags={},
    ),
}
"""In build order. V12 declares each again, in SQL: ``verified`` refuses a build if they differ."""


def _observations(
    con: duckdb.DuckDBPyConnection, table: CesTable, band: str, version: int
) -> pl.LazyFrame:
    """The ``data_0_allcesseries`` rows of ``band`` ``table`` is built from, codes as columns.

    DuckDB reads the rows of ``table``'s data types and periods in the years of ``band`` (one of
    its ``bands``) at lake snapshot ``version`` when this is called. Added from
    ``series_id``: ``seasonal`` (``S`` / ``U``), ``seasonally_adjusted`` (null for any other
    code, for ``labels_found``), ``industry_code`` and ``data_type_code``.
    """
    series_id: pl.Expr = pl.col("series_id")
    seasonal: pl.Expr = series_id.str.slice(2, 1)
    return read(
        con,
        CES_FILES["ce.data.0.AllCESSeries"],
        columns=["series_id", "year", "period", "value", "footnote_codes", *LINEAGE],
        where=f"{CES_TABLES[table].where} and {band}",
        version=version,
    ).with_columns(
        seasonal=seasonal,
        # no otherwise: an unknown seasonal code stays null for labels_found to report
        seasonally_adjusted=pl.when(seasonal == "S")
        .then(pl.lit(value=True))
        .when(seasonal == "U")
        .then(pl.lit(value=False)),
        industry_code=series_id.str.slice(3, 8),
        data_type_code=series_id.str.slice(11, 2),
    )


def _industries(con: duckdb.DuckDBPyConnection, version: int) -> pl.LazyFrame:
    """``ce.industry`` at snapshot ``version`` as the seven ``_INDUSTRY`` columns, one row each.

    ``supersector_industry_code`` / ``supersector_industry_name`` are the last ``display_level`` 2
    row at or before the industry in ``sort_sequence`` (its level-2 parent, itself on a level-2
    row), null on levels 0-1. ``naics_code`` is BLS's ``naics_code`` in the OEWS workbook form
    where it is one code: a 2-digit code as written, a 3- to 6-digit one right-padded with ``0`` to
    6 characters, the three sectors that span several as ``31-33``; null for a list
    (``3361,2,3``), a ``part`` code or ``-``. ``naics_text`` is BLS's text, null for ``-``.
    """
    code: pl.Expr = pl.col("industry_code")
    level: pl.Expr = pl.col("display_level")
    text: pl.Expr = pl.col("naics_code")
    # manufacturing, retail trade, transportation and warehousing: BLS prints "-" for them
    sectors: dict[str, str] = {"30000000": "31-33", "42000000": "44-45", "43000000": "48-49"}
    return (
        read(
            con,
            CES_FILES["ce.industry"],
            columns=[
                "industry_code",
                "industry_name",
                "display_level",
                "naics_code",
                "sort_sequence",
            ],
            version=version,
        )
        .sort("sort_sequence")
        .select(
            "industry_code",
            "industry_name",
            "display_level",
            supersector_industry_code=pl.when(level >= 2).then(
                pl.when(level == 2).then(code).forward_fill()
            ),
            supersector_industry_name=pl.when(level >= 2).then(
                pl.when(level == 2).then(pl.col("industry_name")).forward_fill()
            ),
            naics_code=pl.when(code.is_in(list(sectors)))
            .then(code.replace_strict(sectors, default=None, return_dtype=pl.String))
            .when(text.str.contains(r"^[0-9]{2}$"))
            .then(text)
            .when(text.str.contains(r"^[0-9]{3,6}$"))
            .then(text.str.pad_end(6, "0")),
            naics_text=pl.when(text != "-").then(text),
        )
    )


def build_ces(con: duckdb.DuckDBPyConnection, table: CesTable, version: int) -> pl.LazyFrame:
    """The rows of ``table``, lazily: its observations pivoted to one column per measure, labelled.

    One row per ``group`` of observations (in ``ces.monthly`` and ``ces.annual``
    one per raw ``(seasonal, industry, year, period)``), each measure the ``value`` of its data
    type (and, in ``ces.diffusion``, seasonal code; in ``ces.collection_rates``, series) or null:
    each observation is spread to its measure's column, null in the others, and the ``max`` of
    each column over the row picks the one observation; were there ever two,
    ``values_reconcile`` fails rather than one being dropped. The observations are read and
    merged one of the table's ``bands`` at a time, when this is called; what is returned is lazy
    over the merged rows (808,868 x 35 for ``ces.monthly``, 205 MB). Counts are
    ``round(value * 1000)``; ``date`` is the first of the month ``period`` names (a period that is
    not a month fails when the frame is collected); ``preliminary`` is footnote ``P`` on any of
    the row's observations, ``real_earnings_omit_october`` footnote ``B`` on any of its
    real-earnings ones (``flags``); the lineage columns are the max over the row's observations.
    Labels are left-joined from ``_industries``, so an unknown industry keeps its row with null
    labels for ``labels_found``.
    """
    target: CesDataTable = CES_TABLES[table]
    rows: pl.LazyFrame = (
        pl.concat(
            [  # each band merged and collected before the next is read
                _observations(con, table, band, version)
                .select(*target.group, *LINEAGE, **target.flags, **target.measures)
                .group_by(target.group)
                .max()
                .collect()
                for band in target.bands
            ]
        )
        .lazy()
        .with_columns(
            # thousands to whole units; value * 1000 is integral only to within float error
            **{
                c: pl.col(c).mul(1000).round().cast(pl.Int64)
                for c in CES_COUNTS
                if c in target.measures
            }
        )
    )
    dated: pl.LazyFrame = (
        rows
        if table == "ces.annual"
        else rows.with_columns(
            # the first of the month: 2026, M10 -> 2026-10-01; M13 or S01 does not parse
            date=pl.concat_str(pl.col("year").cast(pl.String), pl.col("period")).str.to_date(
                "%YM%m"
            )
        )
    )
    labelled: pl.LazyFrame = (
        dated.join(_industries(con, version), on="industry_code", how="left")
        if "industry_code" in target.group
        else dated
    )
    return labelled.select(target.schema.names()).sort(target.key)


def ces_checks(
    con: duckdb.DuckDBPyConnection, table: CesTable, built: pl.DataFrame, version: int
) -> None:
    """Assert the invariants ``built``, read at lake snapshot ``version``, must hold for ``table``.

    ``AssertionError`` names the first invariant broken with up to five offending rows:
    ``unique_key``, ``fixed_adjustment``, ``known_data_types``, ``labels_found`` (only
    its ``nullable`` columns are null), ``supersector_parent``, ``naics_code_unique``,
    ``effective_matches_period``, ``values_reconcile`` (per year, the non-null measure cells are
    the non-null raw values of the table's data types and periods), ``counts_whole``,
    ``one_vintage`` (``built`` and raw hold one upload stamp), ``annual_unadjusted``,
    ``footnote_b_scoped`` and ``preliminary_whole_row``, each on the tables
    ``docs/knowledge-base/bls/ces/clean_tables.md`` lists. Raw is read at ``version``, the
    snapshot ``built`` was read at. ``known_data_types`` and the raw side of ``values_reconcile``
    read only the columns they count, in one read each, not the build's bands, so a year a band
    misses fails. ``fixed_adjustment`` and the checks from ``counts_whole`` on read the table's
    observations again band by band, each reduced to its offending rows (to its
    upload stamps for ``one_vintage``) before the next is read; no group they are checked on spans
    two bands, as each holds ``year``. ``fixed_adjustment`` runs early, as a stray series would
    otherwise fail ``values_reconcile`` first, which names it less clearly.
    """
    declared: CesDataTable = CES_TABLES[table]
    lf: pl.LazyFrame = built.lazy()
    required: list[str] = [c for c in declared.schema if c not in declared.nullable]
    bands: list[dict[str, pl.DataFrame]] = []
    for band in declared.bands:
        observed: pl.LazyFrame = _observations(con, table, band, version)
        reduced: dict[str, pl.LazyFrame] = {
            "one_vintage": observed.select(AS_AT_DATE, SOURCED_AT).unique()
        }
        if table == "ces.diffusion":
            reduced["fixed_adjustment"] = observed.filter(
                pl.any_horizontal(
                    (pl.col("data_type_code") == c) & (pl.col("seasonal") != s)
                    for c, s in CES_DIFFUSION.values()
                )
            ).select("series_id", "year", "period")
        if table == "ces.collection_rates":
            reduced["fixed_adjustment"] = observed.filter(
                ~pl.col("series_id").is_in(list(CES_RATES.values()))
            ).select("series_id", "year", "period")
        if table in ("ces.monthly", "ces.annual"):
            thousands: pl.Expr = pl.col("value") * 1000
            reduced["counts_whole"] = observed.filter(
                pl.col("data_type_code").is_in([CES_MEASURES[c] for c in CES_COUNTS]),
                (thousands - thousands.round()).abs() > 1e-3,  # float error is under 1e-4 at 2e11
            ).select("year", "period", "industry_code", "data_type_code", "value")
        if table == "ces.annual":
            reduced["annual_unadjusted"] = observed.filter(pl.col("seasonal") != "U").select(
                "year", "industry_code", "data_type_code", "seasonal"
            )
            reduced["footnote_b_scoped"] = (
                observed.filter(pl.col("data_type_code").is_in(CES_REAL_EARNINGS))
                .group_by("year", "industry_code")
                .agg(some=_FOOTNOTE_B.any(), every=_FOOTNOTE_B.all())
                .filter(pl.col("some") != pl.col("every"))
                .select(
                    "year",
                    "industry_code",
                    problem=pl.lit("B on some of the row's real-earnings averages"),
                )
            )
        if table in ("ces.monthly", "ces.diffusion"):
            reduced["preliminary_whole_row"] = (
                observed.group_by(declared.group)
                .agg(some=_FOOTNOTE_P.any(), every=_FOOTNOTE_P.all())
                .filter(pl.col("some") != pl.col("every"))
            )
        bands.append(dict(zip(reduced, pl.collect_all(reduced.values()), strict=True)))
    raw: dict[str, pl.LazyFrame] = {
        check: pl.concat([band[check] for band in bands]).lazy() for check in bands[0]
    }
    unique_key(
        declared.name,
        declared.key,
        lf,
        " (a duplicate key in ce.industry, or two bands sharing a year, repeats rows)",
    )
    if table == "ces.diffusion":
        refuse(
            declared.name,
            "fixed_adjustment",
            "the 1-, 3- and 6-month diffusion indexes (21-23) are published seasonally adjusted "
            "only and the 12-month one (24) not adjusted only: the table has no adjustment "
            "column for another series to land in.",
            raw["fixed_adjustment"].sort("series_id", "year", "period"),
        )
    if table == "ces.collection_rates":
        refuse(
            declared.name,
            "fixed_adjustment",
            f"the collection and response rates are published only as {sorted(CES_RATES.values())}"
            ": the table has no industry or adjustment column for another series to land in.",
            raw["fixed_adjustment"].sort("series_id", "year", "period"),
        )
    known: list[str] = sorted(
        {
            *CES_MEASURES.values(),
            *(code for code, _ in CES_DIFFUSION.values()),
            *(series[-2:] for series in CES_RATES.values()),
            # in no table: quarterly averages, 3-month average change (recompute from ces.monthly)
            *("19", "20", "25", "26", "36", "37"),
        }
    )
    refuse(
        declared.name,
        "known_data_types",
        f"raw.bls.ces holds only the data types {known}: a new one would reach no table.",
        read(  # every observation of an unknown type, of any table's or none
            con,
            CES_FILES["ce.data.0.AllCESSeries"],
            columns=["series_id"],
            where=f"substr(series_id, 12, 2) not in ({str(known)[1:-1]})",
            version=version,
        )
        .group_by(data_type_code=pl.col("series_id").str.slice(11, 2))
        .agg(observations=pl.len(), series=pl.col("series_id").unique().sort().head(3))
        .sort("data_type_code"),
    )
    refuse(
        declared.name,
        "labels_found",
        f"only {sorted(declared.nullable)} are null (an industry missing from ce.industry, a "
        "seasonal code that is neither S nor U, or a row without its employment or a diffusion "
        "span leaves a required column null).",
        lf.filter(pl.any_horizontal(pl.col(required).is_null())).select(required),
    )
    if table in ("ces.monthly", "ces.annual"):
        # they add up to total nonfarm; one that BLS adds fails the check until it is here
        supersectors: list[str] = [
            *("10000000", "20000000", "30000000", "40000000", "50000000", "55000000"),
            *("60000000", "65000000", "70000000", "80000000", "90000000"),
        ]
        level: pl.Expr = pl.col("display_level")
        parent: pl.Expr = pl.col("supersector_industry_code")
        prefix: pl.Expr = pl.col("industry_code").str.slice(0, 2)
        refuse(
            declared.name,
            "supersector_parent",
            f"supersector_industry_code is one of {supersectors} on every row at "
            "display_level 2-7, the one whose code prefix the industry's has (30000000 takes "
            "30-32, 40000000 40-44, every other its own), and null, with its name, on levels 0-1 "
            "(a new level-2 row or a re-sorted ce.industry).",
            lf.filter(
                pl.when(level >= 2)
                .then(
                    ~parent.is_in(supersectors).fill_null(value=False)
                    | parent.ne_missing(
                        pl.when(prefix.is_in(["30", "31", "32"]))
                        .then(pl.lit("30000000"))
                        .when(prefix.is_in(["40", "41", "42", "43", "44"]))
                        .then(pl.lit("40000000"))
                        .otherwise(prefix + "000000")
                    )
                )
                .otherwise(parent.is_not_null())
                | (parent.is_null() != pl.col("supersector_industry_name").is_null())
            )
            .select(
                *declared.key,
                "display_level",
                "supersector_industry_code",
                "supersector_industry_name",
            )
            .sort(declared.key),
        )
        refuse(
            declared.name,
            "naics_code_unique",
            "at most one industry_code per non-null naics_code, so a join to OEWS or QCEW on it "
            "cannot fan out.",
            lf.filter(pl.col("naics_code").is_not_null())
            .group_by("naics_code")
            .agg(industries=pl.col("industry_code").unique().sort())
            .filter(pl.col("industries").list.len() > 1)
            .sort("naics_code"),
        )
    refuse(
        declared.name,
        "effective_matches_period",
        f"{EFFECTIVE_DATE} is the first of the month after the row's reference month (January 1 "
        "of the next year for an annual average): the month BLS schedules its first release in.",
        lf.filter(
            pl.col(EFFECTIVE_DATE)
            != (
                pl.date(pl.col("year").cast(pl.Int32) + 1, 1, 1)
                if table == "ces.annual"
                else pl.col("date").dt.offset_by("1mo")
            )
        )
        .select(*declared.key, EFFECTIVE_DATE)
        .sort(declared.key),
    )
    refuse(
        declared.name,
        "values_reconcile",
        "each year holds as many measure values as raw.bls.ces publishes for the table's data "
        "types and periods (fewer: two observations of one cell, or one under a series or "
        "seasonal code the table does not take).",
        lf.group_by("year")
        .agg(built=pl.sum_horizontal(pl.col(*declared.measures).count()))
        .join(
            read(  # unbanded: a year no band reads is still counted here
                con,
                CES_FILES["ce.data.0.AllCESSeries"],
                columns=["year", "value"],
                where=declared.where,
                version=version,
            )
            .group_by("year")
            .agg(published=pl.col("value").count()),
            on="year",
            how="full",
            coalesce=True,
        )
        .with_columns(pl.col("built", "published").fill_null(0))
        .filter(pl.col("built") != pl.col("published"))
        .sort("year"),
    )
    if table in ("ces.monthly", "ces.annual"):
        refuse(
            declared.name,
            "counts_whole",
            "every value BLS publishes in thousands is a whole number of jobs, hours or dollars, "
            "so storing it as a bigint loses nothing.",
            raw["counts_whole"].sort("year", "period", "industry_code", "data_type_code"),
        )
    refuse(
        declared.name,
        "one_vintage",
        "every observation, raw and built, is from one upload of ce.data.0.AllCESSeries (BLS "
        "restates every series at each upload, so two would mix revisions within a series).",
        pl.concat([raw["one_vintage"], lf.select(AS_AT_DATE, SOURCED_AT)])
        .unique()
        .filter(pl.len() > 1)
        .sort(AS_AT_DATE, SOURCED_AT),
    )
    if table == "ces.annual":
        refuse(
            declared.name,
            "annual_unadjusted",
            "BLS publishes annual averages only of series that are not seasonally adjusted, "
            "which is what seasonally_adjusted = false on every row says.",
            raw["annual_unadjusted"].sort("year", "industry_code", "data_type_code"),
        )
        refuse(
            declared.name,
            "footnote_b_scoped",
            "footnote B is only on annual averages (M13) of the real-earnings data types 12, 13, "
            "31 and 32, and on all or none of a row's such observations, so "
            "real_earnings_omit_october describes exactly the row's real-earnings columns.",
            pl.concat(
                [
                    read(  # every period and data type: B where the table does not look
                        con,
                        CES_FILES["ce.data.0.AllCESSeries"],
                        columns=["series_id", "year", "period", "footnote_codes"],
                        where="footnote_codes like '%B%'",
                        version=version,
                    )
                    .filter(
                        _FOOTNOTE_B,
                        (pl.col("period") != "M13")
                        | ~pl.col("series_id").str.slice(11, 2).is_in(CES_REAL_EARNINGS),
                    )
                    .select(
                        "year",
                        industry_code=pl.col("series_id").str.slice(3, 8),
                        problem=pl.format("B on {} {}", "series_id", "period"),
                    ),
                    raw["footnote_b_scoped"],
                ]
            ).sort("year", "industry_code"),
        )
    if table in ("ces.monthly", "ces.diffusion"):
        refuse(
            declared.name,
            "preliminary_whole_row",
            "footnote P is on all or none of a row's observations, so preliminary describes the "
            "whole row.",
            raw["preliminary_whole_row"].sort(declared.group),
        )


def write_ces(con: duckdb.DuckDBPyConnection, table: CesTable) -> int:
    """Build ``table``, check it, then replace every row of it, all of one lake snapshot.

    Returns the rows written.
    The whole table in one transaction, not ``write_oews``'s years, because each BLS upload
    restates every series: rows kept from an earlier build would mix vintages. A failure keeps the
    previous rows. ``AssertionError`` is a failed ``ces_checks`` invariant, ``ValueError`` a
    drifted schema or an empty build, ``pl.exceptions.InvalidOperationError`` a period that is not
    a month.
    """
    verified(con, CES_TABLES[table])  # the migration is applied and agrees with schema: before work
    version: int = snapshot(con)  # one for every read: a landing meanwhile cannot mix two uploads
    staged: pl.DataFrame = build_ces(con, table, version).collect()
    ces_checks(con, table, staged, version)
    return replace(con, CES_TABLES[table], staged)
