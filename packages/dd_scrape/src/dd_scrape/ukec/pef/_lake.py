"""One run's downloads into ``lake.raw.ukec.pef``: sixteen tables replaced in one transaction.

``land`` reads exactly the files ``fetch`` yielded, with polars, under ``_schemas``: the JSON search
pages by key name (the server's key order moves), the CSVs as text, the period lists and the emblem
bytes as sent. Every table of ``incubator/V27__raw_ukec_pef.sql`` is replaced whole, so the lake
holds one crawl, and only after every check has passed; a failure leaves the lake as it was. The
source sends no ``Last-Modified``, so nothing is skipped as unchanged: each run lands all of it.
The lineage rules are the sourcing page's (``docs/sourcing/ukec/PEF_political_finance.md``,
Lineage columns): ``dd_as_at_date`` is the stamp in the cache file's name (the response's
``Date``), ``dd_sourced_at`` the run's start.
"""

import gzip
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple

import duckdb
import polars as pl
from loguru import logger

from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Run
from dd_scrape.ukec.pef._schemas import HEADER, PAGE, PERIOD, ROW, CsvTable
from dd_scrape.ukec.pef._source import FIRST_YEAR, PAGE_ROWS, REGISTERS, Register
from duckdata import EFFECTIVE_DATE, LINEAGE, open_lake, table, transaction

type SearchTable = Literal[
    "search_assetsandliabilities",
    "search_registrations",
    "search_loans",
    "search_accounts",
    "search_donations",
    "search_spending",
]
type Table = Literal["reportingperiods", "search", "registrations_emblems"] | SearchTable | CsvTable

SEARCH: Final[Mapping[Register, SearchTable]] = {
    "Assetsandliabilities": "search_assetsandliabilities",
    "Registrations": "search_registrations",
    "Loans": "search_loans",
    "Accounts": "search_accounts",
    "Donations": "search_donations",
    "Spending": "search_spending",
}


class CsvFiles(NamedTuple):
    """A CSV table's files and the search table it is checked against."""

    pattern: str
    """The files: a regex of the cache name without its stamp."""
    glob: str
    """The same files as a glob in the run directory, for the message that says to delete them."""
    twin: SearchTable | None
    """The search table whose ``ECRef``s the files hold, exactly: on 2026-12-21 every CSV row was
    in the run's pages and every page row in a CSV, but the 2,211 donations with no
    ``AcceptedDate``, which no yearly file holds. None for the descriptions, one row per party
    description."""
    dated: bool
    """Whether the rows take ``twin``'s ``dd_effective_date`` by ``ecref``; else the CSV dates its
    own rows."""


CSV: Final[Mapping[CsvTable, CsvFiles]] = {
    "csv_assetsandliabilities": CsvFiles(
        r"csv_Assetsandliabilities",
        "csv_Assetsandliabilities_2*",
        "search_assetsandliabilities",
        dated=False,
    ),
    "csv_registrations": CsvFiles(
        r"csv_Registrations", "csv_Registrations_2*", "search_registrations", dated=False
    ),
    "csv_registrations_descriptions": CsvFiles(
        r"csv_Registrations_descriptions", "csv_Registrations_descriptions_*", None, dated=False
    ),
    "csv_loans": CsvFiles(r"csv_Loans", "csv_Loans_*", "search_loans", dated=True),
    "csv_accounts": CsvFiles(r"csv_Accounts", "csv_Accounts_*", "search_accounts", dated=True),
    "csv_donations": CsvFiles(
        r"csv_Donations_accepted_\d{4}", "csv_Donations_accepted_*", "search_donations", dated=True
    ),
    "csv_spending": CsvFiles(
        r"csv_Spending_period_\d+", "csv_Spending_period_*", "search_spending", dated=True
    ),
}
PARTITIONED: Final = frozenset({"csv_donations", "csv_spending"})
"""The CSV tables of one file per period, which carry the file's name in ``filename``."""
STAMPED: Final = r"_(\d{8}T\d{6}Z)\.gz$"
"""The cache stamp that ends a path: the response's ``Date``."""
AS_AT: Final = pl.col("path").str.extract(STAMPED).str.to_datetime(RUN_STAMP, time_zone="UTC")
"""A row's ``dd_as_at_date``, from the ``path`` of the file that held it."""
NAME: Final = pl.col("path").str.extract(r"([^/]+)" + STAMPED)
"""The cache name without its stamp: ``search_Loans_000050``, ``csv_Spending_period_3863``."""
FIRST_DAY: Final = date(FIRST_YEAR, 1, 1)
"""A date before PPERA's first year is a placeholder (``0001-01-01``, ``1900-01-01``)."""


def london(text: pl.Expr) -> pl.Expr:
    """A ``/Date(ms)/`` instant as its Europe/London date; null stays null, other text raises."""
    ms: pl.Expr = text.str.strip_prefix("/Date(").str.strip_suffix(")/").str.to_integer()
    return (
        pl.from_epoch(ms, "ms")
        .dt.replace_time_zone("UTC")
        .dt.convert_time_zone("Europe/London")
        .dt.date()
    )


def usable(day: pl.Expr) -> pl.Expr:
    """``day`` where it is from PPERA's first year on, else null: placeholders drop out."""
    return pl.when(day >= FIRST_DAY).then(day)


def lowercase(row: pl.Struct) -> list[pl.Expr]:
    """``row``'s keys as the lake's columns: each key, and each key of a nested list, lowercased."""
    return [
        (
            pl.col(f.name).list.eval(
                pl.element().struct.rename_fields([g.name.lower() for g in inner.fields])
            )
            if isinstance(f.dtype, pl.List) and isinstance(inner := f.dtype.inner, pl.Struct)
            else pl.col(f.name)
        ).alias(f.name.lower())
        for f in row.fields
    ]


def unexpected(read: object, declared: object, at: str = "") -> list[str]:
    """The keys of ``read``, a type polars inferred from a response, that ``declared`` lacks."""
    match read, declared:
        case pl.Struct(), pl.Struct():
            known: dict[str, object] = {f.name: f.dtype for f in declared.fields}
            return [
                miss
                for f in read.fields
                for miss in (
                    unexpected(f.dtype, known[f.name], f"{at}{f.name}.")
                    if f.name in known
                    else [f"{at}{f.name}"]
                )
            ]
        case pl.List(inner=pl.Struct() as r), pl.List(inner=pl.Struct() as d):
            return unexpected(r, d, at)
        case _:
            return []


def read_periods(lists: Mapping[Register, str]) -> pl.DataFrame:
    """The period lists as sent, one row per period, with ``searchtype``, ``path`` and ``end``.

    ``end`` is ``ReportingPeriodEndDate`` as a London date, the last fallback of a row's
    ``dd_effective_date``. A key no column declares raises.
    """
    frames: list[pl.DataFrame] = []
    for register, path in lists.items():
        with gzip.open(path, "rb") as fh:
            body: bytes = fh.read()
        if extra := unexpected(
            pl.read_json(body, infer_schema_length=None).to_struct().dtype, PERIOD
        ):
            raise ValueError(f"{path}: keys {extra} are in no column: declare them first")
        frames.append(
            pl.read_json(body, schema=PERIOD.to_schema()).with_columns(
                searchtype=pl.lit(register), path=pl.lit(path)
            )
        )
    return pl.concat(frames).with_columns(end=london(pl.col("ReportingPeriodEndDate")))


def read_register(
    register: Register, pages: Sequence[str], periods: pl.DataFrame, sourced_at: datetime
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """A register's search pages: its table, stamped, and each page's wrapper as sent.

    The pages must be one crawl: every page states the same ``Total``, a page starts at every
    multiple of ``PAGE_ROWS`` below it, and they hold exactly ``Total`` rows of distinct
    ``ECRef``. Else a ``ValueError`` names the pages to delete before ``--resume`` asks for them
    again. ``dd_effective_date`` is the London date of the first usable one of ``PublishedDate``,
    the day the report reached the Commission and the end of the row's reporting period; a
    registration's ``ApprovedDate``.
    """
    if not pages:
        raise ValueError(f"{register}: no search page in the run")
    page: pl.Struct = pl.Struct({**PAGE.to_schema(), "Result": pl.List(ROW[register])})
    bodies: list[bytes] = []
    for path in pages:  # every page: a nested list empty on one page shows its keys on another
        with gzip.open(path, "rb") as fh:
            bodies.append(fh.read())
    sent: pl.Schema = pl.scan_ndjson(b"\n".join(bodies), infer_schema_length=None).collect_schema()
    if extra := unexpected(pl.Struct(sent), page):
        raise ValueError(f"{register}: keys {extra} are in no column: declare them first")
    del bodies
    read: pl.DataFrame = (
        pl.scan_ndjson(list(pages), schema=page.to_schema(), include_file_paths="path")
        .with_columns(
            searchtype=pl.lit(register), start=NAME.str.extract(r"_(\d+)$").cast(pl.Int64)
        )
        .collect()
    )
    match read.select(
        pl.col("Total").unique().sort().implode(),
        pl.col("start").sort().implode(),
        pl.col("Result").list.len().sum(),
        pl.col("Result").explode().struct.field("ECRef").drop_nulls().n_unique(),
    ).row(0):
        case [[int(total)], list(starts), int(n), int(unique)] if (
            starts == list(range(0, max(total, 1), PAGE_ROWS)) and n == unique == total
        ):
            pass
        case [totals, _, n, unique]:
            raise ValueError(
                f"{register}: {len(pages):,} pages state Total {totals} and hold {n:,} rows of "
                f"{unique:,} ECRefs, not one crawl: delete {Path(pages[0]).parent}/search_"
                f"{register}_*.gz, then run again with --resume"
            )
    published: pl.Expr = usable(london(pl.col("publisheddate")))
    on: str | None = "reportingperiodid"
    match register:
        case "Donations":
            day: pl.Expr = pl.coalesce(
                published, usable(london(pl.col("reporteddate"))), pl.col("end")
            )
        case "Loans":
            day = pl.coalesce(published, pl.col("end"))
        case "Spending":
            day = pl.coalesce(
                published, usable(london(pl.col("returnsubmitteddate"))), pl.col("end")
            )
        case "Accounts":  # no period id: the period by its description, unique in the list
            day = pl.coalesce(published, usable(london(pl.col("submitteddate"))), pl.col("end"))
            on = "reportingperioddescription"
        case "Registrations" | "Assetsandliabilities":
            day = london(pl.col("approveddate"))
            on = None
    found: pl.LazyFrame = (
        read.lazy()
        .select("path", "start", "Result")
        .explode("Result")
        .unnest("Result")
        .select(*lowercase(ROW[register]), "start", "path")
    )
    if on is not None:
        found = found.join(
            periods.lazy()
            .filter(pl.col("searchtype") == register)
            .select(
                reportingperiodid="ReportingPeriodId",
                reportingperioddescription="ReportingPeriodDescription",
                end="end",
            )
            .select(on, "end"),
            on=on,
            how="left",
            validate="m:1",
        )
    rows: pl.DataFrame = (
        stamp(found, effective_date=day, as_at=AS_AT, sourced_at=sourced_at)
        .select(*(f.name.lower() for f in ROW[register].fields), "start", *LINEAGE)
        .collect()
    )
    return rows, read.drop("Result")


def read_csv(
    name: CsvTable, paths: Sequence[str], twin: pl.DataFrame | None, sourced_at: datetime
) -> pl.DataFrame:
    """A CSV table's files, every cell text as sent, stamped.

    ``twin`` is ``CSV[name].twin``'s ``ecref``, ``dd_effective_date`` and ``incsv`` (whether a
    CSV holds the row). ``dd_effective_date`` is the date ``twin`` holds for the row's ``ecref``
    where ``CSV[name].dated``; else the row's own ``ApprovedDate``, or
    ``DateDescriptionFirstApproved`` where a description has one. A header that is not
    ``HEADER[name]``, an ``ecref`` that repeats (but in the descriptions file), and ``ecref``s
    that are not those of ``twin``'s ``incsv`` rows raise ``ValueError``: the source changed
    between the CSVs and the pages (or a file is short), and the message names the files to
    delete before ``--resume``.
    """
    parts: list[pl.LazyFrame] = []
    for path in paths:
        scan: pl.LazyFrame = pl.scan_csv(path, infer_schema=False, encoding="utf8")
        if (got := tuple(scan.collect_schema().names())) != HEADER[name]:
            raise ValueError(f"{path}: header {list(got)} is not {list(HEADER[name])}")
        parts.append(scan.with_columns(path=pl.lit(path)))
    if not parts:
        raise ValueError(f"{name}: no file in the run")
    text: pl.LazyFrame = pl.concat(parts).select(
        *(pl.col(h).alias(h.lower()) for h in HEADER[name]),
        *((NAME.alias("filename"),) if name in PARTITIONED else ()),
        "path",
    )
    approved: pl.Expr = pl.col("approveddate").str.to_date("%d/%m/%Y")
    if twin is not None and CSV[name].dated:
        text = text.join(twin.lazy().drop("incsv"), on="ecref", how="left", validate="m:1")
        day: pl.Expr = pl.col(EFFECTIVE_DATE)
    elif name == "csv_registrations_descriptions":
        first: pl.Expr = pl.col("datedescriptionfirstapproved").str.to_datetime("%d/%m/%Y %H:%M:%S")
        day = pl.coalesce(first.dt.date(), approved)
    else:
        day = approved
    rows: pl.DataFrame = stamp(
        text, effective_date=day, as_at=AS_AT, sourced_at=sourced_at
    ).collect()
    if name != "csv_registrations_descriptions" and rows["ecref"].is_duplicated().any():
        raise ValueError(f"{name}: an ECRef repeats")
    if twin is not None:
        paged: pl.Series = twin.filter("incsv")["ecref"]
        strays: pl.Series = rows.filter(~pl.col("ecref").is_in(paged.implode()))["ecref"]
        unsent: pl.Series = paged.filter(~paged.is_in(rows["ecref"].implode()))
        if strays.len() or unsent.len():
            run_dir: Path = Path(paths[0]).parent
            raise ValueError(
                f"{name}: {strays.len():,} ECRefs in no search page of the run "
                f"{strays.head(3).to_list()}, {unsent.len():,} in the pages and no file "
                f"{unsent.head(3).to_list()}: the source changed between them. Delete "
                f"{run_dir}/{CSV[name].glob}.gz and run again with --resume, which asks for them "
                f"again; if they still differ, delete the register's search_*.gz pages too"
            )
    return rows.drop("path")


def read_emblems(
    paths: Sequence[str], registrations: pl.DataFrame, sourced_at: datetime
) -> pl.DataFrame:
    """The emblem images as sent, stamped with their first approval, else their party's."""
    bodies: list[bytes] = []
    for path in paths:
        with gzip.open(path, "rb") as fh:
            bodies.append(fh.read())
    approvals: pl.LazyFrame = (
        registrations.lazy()
        .select("approveddate", "partyemblems")
        .explode("partyemblems")
        .unnest("partyemblems")
        .drop_nulls("partyemblemid")
        .group_by("partyemblemid")
        .agg(
            pl.coalesce(london(pl.col("dateemblemfirstapproved")), london(pl.col("approveddate")))
            .min()
            .alias("day")
        )
    )
    return (
        stamp(
            pl.LazyFrame(
                {"path": list(paths), "content": bodies},
                schema={"path": pl.String, "content": pl.Binary},
            )
            .with_columns(partyemblemid=NAME.str.extract(r"_(\d+)$").cast(pl.Int64))
            .join(approvals, on="partyemblemid", how="left", validate="1:1"),
            effective_date=pl.col("day"),
            as_at=AS_AT,
            sourced_at=sourced_at,
        )
        .select("partyemblemid", "content", *LINEAGE)
        .collect()
    )


def write(con: duckdb.DuckDBPyConnection, name: Table, rows: pl.DataFrame) -> int:
    """Replace ``name``'s rows with ``rows`` inside the caller's transaction; how many.

    A row without a ``dd_effective_date`` raises ``ValueError`` before the lake is touched, and
    so does the lake writing another number of rows than ``rows`` holds.
    """
    if missing := rows[EFFECTIVE_DATE].null_count():
        first: tuple[object, ...] = rows.filter(pl.col(EFFECTIVE_DATE).is_null()).row(0)
        raise ValueError(
            f"{name}: {missing:,} rows have no {EFFECTIVE_DATE}, the first {first[:2]}"
        )
    con.register(name, rows.lazy().collect_batches(lazy=True))
    target: str = table("raw", "ukec.pef", name)
    con.execute(f"delete from {target}")  # noqa: S608
    wrote: list[tuple[object, ...]] = con.execute(
        f"insert into {target} by name from {name}"
    ).fetchall()
    con.unregister(name)
    if wrote != [(rows.height,)]:
        raise ValueError(f"{name}: the lake wrote {wrote}, the files hold {rows.height:,}")
    logger.info(f"{target}: {rows.height:,} rows")
    return rows.height


def land(run: Run, paths: Sequence[Path]) -> dict[Table, int]:
    """Replace every table of ``lake.raw.ukec.pef`` with ``paths``; the rows written to each.

    ``paths`` are the files ``fetch`` yielded for ``run``. Nothing lands unless all of them do,
    in one transaction: a ``ValueError`` where the run is not one consistent crawl (a register's
    pages, a CSV's ``ecref``s against them), where a response holds a key no column declares or
    a CSV another header, or where a row has no ``dd_effective_date``; a
    ``pl.exceptions.PolarsError`` for a value that is not its declared type or a date that is not
    ``/Date(ms)/``; a ``duckdb.Error`` for a null in a ``not null`` column or a lake not migrated
    through V27.
    """
    held: pl.DataFrame = pl.DataFrame({"path": [str(p) for p in paths]}, schema={"path": pl.String})
    if (unnamed := held.filter(NAME.is_null())).height:
        raise ValueError(f"not cache files of a run: {unnamed['path'].head(3).to_list()}")

    def files(pattern: str) -> list[str]:
        return held.filter(NAME.str.contains(f"^{pattern}$"))["path"].sort().to_list()

    def one(pattern: str) -> str:
        match files(pattern):
            case [path]:
                return path
            case many:
                raise ValueError(f"{pattern}: {len(many)} files in the run, not one")

    rows: dict[Table, int] = {}
    twins: dict[SearchTable, pl.DataFrame] = {}
    wrappers: list[pl.DataFrame] = []
    registrations: pl.DataFrame = pl.DataFrame()
    periods: pl.DataFrame = read_periods(
        {r: one(f"ReportingPeriods_{r}") for r in ("Donations", "Loans", "Accounts", "Spending")}
    )
    with open_lake("write") as con, transaction(con):
        rows["reportingperiods"] = write(
            con,
            "reportingperiods",
            stamp(
                periods.lazy().select("searchtype", *lowercase(PERIOD), "path"),
                effective_date=AS_AT.dt.date(),
                as_at=AS_AT,
                sourced_at=run.sourced_at,
            )
            .drop("path")
            .collect(),
        )
        for register in REGISTERS:
            found, wrapper = read_register(
                register, files(f"search_{register}_\\d{{6}}"), periods, run.sourced_at
            )
            rows[SEARCH[register]] = write(con, SEARCH[register], found)
            twins[SEARCH[register]] = found.select(
                "ecref",
                EFFECTIVE_DATE,
                incsv=pl.col("accepteddate").is_not_null() if register == "Donations" else True,
            )
            wrappers.append(wrapper)
            if register == "Registrations":
                registrations = found
        rows["search"] = write(
            con,
            "search",
            stamp(
                pl.concat(wrappers).lazy().select("searchtype", "start", *lowercase(PAGE), "path"),
                effective_date=AS_AT.dt.date(),
                as_at=AS_AT,
                sourced_at=run.sourced_at,
            )
            .drop("path")
            .collect(),
        )
        for csv, (pattern, _, twin, _) in CSV.items():
            rows[csv] = write(
                con,
                csv,
                read_csv(
                    csv, files(pattern), None if twin is None else twins[twin], run.sourced_at
                ),
            )
        rows["registrations_emblems"] = write(
            con,
            "registrations_emblems",
            read_emblems(files(r"Emblems_\d+"), registrations, run.sourced_at),
        )
    return rows
