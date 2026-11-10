"""Prototype of the QCEW clean build: ``lake.bls.raw.qcew_*`` -> two friendly tables, as parquet.

Throwaway (stage 2 of the QCEW clean build; see ``docs/dev/qcew-clean-prototype.md``). Run from the
repo root::

    uv run python prototypes/qcew_clean_prototype.py build --out <dir> [--ratios] [--no-sort]
    uv run python prototypes/qcew_clean_prototype.py explore --out <dir>

``build`` is narwhals over DuckDB relations, lazy end to end: one yearly file at a time it stages
the built rows in a DuckDB temp table, checks the stage and copies it to
``<out>/<table>/<year>.parquet``. Nothing is written to the lake. ``explore`` is plain SQL over
those parquet files and ``bls.raw``: the questions stage 3 needs answered.
"""

import time
from collections.abc import Mapping
from pathlib import Path
from typing import Final, Literal

import duckdb
import narwhals as nw
import polars as pl
from cyclopts import App

from dd_clean._lake import LakeFrame, collect, scan
from dd_clean.bls import Table
from dd_scrape.bls import EXTRACTED_AT, SRC_MODIFIED_AT, qcew
from duckdata import open_lake

type Kind = Literal["qtrly", "annual"]

app: Final = App(name="qcew-clean-prototype")
_LINEAGE: Final = {
    EXTRACTED_AT: nw.Datetime("us", "UTC"),
    SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
}
RAW: Final[Mapping[str, Table]] = {
    name: Table(
        qcew.qcew_table(name),
        nw.Schema({**nw.Schema.from_polars(qcew.file_schema(name)), **_LINEAGE}),
    )
    for name in (
        "qcew.1990_qtrly_singlefile",  # any year: one table, one schema per kind
        "qcew.1990_annual_singlefile",
        "qcew.area_titles",
        "qcew.industry_titles",
        "qcew.ownership_titles",
    )
}
OUT: Final[Mapping[Kind, str]] = {"qtrly": "qcew_quarterly", "annual": "qcew_annual"}
KEY: Final[Mapping[Kind, tuple[str, ...]]] = {
    "qtrly": ("year", "quarter", "area_fips", "own_code", "industry_code"),
    "annual": ("year", "area_fips", "own_code", "industry_code"),
}
# Raw level measure -> friendly name. Establishments first: the one measure BLS never suppresses.
LEVELS: Final[Mapping[Kind, Mapping[str, str]]] = {
    "qtrly": {
        "qtrly_estabs": "establishments",
        "month1_emplvl": "employment_month1",
        "month2_emplvl": "employment_month2",
        "month3_emplvl": "employment_month3",
        "total_qtrly_wages": "total_wages",
        "taxable_qtrly_wages": "taxable_wages",
        "qtrly_contributions": "contributions",
        "avg_wkly_wage": "avg_weekly_wage",
    },
    "annual": {
        "annual_avg_estabs": "avg_establishments",
        "annual_avg_emplvl": "avg_employment",
        "total_annual_wages": "total_wages",
        "taxable_annual_wages": "taxable_wages",
        "annual_contributions": "contributions",
        "annual_avg_wkly_wage": "avg_weekly_wage",
        "avg_annual_pay": "avg_annual_pay",
    },
}
ESTABS: Final[Mapping[Kind, str]] = {"qtrly": "qtrly_estabs", "annual": "annual_avg_estabs"}
# Ratios of wages to employment: BLS writes 0 when employment is 0 (a division by zero, no wage).
RATES: Final[Mapping[Kind, tuple[str, ...]]] = {
    "qtrly": ("avg_wkly_wage",),
    "annual": ("annual_avg_wkly_wage", "avg_annual_pay"),
}
# agglvl_code is the only reliable source of both levels (docs/dev/qcew-clean-notes.md, trap 13).
AREA_TYPE: Final[Mapping[str, tuple[str, ...]]] = {
    "national": ("10", "11", "12", "13", "14", "15", "16", "17", "18", "94", "95"),
    "national_msa": ("91",),  # USMSA: all MSAs combined
    "national_csa": ("92",),  # USCMS
    "national_nonmsa": ("93",),  # USNMS
    "state": ("50", "51", "52", "53", "54", "55", "56", "57", "58", "96"),
    "county": ("70", "71", "72", "73", "74", "75", "76", "77", "78"),
    "msa": ("40", "41", "42", "43", "44", "45", "46", "47", "48"),
    "microsa": ("80",),
    "csa": ("30",),
}
INDUSTRY_LEVEL: Final[Mapping[str, str]] = {  # last digit of agglvl_code below 90
    "0": "total",
    "1": "total",
    "2": "domain",
    "3": "supersector",
    "4": "sector",
    "5": "naics3",
    "6": "naics4",
    "7": "naics5",
    "8": "naics6",
}


def build(
    con: duckdb.DuckDBPyConnection, kind: Kind, year: int, *, ratios: bool, sort: bool
) -> LakeFrame:
    """The friendly rows of one yearly file, lazily."""
    levels: Mapping[str, str] = LEVELS[kind]
    disclosure: nw.Expr = nw.col("disclosure_code")
    published: nw.Expr = disclosure.is_null()
    has_jobs: nw.Expr = (
        nw.sum_horizontal("month1_emplvl", "month2_emplvl", "month3_emplvl") > 0
        if kind == "qtrly"
        # the annual file has no 12-month sum: pay can be real where the rounded average is 0
        else (nw.col("annual_avg_emplvl") > 0) | (nw.col("avg_annual_pay") > 0)
    )
    agglvl: nw.Expr = nw.col("agglvl_code")
    area_type: nw.Expr = nw.coalesce(
        *(nw.when(agglvl.is_in(codes)).then(nw.lit(name)) for name, codes in AREA_TYPE.items())
    )
    industry_level: nw.Expr = nw.coalesce(
        nw.when(agglvl >= "90").then(nw.lit("total")),
        *(
            nw.when(agglvl.str.slice(1, 1) == digit).then(nw.lit(name))
            for digit, name in INDUSTRY_LEVEL.items()
        ),
    )

    measures: dict[str, nw.Expr] = {
        friendly: (
            nw.col(raw)
            if raw == ESTABS[kind]  # survives suppression
            else nw.when(published & has_jobs).then(nw.col(raw))
            if raw in RATES[kind]
            else nw.when(published).then(nw.col(raw))
        )
        for raw, friendly in levels.items()
    }
    if ratios:  # each block nulled by its own flag, the establishment columns exempt (trap 3)
        lq_ok: nw.Expr = nw.col("lq_disclosure_code").is_null()
        oty_ok: nw.Expr = nw.col("oty_disclosure_code").is_null()
        for raw, friendly in levels.items():
            kept: bool = raw == ESTABS[kind]
            measures |= {
                f"lq_{friendly}": nw.col(f"lq_{raw}")
                if kept
                else nw.when(lq_ok).then(nw.col(f"lq_{raw}")),
                f"oty_{friendly}_chg": nw.col(f"oty_{raw}_chg")
                if kept
                else nw.when(oty_ok).then(nw.col(f"oty_{raw}_chg")),
                f"oty_{friendly}_pct_chg": nw.col(f"oty_{raw}_pct_chg")
                if kept
                else nw.when(oty_ok).then(nw.col(f"oty_{raw}_pct_chg")),
            }

    all_zero: nw.Expr = nw.sum_horizontal(*levels) == 0
    rows: LakeFrame = (
        scan(con, *RAW[f"qcew.1990_{kind}_singlefile"])
        .filter(nw.col("filename") == f"qcew.{year}_{kind}_singlefile")  # one partition
        # '-' is a rectangle filler (the cell did not exist that quarter); a disclosed row with no
        # establishments and no measures is the same thing without its dash
        # (2025 Q1 MSA rows). Quarterly only: a disclosed all-zero annual row is a real cell whose
        # 4-quarter establishment mean rounds to 0
        .filter(
            ~((disclosure == "-").fill_null(value=False)),
            ~(published & all_zero) if kind == "qtrly" else nw.lit(value=True),
        )
        .select(
            "year",
            *([nw.col("qtr").cast(nw.Int8()).alias("quarter")] if kind == "qtrly" else []),
            "area_fips",
            "own_code",
            "industry_code",
            "agglvl_code",
            EXTRACTED_AT,
            SRC_MODIFIED_AT,
            area_type=area_type,
            industry_level=industry_level,
            suppressed=~published,
            **measures,
        )
    )
    areas: LakeFrame = scan(con, *RAW["qcew.area_titles"]).select(
        "area_fips",
        area_name=nw.col("area_title").str.replace_all(r" -- Statewide$| MSA$| MicroSA$| CSA$", ""),
    )
    owners: LakeFrame = scan(con, *RAW["qcew.ownership_titles"]).select(
        "own_code", ownership_name=nw.col("own_title")
    )
    industries: LakeFrame = scan(con, *RAW["qcew.industry_titles"]).select(
        "industry_code",  # "NAICS 445 Food ...", "NAICS12 21111 Oil ...", "10 Total, ..."
        industry_name=nw.col("industry_title").str.replace_all(r"^(NAICS\d* )?[0-9-]+ ", ""),
    )
    built: LakeFrame = (
        rows.join(areas, on="area_fips", how="left")
        .join(owners, on="own_code", how="left")
        .join(industries, on="industry_code", how="left")
        .with_columns(
            state_fips=nw.when(nw.col("area_type").is_in(["state", "county"])).then(
                nw.col("area_fips").str.slice(0, 2)
            )
        )
        .select(
            *KEY[kind][:-3],
            "area_fips",
            "area_name",
            "area_type",
            "state_fips",
            "own_code",
            "ownership_name",
            "industry_code",
            "industry_name",
            "industry_level",
            "agglvl_code",
            "suppressed",
            *measures,
            EXTRACTED_AT,
            SRC_MODIFIED_AT,
        )
    )
    return built.sort(*KEY[kind]) if sort else built


def checks(
    con: duckdb.DuckDBPyConnection, kind: Kind, year: int, stage: LakeFrame
) -> dict[str, int]:
    """The candidate invariants on one staged year; returns the counts instead of asserting."""
    measures: list[str] = [c for c in stage.collect_schema().names() if c in LEVELS[kind].values()]
    required: list[str] = [
        c
        for c in stage.collect_schema().names()
        if c not in measures and c != "state_fips" and not c.startswith(("lq_", "oty_"))
    ]
    employment: str = "employment_month3" if kind == "qtrly" else "avg_employment"
    raw: LakeFrame = scan(con, *RAW[f"qcew.1990_{kind}_singlefile"]).filter(
        nw.col("filename") == f"qcew.{year}_{kind}_singlefile"
    )
    return {
        "rows": collect(stage.select(n=nw.len()))["n"][0],
        "duplicate_keys": collect(
            stage.group_by(*KEY[kind]).agg(n=nw.len()).filter(nw.col("n") > 1).select(n=nw.len())
        )["n"][0],
        "null_in_required": collect(
            stage.filter(nw.any_horizontal(nw.col(*required).is_null(), ignore_nulls=False)).select(
                n=nw.len()
            )
        )["n"][0],
        "employment_cells": collect(stage.select(n=nw.col(employment).count()))["n"][0],
        "raw_disclosed_rows": collect(
            raw.filter(nw.col("disclosure_code").is_null()).select(n=nw.len())
        )["n"][0],
        "raw_not_dash_rows": collect(
            raw.filter(~((nw.col("disclosure_code") == "-").fill_null(value=False))).select(
                n=nw.len()
            )
        )["n"][0],
        "suppressed_rows": collect(stage.filter(nw.col("suppressed")).select(n=nw.len()))["n"][0],
        "suppressed_with_employment": collect(
            stage.filter(nw.col("suppressed"), ~nw.col(employment).is_null()).select(n=nw.len())
        )["n"][0],
        "unsuppressed_without_employment": collect(
            stage.filter(~nw.col("suppressed"), nw.col(employment).is_null()).select(n=nw.len())
        )["n"][0],
    }


@app.command(name="build")
def run_build(
    *, out: Path, ratios: bool = False, sort: bool = True, memory_limit: str | None = None
) -> None:
    """Build every yearly file in ``bls.raw`` into ``<out>/<table>/<year>.parquet``."""
    with open_lake("read") as con:
        if memory_limit is not None:
            con.execute(f"set memory_limit = '{memory_limit}'")
        for kind in ("qtrly", "annual"):
            (out / OUT[kind]).mkdir(parents=True, exist_ok=True)
            years: list[int] = sorted(
                collect(scan(con, *RAW[f"qcew.1990_{kind}_singlefile"]).select("year").unique())[
                    "year"
                ]
            )
            for year in years:
                t0: float = time.perf_counter()
                built: LakeFrame = build(con, kind, year, ratios=ratios, sort=sort)
                con.register("built", built.to_native())
                con.execute("create or replace temp table stage as from built")
                t1: float = time.perf_counter()
                mem: int = con.sql(
                    "select sum(memory_usage_bytes) from duckdb_memory()"
                ).fetchall()[0][0]
                found: dict[str, int] = checks(
                    con, kind, year, scan(con, "stage", built.collect_schema())
                )
                t2: float = time.perf_counter()
                target: Path = out / OUT[kind] / f"{year}.parquet"
                con.execute(f"copy stage to '{target}' (format parquet, compression zstd)")
                t3: float = time.perf_counter()
                print(
                    f"{OUT[kind]} {year}: stage {t1 - t0:.2f}s, checks {t2 - t1:.2f}s, "
                    f"parquet {t3 - t2:.2f}s ({target.stat().st_size / 1e6:.0f} MB), "
                    f"duckdb memory after stage {mem / 1e9:.2f} GB\n  {found}",
                    flush=True,
                )
            con.execute("drop table if exists stage")


@app.command(name="explore")
def explore(*, out: Path, sql: Path) -> None:
    """Run the ``;;``-separated statements of ``sql``, printing each result and its time.

    Views ``q`` / ``a`` are the built parquet files, ``rq`` / ``ra`` the raw tables.
    """
    pl.Config.set_tbl_rows(100).set_tbl_cols(40).set_tbl_width_chars(260).set_fmt_str_lengths(60)
    with open_lake("read") as con:
        con.execute(f"create view q as from read_parquet('{out}/qcew_quarterly/*.parquet')")
        con.execute(f"create view a as from read_parquet('{out}/qcew_annual/*.parquet')")
        con.execute("create view rq as from lake.bls.raw.qcew_qtrly_singlefile")
        con.execute("create view ra as from lake.bls.raw.qcew_annual_singlefile")
        for stmt in sql.read_text().split(";;"):
            if stmt.strip():
                t: float = time.perf_counter()
                print(f"-- {stmt.strip()}")
                rel: duckdb.DuckDBPyRelation | None = con.sql(stmt)
                if rel is not None:
                    print(rel.pl())
                print(f"   [{time.perf_counter() - t:.2f}s]", flush=True)


if __name__ == "__main__":
    app()
