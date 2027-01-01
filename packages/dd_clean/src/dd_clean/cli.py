"""``dd-clean``: the cyclopts entrypoint. Results go to stdout, failures to stderr via loguru."""

import sys
from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager
from functools import partial
from typing import Annotated, Final, Literal

import duckdb
import polars as pl
from loguru import logger

from dd_clean import bls, fred, gleif
from dd_clean.ffiec import hmda
from dd_clean.house import disbursement_scans as house_disbursement_scans
from dd_clean.house import disbursements as house_disbursements
from dd_clean.house import financial_disclosures as house_financial_disclosures
from dd_clean.house import foreign_travel as house_foreign_travel
from dd_clean.house import gift_travel as house_gift_travel
from dd_clean.house import lobbying_disclosures as house_lobbying_disclosures
from dd_clean.house import members as house_members
from dd_clean.house import post_employment as house_post_employment
from dd_clean.house import printed_financial_disclosures as house_printed_financial_disclosures
from dd_clean.orcl import rcl
from dd_clean.senate import disbursements as senate_disbursements
from dd_clean.senate import financial_disclosures as senate_financial_disclosures
from dd_clean.senate import gift_travel as senate_gift_travel
from dd_clean.senate import lobbying_disclosures as senate_lobbying_disclosures
from dd_clean.senate import members as senate_members
from dd_clean.senate import post_employment as senate_post_employment
from dd_flock import lakes
from duckdata import LAKE, open_lake
from duckdata.registry import LAYERS, KnownDatasetName, SourceName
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
gleif_app: Final = App(
    name="gleif",
    help="GLEIF: read the Golden Copy and the code lists in lake.raw.gleif (from dd-scrape), write "
    "lake.data.gleif.golden_copy and .code_lists.",
)
app.command(gleif_app)

type Build = Callable[[duckdb.DuckDBPyConnection], Mapping[str, int]]
"""Build a dataset's tables on a connection that writes: the rows written, by the table's path."""

BUILDS: Final[Mapping[KnownDatasetName, Build]] = {
    # "<source>.<dataset>": <its module>.build,
    # first, as the rest of the House and Senate find the Bioguide ID of a name in house.members
    "house.members": house_members.build,
    "senate.members": senate_members.build,
    "house.financial_disclosures": house_financial_disclosures.build,
    "senate.financial_disclosures": senate_financial_disclosures.build,
    "house.gift_travel": house_gift_travel.build,
    "senate.gift_travel": senate_gift_travel.build,
    "house.lobbying_disclosures": house_lobbying_disclosures.build,
    "house.disbursements": house_disbursements.build,
    "house.post_employment": house_post_employment.build,
    "senate.post_employment": senate_post_employment.build,
    "house.foreign_travel": house_foreign_travel.build,
    "senate.lobbying_disclosures": senate_lobbying_disclosures.build,
    "house.disbursement_scans": house_disbursement_scans.build,
    "house.printed_financial_disclosures": house_printed_financial_disclosures.build,
    "senate.disbursements": senate_disbursements.build,
}
"""The datasets of the sources that have no app above, each built whole, in this order."""

type BlsFile = bls.OewsFile | bls.CesFile | bls.SaeFile | bls.QcewFile
type BlsTable = (
    bls.OewsYearTable | bls.OewsSeriesTable | bls.CesTable | bls.SaeTable | bls.QcewTable
)


def chosen[T: str](names: Sequence[str], order: Sequence[T]) -> list[T]:
    """The tables of ``order`` that ``names`` names, itself or by its dataset; all for no name."""
    return [t for t in order if not names or t in names or t.partition(".")[0] in names]


def _needs(source: SourceName, todo: Sequence[str]) -> list[str]:
    """The schemas, raw and clean, of the datasets whose tables a build of ``todo`` writes."""
    datasets: dict[str, None] = dict.fromkeys(t.partition(".")[0] for t in todo)
    return [f"lake.{layer}.{source}.{dataset}" for dataset in datasets for layer in LAYERS]


@contextmanager
def _lake(
    mode: Literal["read", "write"], scopes: Sequence[str]
) -> Generator[duckdb.DuckDBPyConnection]:
    """``open_lake``, or exit 1: also unless each live file of ``scopes`` is on this machine."""
    try:
        with open_lake(mode) as con:
            lakes.require(con, *scopes)
            yield con
    except FileNotFoundError as e:
        sys.exit(str(e))
    except duckdb.Error as e:
        sys.exit(f"cannot open the lake {LAKE}: {e}")


def _tried[T](what: str, todo: Mapping[str, T], run: Callable[[T], None], of: str = "") -> None:
    """``run`` each of ``todo``; log a failure and carry on, then a ``ValueError`` naming them.

    ``what`` they are is for that error, ``of`` goes before each name in the log.
    """
    failed: list[str] = []
    for name, one in todo.items():
        try:
            run(one)
        # OSError: a write that could not be staged on Cloudflare, so not in the lake
        except (ValueError, AssertionError, OSError, duckdb.Error, pl.exceptions.PolarsError) as e:
            logger.error(f"{of}{name}: {type(e).__name__}: {e}")
            failed.append(name)
    if failed:
        raise ValueError(f"{len(failed)} of {len(todo)} {what} failed: {', '.join(failed)}")


def _each[T: str](
    mode: Literal["read", "write"],
    scopes: Sequence[str],
    todo: Sequence[T],
    run: Callable[[duckdb.DuckDBPyConnection, T], None],
) -> None:
    """``run`` each table of ``todo`` on one ``_lake`` connection; exit 1 if any failed."""
    with _lake(mode, scopes) as con:
        try:
            _tried("tables", {t: t for t in todo}, partial(run, con))
        except ValueError as e:
            sys.exit(str(e))


def _yearly(
    table: str, years: Sequence[int], available: Sequence[int], write: Callable[[int], None]
) -> None:
    """``write`` each of ``years`` of ``table``; a ``ValueError`` if raw lacks one or one failed."""
    if missing := [y for y in years if y not in available]:
        raise ValueError(
            f"raw holds nothing of {', '.join(map(str, missing))} to build from, only of "
            f"{', '.join(map(str, available))}"
        )
    _tried("years", {str(y): y for y in years}, write, f"{table} ")


def _wrote(name: str, rows: int) -> None:
    """Print the ``rows`` that landed in ``name``: a table, or a year or period of it."""
    print(f"{name:<48} {rows:>12,} rows", flush=True)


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


def _qcew(con: duckdb.DuckDBPyConnection, table: bls.QcewTable, wanted: Sequence[int]) -> None:
    """``build`` of one QCEW table: each wanted year, a period at a time.

    Then ``bls.settle_qcew``, whatever failed: a period raw lacks, a stale ``preliminary``.
    """
    target = bls.QCEW_TABLES[table]
    periods: list[bls.QcewPeriod] = bls.qcew_periods(con, target.grain)
    available: list[int] = sorted({p.year for p in periods})

    def write(period: bls.QcewPeriod) -> None:
        _wrote(f"{target.name} {period.label}", bls.write_qcew(con, table, period))

    def write_year(y: int) -> None:
        _tried("periods", {p.label: p for p in periods if p.year == y}, write, f"{table} ")

    try:
        _yearly(table, wanted or available, available, write_year)
    finally:  # whatever --year and the tables named: no stale period, no stale flag
        for changed, rows in bls.settle_qcew(con, table):
            _wrote(changed, rows)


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
        qcew.GEOGRAPHY_GRAIN (geography national, state, county, msa, microsa or csa; grain
        quarterly or annual). Defaults to all.
    year
        Build only these years of each yearly table (repeat: --year 2024 --year 2025); a year
        the lake holds no raw rows of fails that table, except that oews.metro_division skips
        the years after May 2017. Whole tables ignore it. Defaults to every year.
    """
    wanted: list[int] = sorted(set(year))

    def one(con: duckdb.DuckDBPyConnection, table: BlsTable) -> None:
        if table == "oews.series":
            _wrote(bls.OEWS_SERIES.name, bls.write_oews_series(con))
        elif table in bls.OEWS_TABLES:
            available: list[int] = bls.oews_years(con, table)
            years: list[int] = [
                y
                for y in wanted or available
                if table != "oews.metro_division" or y <= bls.DIVISIONS_THROUGH
            ]

            def write_year(y: int) -> None:
                _wrote(f"{bls.OEWS_TABLES[table].name} {y}", bls.write_oews(con, table, y))

            _yearly(table, years, available, write_year)
        elif table in bls.CES_TABLES:
            _wrote(bls.CES_TABLES[table].name, bls.write_ces(con, table))
        elif table in bls.SAE_TABLES:
            _wrote(bls.SAE_TABLES[table].name, bls.write_sae(con, table))
        elif table in bls.QCEW_TABLES:
            _qcew(con, table, wanted)

    order: list[BlsTable] = [
        *bls.OEWS_TABLES,
        "oews.series",
        *bls.CES_TABLES,
        *bls.SAE_TABLES,
        *bls.QCEW_TABLES,
    ]
    todo: list[BlsTable] = chosen(tables, order)
    _each("write", _needs("bls", todo), todo, one)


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
        _wrote(f"lake.data.fred.{table}", fred.WRITERS[table](con))

    todo: list[fred.FredTable] = chosen(tables, list(fred.WRITERS))
    _each("write", [*_needs("fred", todo), "lake.raw.fred.catalog"], todo, one)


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

        def write_year(y: int) -> None:
            _wrote(f"{hmda.TABLES[table].name} {y}", hmda.write(con, table, y))

        _yearly(table, wanted or available, available, write_year)

    todo: list[hmda.HmdaTable] = chosen(tables, list(hmda.TABLES))
    _each("write", _needs("ffiec", todo), todo, one)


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
    todo: list[rcl.RclTable] = chosen(tables, rcl.TABLES)
    with _lake("write", _needs("orcl", todo)) as con:
        try:
            done: rcl.Written = rcl.write(con, todo)
        except (ValueError, OSError, duckdb.Error) as e:
            sys.exit(f"nothing written: {type(e).__name__}: {e}")
    for name, rows in done.rows.items():
        _wrote(f"lake.data.orcl.{name}", rows)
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


@gleif_app.command(name="build")
def gleif_build(*tables: gleif.CodeListName | Literal["golden_copy", "code_lists"]) -> None:
    """Build lake.data.gleif.code_lists and lake.data.gleif.golden_copy from what raw last landed.

    Run from the repo root, on a migrated lake. Every live file of the datasets built, raw and
    clean, must be on this machine, or nothing is built and the exit is 1, naming the just pull to
    run. Each prints its rows. What fails is logged, keeps its previous rows and holds back nothing
    else; exits 1 if any failed. What to do when a check refuses is in clean_tables.md, in
    docs/knowledge-base/gleif/golden_copy and in docs/knowledge-base/gleif/code_lists.

    code_lists: each list is built, checked, and replaced in a transaction of its own. The issuers
    are two tables, issuers and issuer_jurisdictions, replaced together.

    golden_copy: its nine tables are of one publish, so they are built from one lake snapshot,
    checked, and replaced whole in one transaction, with 8 GB of memory. If a check fails or GLEIF
    has a code this does not know, all nine keep their previous rows.

    Every row ends with its raw row's lineage: dd_as_at_date (the publish; when GLEIF put a
    list's file on its site, or its API served the list), dd_effective_date (its UTC day) and
    dd_sourced_at (the dd-scrape run that landed it).

    Parameters
    ----------
    tables
        Each is a dataset (golden_copy, code_lists) or one of the lists: code_lists.legal_forms,
        code_lists.roles, code_lists.registration_authorities, code_lists.jurisdictions,
        code_lists.regions, code_lists.countries, code_lists.issuers. Built in that order, the
        golden copy last. Defaults to all.
    """

    def one(
        con: duckdb.DuckDBPyConnection, name: gleif.CodeListName | Literal["golden_copy"]
    ) -> None:
        if name == "golden_copy":
            for part, rows in gleif.write(con).items():
                _wrote(f"lake.data.gleif.golden_copy.{part}", rows)
        else:
            for part, rows in gleif.write_code_list(con, name).items():
                _wrote(f"lake.data.gleif.code_lists.{part}", rows)

    order: list[gleif.CodeListName | Literal["golden_copy"]] = [*gleif.CODE_LISTS, "golden_copy"]
    todo: list[gleif.CodeListName | Literal["golden_copy"]] = chosen(tables, order)
    _each("write", _needs("gleif", todo), todo, one)


def whole(source: str, builds: Mapping[KnownDatasetName, Build]) -> App:
    """The app of ``source``: its ``build`` runs those of ``builds`` that are the source's."""
    of: dict[str, Build] = {
        key.partition(".")[2]: build
        for key, build in builds.items()
        if key.startswith(f"{source}.")
    }

    def build(*datasets: str) -> None:
        if unknown := sorted(set(datasets) - set(of)):
            sys.exit(f"{source} has no dataset {', '.join(unknown)}: {', '.join(of)}")

        def one(dataset: str) -> None:
            # a connection of its own: a build may leave settings, macros and temp tables on it
            with open_lake("write") as con:
                for name, rows in of[dataset](con).items():
                    _wrote(name, rows)

        todo: list[str] = chosen(datasets, list(of))
        scopes = [f"lake.{layer}.{source}.{dataset}" for dataset in todo for layer in LAYERS]
        with _lake("read", scopes):
            pass  # a file missing of any ends it before the first is built
        try:
            _tried("datasets", {dataset: dataset for dataset in todo}, one)
        except ValueError as e:
            sys.exit(str(e))

    sub: App = App(
        name=source, help=f"Read lake.raw.{source} (from dd-scrape), write lake.data.{source}."
    )
    sub.command(
        build,
        step={"name": f"{__name__}.{source}_build"},  # DBOS wants another for each source
        name="build",
        help=f"Build the tables of lake.data.{source} from lake.raw.{source}, of the datasets "
        f"named or of all: {', '.join(of)}. Run from the repo root, on a migrated lake that has "
        "every live file of those datasets, raw and clean, on this machine. Each table prints its "
        "rows as it is written. A dataset that fails is logged and the rest still run; exits 1 if "
        "any failed.",
    )
    return sub


for _source in dict.fromkeys(key.partition(".")[0] for key in BUILDS):
    app.command(whole(_source, BUILDS))
