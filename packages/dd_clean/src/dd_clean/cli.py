"""``dd-clean``: the cyclopts entrypoint. Results go to stdout, failures to stderr via loguru."""

import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Final, Literal

import duckdb
import narwhals as nw
from cyclopts import App
from loguru import logger

from dd_clean import bls
from duckdata import LAKE, open_lake

app: Final = App(
    name="dd-clean", help="Build friendly, analysis-ready tables from the lake's raw tables."
)
bls_app: Final = App(
    name="bls", help="BLS: read lake.bls.raw (from dd-scrape), write lake.bls.data."
)
app.command(bls_app)


def _each[T: str](
    mode: Literal["read", "write"],
    names: Sequence[T],
    run: Callable[[duckdb.DuckDBPyConnection, T], None],
) -> None:
    """``run`` each distinct name on one lake connection; log a failure, carry on, then exit 1."""
    todo: list[T] = list(dict.fromkeys(names))
    failed: list[T] = []
    try:
        with open_lake(mode) as con:
            for name in todo:
                try:
                    run(con, name)
                except (ValueError, AssertionError, duckdb.Error) as e:
                    logger.error(f"{name}: {type(e).__name__}: {e}")
                    failed.append(name)
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} tables failed: {', '.join(failed)}")


@bls_app.command(name="describe")
def describe(*names: bls.OewsFile | bls.CesFile | bls.QcewFile) -> None:
    """Print each raw BLS table's row count and schema, checking it is what dd-clean expects.

    Run from the repo root; the lake is only read. One line per table on stdout. A missing or
    drifted table is logged and the rest still run; exits 1 if any failed.

    Parameters
    ----------
    names
        BLS OEWS and CES files (oe.series, oe.data.1.AllData, ce.industry,
        ce.data.0.AllCESSeries, ...) and the raw QCEW tables (qcew.qtrly_singlefile,
        qcew.annual_singlefile, qcew.area_titles, ...). Defaults to every OEWS and CES file: QCEW
        is opt-in, as its fetch is.
    """
    files: Mapping[bls.OewsFile | bls.CesFile | bls.QcewFile, bls.Table] = {
        **bls.OEWS_FILES,
        **bls.CES_FILES,
        **bls.QCEW_FILES,
    }

    def one(
        con: duckdb.DuckDBPyConnection, name: bls.OewsFile | bls.CesFile | bls.QcewFile
    ) -> None:
        lf: bls.LakeFrame = bls.scan(con, *files[name])
        print(
            f"{files[name].name:<35} {len(lf.to_native()):>12,} rows  "
            + ", ".join(f"{c} {d}" for c, d in lf.collect_schema().items()),
            flush=True,
        )

    todo: Sequence[bls.OewsFile | bls.CesFile | bls.QcewFile] = names or [
        *bls.OEWS_FILES,
        *bls.CES_FILES,
    ]
    _each("read", todo, one)


@bls_app.command(name="build")
def build(*tables: bls.OewsTable | bls.CesTable | bls.QcewTable) -> None:
    """Build the OEWS, CES and QCEW tables of lake.bls.data from lake.bls.raw.

    Run from the repo root, after dd-scrape bls fetch and incubate migrate. Each table is built
    and checked inside DuckDB, then written in one transaction, so a table that fails a check
    keeps its previous rows. An OEWS table has the years it holds replaced and keeps earlier
    years; a CES table is replaced whole, as BLS restates every series each month. Prints each
    table's rows per year (and geo_type) on stdout. A failed table is logged and the rest still
    run; exits 1 if any failed.

    A QCEW table is built from every yearly file bls.raw holds, one year per transaction, its
    rows printed as each year lands. A year that fails is logged and keeps its previous rows; the
    other years still run and the table counts as failed.

    Parameters
    ----------
    tables
        oews_national, oews_geo, ces_monthly, ces_annual, qcew_quarterly, qcew_annual. Defaults
        to the OEWS and CES tables: QCEW is opt-in, as its fetch is.
    """

    def one(
        con: duckdb.DuckDBPyConnection, table: bls.OewsTable | bls.CesTable | bls.QcewTable
    ) -> None:
        written: bls.Table
        match table:
            case "oews_national" | "oews_geo":
                bls.write_oews(con, table, bls.OEWS_BUILDS[table](con))
                written = bls.OEWS_TABLES[table]
            case "ces_monthly" | "ces_annual":
                bls.write_ces(con, table, bls.build_ces(con, table))
                written = bls.CES_TABLES[table]
            case "qcew_quarterly" | "qcew_annual":
                years: list[int] = bls.qcew_years(con, table)
                failed: list[int] = []
                for year in years:
                    try:
                        bls.write_qcew(con, table, year, bls.build_qcew(con, table, year))
                    except (ValueError, AssertionError, duckdb.Error) as e:
                        logger.error(f"{table} {year}: {type(e).__name__}: {e}")
                        failed.append(year)
                        continue
                    landed: bls.LakeFrame = bls.scan(con, *bls.QCEW_TABLES[table]).filter(
                        nw.col("year") == year
                    )
                    print(
                        f"{f'{bls.QCEW_TABLES[table].name} {year}':<40} "
                        f"{len(landed.to_native()):>12,} rows",
                        flush=True,
                    )
                if failed:
                    raise ValueError(
                        f"{len(failed)} of {len(years)} years failed: {', '.join(map(str, failed))}"
                    )
                return
        by: list[str] = ["year", "geo_type"] if table == "oews_geo" else ["year"]
        for *labels, rows in bls.collect(
            bls.scan(con, *written).group_by(*by).agg(nw.len()).sort(*by)
        ).rows():
            name: str = " ".join(map(str, [written.name, *labels]))
            print(f"{name:<40} {rows:>12,} rows", flush=True)

    todo: Sequence[bls.OewsTable | bls.CesTable | bls.QcewTable] = tables or [
        *bls.OEWS_TABLES,
        *bls.CES_TABLES,
    ]
    _each("write", todo, one)
