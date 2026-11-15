"""The national CES tables of ``lake.data.bls.ces``: schemas, lazy polars builds, checks, writes.

Four tables, each one question, all built from ``lake.raw.bls.ces.data_0_allcesseries`` and
labelled from ``ce.industry``: ``ces.monthly`` (an industry's jobs, hours and earnings, month by
month, both adjustments), ``ces.annual`` (BLS's annual averages), ``ces.diffusion`` (how
broad-based job growth is) and ``ces.collection_rates`` (how complete the sample behind a month
was). Each BLS upload restates every series, so every table is replaced whole from one vintage.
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
from typing import Final, Literal, NamedTuple

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._polars import read, replace, snapshot, verified
from dd_clean.bls._oews import DataTable, Table, _refuse
from dd_scrape.bls import CE, LINEAGE_SCHEMA, bls_table, file_schema
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, table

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
"""A BLS CES national file ``dd-scrape bls fetch`` lands by default, one ``lake.raw.bls.ces``
table each. The other 54 ``ce.data.*`` files are not: each is a subset of
``ce.data.0.AllCESSeries``."""
type CesTable = Literal["ces.monthly", "ces.annual", "ces.diffusion", "ces.collection_rates"]
"""A CES table of ``lake.data.bls``, as ``dd-clean bls build`` names it."""
type _RawCheck = Literal[
    "fixed_adjustment",
    "counts_whole",
    "one_vintage",
    "annual_unadjusted",
    "footnote_b_scoped",
    "preliminary_whole_row",
]
"""A ``ces_checks`` check that reads the table's raw observations band by band (``_Source``)."""
CES_FILES: Final[Mapping[CesFile, Table]] = {
    name: Table(
        bls_table(name),
        nw.Schema(
            {  # the file's dd_scrape schema, then the lineage columns
                **nw.Schema.from_polars(file_schema(CE, name)),
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    )
    for name in (
        "ce.datatype",
        "ce.footnote",
        "ce.industry",
        "ce.period",
        "ce.seasonal",
        "ce.supersector",
        "ce.series",
        "ce.data.0.AllCESSeries",
    )
}
"""Every ``CesFile``, in fetch order -> its ``lake.raw.bls.ces`` table, as ``dd-clean bls
describe`` scans it."""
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
"""Measure column -> its CES ``data_type_code``, in column order: the 27 data types that are a
monthly measure of one industry, in ``ces.monthly`` and ``ces.annual``. Null is "BLS published
none". Of the other 14, ``CES_DIFFUSION`` and ``CES_RATES`` have tables of their own; the
quarterly averages and the 3-month average change (``CES_RAW_ONLY``) recompute exactly from
``ces.monthly`` and stay in ``raw.bls.ces``."""
CES_RAW_ONLY: Final[frozenset[str]] = frozenset({"19", "20", "25", "26", "36", "37"})
"""The data types no table takes: the quarterly averages (19, 20, 25, 36, 37) and the 3-month
average change in employment (26), which recompute from ``ces.monthly``. With ``CES_MEASURES``,
``CES_DIFFUSION`` and ``CES_RATES``, every data type ``data_0_allcesseries`` may hold
(``known_data_types``)."""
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
"""The ``CES_MEASURES`` BLS publishes in thousands (of jobs, hours, dollars). They are stored
whole, ``round(value * 1000)`` as ``Int64``, which is exact: no value has more than one decimal
(``counts_whole``). Every other measure is ``Float64`` as published."""
CES_REAL_EARNINGS: Final[frozenset[str]] = frozenset({"12", "13", "31", "32"})
"""The data types of the four real-earnings measures: what footnote ``B`` may mark, and what
``ces.annual.real_earnings_omit_october`` describes."""
CES_DIFFUSION: Final[Mapping[str, tuple[str, Literal["S", "U"]]]] = {
    "diffusion_index_1_month": ("21", "S"),
    "diffusion_index_3_month": ("22", "S"),
    "diffusion_index_6_month": ("23", "S"),
    "diffusion_index_12_month": ("24", "U"),
}
"""``ces.diffusion`` column -> its data type and the one seasonal code BLS publishes it under."""
CES_RATES: Final[Mapping[str, str]] = {
    "collection_rate_first_closing_pct": "CEU00000000C1",
    "collection_rate_second_closing_pct": "CEU00000000C2",
    "collection_rate_third_closing_pct": "CEU00000000C3",
    "private_response_rate_third_closing_pct": "CEU05000000RR",
}
"""``ces.collection_rates`` column -> the one series it is read from: the rates describe the
survey, not the industry they are filed under, so the table has no industry."""
CES_SUPERSECTORS: Final[frozenset[str]] = frozenset(
    {
        *("10000000", "20000000", "30000000", "40000000", "50000000", "55000000"),
        *("60000000", "65000000", "70000000", "80000000", "90000000"),
    }
)
"""The industry codes of the 11 supersectors, ``ce.industry``'s ``display_level`` 2 rows, which
add up to total nonfarm: every ``supersector_industry_code`` is one. A new level-2 row fails
``supersector_parent`` until it is added here."""
_NAICS_SECTORS: Final[Mapping[str, str]] = {
    "30000000": "31-33",  # manufacturing
    "42000000": "44-45",  # retail trade
    "43000000": "48-49",  # transportation and warehousing
}
"""``industry_code`` -> ``naics_code`` of the three CES industries that are a NAICS sector spanning
several 2-digit codes, for which BLS prints ``-``."""
_INDUSTRY: Final[Mapping[str, pl.DataType]] = {
    "industry_code": pl.String(),
    "industry_name": pl.String(),
    "display_level": pl.Int8(),
    "supersector_industry_code": pl.String(),
    "supersector_industry_name": pl.String(),
    "naics_code": pl.String(),
    "naics_text": pl.String(),
}
"""The industry columns of ``ces.monthly`` and ``ces.annual``, after their period."""
_MEASURES: Final[Mapping[str, pl.DataType]] = {
    measure: pl.Int64() if measure in CES_COUNTS else pl.Float64() for measure in CES_MEASURES
}
"""Every ``CES_MEASURES`` column with its dtype, in column order."""
CES_TABLES: Final[Mapping[CesTable, DataTable]] = {
    "ces.monthly": DataTable(
        table("data", "bls.ces", "monthly"),
        pl.Schema(
            {
                "year": pl.Int16(),
                "date": pl.Date(),
                **_INDUSTRY,
                "seasonally_adjusted": pl.Boolean(),
                **_MEASURES,
                "preliminary": pl.Boolean(),
                **LINEAGE_SCHEMA,
            }
        ),
        ("date", "industry_code", "seasonally_adjusted"),
    ),
    "ces.annual": DataTable(
        table("data", "bls.ces", "annual"),
        pl.Schema(
            {
                "year": pl.Int16(),
                **_INDUSTRY,
                "seasonally_adjusted": pl.Boolean(),
                **_MEASURES,
                "real_earnings_omit_october": pl.Boolean(),
                **LINEAGE_SCHEMA,
            }
        ),
        ("year", "industry_code"),
    ),
    "ces.diffusion": DataTable(
        table("data", "bls.ces", "diffusion"),
        pl.Schema(
            {
                "year": pl.Int16(),
                "date": pl.Date(),
                "industry_code": pl.String(),
                "industry_name": pl.String(),
                **dict.fromkeys(CES_DIFFUSION, pl.Float64()),
                "preliminary": pl.Boolean(),
                **LINEAGE_SCHEMA,
            }
        ),
        ("date", "industry_code"),
    ),
    "ces.collection_rates": DataTable(
        table("data", "bls.ces", "collection_rates"),
        pl.Schema(
            {
                "year": pl.Int16(),
                "date": pl.Date(),
                **dict.fromkeys(CES_RATES, pl.Float64()),
                **LINEAGE_SCHEMA,
            }
        ),
        ("date",),
    ),
}
"""Every ``CesTable``, in build order -> its ``lake.data.bls.ces`` table, which
``incubator/V12__data_bls_ces_by_question.sql`` must also declare (NOT NULL on all but
``CES_NULLABLE``)."""
CES_NULLABLE: Final[Mapping[CesTable, frozenset[str]]] = {
    "ces.monthly": frozenset(
        {
            *CES_MEASURES,
            *("supersector_industry_code", "supersector_industry_name", "naics_code", "naics_text"),
        }
        - {"employment"}
    ),
    "ces.annual": frozenset(
        {
            *CES_MEASURES,
            *("supersector_industry_code", "supersector_industry_name", "naics_code", "naics_text"),
        }
        - {"employment"}
    ),
    "ces.diffusion": frozenset(),
    "ces.collection_rates": frozenset(CES_RATES),
}
"""Table -> its only nullable columns: a measure BLS did not publish (never ``employment`` or a
diffusion span, which BLS has published for every row it published anything for), the supersector
of the 5 industries at levels 0-1, which contain several, and the NAICS columns of an industry
that has no single NAICS code."""
_FOOTNOTE_B: Final = (
    pl.col("footnote_codes").str.split(",").list.contains("B").fill_null(value=False)
)
"""True when an observation's comma-separated ``footnote_codes`` hold ``B`` (a real-earnings
annual average that omits October 2025); never null."""
_FOOTNOTE_P: Final = (
    pl.col("footnote_codes").str.split(",").list.contains("P").fill_null(value=False)
)
"""True when an observation's ``footnote_codes`` hold ``P`` (preliminary); never null."""


class _Source(NamedTuple):
    """How a ``CesTable`` is read from ``data_0_allcesseries`` and merged into its rows."""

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


_PER_TYPE: Final[Mapping[str, pl.Expr]] = {
    m: pl.when(pl.col("data_type_code") == c).then(pl.col("value")) for m, c in CES_MEASURES.items()
}
"""Every ``CES_MEASURES`` column -> the observation's ``value`` where it is of that data type."""
_SOURCES: Final[Mapping[CesTable, _Source]] = {
    "ces.monthly": _Source(
        tuple(CES_MEASURES.values()),
        "period <> 'M13'",
        (
            "year < 1990",
            "year between 1990 and 2005",
            "year between 2006 and 2015",
            "year >= 2016",
        ),
        ("year", "period", "industry_code", "seasonally_adjusted"),
        _PER_TYPE,
        {"preliminary": _FOOTNOTE_P},
    ),
    "ces.annual": _Source(
        tuple(CES_MEASURES.values()),
        "period = 'M13'",
        ("true",),
        # period is always M13 and seasonally_adjusted false (annual_unadjusted)
        ("year", "period", "industry_code", "seasonally_adjusted"),
        _PER_TYPE,
        {
            "real_earnings_omit_october": _FOOTNOTE_B
            & pl.col("data_type_code").is_in(CES_REAL_EARNINGS)
        },
    ),
    "ces.diffusion": _Source(
        tuple(code for code, _ in CES_DIFFUSION.values()),
        "true",  # monthly only: an M13 would fail the date parse
        ("true",),
        ("year", "period", "industry_code"),
        {
            m: pl.when((pl.col("data_type_code") == c) & (pl.col("seasonal") == s)).then(
                pl.col("value")
            )
            for m, (c, s) in CES_DIFFUSION.items()
        },
        {"preliminary": _FOOTNOTE_P},
    ),
    "ces.collection_rates": _Source(
        tuple(series[-2:] for series in CES_RATES.values()),
        "period <> 'M13'",  # their annual averages stay in raw
        ("true",),
        ("year", "period"),
        {m: pl.when(pl.col("series_id") == s).then(pl.col("value")) for m, s in CES_RATES.items()},
        {},
    ),
}
"""Every ``CesTable`` -> how it is read and merged. Only ``ces.monthly`` is read in year bands:
its 8,069,884 observations are read as 356,802 / 2,247,888 / 2,622,264 / 2,842,930 rows, the
last band, open-ended, growing by about 290,000 a year. Measured (2026-11-15, ``dd-clean bls
build ces.monthly``, checks included, ``/usr/bin/time -v``): one read peaked at 4.0 GB RSS, the
four bands at 2.2 GB. The other tables read at most 323,713 rows and are read whole: four reads
of them cost 45 MB more than one."""


def _raw(name: CesFile) -> tuple[str, pl.Schema]:
    """The lake table of the ``ce`` file ``name`` and its exact schema, as ``read`` takes them."""
    return bls_table(name), pl.Schema({**file_schema(CE, name), **LINEAGE_SCHEMA})


def _observations(
    con: duckdb.DuckDBPyConnection, table: CesTable, band: str, version: int
) -> pl.LazyFrame:
    """The ``data_0_allcesseries`` rows of ``band`` ``table`` is built from, codes as columns.

    DuckDB reads the rows of ``table``'s data types and periods (``_SOURCES``) in the years of
    ``band`` (one of its ``bands``) at lake snapshot ``version`` when this is called. Added from
    ``series_id``: ``seasonal`` (``S`` / ``U``), ``seasonally_adjusted`` (null for any other
    code, for ``labels_found``), ``industry_code`` and ``data_type_code``.
    """
    series_id: pl.Expr = pl.col("series_id")
    seasonal: pl.Expr = series_id.str.slice(2, 1)
    return read(
        con,
        *_raw("ce.data.0.AllCESSeries"),
        columns=["series_id", "year", "period", "value", "footnote_codes", *LINEAGE],
        where=f"{_SOURCES[table].where} and {band}",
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
    6 characters, the three multi-code sectors of ``_NAICS_SECTORS``; null for a list
    (``3361,2,3``), a ``part`` code or ``-``. ``naics_text`` is BLS's text, null for ``-``.
    """
    code: pl.Expr = pl.col("industry_code")
    level: pl.Expr = pl.col("display_level")
    text: pl.Expr = pl.col("naics_code")
    return (
        read(
            con,
            *_raw("ce.industry"),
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
            naics_code=pl.when(code.is_in(list(_NAICS_SECTORS)))
            .then(code.replace_strict(_NAICS_SECTORS, default=None, return_dtype=pl.String))
            .when(text.str.contains(r"^[0-9]{2}$"))
            .then(text)
            .when(text.str.contains(r"^[0-9]{3,6}$"))
            .then(text.str.pad_end(6, "0")),
            naics_text=pl.when(text != "-").then(text),
        )
    )


class CesBuild(NamedTuple):
    """What ``build_ces`` returns, ``write_ces`` takes: a ``CesTable``'s rows and their snapshot."""

    rows: pl.LazyFrame
    """The table's rows, lazily, with exactly its schema."""
    version: int
    """The lake snapshot every read of the build was of, which ``ces_checks`` reads raw at too."""


def build_ces(con: duckdb.DuckDBPyConnection, table: CesTable) -> CesBuild:
    """The rows of ``table``, lazily: its observations pivoted to one column per measure, labelled.

    Every read is of the lake's latest snapshot when this is called (``CesBuild.version``), so a
    fetch that another process commits meanwhile cannot mix two uploads into the rows.

    One row per ``group`` of observations (``_SOURCES``; in ``ces.monthly`` and ``ces.annual``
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
    source: _Source = _SOURCES[table]
    version: int = snapshot(con)
    rows: pl.LazyFrame = (
        pl.concat(
            [  # each band merged and collected before the next is read
                _observations(con, table, band, version)
                .select(*source.group, *LINEAGE, **source.flags, **source.measures)
                .group_by(source.group)
                .max()
                .collect()
                for band in source.bands
            ]
        )
        .lazy()
        .with_columns(
            # thousands to whole units; value * 1000 is integral only to within float error
            **{
                c: pl.col(c).mul(1000).round().cast(pl.Int64)
                for c in CES_COUNTS
                if c in source.measures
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
        if "industry_code" in source.group
        else dated
    )
    return CesBuild(
        labelled.select(CES_TABLES[table].schema.names()).sort(CES_TABLES[table].key), version
    )


def ces_checks(
    con: duckdb.DuckDBPyConnection, table: CesTable, built: pl.DataFrame, version: int
) -> None:
    """Assert the invariants ``built``, read at lake snapshot ``version``, must hold for ``table``.

    ``AssertionError`` names the first invariant broken with up to five offending rows:
    ``unique_key``, ``fixed_adjustment``, ``known_data_types``, ``labels_found`` (only
    ``CES_NULLABLE`` is null), ``supersector_parent``, ``naics_code_unique``,
    ``effective_matches_period``, ``values_reconcile`` (per year, the non-null measure cells are
    the non-null raw values of the table's data types and periods), ``counts_whole``,
    ``one_vintage`` (``built`` and raw hold one upload stamp), ``annual_unadjusted``,
    ``footnote_b_scoped`` and ``preliminary_whole_row``, each on the tables
    ``docs/knowledge-base/bls/ces/clean_tables.md`` lists. Raw is read at ``version``, the
    snapshot ``built`` was read at. ``known_data_types`` and the raw side of ``values_reconcile``
    read only the columns they count, in one read each, not the build's bands, so a year a band
    misses fails. ``fixed_adjustment`` and the checks from ``counts_whole`` on read the table's
    observations again band by band (``_SOURCES``), each reduced to its offending rows (to its
    upload stamps for ``one_vintage``) before the next is read; no group they are checked on spans
    two bands, as each holds ``year``. ``fixed_adjustment`` runs early, as a stray series would
    otherwise fail ``values_reconcile`` first, which names it less clearly. Being ``assert``s,
    they need a Python that is not run with ``-O``.
    """
    target, schema, key = CES_TABLES[table]
    lf: pl.LazyFrame = built.lazy()
    required: list[str] = [c for c in schema if c not in CES_NULLABLE[table]]
    source: _Source = _SOURCES[table]
    bands: list[dict[_RawCheck, pl.DataFrame]] = []
    for band in source.bands:
        observed: pl.LazyFrame = _observations(con, table, band, version)
        reduced: dict[_RawCheck, pl.LazyFrame] = {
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
                observed.group_by(source.group)
                .agg(some=_FOOTNOTE_P.any(), every=_FOOTNOTE_P.all())
                .filter(pl.col("some") != pl.col("every"))
            )
        bands.append(dict(zip(reduced, pl.collect_all(reduced.values()), strict=True)))
    raw: dict[_RawCheck, pl.LazyFrame] = {
        check: pl.concat([band[check] for band in bands]).lazy() for check in bands[0]
    }
    _refuse(
        target,
        "unique_key",
        f"one row per {key} (a duplicate key in ce.industry, or two bands sharing a year, repeats "
        "rows).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    if table == "ces.diffusion":
        _refuse(
            target,
            "fixed_adjustment",
            "the 1-, 3- and 6-month diffusion indexes (21-23) are published seasonally adjusted "
            "only and the 12-month one (24) not adjusted only: the table has no adjustment "
            "column for another series to land in.",
            raw["fixed_adjustment"].sort("series_id", "year", "period"),
        )
    if table == "ces.collection_rates":
        _refuse(
            target,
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
            *CES_RAW_ONLY,
        }
    )
    _refuse(
        target,
        "known_data_types",
        f"raw.bls.ces holds only the data types {known}: a new one would reach no table.",
        read(  # every observation of an unknown type, of any table's or none
            con,
            *_raw("ce.data.0.AllCESSeries"),
            columns=["series_id"],
            where=f"substr(series_id, 12, 2) not in ({str(known)[1:-1]})",
            version=version,
        )
        .group_by(data_type_code=pl.col("series_id").str.slice(11, 2))
        .agg(observations=pl.len(), series=pl.col("series_id").unique().sort().head(3))
        .sort("data_type_code"),
    )
    _refuse(
        target,
        "labels_found",
        f"only {sorted(CES_NULLABLE[table])} are null (an industry missing from ce.industry, a "
        "seasonal code that is neither S nor U, or a row without its employment or a diffusion "
        "span leaves a required column null).",
        lf.filter(pl.any_horizontal(pl.col(required).is_null())).select(required),
    )
    if table in ("ces.monthly", "ces.annual"):
        level: pl.Expr = pl.col("display_level")
        parent: pl.Expr = pl.col("supersector_industry_code")
        prefix: pl.Expr = pl.col("industry_code").str.slice(0, 2)
        _refuse(
            target,
            "supersector_parent",
            f"supersector_industry_code is one of {sorted(CES_SUPERSECTORS)} on every row at "
            "display_level 2-7, the one whose code prefix the industry's has (30000000 takes "
            "30-32, 40000000 40-44, every other its own), and null, with its name, on levels 0-1 "
            "(a new level-2 row or a re-sorted ce.industry).",
            lf.filter(
                pl.when(level >= 2)
                .then(
                    ~parent.is_in(CES_SUPERSECTORS).fill_null(value=False)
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
            .select(*key, "display_level", "supersector_industry_code", "supersector_industry_name")
            .sort(key),
        )
        _refuse(
            target,
            "naics_code_unique",
            "at most one industry_code per non-null naics_code, so a join to OEWS or QCEW on it "
            "cannot fan out.",
            lf.filter(pl.col("naics_code").is_not_null())
            .group_by("naics_code")
            .agg(industries=pl.col("industry_code").unique().sort())
            .filter(pl.col("industries").list.len() > 1)
            .sort("naics_code"),
        )
    _refuse(
        target,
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
        .select(*key, EFFECTIVE_DATE)
        .sort(key),
    )
    _refuse(
        target,
        "values_reconcile",
        "each year holds as many measure values as raw.bls.ces publishes for the table's data "
        "types and periods (fewer: two observations of one cell, or one under a series or "
        "seasonal code the table does not take).",
        lf.group_by("year")
        .agg(built=pl.sum_horizontal(pl.col(*source.measures).count()))
        .join(
            read(  # unbanded: a year no band reads is still counted here
                con,
                *_raw("ce.data.0.AllCESSeries"),
                columns=["year", "value"],
                where=source.where,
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
        _refuse(
            target,
            "counts_whole",
            "every value BLS publishes in thousands is a whole number of jobs, hours or dollars, "
            "so storing it as a bigint loses nothing.",
            raw["counts_whole"].sort("year", "period", "industry_code", "data_type_code"),
        )
    _refuse(
        target,
        "one_vintage",
        "every observation, raw and built, is from one upload of ce.data.0.AllCESSeries (BLS "
        "restates every series at each upload, so two would mix revisions within a series).",
        pl.concat([raw["one_vintage"], lf.select(AS_AT_DATE, SOURCED_AT)])
        .unique()
        .filter(pl.len() > 1)
        .sort(AS_AT_DATE, SOURCED_AT),
    )
    if table == "ces.annual":
        _refuse(
            target,
            "annual_unadjusted",
            "BLS publishes annual averages only of series that are not seasonally adjusted, "
            "which is what seasonally_adjusted = false on every row says.",
            raw["annual_unadjusted"].sort("year", "industry_code", "data_type_code"),
        )
        _refuse(
            target,
            "footnote_b_scoped",
            "footnote B is only on annual averages (M13) of the real-earnings data types 12, 13, "
            "31 and 32, and on all or none of a row's such observations, so "
            "real_earnings_omit_october describes exactly the row's real-earnings columns.",
            pl.concat(
                [
                    read(  # every period and data type: B where the table does not look
                        con,
                        *_raw("ce.data.0.AllCESSeries"),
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
        _refuse(
            target,
            "preliminary_whole_row",
            "footnote P is on all or none of a row's observations, so preliminary describes the "
            "whole row.",
            raw["preliminary_whole_row"].sort(source.group),
        )


def write_ces(con: duckdb.DuckDBPyConnection, table: CesTable, built: CesBuild) -> int:
    """Collect ``built`` once, check it at its snapshot, then replace every row of ``table``.

    Returns the rows written.
    The whole table in one transaction, not ``write_oews``'s years, because each BLS upload
    restates every series: rows kept from an earlier build would mix vintages. A failure keeps the
    previous rows. ``AssertionError`` is a failed ``ces_checks`` invariant, ``ValueError`` a
    drifted schema or an empty build, ``pl.exceptions.InvalidOperationError`` a period that is not
    a month.
    """
    target, schema, _ = CES_TABLES[table]
    verified(con, target, schema)  # the migration is applied and agrees with schema: before work
    if (got := built.rows.collect_schema()) != schema:
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = built.rows.collect()
    if staged.is_empty():
        raise ValueError(f"{target}: nothing to write, raw.bls.ces holds no observations for it")
    ces_checks(con, table, staged, built.version)
    return replace(con, target, schema, staged)
