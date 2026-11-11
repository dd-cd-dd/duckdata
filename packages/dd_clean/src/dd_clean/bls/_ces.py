"""The national CES tables of ``lake.data.bls.ces``: schemas, the lazy build, checks and write.

``ces.monthly`` is one row per month x industry x seasonal adjustment, ``ces.annual`` one per
year x industry: BLS's own annual averages, which the monthly rows cannot reproduce. What each
column means: ``docs/knowledge-base/bls/ces/ces_clean_data_dictionary.md``; why the tables look
this way: ``docs/knowledge-base/bls/ces/clean_tables.md``.
"""

from collections.abc import Mapping
from typing import Final, Literal

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, collect, scan
from dd_clean.bls._oews import Table
from dd_scrape.bls import CE, LINEAGE_SCHEMA, bls_table, file_schema
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, table, transaction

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
type CesTable = Literal["ces.monthly", "ces.annual"]
"""A CES table of ``lake.data.bls``, as ``dd-clean bls build`` names it."""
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
"""Every ``CesFile``, in fetch order -> its ``lake.raw.bls.ces`` table."""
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
monthly measure of one industry, in both tables. Null is "BLS published none". The other 14 stay
in ``raw.bls.ces``: quarterly averages (19, 20, 25, 36, 37), the 3-month average change (26),
diffusion indexes (21-24) and survey rates (C1-C3, RR)."""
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
whole, ``round(value * 1000)`` as ``Int64``, which is exact: no value has more than one decimal.
Every other measure is ``Float64`` as published."""
CES_NULLABLE: Final[frozenset[str]] = frozenset({*CES_MEASURES, "naics_code"} - {"employment"})
"""The only nullable columns of either table: a measure BLS did not publish, and the NAICS code of
an industry that has none (BLS prints ``-`` for 37 aggregates and government-by-ownership codes).
Not ``employment``: BLS has published it for every industry and period it published anything."""
_INDUSTRY: Final[Mapping[str, nw.dtypes.DType]] = {
    "industry_code": nw.String(),
    "industry_name": nw.String(),
    "industry_level": nw.Int8(),
    "supersector_code": nw.String(),
    "supersector_name": nw.String(),
    "naics_code": nw.String(),
}
"""The industry columns both tables hold, after their period."""
_MEASURES: Final[Mapping[str, nw.dtypes.DType]] = {
    measure: nw.Int64() if measure in CES_COUNTS else nw.Float64() for measure in CES_MEASURES
}
"""Every ``CES_MEASURES`` column with its dtype, in column order."""
CES_TABLES: Final[Mapping[CesTable, Table]] = {
    "ces.monthly": Table(
        table("data", "bls.ces", "monthly"),
        nw.Schema(
            {
                "year": nw.Int16(),
                "date": nw.Date(),
                **_INDUSTRY,
                "seasonally_adjusted": nw.Boolean(),
                **_MEASURES,
                "preliminary": nw.Boolean(),
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    ),
    "ces.annual": Table(
        table("data", "bls.ces", "annual"),
        nw.Schema(
            {
                "year": nw.Int16(),
                **_INDUSTRY,
                **_MEASURES,
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    ),
}
"""Every ``CesTable``, in build order -> its ``lake.data.bls.ces`` table, which
``incubator/V8__data_bls_ces.sql`` must also declare (NOT NULL on all but ``CES_NULLABLE``)."""
_KEYS: Final[Mapping[CesTable, tuple[str, ...]]] = {
    "ces.monthly": ("date", "industry_code", "seasonally_adjusted"),
    "ces.annual": ("year", "industry_code"),
}
"""The unique key of each table: its build sorts by it and, DuckLake having no UNIQUE,
``ces_checks`` asserts it. The sort clusters the written files by period; DuckLake's parallel
insert does not keep it as a row order."""


def _observations(con: duckdb.DuckDBPyConnection, table: CesTable) -> LakeFrame:
    """The ``ce.data.0.AllCESSeries`` rows ``table`` is built from, ``series_id`` codes as columns.

    A ``series_id`` is ``CE`` + seasonal (1) + industry (8) + data type (2), so an observation
    carries its own key and ``ce.series`` is never joined. Kept: the ``CES_MEASURES`` data types,
    of the months (``M01``-``M12``) for ``ces.monthly`` and of the annual average (``M13``) for
    ``ces.annual``.
    """
    series_id: nw.Expr = nw.col("series_id")
    seasonal: nw.Expr = series_id.str.slice(2, 1)
    return (
        scan(con, *CES_FILES["ce.data.0.AllCESSeries"])
        .select(
            "year",
            "period",
            "value",
            "footnote_codes",
            *LINEAGE,
            # No otherwise: an unknown seasonal code stays null for labels_found to report.
            seasonally_adjusted=nw.when(seasonal == "S")
            .then(nw.lit(value=True))
            .when(seasonal == "U")
            .then(nw.lit(value=False)),
            industry_code=series_id.str.slice(3, 8),
            data_type_code=series_id.str.slice(11, 2),
        )
        .filter(
            nw.col("data_type_code").is_in(CES_MEASURES.values()),
            nw.col("period") != "M13" if table == "ces.monthly" else nw.col("period") == "M13",
        )
    )


def build_ces(con: duckdb.DuckDBPyConnection, table: CesTable) -> LakeFrame:
    """The rows of ``table``, lazily: its observations pivoted to one column per measure, labelled.

    Labels are left-joined: a code missing from its mapping table keeps its row with a null label,
    which the ``labels_found`` check reports.
    """
    data_type: nw.Expr = nw.col("data_type_code")
    return (
        _observations(con, table)
        # Both tables group alike. In ces.annual period is always M13 and BLS averages only the
        # unadjusted series (the annual_unadjusted check), so the group is its key.
        .group_by("year", "period", "industry_code", "seasonally_adjusted")
        .agg(
            # one value per key (its month's release) and, given one_vintage, per table; the
            # latest run that downloaded any of the key's observations
            nw.col(*LINEAGE).max(),
            # observation footnote P; null-safe, as bool_or over only nulls is null
            preliminary=nw.col("footnote_codes")
            .str.contains("P", literal=True)
            .fill_null(value=False)
            .any(),
            **{  # a key has one observation per data type, so max picks it (or null); were there
                # ever two, the values_reconcile check fails rather than one being dropped
                measure: nw.when(data_type == code).then(nw.col("value")).max()
                for measure, code in CES_MEASURES.items()
            },
        )
        .with_columns(
            # thousands to whole units; value * 1000 is integral only to within float error
            (nw.col(*CES_COUNTS) * 1000).round().cast(nw.Int64()),
            supersector_code=nw.col("industry_code").str.slice(0, 2),
            **(
                {  # the first of the month: 2026, M10 -> 2026-10-01. A period that is not a
                    # month (S01, Q01) does not parse, so the build raises and nothing is written
                    "date": nw.concat_str(
                        nw.col("year").cast(nw.String()), nw.col("period")
                    ).str.to_date("%YM%m")
                }
                if table == "ces.monthly"
                else {}
            ),
        )
        .join(
            scan(con, *CES_FILES["ce.industry"]).select(
                "industry_code",
                "industry_name",
                industry_level=nw.col("display_level"),
                # BLS prints - for an industry with no NAICS code
                naics_code=nw.when(nw.col("naics_code") != "-").then(nw.col("naics_code")),
            ),
            on="industry_code",
            how="left",
        )
        .join(
            scan(con, *CES_FILES["ce.supersector"]).select("supersector_code", "supersector_name"),
            on="supersector_code",
            how="left",
        )
        .select(CES_TABLES[table].schema.names())
        .sort(*_KEYS[table])
    )


def ces_checks(con: duckdb.DuckDBPyConnection, table: CesTable, built: LakeFrame) -> None:
    """Assert the invariants ``built`` must hold to be written to ``table``, one query each.

    ``AssertionError`` names the first invariant broken (``unique_key``, ``labels_found``,
    ``values_reconcile``, ``effective_matches_period``, ``counts_whole``, ``one_vintage``,
    ``annual_unadjusted``) with up to five offending rows. The last three read the table's
    ``raw.bls.ces`` observations, not ``built``.
    Hand in a staged build, as ``write_ces`` does: over the lazy pipeline every query re-runs it.
    Being ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, schema = CES_TABLES[table]
    key: tuple[str, ...] = _KEYS[table]
    required: list[str] = [c for c in schema if c not in CES_NULLABLE]

    duplicated: pl.DataFrame = collect(
        built.group_by(*key).agg(rows=nw.len()).filter(nw.col("rows") > 1).head(5)
    )
    assert duplicated.is_empty(), (  # noqa: S101
        f"{target} failed check unique_key: one row per {key} (a duplicate key in a mapping table "
        f"repeats rows). Offending rows (up to 5):\n{duplicated.write_ndjson()}"
    )

    unlabelled: pl.DataFrame = collect(
        built.filter(nw.any_horizontal(nw.col(*required).is_null(), ignore_nulls=False))
        .select(required)
        .head(5)
    )
    assert unlabelled.is_empty(), (  # noqa: S101
        f"{target} failed check labels_found: only naics_code and the measures other than "
        "employment are null (a code missing from its mapping table or an unknown seasonal code "
        "leaves a label null; BLS has never published an industry and period without its "
        f"employment). Offending rows (up to 5):\n{unlabelled.write_ndjson()}"
    )

    unreconciled: pl.DataFrame = collect(
        built.group_by("year")
        .agg(built=nw.sum_horizontal(nw.col(*CES_MEASURES).count()))
        .join(
            _observations(con, table).group_by("year").agg(published=nw.col("value").count()),
            on="year",
            how="full",
            suffix="_published",
        )
        .select(  # full join: a year on one side only still shows, counted 0 on the other
            year=nw.coalesce("year", "year_published"),
            built=nw.col("built").fill_null(0),
            published=nw.col("published").fill_null(0),
        )
        .filter(nw.col("built") != nw.col("published"))
        .sort("year")
        .head(5)
    )
    assert unreconciled.is_empty(), (  # noqa: S101
        f"{target} failed check values_reconcile: each year holds as many measure values as "
        "raw.bls.ces publishes for the table's series (fewer: two observations of one key and "
        f"data type). Offending rows (up to 5):\n{unreconciled.write_ndjson()}"
    )

    effective: nw.Expr = nw.col(EFFECTIVE_DATE)
    year: nw.Expr = nw.col("year").cast(nw.Int32())
    reference: nw.Expr = nw.col("date")
    misdated: pl.DataFrame = collect(
        built.filter(
            (effective.dt.day() != 1)
            | (
                (
                    effective.dt.year() * 12 + effective.dt.month()
                    != reference.dt.year() * 12 + reference.dt.month() + 1
                )
                if table == "ces.monthly"
                else (effective.dt.year() != year + 1) | (effective.dt.month() != 1)
            )
        )
        .select(*key, EFFECTIVE_DATE)
        .sort(*key)
        .head(5)
    )
    assert misdated.is_empty(), (  # noqa: S101
        f"{target} failed check effective_matches_period: {EFFECTIVE_DATE} is the first day of "
        "the month BLS schedules the row's first release in, the month after its reference month "
        "and, for an annual average, January of the next year. Offending rows (up to 5):\n"
        f"{misdated.write_ndjson()}"
    )

    thousands: nw.Expr = nw.col("value") * 1000
    fractional: pl.DataFrame = collect(
        _observations(con, table)
        .filter(
            nw.col("data_type_code").is_in([CES_MEASURES[c] for c in CES_COUNTS]),
            (thousands - thousands.round()).abs() > 1e-3,  # float error is under 1e-4 at 2e11
        )
        .select("year", "period", "industry_code", "data_type_code", "value")
        .sort("year", "period", "industry_code", "data_type_code")
        .head(5)
    )
    assert fractional.is_empty(), (  # noqa: S101
        f"{target} failed check counts_whole: every value BLS publishes in thousands is a whole "
        "number of jobs, hours or dollars, so storing it as a bigint loses nothing. Offending "
        f"rows (up to 5):\n{fractional.write_ndjson()}"
    )

    vintages: pl.DataFrame = collect(  # of raw: built holds only the latest of each row
        _observations(con, table).select(AS_AT_DATE).unique().sort(AS_AT_DATE).head(5)
    )
    assert len(vintages) <= 1, (  # noqa: S101
        f"{target} failed check one_vintage: every observation is from one upload of "
        "ce.data.0.AllCESSeries (BLS restates every series at each upload, so two would mix "
        f"revisions within a series). Offending rows (up to 5):\n{vintages.write_ndjson()}"
    )

    if table == "ces.annual":  # it has no seasonally_adjusted column to tell such a row by
        adjusted: pl.DataFrame = collect(
            _observations(con, table)
            .filter(nw.col("seasonally_adjusted").fill_null(value=True))
            .select("year", "industry_code", "data_type_code", "seasonally_adjusted")
            .sort("year", "industry_code", "data_type_code")
            .head(5)
        )
        assert adjusted.is_empty(), (  # noqa: S101
            f"{target} failed check annual_unadjusted: BLS publishes annual averages only of "
            "series that are not seasonally adjusted, which is what every row of ces.annual is "
            f"read as. Offending rows (up to 5):\n{adjusted.write_ndjson()}"
        )


def write_ces(con: duckdb.DuckDBPyConnection, table: CesTable, built: LakeFrame) -> None:
    """Stage ``built`` once, check the stage, then replace every row of ``table``'s lake table.

    All in one transaction: re-runs are idempotent, and a failure keeps the previous rows and
    leaves no stage behind. The whole table is replaced, not ``write_oews``'s years, because each
    BLS upload restates every series: rows kept from an earlier build would mix vintages.
    ``AssertionError`` is a failed ``ces_checks`` invariant, ``ValueError`` a drifted schema or an
    empty build, ``duckdb.Error`` a period that is not a month.
    """
    target, schema = CES_TABLES[table]
    staged: str = f"{table.replace('.', '_')}_stage"  # a temp table name cannot hold a dot
    scan(con, target, schema)  # the migration is applied and agrees with schema: before any work
    # A temp table is the one thing DuckDB lets a transaction write beside the lake, and a
    # rollback drops it and the registered build with the rows.
    with transaction(con):  # both names come from a CesTable literal, never input
        con.register("ces_built", built.to_native())
        con.execute(f"create temp table {staged} as from ces_built")
        stage: LakeFrame = scan(con, staged, schema)
        if collect(stage.head(1)).is_empty():
            raise ValueError(
                f"{target}: nothing to write, raw.bls.ces holds no observations for it"
            )
        ces_checks(con, table, stage)
        con.execute(f"delete from {target}")  # noqa: S608
        con.execute(f"insert into {target} by name from {staged}")
        con.execute(f"drop table {staged}")
        con.unregister("ces_built")
