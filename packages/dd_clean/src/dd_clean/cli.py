"""``dd-clean``: the cyclopts entrypoint over every data source.

``dd-clean bls describe`` checks the raw BLS OEWS tables ``dd_clean`` reads; ``dd-clean bls
build`` writes the friendly ones, ``lake.bls.data.oews_national`` and ``lake.bls.data.oews_geo``.
"""

import sys
from typing import Final

import duckdb
import narwhals as nw
from cyclopts import App
from loguru import logger

from dd_clean import bls
from dd_clean.bls import BLS_DATA, OEWS_FILES, OEWS_TABLES, LakeFrame, OewsFile, OewsTable
from dd_scrape.bls import LAKE, bls_table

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
    """Log the row count and schema of each raw OEWS table, checking it is what dd-clean expects.

    Run from the repo root: the lake is ducklake:sqlite:duckdata/catalog.sqlite, relative to the
    working directory, and is only read. Logs one line per table: table, rows, then every column
    and its dtype.

    A table that is missing or whose schema has drifted is logged and the others still run; the
    exit status is 1 if any failed.

    Parameters
    ----------
    names
        BLS OEWS files (oe.series, oe.data.1.AllData, oe.area, ...). Defaults to every one.
    """
    todo: list[OewsFile] = list(dict.fromkeys(names or OEWS_FILES))
    failed: list[str] = []
    try:
        with bls.open_lake() as con:
            for name in todo:
                try:
                    lf: LakeFrame = bls.scan_raw(con, name)
                    match bls.collect(lf.select(nw.len())).rows():
                        case [(int() as rows,)]:
                            logger.info(
                                f"{bls_table(name):<35} {rows:>12,} rows  "
                                + ", ".join(f"{c} {d}" for c, d in lf.collect_schema().items())
                            )
                        case other:
                            logger.error(f"{name}: no row count: {other!r}")
                            failed.append(name)
                except (ValueError, duckdb.Error) as e:
                    logger.error(f"{name}: {e!r}")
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
    lake.bls.raw published for its series. Logs one line per table, table then rows written, and
    for oews_geo one more per year and geo_type in the table.

    A table that fails is logged and the others still run; the exit status is 1 if any failed.

    Parameters
    ----------
    tables
        oews_national, oews_geo. Defaults to both.
    """
    todo: list[OewsTable] = list(dict.fromkeys(tables or OEWS_TABLES))
    failed: list[str] = []
    try:
        with bls.open_lake(mode="write") as con:
            for table in todo:
                try:
                    rows: int = bls.write_oews(con, table, bls.build_oews(con, table))
                    logger.info(f"{f'lake.{BLS_DATA}.{table}':<40} {rows:>12,} rows")
                    if table == "oews_geo":
                        for row in bls.collect(
                            bls.scan_data(con, table)
                            .group_by("year", "geo_type")
                            .agg(nw.len())
                            .sort("year", "geo_type")
                        ).rows():
                            match row:
                                case (int(year), str(geo_type), int(n)):
                                    logger.info(
                                        f"{f'lake.{BLS_DATA}.{table}  {year} {geo_type}':<40} "
                                        f"{n:>12,} rows"
                                    )
                                case other:  # written already: only the log line is lost
                                    logger.error(f"{table}: no geo_type count: {other!r}")
                                    break
                except (ValueError, duckdb.Error) as e:
                    logger.error(f"{table}: {e!r}")
                    failed.append(table)
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} tables failed: {', '.join(failed)}")
