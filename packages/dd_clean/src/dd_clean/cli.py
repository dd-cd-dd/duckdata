"""``dd-clean``: the cyclopts entrypoint. Results go to stdout, failures to stderr via loguru."""

import sys
from collections.abc import Callable, Sequence
from typing import Final, Literal

import duckdb
import narwhals as nw
from cyclopts import App
from loguru import logger

from dd_clean.bls import (
    BLS_DATA,
    OEWS_BUILDS,
    OEWS_FILES,
    OEWS_TABLES,
    LakeFrame,
    OewsFile,
    OewsTable,
    collect,
    scan_oews,
    write_oews,
)
from dd_scrape.bls import bls_table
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
                except (ValueError, duckdb.Error) as e:
                    logger.error(f"{name}: {type(e).__name__}: {e}")
                    failed.append(name)
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} tables failed: {', '.join(failed)}")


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

    def one(con: duckdb.DuckDBPyConnection, name: OewsFile) -> None:
        lf: LakeFrame = scan_oews(con, name)
        print(
            f"{bls_table(name):<35} {len(lf.to_native()):>12,} rows  "
            + ", ".join(f"{c} {d}" for c, d in lf.collect_schema().items()),
            flush=True,
        )

    _each("read", names or OEWS_FILES, one)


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

    def one(con: duckdb.DuckDBPyConnection, table: OewsTable) -> None:
        write_oews(con, table, OEWS_BUILDS[table](con))
        by: list[str] = ["year", "geo_type"] if table == "oews_geo" else ["year"]
        for *labels, rows in collect(
            scan_oews(con, table).group_by(*by).agg(nw.len()).sort(*by)
        ).rows():
            name: str = " ".join(map(str, [f"lake.{BLS_DATA}.{table}", *labels]))
            print(f"{name:<40} {rows:>12,} rows", flush=True)

    _each("write", tables or OEWS_TABLES, one)
