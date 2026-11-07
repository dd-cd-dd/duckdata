"""``dd-clean``: the cyclopts entrypoint over every data source.

``dd-clean bls describe`` checks the raw BLS OEWS tables ``dd_clean`` reads.
"""

import sys
from typing import Final

import duckdb
import narwhals as nw
from cyclopts import App
from loguru import logger

from dd_clean import bls
from dd_clean.bls import OEWS_FILES, LakeFrame, OewsFile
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
