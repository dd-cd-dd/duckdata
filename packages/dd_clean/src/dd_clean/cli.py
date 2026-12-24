"""``dd-clean``: the cyclopts entrypoint. Results go to stdout, failures to stderr via loguru."""

import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Annotated, Final, Literal

import duckdb
import polars as pl
from loguru import logger

from dd_clean import bls, fred
from dd_clean.ffiec import hmda
from dd_clean.orcl import rcl
from dd_flock import lakes
from duckdata import LAKE, open_lake
from duckify import App, Parameter

app: Final = App(
    name="dd-clean",
    help="Build friendly, analysis-ready tables from the lake's raw tables.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
)
bls_app: Final = App(
    name="bls",
    help="BLS: read the schemas of lake.raw.bls (from dd-scrape), write those of lake.data.bls.",
)
app.command(bls_app)
fred_app: Final = App(
    name="fred",
    help="FRED: read lake.raw.fred.series (from dd-scrape), write lake.data.fred.series.",
)
app.command(fred_app)
ffiec_app: Final = App(
    name="ffiec",
    help="FFIEC: read the snapshot files of lake.raw.ffiec.hmda (from dd-scrape), write "
    "lake.data.ffiec.hmda.",
)
app.command(ffiec_app)
orcl_app: Final = App(
    name="orcl",
    help="The Registrar of Consultant Lobbyists: read the crawl in lake.raw.orcl.rcl (from "
    "dd-scrape), write lake.data.orcl.rcl.",
)
app.command(orcl_app)

_FAILURES: Final = (
    ValueError,
    AssertionError,
    OSError,
    duckdb.Error,
    pl.exceptions.PolarsError,
)
"""What one table can fail with and the run still goes on. ``OSError`` is a write that could not be
staged (``dd_flock.pages.CloudflareError``, niquests' own), which the lake then does not hold."""

type BlsFile = bls.OewsFile | bls.CesFile | bls.SaeFile | bls.QcewFile
type BlsTable = (
    bls.OewsYearTable | bls.OewsSeriesTable | bls.CesTable | bls.SaeTable | bls.QcewTable
)


def chosen[T: str](names: Sequence[str], order: Sequence[T]) -> list[T]:
    """The tables of ``order`` that ``names`` names, itself or by its dataset; all for no name."""
    return [t for t in order if not names or t in names or t.partition(".")[0] in names]


def _each[T: str](
    mode: Literal["read", "write"],
    scopes: Sequence[str],
    todo: Sequence[T],
    run: Callable[[duckdb.DuckDBPyConnection, T], None],
) -> None:
    """``run`` each of ``todo`` on one lake connection; log a failure, carry on, then exit 1.

    Nothing is run, and the exit is 1, unless each live file of ``scopes`` is on this machine.
    """
    failed: list[T] = []
    try:
        with open_lake(mode) as con:
            lakes.require(con, *scopes)
            for name in todo:
                try:
                    run(con, name)
                except _FAILURES as e:
                    logger.error(f"{name}: {type(e).__name__}: {e}")
                    failed.append(name)
    except FileNotFoundError as e:
        sys.exit(str(e))
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    if failed:
        sys.exit(f"{len(failed)} of {len(todo)} tables failed: {', '.join(failed)}")


@bls_app.command(name="describe")
def describe(*names: BlsFile) -> None:
    """Print each raw BLS table's current rows and schema, checking it is what dd-clean expects.

    Run from the repo root; the lake is only read. One line per table on stdout, under its lake
    path (oe.series is lake.raw.bls.oews.series, ce.industry lake.raw.bls.ces.industry). Every
    schema ends with the three lineage columns dd-scrape stamps: dd_effective_date, dd_as_at_date,
    dd_sourced_at. A missing or drifted table is logged and the rest still run; exits 1 if any
    failed.

    Parameters
    ----------
    names
        BLS OEWS, CES and SAE files (oe.series, oe.data.1.AllData, ce.industry,
        ce.data.0.AllCESSeries, sm.series, sm.data.1.AllData, ...) and the tables of
        lake.raw.bls.qcew (qcew.qtrly_singlefile, qcew.annual_singlefile, qcew.area_titles, ...).
        Defaults to all.
    """
    files: Mapping[BlsFile, bls.Table] = {
        **bls.OEWS_FILES,
        **bls.CES_FILES,
        **bls.SAE_FILES,
        **bls.QCEW_FILES,
    }

    def one(con: duckdb.DuckDBPyConnection, name: BlsFile) -> None:
        lf: bls.LakeFrame = bls.scan(con, files[name])
        print(
            f"{files[name].name:<36} {len(lf.to_native()):>12,} rows  "
            + ", ".join(f"{c} {d}" for c, d in lf.collect_schema().items()),
            flush=True,
        )

    _each("read", (), chosen(names, list(files)), one)


type Wrote = Callable[[str, int], None]
type Yearly = Callable[[list[int], Callable[[int], None]], None]


def _qcew(
    con: duckdb.DuckDBPyConnection, table: bls.QcewTable, yearly: Yearly, wrote: Wrote
) -> None:
    """``build`` of one QCEW table: each wanted year through ``yearly``, a period at a time.

    Then ``bls.settle_qcew``, whatever failed: a period raw lacks, a stale ``preliminary``.
    """
    periods: list[bls.QcewPeriod] = bls.qcew_periods(con, bls.QCEW_TABLES[table].grain)

    def write_year(y: int) -> None:
        """Write each period of ``y`` in order; raise once all were tried."""
        failed: list[str] = []
        for period in [p for p in periods if p.year == y]:
            try:
                wrote(
                    f"{bls.QCEW_TABLES[table].name} {period.label}",
                    bls.write_qcew(con, table, period, bls.build_qcew(con, table, period)),
                )
            except _FAILURES as e:
                logger.error(f"{table} {period.label}: {type(e).__name__}: {e}")
                failed.append(period.label)
        if failed:
            raise ValueError(f"{', '.join(failed)} failed")

    try:
        yearly(sorted({p.year for p in periods}), write_year)
    finally:  # whatever --year and the tables named: no stale period, no stale flag
        for name, rows in bls.settle_qcew(con, table):
            wrote(name, rows)


@bls_app.command(name="build")
def build(
    *tables: BlsTable | Literal["oews", "ces", "sae", "qcew"],
    year: Annotated[tuple[int, ...], Parameter(metavar="YYYY", show_default=False)] = (),
) -> None:
    """Build the tables of lake.data.bls.oews, .ces, .sae and .qcew from their lake.raw.bls twins.

    Run from the repo root, on a migrated lake. Every live file of the datasets built, raw and
    clean, must be on this machine, or nothing is built and the exit is 1, naming the just pull to
    run. Each table is built and checked, then written in one transaction, so a build that fails a
    check keeps its previous rows. A failed table is logged and the rest still run; exits 1 if any
    failed.

    Every built row ends with the lineage of the raw rows it came from: dd_effective_date (the
    first day of the month BLS schedules the row's first release in), dd_as_at_date (the
    Last-Modified of the source file) and dd_sourced_at (the start of the dd-scrape run that
    downloaded it; never the build's own clock).

    Yearly tables: the seven OEWS workbook tables (oews.national_occupation,
    oews.national_industry, oews.national_ownership, oews.state, oews.metro,
    oews.metro_division, oews.nonmetro) are built from the all-data workbook of each year
    lake.raw.bls.oews holds (May 2011 on; oews.metro_division to May 2017), one year per
    transaction that replaces that year only. A QCEW table is built from each yearly file, one
    period per transaction: a quarterly table each quarter in order, an annual one the year.
    Each year (QCEW: each period) prints its rows on stdout as it lands
    (lake.data.bls.oews.state 2025 37,408 rows; lake.data.bls.qcew.county_quarterly 2026 Q1
    2,908,274 rows). A year or period that fails is logged and keeps its previous rows; the
    others still run and the table counts as failed. After a QCEW table's periods, a period that
    the current landings of lake.raw.bls.qcew lack is deleted from it, and preliminary is reset on
    every row of every QCEW table it is stale on (the latest quarterly year), whatever --year and
    the tables named; each prints its rows (lake.data.bls.qcew.county_annual preliminary reset
    2,947,425 rows).

    Whole tables: oews.series (the current time.series release), the CES and the SAE tables are
    replaced whole, as BLS restates every series at each release, and print their rows
    (lake.data.bls.oews.series 6,023,970 rows).

    Parameters
    ----------
    tables
        Each is a dataset (oews, ces, sae, qcew) or a table's path under lake.data.bls, built in
        this order whatever order they are named in: the seven OEWS workbook tables,
        oews.series, ces.monthly, ces.annual, ces.diffusion, ces.collection_rates, the nine SAE
        tables (sae.state_monthly, sae.state_annual, sae.metro_monthly, sae.metro_annual,
        sae.metro_division_monthly, sae.metro_division_annual, sae.new_york_city_monthly,
        sae.new_york_city_annual, sae.diffusion_index), and the twelve QCEW tables
        qcew.<geography>_<grain> (geography national, state, county, msa, microsa or csa; grain
        quarterly or annual). Defaults to all.
    year
        Build only these years of each yearly table (repeat: --year 2024 --year 2025); a year
        the lake holds no raw rows of fails that table, except that oews.metro_division skips
        the years after May 2017. Whole tables ignore it. Defaults to every year.
    """
    wanted: list[int] = sorted(set(year))

    def one(con: duckdb.DuckDBPyConnection, table: BlsTable) -> None:
        def wrote(name: str, rows: int) -> None:
            """Print the ``rows`` a polars write landed in ``name``: a table, or a year of it."""
            print(f"{name:<40} {rows:>12,} rows", flush=True)

        def yearly(available: list[int], write: Callable[[int], None]) -> None:
            """``write`` each wanted year, which prints its rows; raise once all were tried."""
            skipped: list[int] = [
                y for y in wanted if table == "oews.metro_division" and y > bls.DIVISIONS_THROUGH
            ]
            if missing := [y for y in wanted if y not in available and y not in skipped]:
                raise ValueError(
                    f"no raw rows of {', '.join(map(str, missing))} to build: the lake holds "
                    f"{', '.join(map(str, available))}"
                )
            years: list[int] = [y for y in available if not wanted or y in wanted]
            failed: list[int] = []
            for y in years:
                try:
                    write(y)
                except _FAILURES as e:
                    logger.error(f"{table} {y}: {type(e).__name__}: {e}")
                    failed.append(y)
            if failed:
                raise ValueError(
                    f"{len(failed)} of {len(years)} years failed: {', '.join(map(str, failed))}"
                )

        match table:
            case "oews.series":
                wrote(bls.OEWS_SERIES.name, bls.write_oews_series(con, bls.build_oews_series(con)))
            case (
                "oews.national_occupation"
                | "oews.national_industry"
                | "oews.national_ownership"
                | "oews.state"
                | "oews.metro"
                | "oews.metro_division"
                | "oews.nonmetro"
            ):
                yearly(
                    bls.oews_years(con, table),
                    lambda y: wrote(
                        f"{bls.OEWS_TABLES[table].name} {y}",
                        bls.write_oews(con, table, y, bls.build_oews(con, table, y)),
                    ),
                )
            case "ces.monthly" | "ces.annual" | "ces.diffusion" | "ces.collection_rates":
                wrote(
                    bls.CES_TABLES[table].name, bls.write_ces(con, table, bls.build_ces(con, table))
                )
            case (
                "sae.state_monthly"
                | "sae.state_annual"
                | "sae.metro_monthly"
                | "sae.metro_annual"
                | "sae.metro_division_monthly"
                | "sae.metro_division_annual"
                | "sae.new_york_city_monthly"
                | "sae.new_york_city_annual"
                | "sae.diffusion_index"
            ):
                wrote(bls.SAE_TABLES[table].name, bls.write_sae(con, table))
            case (
                "qcew.national_quarterly"
                | "qcew.state_quarterly"
                | "qcew.county_quarterly"
                | "qcew.msa_quarterly"
                | "qcew.microsa_quarterly"
                | "qcew.csa_quarterly"
                | "qcew.national_annual"
                | "qcew.state_annual"
                | "qcew.county_annual"
                | "qcew.msa_annual"
                | "qcew.microsa_annual"
                | "qcew.csa_annual"
            ):
                _qcew(con, table, yearly, wrote)

    order: list[BlsTable] = [
        *bls.OEWS_TABLES,
        "oews.series",
        *bls.CES_TABLES,
        *bls.SAE_TABLES,
        *bls.QCEW_TABLES,
    ]
    todo: list[BlsTable] = chosen(tables, order)
    datasets: dict[str, None] = dict.fromkeys(t.partition(".")[0] for t in todo)
    _each("write", [f"{layer}.bls.{d}" for d in datasets for layer in ("raw", "data")], todo, one)


@fred_app.command(name="build")
def fred_build(*tables: fred.FredTable | Literal["series"]) -> None:
    """Build the tables of lake.data.fred.series from lake.raw.fred.series and .catalog.

    Run from the repo root, on a migrated lake. Every live file of the FRED datasets, raw and
    clean, must be on this machine, or nothing is built and the exit is 1, naming the just pull to
    run. Each table is built from one lake snapshot and checked, then replaced whole in one
    transaction, so a build that fails a check keeps its previous rows, and prints its rows
    (lake.data.fred.series.observations N rows). A failed table is logged and the rest still run;
    exits 1 if any failed. A series scraped after the catalog was last crawled needs another crawl.

    series.observations holds every published version of every value, one row each: filter
    latest for today's values. Its lineage is the data's own, not the API's: dd_as_at_date is the
    value's ALFRED vintage (realtime_start, its publication date) at 00:00 America/Chicago, stored
    as UTC, or FRED's Last-Modified of the response where ALFRED holds no vintage (SP500, DJIA;
    as_at_basis says which); dd_effective_date is FRED's own date of the observation (the first
    day of a month, quarter or year, but the last day of a fiscal year; the stated day of a day or
    week), as in raw; dd_sourced_at is the dd-scrape run that downloaded the value, never the
    build's own clock.

    series.series has one row per series of observations (every table beside it is keyed by
    series_id first): its current title, units, frequency and seasonal adjustment, what its
    values cover (first_date, last_date, latest_values), how often and how recently new values
    landed (publications, last_publication, publication_periodicity), its popularity and its
    notes. It needs lake.raw.fred.catalog for group_popularity and fails catalog_found, naming
    the crawl to run, without it. Its lineage is aggregated over the series'
    observations rows: dd_as_at_date its latest publication, dd_effective_date the last period
    FRED dates, dd_sourced_at the last run that downloaded a value.

    series._releases has a row per release interval of each series of observations: the release
    that carried it, with its name, link and notes as they read then, over the realtime days it
    did (a rename or new notes starts a row; null days for a series ALFRED does not hold), and
    current on today's row. Each row keeps the lineage of the raw row it states: dd_as_at_date is
    when FRED generated the release response, never a vintage.

    series._catalog, series._categories and series._sources hold every series of FRED's catalog,
    not only those of observations, and flag scraped (true exactly where observations holds the
    series): filter scraped for the series the lake holds values of. They need
    lake.raw.fred.catalog and fail series_found, naming the crawl to run, without it.

    series._catalog has a row per catalog series: its labels as of the crawl (title, units,
    frequency, seasonal adjustment, observation dates, last_updated, popularity, notes) and the
    release carrying it today (release_id, release_name). series.series has the fresher labels of
    a scraped series. It fails release_agrees, naming the crawl to run, where the crawl and the
    series scrape disagree on a scraped series' release.

    series._categories has a row per series and category FRED files it in directly (a series can
    have several), with the category's path from the root over major, minor and detail_1 to
    detail_7 (null below the leaf). Each row keeps the lineage of the catalog row it states:
    dd_as_at_date is when FRED generated that page, dd_sourced_at the crawl.

    series._sources has a row per series and source of the release the catalog puts the series
    on today (a release can have several), with the source's name and link. It fails
    release_agrees as series._catalog does. Each row keeps the later lineage of the catalog's
    release_series and source_releases rows it joins.

    series._fred_tags has a row per FRED tag of each series (its licence class, frequency, place,
    source and so on, by group_id; FRED keeps no tag history). Each row keeps the lineage of the
    raw tag row: dd_as_at_date is when FRED generated the tags response, dd_sourced_at the scrape.

    Parameters
    ----------
    tables
        Each is the dataset (series) or a table's path under lake.data.fred: series.observations,
        series.series, series._releases, series._catalog, series._categories, series._sources,
        series._fred_tags. Built in that order whatever order they are named in (the series tables
        are checked against observations). Defaults to all.
    """

    def one(con: duckdb.DuckDBPyConnection, table: fred.FredTable) -> None:
        match table:
            case "series.observations":
                print(
                    f"{fred.OBSERVATIONS.name:<40} {fred.write_observations(con):>12,} rows",
                    flush=True,
                )
            case "series.series":
                print(f"{fred.SERIES.name:<40} {fred.write_series(con):>12,} rows", flush=True)
            case "series._releases":
                print(f"{fred.RELEASES.name:<40} {fred.write_releases(con):>12,} rows", flush=True)
            case "series._catalog":
                print(
                    f"{fred.SERIES_CATALOG.name:<40} {fred.write_series_catalog(con):>12,} rows",
                    flush=True,
                )
            case "series._categories":
                print(
                    f"{fred.CATEGORIES.name:<40} {fred.write_categories(con):>12,} rows",
                    flush=True,
                )
            case "series._sources":
                print(f"{fred.SOURCES.name:<40} {fred.write_sources(con):>12,} rows", flush=True)
            case "series._fred_tags":
                print(
                    f"{fred.FRED_TAGS.name:<40} {fred.write_fred_tags(con):>12,} rows",
                    flush=True,
                )

    order: list[fred.FredTable] = [
        "series.observations",
        "series.series",
        "series._releases",
        "series._catalog",
        "series._categories",
        "series._sources",
        "series._fred_tags",
    ]
    _each("write", ("raw.fred", "data.fred.series"), chosen(tables, order), one)


@ffiec_app.command(name="build")
def ffiec_build(
    *tables: hmda.HmdaTable | Literal["hmda"],
    year: Annotated[tuple[int, ...], Parameter(metavar="YYYY", show_default=False)] = (),
) -> None:
    """Build the tables of lake.data.ffiec.hmda from the snapshot files of lake.raw.ffiec.hmda.

    Run from the repo root, on a migrated lake. Every live file of the dataset, raw and clean, must
    be on this machine, or nothing is built and the exit is 1, naming the just pull to run. Each
    table is built for each activity year raw holds a snapshot file of, one transaction per table
    and year that replaces that year only, every read of it pinned to one lake snapshot, and prints
    its rows as it lands (lake.data.ffiec.hmda.loans 2024 12,229,298 rows). A year that fails
    a check is logged and keeps its previous rows; the other years still run and the table counts
    as failed; exits 1 if any failed. The dynamic files stay in raw.

    loans holds one row per snapshot LAR record, keyed by loan_id, the raw row's DuckLake rowid:
    the same on every read of one landing, other in each landing, so a year landed again must be
    rebuilt in every table (each table but loans and filers checks that loans holds the current
    landing's keys, keys_in_loans, and fails otherwise). A loan-grain year is built
    in bands of 1,000,000 rowids streamed into one insert, which DuckDB sorts whole (about 14.5 GB
    peak RSS on the largest year). Every row ends with the raw row's lineage: dd_effective_date
    (March 1 after the activity year, the filing deadline), dd_as_at_date (the Last-Modified of the
    snapshot zip) and dd_sourced_at (the dd-scrape run that downloaded it; never the build's own
    clock).

    Parameters
    ----------
    tables
        Each is the dataset (hmda) or a table's path under lake.data.ffiec: hmda.filers, hmda.loans,
        hmda.applicants, hmda.underwriting, hmda.repayment_terms,
        hmda.origination_fees, hmda.subject_properties, hmda.census_tracts.
        Built in that order whatever order they are named in (loans before the tables that
        check against it). Defaults to all eight.
    year
        Build only these activity years (repeat: --year 2023 --year 2024); a year raw holds no
        snapshot file of fails the table. Defaults to every year raw holds.
    """
    wanted: list[int] = sorted(set(year))

    def one(con: duckdb.DuckDBPyConnection, table: hmda.HmdaTable) -> None:
        available: list[int] = hmda.years(con, table)
        if not available:
            raise ValueError(
                "raw holds no snapshot file to build from: just scrape --from-scratch ffiec hmda"
            )
        if missing := [y for y in wanted if y not in available]:
            raise ValueError(
                f"no snapshot file of {', '.join(map(str, missing))} to build: raw holds "
                f"{', '.join(map(str, available))}"
            )
        years: list[int] = [y for y in available if not wanted or y in wanted]
        failed: list[int] = []
        for y in years:
            try:
                rows: int = hmda.write(con, table, y)
                print(f"{hmda.TABLES[table].name + ' ' + str(y):<48} {rows:>12,} rows", flush=True)
            except _FAILURES as e:
                logger.error(f"{table} {y}: {type(e).__name__}: {e}")
                failed.append(y)
        if failed:
            raise ValueError(
                f"{len(failed)} of {len(years)} years failed: {', '.join(map(str, failed))}"
            )

    _each("write", ("raw.ffiec.hmda", "data.ffiec.hmda"), chosen(tables, list(hmda.TABLES)), one)


@orcl_app.command(name="build")
def orcl_build(*tables: rcl.RclTable | Literal["rcl"]) -> None:
    """Build the tables of lake.data.orcl.rcl from the crawl in lake.raw.orcl.rcl.

    Run from the repo root, on a migrated lake. Every live file of the dataset, raw and clean, must
    be on this machine, or nothing is built and the exit is 1, naming the just pull to run. Every
    table is built from one lake snapshot and checked, then those that passed are replaced whole in
    one transaction and print their rows (lake.data.orcl.rcl.returns N rows). A table that fails is
    logged, with what a person should do where its check asks one, and keeps its previous rows;
    exits 1 if any failed or was held back.

    The ten tables tied to the register (registrants, register_editions, officers, returns,
    return_clients, clients, client_page_registrants, quarterly_file_clients, bulk_files,
    civil_penalties) share ids and counts, so they are built together, whichever is named, and if
    one fails all ten keep their previous rows; only civil_penalties holds back no other. The three
    of the statements of accounts (accounts_years, accounts_documents, accounts_pages) depend on no
    other table and are written whatever fails beside them. A statement whose figures nobody has
    read yet fails accounts_years alone: read it into dd_clean/orcl/rcl/_accounts_figures.py and
    build again.

    Every row ends with its raw rows' lineage, the latest where rows merge: dd_effective_date (the
    first day after the quarter a return, a client's page or a quarterly file tells of; a register
    file's own date; else the day the page was read or the statement published), dd_as_at_date (when
    the page or file was served) and dd_sourced_at (the dd-scrape run that read it, never the
    build's own clock).

    Parameters
    ----------
    tables
        Each is the dataset (rcl) or a table's path under lake.data.orcl: the ten above as
        rcl.registrants, ..., or rcl.accounts_years, rcl.accounts_documents, rcl.accounts_pages.
        Defaults to all thirteen.
    """
    try:
        with open_lake("write") as con:
            lakes.require(con, "raw.orcl.rcl", "data.orcl.rcl")
            try:
                done: rcl.Written = rcl.write(con, chosen(tables, rcl.TABLES))
            except (ValueError, OSError, duckdb.Error) as e:
                sys.exit(f"nothing written: {type(e).__name__}: {e}")
    except FileNotFoundError as e:
        sys.exit(str(e))
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")
    for name, rows in done.rows.items():
        print(f"{f'lake.data.orcl.{name}':<44} {rows:>12,} rows", flush=True)
    for name, failure in done.failed.items():
        logger.error(f"{name}: {type(failure).__name__}: {failure}")
    if done.failed:
        held: str = (
            f"; {len(done.held_back)} held back, as the register's tables change together: "
            f"{', '.join(done.held_back)}"
            if done.held_back
            else ""
        )
        sys.exit(
            f"{len(done.failed)} of {len(done.rows) + len(done.failed) + len(done.held_back)} "
            f"tables failed: {', '.join(done.failed)}{held}"
        )
