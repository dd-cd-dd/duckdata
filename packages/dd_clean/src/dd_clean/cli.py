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
    name="bls",
    help="BLS: read the schemas of lake.raw.bls (from dd-scrape), write those of lake.data.bls.",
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

    Run from the repo root; the lake is only read. One line per table on stdout, under its lake
    path (oe.series is lake.raw.bls.oews.series, ce.industry lake.raw.bls.ces.industry). Every
    schema ends with the three lineage columns dd-scrape stamps: dd_effective_date, dd_as_at_date,
    dd_sourced_at. A missing or drifted table is logged and the rest still run; exits 1 if any
    failed.

    Parameters
    ----------
    names
        BLS OEWS and CES files (oe.series, oe.data.1.AllData, ce.industry,
        ce.data.0.AllCESSeries, ...) and the tables of lake.raw.bls.qcew (qcew.qtrly_singlefile,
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
            f"{files[name].name:<36} {len(lf.to_native()):>12,} rows  "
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
    """Build the tables of lake.data.bls.oews, .ces and .qcew from their lake.raw.bls twins.

    Run from the repo root, after dd-scrape bls fetch and incubate migrate. Each table is built
    and checked inside DuckDB, then written in one transaction, so a build that fails a check
    keeps its previous rows. A CES table is replaced whole, as BLS restates every series each
    month. Prints each table's rows per year (and geo_type) on stdout. A failed table is logged
    and the rest still run; exits 1 if any failed.

    Every built row ends with the lineage of the raw rows it came from: dd_effective_date (the
    first day of the month BLS schedules the row's first release in), dd_as_at_date (the
    Last-Modified of the source file) and dd_sourced_at (the start of the dd-scrape run that
    downloaded it; never the build's own clock).

    An OEWS table is built from every yearly all-data workbook lake.raw.bls.oews holds (May 2011
    on) and a QCEW table from every yearly file, one year per transaction, its rows printed as
    each year lands. A year that fails is logged and keeps its previous rows; the other years
    still run and the table counts as failed.

    Parameters
    ----------
    tables
        oews.national, oews.geo, ces.monthly, ces.annual, qcew.quarterly, qcew.annual: each is
        its table's path under lake.data.bls. Defaults to the OEWS and CES tables: QCEW is
        opt-in, as its fetch is.
    """

    def one(
        con: duckdb.DuckDBPyConnection, table: bls.OewsTable | bls.CesTable | bls.QcewTable
    ) -> None:
        def landed(written: bls.Table, by: Sequence[str], year: int | None = None) -> None:
            """Print the rows ``written`` holds per ``by``: of ``year``, or of every year."""
            held: bls.LakeFrame = bls.scan(con, *written)
            for *labels, rows in bls.collect(
                (held if year is None else held.filter(nw.col("year") == year))
                .group_by(*by)
                .agg(nw.len())
                .sort(*by)
            ).rows():
                name: str = " ".join(map(str, [written.name, *labels]))
                print(f"{name:<40} {rows:>12,} rows", flush=True)

        def yearly(
            written: bls.Table, by: Sequence[str], years: list[int], write: Callable[[int], None]
        ) -> None:
            """``write`` each year, printing its rows as it lands; raise once all were tried."""
            failed: list[int] = []
            for year in years:
                try:
                    write(year)
                except (ValueError, AssertionError, duckdb.Error) as e:
                    logger.error(f"{table} {year}: {type(e).__name__}: {e}")
                    failed.append(year)
                    continue
                landed(written, by, year)
            if failed:
                raise ValueError(
                    f"{len(failed)} of {len(years)} years failed: {', '.join(map(str, failed))}"
                )

        match table:
            case "oews.national" | "oews.geo":
                yearly(
                    bls.OEWS_TABLES[table],
                    ["year", "geo_type"] if table == "oews.geo" else ["year"],
                    bls.oews_years(con),
                    lambda year: bls.write_oews(con, table, year, bls.build_oews(con, table, year)),
                )
            case "ces.monthly" | "ces.annual":
                bls.write_ces(con, table, bls.build_ces(con, table))
                landed(bls.CES_TABLES[table], ["year"])
            case "qcew.quarterly" | "qcew.annual":
                yearly(
                    bls.QCEW_TABLES[table],
                    ["year"],
                    bls.qcew_years(con, table),
                    lambda year: bls.write_qcew(con, table, year, bls.build_qcew(con, table, year)),
                )

    todo: Sequence[bls.OewsTable | bls.CesTable | bls.QcewTable] = tables or [
        *bls.OEWS_TABLES,
        *bls.CES_TABLES,
    ]
    _each("write", todo, one)
