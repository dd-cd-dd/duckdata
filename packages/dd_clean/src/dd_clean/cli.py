"""``dd-clean``: the cyclopts entrypoint. Results go to stdout, failures to stderr via loguru."""

import sys
from typing import Final

import duckdb
import narwhals as nw
from cyclopts import App
from loguru import logger

from dd_clean import bls
from dd_clean.bls import BLS_DATA, OEWS_FILES, OEWS_TABLES, LakeFrame, OewsFile, OewsTable
from dd_scrape.bls import bls_table
from duckdata import LAKE, open_lake

app: Final = App(
    name="dd-clean", help="Build friendly, analysis-ready tables from the lake's raw tables."
)
bls_app: Final = App(
    name="bls", help="BLS: read lake.bls.raw (from dd-scrape), write lake.bls.data."
)
app.command(bls_app)


@bls_app.command(name="describe")
def describe(*names: OewsFile) -> None:
    """Print each raw OEWS table's row count and schema, checking it is what dd-clean expects.

    Run from the repo root; the lake is only read. One line per table on stdout. A missing or
    drifted table is logged and the rest still run; exits 1 if any failed.

    Parameters
    ----------
    names
        BLS OEWS files (oe.series, oe.data.1.AllData, oe.area, ...). Defaults to every one.
    """
    todo: list[OewsFile] = list(dict.fromkeys(names or OEWS_FILES))
    failed: list[str] = []
    try:
        with open_lake() as con:
            for name in todo:
                try:
                    lf: LakeFrame = bls.scan_oews(con, name)
                    print(
                        f"{bls_table(name):<35} {len(lf.to_native()):>12,} rows  "
                        + ", ".join(f"{c} {d}" for c, d in lf.collect_schema().items()),
                        flush=True,
                    )
                except (ValueError, duckdb.Error) as e:
                    logger.error(f"{name}: {type(e).__name__}: {e}")
                    failed.append(name)
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} tables failed: {', '.join(failed)}")


@bls_app.command(name="build")
def build(*tables: OewsTable) -> None:
    """Build the OEWS tables of lake.bls.data from lake.bls.raw.

    Run from the repo root, after dd-scrape bls fetch and incubate migrate. Each table is built
    and checked inside DuckDB, then the years it holds are replaced in one transaction: earlier
    years stay, and a table that fails a check keeps its previous rows. Prints each table's rows
    per year (and geo_type) on stdout. A failed table is logged and the rest still run; exits 1
    if any failed.

    Parameters
    ----------
    tables
        oews_national, oews_geo. Defaults to both.
    """
    todo: list[OewsTable] = list(dict.fromkeys(tables or OEWS_TABLES))
    failed: list[str] = []
    try:
        with open_lake("write") as con:
            for table in todo:
                try:
                    bls.write_oews(con, table, bls.OEWS_BUILDS[table](con))
                    by: list[str] = ["year", "geo_type"] if table == "oews_geo" else ["year"]
                    for *labels, rows in bls.collect(
                        bls.scan_oews(con, table).group_by(*by).agg(nw.len()).sort(*by)
                    ).rows():
                        name: str = " ".join(map(str, [f"lake.{BLS_DATA}.{table}", *labels]))
                        print(f"{name:<40} {rows:>12,} rows", flush=True)
                except (ValueError, duckdb.Error) as e:
                    logger.error(f"{table}: {type(e).__name__}: {e}")
                    failed.append(table)
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} tables failed: {', '.join(failed)}")
