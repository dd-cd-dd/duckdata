"""``dd-clean``: the cyclopts entrypoint over every data source.

``dd-clean bls describe`` checks the raw BLS OEWS tables ``dd_clean`` reads; ``dd-clean bls
build`` writes the friendly ones, ``lake.bls.data.oews_national`` and ``lake.bls.data.oews_geo``.
Each command ``print``s what it returns, one record per line on stdout; failures are loguru's, on
stderr.
"""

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
    name="bls",
    help="BLS time.series tables: read lake.bls.raw (landed by dd-scrape), write lake.bls.data.",
)
app.command(bls_app)


@bls_app.command(name="describe")
def describe(*names: OewsFile) -> None:
    """Print the row count and schema of each raw OEWS table, checking it is what dd-clean expects.

    Run from the repo root: the lake is ducklake:sqlite:duckdata/catalog.sqlite, relative to the
    working directory, and is only read. Prints one line per table on stdout: table, rows, then
    every column and its dtype.

    A table that is missing or whose schema has drifted is logged (stderr) and the others still
    run; the exit status is 1 if any failed.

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
                    lf: LakeFrame = bls.scan_raw(con, name)
                    match bls.collect(lf.select(nw.len())).rows():
                        case [(int() as rows,)]:
                            print(
                                f"{bls_table(name):<35} {rows:>12,} rows  "
                                + ", ".join(f"{c} {d}" for c, d in lf.collect_schema().items()),
                                flush=True,
                            )
                        case other:
                            logger.error(f"{name}: no row count: {other!r}")
                            failed.append(name)
                except (ValueError, duckdb.Error) as e:
                    logger.error(f"{name}: {type(e).__name__}: {e}")
                    failed.append(name)
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} tables failed: {', '.join(failed)}")


@bls_app.command(name="build")
def build(*tables: OewsTable) -> None:
    """Build the friendly OEWS tables from lake.bls.raw and write them to lake.bls.data.

    Run from the repo root, after dd-scrape bls fetch and incubate migrate: the lake is
    ducklake:sqlite:duckdata/catalog.sqlite, relative to the working directory, and is written.
    Each table is built inside DuckDB, then the years it holds are replaced in one transaction, so
    earlier years stay and a failed table keeps its previous rows. Before writing, each table is
    checked: its key is unique and, per year, it holds exactly as many measure values as
    lake.bls.raw published for its series. Prints on stdout, per table, one line per year (and
    per geo_type for oews_geo) with its rows. Replaced years' parquet files stay under duckdata/
    as time-travel history until ducklake_expire_snapshots / ducklake_cleanup_old_files.

    A table that fails is logged (stderr) and the others still run; the exit status is 1 if any
    failed.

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
                    bls.write_oews(con, table, bls.build_oews(con, table))
                    by: list[str] = ["year", "geo_type"] if table == "oews_geo" else ["year"]
                    counts: list[tuple[object, ...]] = bls.collect(  # (year[, geo_type], rows)
                        bls.scan_data(con, table).group_by(*by).agg(nw.len()).sort(*by)
                    ).rows()
                    for *labels, n in counts:
                        name: str = " ".join(map(str, [f"lake.{BLS_DATA}.{table}", *labels]))
                        print(f"{name:<40} {n:>12,} rows", flush=True)
                except (ValueError, duckdb.Error) as e:
                    logger.error(f"{table}: {type(e).__name__}: {e}")
                    failed.append(table)
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} tables failed: {', '.join(failed)}")
