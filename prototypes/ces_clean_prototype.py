"""Prototype: lake.bls.raw.ce_* -> friendly CES tables. Throwaway.

See docs/dev/ces-clean-prototype.md.

Lazy narwhals over DuckDB relations end to end (``dd_clean._lake.scan``), like
``dd_clean.bls._oews``.
Nothing is written to the lake: each shape is materialised into a parquet file under ``--out``.

    uv run python prototypes/ces_clean_prototype.py OUT_DIR [shape ...]

Shapes: ``monthly`` (wide, the recommendation), ``annual`` (wide, M13), ``long`` (one row per
observation, labelled), ``paired`` (S and U side by side), ``core`` (monthly without the derived
aggregates and indexes), ``special`` (diffusion indexes and survey rates, long).
"""

import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

import duckdb
import narwhals as nw

from dd_clean._lake import LakeFrame, scan
from dd_clean.bls._oews import Table
from dd_scrape.bls import EXTRACTED_AT, SRC_MODIFIED_AT, bls_table
from dd_scrape.bls._ces import CE
from dd_scrape.bls._common import file_schema
from duckdata import open_lake

CES_FILES: Final[Mapping[str, Table]] = {
    name: Table(
        bls_table(name),
        nw.Schema(
            {
                **nw.Schema.from_polars(file_schema(CE, name)),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    )
    for name in ("ce.industry", "ce.supersector", "ce.series", "ce.data.0.AllCESSeries")
}

# Measure column -> CES data_type_code. Three employee groups: all employees (unprefixed),
# production and nonsupervisory employees (production_), women.
EMPLOYMENT: Final[Mapping[str, str]] = {
    "employment": "01",
    "production_employment": "06",
    "women_employment": "10",
}
"""Published in thousands with at most one decimal; stored as whole jobs."""
ESTIMATES: Final[Mapping[str, str]] = {
    "avg_weekly_hours": "02",
    "avg_hourly_earnings": "03",
    "avg_weekly_overtime_hours": "04",
    "avg_weekly_earnings": "11",
    "avg_hourly_earnings_excl_overtime": "15",
    "real_avg_hourly_earnings": "13",
    "real_avg_weekly_earnings": "12",
    "production_avg_weekly_hours": "07",
    "production_avg_hourly_earnings": "08",
    "production_avg_weekly_overtime_hours": "09",
    "production_avg_weekly_earnings": "30",
    "production_avg_hourly_earnings_excl_overtime": "33",
    "production_real_avg_hourly_earnings": "32",
    "production_real_avg_weekly_earnings": "31",
}
"""Hours and earnings: the core beside employment."""
DERIVED: Final[Mapping[str, str]] = {
    "aggregate_weekly_hours_thousands": "56",
    "aggregate_weekly_payrolls_thousands": "57",
    "aggregate_weekly_overtime_hours_thousands": "58",
    "aggregate_weekly_hours_index_2007": "16",
    "aggregate_weekly_payrolls_index_2007": "17",
    "production_aggregate_weekly_hours_thousands": "81",
    "production_aggregate_weekly_payrolls_thousands": "82",
    "production_aggregate_weekly_overtime_hours_thousands": "83",
    "production_aggregate_weekly_hours_index_2002": "34",
    "production_aggregate_weekly_payrolls_index_2002": "35",
}
"""Aggregates and indexes: employment x hours (x earnings), recomputable only to rounding."""
MEASURES: Final[Mapping[str, str]] = {**EMPLOYMENT, **ESTIMATES, **DERIVED}
"""The 27 monthly data types that are a measure of one industry (3 + 14 + 10)."""
SPECIAL: Final[tuple[str, ...]] = ("21", "22", "23", "24", "C1", "C2", "C3", "RR")
"""Diffusion indexes and survey rates: about the survey or a set of industries, not one industry.
Left out everywhere: 19, 20, 25, 36, 37 (quarterly averages) and 26 (3-month average change)."""


def observations(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """Every data row with its ``series_id`` codes as columns.

    ``CE`` + seasonal (1) + industry (8) + data type (2). Checked equal to the
    ``ce.series`` columns on all 22,049 series, so the catalogue is never joined.
    """
    series_id: nw.Expr = nw.col("series_id")
    return scan(con, *CES_FILES["ce.data.0.AllCESSeries"]).select(
        "year",
        "period",
        "value",
        "footnote_codes",
        EXTRACTED_AT,
        SRC_MODIFIED_AT,
        seasonally_adjusted=series_id.str.slice(2, 1) == "S",
        industry_code=series_id.str.slice(3, 8),
        data_type_code=series_id.str.slice(11, 2),
    )


def industries(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """One row per industry code: its labels, level and supersector."""
    return (
        scan(con, *CES_FILES["ce.industry"])
        .select(
            "industry_code",
            "industry_name",
            "naics_code",
            "sort_sequence",
            industry_level=nw.col("display_level"),
            supersector_code=nw.col("industry_code").str.slice(0, 2),
        )
        .join(
            scan(con, *CES_FILES["ce.supersector"]).select("supersector_code", "supersector_name"),
            on="supersector_code",
            how="left",
        )
    )


def pivot(obs: LakeFrame, key: tuple[str, ...], measures: Mapping[str, str]) -> LakeFrame:
    """``obs`` as one row per ``key`` with one column per measure, employment in jobs."""
    data_type: nw.Expr = nw.col("data_type_code")
    return (
        obs.filter(data_type.is_in(measures.values()))
        .group_by(*key)
        .agg(
            nw.col(EXTRACTED_AT, SRC_MODIFIED_AT).max(),
            preliminary=nw.col("footnote_codes")
            .str.contains("P", literal=True)
            .fill_null(value=False)
            .any(),
            **{
                column: nw.when(data_type == code).then(nw.col("value")).max()
                for column, code in measures.items()
            },
        )
        .with_columns(  # thousands, one decimal at most -> whole jobs; round kills the float noise
            (nw.col(*(c for c in measures if c in EMPLOYMENT)) * 1000).round().cast(nw.Int64())
        )
    )


LABELS: Final = (
    "industry_name",
    "industry_level",
    "supersector_code",
    "supersector_name",
    "naics_code",
)


def month_of(obs: LakeFrame) -> LakeFrame:
    """Monthly rows only, ``period`` M01..M12 as ``month`` and ``date`` (first of the month)."""
    return obs.filter(nw.col("period") != "M13").with_columns(
        month=nw.col("period").str.slice(1, 2).cast(nw.Int8()),
        date=nw.concat_str(
            nw.col("year").cast(nw.String()),
            nw.col("period").str.slice(1, 2),
            nw.lit("01"),
            separator="-",
        ).str.to_date("%Y-%m-%d"),
    )


def build_monthly(
    con: duckdb.DuckDBPyConnection, measures: Mapping[str, str] = MEASURES
) -> LakeFrame:
    """Wide: one row per month x industry x adjustment."""
    key = ("date", "industry_code", "seasonally_adjusted")
    return (
        pivot(month_of(observations(con)), key, measures)
        .join(industries(con), on="industry_code", how="left")
        .select(
            key[0],
            "industry_code",
            *LABELS,
            "seasonally_adjusted",
            *measures,
            "preliminary",
            EXTRACTED_AT,
            SRC_MODIFIED_AT,
        )
        .sort(*key)
    )


def build_core(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """``monthly`` without the derived aggregates and indexes."""
    return build_monthly(con, {**EMPLOYMENT, **ESTIMATES})


def build_annual(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """Wide: one row per year x industry, BLS's own annual averages (M13, unadjusted only)."""
    key = ("year", "industry_code")
    return (
        pivot(observations(con).filter(nw.col("period") == "M13"), key, MEASURES)
        .join(industries(con), on="industry_code", how="left")
        .select("year", "industry_code", *LABELS, *MEASURES, EXTRACTED_AT, SRC_MODIFIED_AT)
        .sort(*key)
    )


def build_paired(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """Wide, one row per month x industry: each measure as ``<measure>`` (U), ``<measure>_sa``."""
    key = ("date", "industry_code")
    data_type, sa = nw.col("data_type_code"), nw.col("seasonally_adjusted")
    return (
        month_of(observations(con))
        .filter(data_type.is_in(MEASURES.values()))
        .group_by(*key)
        .agg(
            nw.col(EXTRACTED_AT, SRC_MODIFIED_AT).max(),
            preliminary=nw.col("footnote_codes")
            .str.contains("P", literal=True)
            .fill_null(value=False)
            .any(),
            **{
                f"{column}{suffix}": nw.when(data_type == code, sa == adjusted)
                .then(nw.col("value"))
                .max()
                for column, code in MEASURES.items()
                for suffix, adjusted in (("", False), ("_sa", True))
            },
        )
        .join(industries(con), on="industry_code", how="left")
        .sort(*key)
    )


def build_long(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """Long: one row per month x industry x adjustment x measure, value as published."""
    key = ("date", "industry_code", "seasonally_adjusted", "data_type_code")
    return (
        month_of(observations(con))
        .filter(nw.col("data_type_code").is_in(MEASURES.values()))
        .join(industries(con), on="industry_code", how="left")
        .select(
            *key[:2],
            *LABELS,
            *key[2:],
            "value",
            preliminary=nw.col("footnote_codes")
            .str.contains("P", literal=True)
            .fill_null(value=False),
            **{c: nw.col(c) for c in (EXTRACTED_AT, SRC_MODIFIED_AT)},
        )
        .sort(*key)
    )


def build_special(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """Long: diffusion indexes and survey rates, the series that fit no industry x measure grid."""
    key = ("date", "data_type_code", "industry_code", "seasonally_adjusted")
    return (
        month_of(observations(con))
        .filter(nw.col("data_type_code").is_in(SPECIAL))
        .select(*key, "value", "footnote_codes", EXTRACTED_AT, SRC_MODIFIED_AT)
        .sort(*key)
    )


BUILDS: Final[Mapping[str, Callable[[duckdb.DuckDBPyConnection], LakeFrame]]] = {
    "monthly": build_monthly,
    "annual": build_annual,
    "core": build_core,
    "paired": build_paired,
    "long": build_long,
    "special": build_special,
}

if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    with open_lake() as con:
        for shape in sys.argv[2:] or BUILDS:
            started = time.perf_counter()
            con.register("built", BUILDS[shape](con).to_native())
            # a temp table first, as write_oews stages; then out to parquet for exploring
            con.execute(f"create or replace temp table ces_{shape} as from built")
            staged = time.perf_counter() - started
            con.execute(
                f"copy ces_{shape} to '{out / f'ces_{shape}.parquet'}' "
                "(format parquet, compression zstd)"
            )
            rows, cols = con.table(f"ces_{shape}").shape
            size = (out / f"ces_{shape}.parquet").stat().st_size / 1e6
            print(
                f"{shape}: {rows:,} rows x {cols} cols, staged in {staged:.1f}s, "
                f"parquet {size:.1f} MB"
            )
            con.execute(f"drop table ces_{shape}")
            con.unregister("built")
