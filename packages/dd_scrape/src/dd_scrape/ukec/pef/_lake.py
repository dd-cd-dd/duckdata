"""One run's downloads into ``lake.raw.ukec.pef``: sixteen tables replaced in one transaction.

``land`` reads exactly the files ``fetch`` yielded, with polars: the JSON under the types of the
lake's own columns, the CSVs as text, the emblem bytes as sent. The tables are those of
``incubator/V27__raw_ukec_pef.sql``, the one place their columns are declared: a column is a key
or a header of the source in lowercase, so a frame keeps the source's spelling and
``insert ... by name`` finds its columns, nested keys included, whatever the case and order. Every
table is replaced whole, so the lake holds one crawl, and only after every check has passed; a
failure leaves the lake as it was. The source sends no ``Last-Modified``, so nothing is skipped as
unchanged: each run lands all of it. The lineage rules are the sourcing page's
(``docs/sourcing/ukec/PEF_political_finance.md``, Lineage columns): ``dd_as_at_date`` is the stamp
in the cache file's name (the response's ``Date``), ``dd_sourced_at`` the run's start.
"""

import gzip
import re
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Final

import polars as pl
from loguru import logger

from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Run
from dd_scrape.ukec.pef._source import (
    FIRST_YEAR,
    PAGE_ROWS,
    REGISTERS,
    Register,
    period_lists,
)
from duckdata import EFFECTIVE_DATE, LINEAGE, open_lake, table, transaction

KIND: Final = re.compile(r"csv_[a-z]+(_descriptions)?|search_[a-z]+|reportingperiods|emblems")
"""What a cache file holds, from the start of its name in lowercase: the CSV or search table it
lands in (``csv_Donations_accepted_2025`` in ``csv_donations``, ``search_Loans_000050`` in
``search_loans``), a period list or an emblem."""
OURS: Final = frozenset({"searchtype", "start", "filename", *LINEAGE})
"""The columns that are no key or header of the source: the request's own values and the lineage."""
STAMPED: Final = r"_(\d{8}T\d{6}Z)\.gz$"
"""The cache stamp that ends a path: the response's ``Date``."""
AS_AT: Final = pl.col("path").str.extract(STAMPED).str.to_datetime(RUN_STAMP, time_zone="UTC")
"""A row's ``dd_as_at_date``, from the ``path`` of the file that held it."""
NAME: Final = pl.col("path").str.extract(r"([^/]+)" + STAMPED)
"""The cache name without its stamp: ``search_Loans_000050``, ``csv_Spending_period_3863``."""
LAST: Final = NAME.str.extract(r"_([^_]+)$")
"""The request's own value, which ends the name: a page's ``start``, an emblem's ID, a period
list's register."""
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


def spelled(declared: pl.Struct, sent: pl.Struct, at: str = "") -> tuple[pl.Struct, list[str]]:
    """``declared`` with each key as ``sent`` spells it, and the keys of ``sent`` it lacks.

    ``declared`` is a row of the lake, its keys lowercase; ``sent`` is the type polars inferred
    from the responses, which gives the source's spelling of each key and no type worth keeping (a
    key null on every row is ``Null``). The result reads a response strictly, in the lake's types
    and order. A key declared and not sent keeps its lowercase name and reads null; the keys of a
    nested list are matched the same way, a missing one named ``<list>.<key>``.
    """
    spelling: dict[str, pl.Field] = {f.name.lower(): f for f in sent.fields}
    known: set[str] = {column.name for column in declared.fields}
    extra: list[str] = [f"{at}{f.name}" for f in sent.fields if f.name.lower() not in known]
    fields: dict[str, pl.DataType | pl.datatypes.DataTypeClass] = {}
    for column in declared.fields:
        key: pl.Field = spelling.get(column.name, column)
        match column.dtype, key.dtype:
            case pl.List(inner=pl.Struct() as row), pl.List(inner=pl.Struct() as got):
                inner, more = spelled(row, got, f"{at}{key.name}.")
                fields[key.name] = pl.List(inner)
                extra += more
            case dtype, _:
                fields[key.name] = dtype
    return pl.Struct(fields), extra


def read_json(paths: Sequence[str], declared: pl.Struct, wrap: bytes = b"%b") -> pl.DataFrame:
    """The JSON files ``paths``, one row each, read as ``declared`` and with their ``path``.

    Every body goes through ``wrap`` (a period list is a bare array, which it makes an object's
    ``Result``) and they are read together, one a line, twice: once inferred, for the keys they
    send, then under ``spelled``. Inferred from every file, not the first: a nested list empty on
    one page shows its keys on another. A key that ``declared`` lacks is a ``ValueError``, a value
    that is not its declared type a ``pl.exceptions.PolarsError``, and so is a body that is not
    one line.
    """
    bodies: bytes = b"\n".join(wrap % gzip.decompress(Path(p).read_bytes()) for p in paths)
    sent: pl.Schema = pl.scan_ndjson(bodies, infer_schema_length=None).collect_schema()
    schema, extra = spelled(declared, pl.Struct(sent))
    if extra:
        raise ValueError(
            f"{paths[0]} and the {len(paths) - 1:,} files after it: keys {extra} are no column of "
            "the lake: declare them first"
        )
    return pl.read_ndjson(bodies, schema=schema.to_schema()).with_columns(
        path=pl.Series(paths, dtype=pl.String)
    )


def read_register(
    register: Register,
    pages: Sequence[str],
    page: pl.Struct,
    periods: pl.DataFrame,
    sourced_at: datetime,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """A register's search pages: its table, stamped, and each page's wrapper as sent.

    ``page`` is a response as the lake declares it: the wrapper's keys, ``result`` a list of the
    register's row. The pages must be one crawl: every page states the same ``Total``, a page
    starts at every multiple of ``PAGE_ROWS`` below it, and they hold exactly ``Total`` rows of
    distinct ``ECRef``. Else a ``ValueError`` names the pages to delete before ``--resume`` asks
    for them again. ``dd_effective_date`` is the London date of the first usable one of
    ``PublishedDate``, the day the report reached the Commission and the end of the row's
    reporting period (``periods``' ``end``); a registration's ``ApprovedDate``.
    """
    read: pl.DataFrame = read_json(pages, page).with_columns(
        searchtype=pl.lit(register), start=LAST.cast(pl.Int64)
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
    published: pl.Expr = usable(london(pl.col("PublishedDate")))
    on: str | None = "ReportingPeriodId"
    match register:
        case "Donations":
            day: pl.Expr = pl.coalesce(published, usable(london(pl.col("ReportedDate"))), "end")
        case "Loans":
            day = pl.coalesce(published, "end")
        case "Spending":
            day = pl.coalesce(published, usable(london(pl.col("ReturnSubmittedDate"))), "end")
        case "Accounts":  # no period id: the period by its description, unique in the list
            day = pl.coalesce(published, usable(london(pl.col("SubmittedDate"))), "end")
            on = "ReportingPeriodDescription"
        case "Registrations" | "Assetsandliabilities":
            day = london(pl.col("ApprovedDate"))
            on = None
    found: pl.LazyFrame = read.lazy().select("path", "start", "Result").explode("Result")
    found = found.unnest("Result")
    if on is not None:
        found = found.join(
            periods.lazy().filter(pl.col("searchtype") == register).select(on, "end"),
            on=on,
            how="left",
            validate="m:1",
        )
    rows: pl.LazyFrame = stamp(found, effective_date=day, as_at=AS_AT, sourced_at=sourced_at)
    return rows.drop("path", "end", strict=False).collect(), read.drop("Result")


def read_csv(
    paths: Sequence[str],
    header: Sequence[str],
    twin: pl.DataFrame | None,
    sourced_at: datetime,
    *,
    filename: bool,
) -> pl.DataFrame:
    """A CSV table's files, every cell text as sent, stamped.

    ``header`` is the lake's columns of the table, which every file's header must be but for
    case. ``twin`` is the ``ECRef``, ``dd_effective_date`` and ``incsv`` (whether a CSV holds the
    row) of the register's search table, which dates the rows: ``dd_effective_date`` is the date
    it holds for the row's ``ECRef``. The files must hold each ``incsv`` ``ECRef`` once and no
    other, else a ``ValueError`` (the source changed between the CSVs and the pages, or a file is
    short) names the files to delete before ``--resume``. With no ``twin``, the descriptions
    file, a row's date is its ``DateDescriptionFirstApproved``, or ``ApprovedDate`` where an
    entity has no description. ``filename`` adds the column of that name, the cache name of the
    row's file.
    """
    parts: list[pl.LazyFrame] = []
    for path in paths:
        scan: pl.LazyFrame = pl.scan_csv(path, infer_schema=False, encoding="utf8")
        got: list[str] = scan.collect_schema().names()
        if [h.lower() for h in got] != list(header):
            raise ValueError(f"{path}: header {got} is not the lake's columns {list(header)}")
        parts.append(scan.with_columns(path=pl.lit(path)))
    text: pl.LazyFrame = pl.concat(parts)
    if filename:
        text = text.with_columns(filename=NAME)
    if twin is None:
        first: pl.Expr = pl.col("DateDescriptionFirstApproved").str.to_date("%d/%m/%Y %H:%M:%S")
        day: pl.Expr = pl.coalesce(first, pl.col("ApprovedDate").str.to_date("%d/%m/%Y"))
    else:
        text = text.join(twin.lazy().drop("incsv"), on="ECRef", how="left", validate="m:1")
        day = pl.col(EFFECTIVE_DATE)
    rows: pl.DataFrame = stamp(
        text, effective_date=day, as_at=AS_AT, sourced_at=sourced_at
    ).collect()
    if twin is not None:
        refs: pl.DataFrame = pl.concat(
            [rows["ECRef"], twin.filter("incsv")["ECRef"]]
        ).value_counts()
        if (odd := refs.filter(pl.col("count") != 2)["ECRef"]).len():
            raise ValueError(
                f"{odd.len():,} ECRefs are not once in the CSV and once in the search pages of "
                f"the run, {odd.head(3).to_list()}: the source changed between them. Delete "
                f"{re.sub(r'(_[0-9]+)?' + STAMPED, '_*.gz', paths[0])} and run again with "
                "--resume, which asks for them again; if they still differ, delete the register's "
                "search_*.gz pages too"
            )
    return rows.drop("path")


def read_emblems(
    paths: Sequence[str], registrations: pl.DataFrame, sourced_at: datetime
) -> pl.DataFrame:
    """The emblem images as sent, stamped with their first approval, else their party's."""
    approvals: pl.LazyFrame = (
        registrations.lazy()
        .select("ApprovedDate", "PartyEmblems")
        .explode("PartyEmblems")
        .unnest("PartyEmblems")
        .drop_nulls("PartyEmblemId")
        .group_by("PartyEmblemId")
        .agg(
            pl.coalesce(london(pl.col("DateEmblemFirstApproved")), london(pl.col("ApprovedDate")))
            .min()
            .alias("day")
        )
    )
    images: pl.LazyFrame = pl.LazyFrame(
        {"path": paths, "content": [gzip.decompress(Path(p).read_bytes()) for p in paths]},
        schema={"path": pl.String, "content": pl.Binary},
    ).with_columns(PartyEmblemId=LAST.cast(pl.Int64))
    return (
        stamp(
            images.join(approvals, on="PartyEmblemId", how="left", validate="1:1"),
            effective_date=pl.col("day"),
            as_at=AS_AT,
            sourced_at=sourced_at,
        )
        .drop("path", "day")
        .collect()
    )


def land(run: Run, paths: Sequence[Path]) -> dict[str, int]:
    """Replace every table of ``lake.raw.ukec.pef`` with ``paths``; the rows written to each.

    ``paths`` are the files ``fetch`` yielded for ``run``. Nothing lands unless all of them do,
    in one transaction: a ``ValueError`` where the run is not one whole, consistent crawl (a
    register with no file, its pages, a CSV's ``ECRef``s against them), where a response holds a
    key no column declares or a CSV another header, or where the lake wrote another number of
    rows than the files hold; a ``pl.exceptions.PolarsError`` for a value that is not its declared
    type or a date that is not ``/Date(ms)/``; a ``duckdb.Error`` for a null in a ``not null``
    column (a row with no ``dd_effective_date`` among them) or a lake not migrated through V27.
    """
    files: defaultdict[str, list[str]] = defaultdict(list)
    for path in sorted(paths):
        if (kind := KIND.match(path.name.lower())) is None:
            raise ValueError(f"not a cache file of a run: {path}")
        files[kind[0]].append(str(path))
    least: dict[str, int] = {
        "reportingperiods": len(period_lists()),
        "csv_registrations_descriptions": 1,
        **{f"{kind}_{r.lower()}": 1 for kind in ("search", "csv") for r in REGISTERS},
    }
    if short := [kind for kind, n in least.items() if len(files[kind]) < n]:
        raise ValueError(f"not a whole run, {short} is short of files: run again with --resume")
    rows: dict[str, int] = {}
    with open_lake("write") as con, transaction(con):

        def declared(name: str) -> pl.Struct:
            """The source's keys or headers in the lake table ``name``, as polars types them."""
            columns: pl.Schema = pl.DataFrame(
                con.table(table("raw", "ukec.pef", name)).limit(0)
            ).schema
            return pl.Struct({c: dtype for c, dtype in columns.items() if c not in OURS})

        def write(name: str, frame: pl.DataFrame) -> None:
            """Replace the table ``name`` with ``frame``, its columns found by name."""
            con.register(name, frame.lazy().collect_batches(lazy=True))
            target: str = table("raw", "ukec.pef", name)
            con.execute(f"delete from {target}")  # noqa: S608
            wrote: list[tuple[object, ...]] = con.execute(
                f"insert into {target} by name from {name}"
            ).fetchall()
            con.unregister(name)
            if wrote != [(frame.height,)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, the files hold {frame.height:,}")
            logger.info(f"{target}: {frame.height:,} rows")
            rows[name] = frame.height

        lists: pl.DataFrame = read_json(
            files["reportingperiods"],
            pl.Struct({"result": pl.List(declared("reportingperiods"))}),
            b'{"Result":%b}',
        )
        periods: pl.DataFrame = (
            lists.explode("Result")
            .unnest("Result")
            .with_columns(searchtype=LAST, end=london(pl.col("ReportingPeriodEndDate")))
        )
        dated: pl.LazyFrame = stamp(
            periods.lazy().drop("end"),
            effective_date=AS_AT.dt.date(),
            as_at=AS_AT,
            sourced_at=run.sourced_at,
        )
        write("reportingperiods", dated.drop("path").collect())
        wrapper: pl.Struct = declared("search")
        wrappers: list[pl.DataFrame] = []
        found: dict[Register, pl.DataFrame] = {}
        for register in REGISTERS:
            name: str = f"search_{register.lower()}"
            page: pl.Struct = pl.Struct({**wrapper.to_schema(), "result": pl.List(declared(name))})
            found[register], sent = read_register(
                register, files[name], page, periods, run.sourced_at
            )
            write(name, found[register])
            wrappers.append(sent)
        dated = stamp(
            pl.concat(wrappers).lazy(),
            effective_date=AS_AT.dt.date(),
            as_at=AS_AT,
            sourced_at=run.sourced_at,
        )
        write("search", dated.drop("path").collect())
        for register in REGISTERS:
            name = f"csv_{register.lower()}"
            twin: pl.DataFrame = found[register].select(
                "ECRef",
                EFFECTIVE_DATE,
                incsv=pl.col("AcceptedDate").is_not_null() if register == "Donations" else True,
            )
            write(
                name,
                read_csv(
                    files[name],
                    [f.name for f in declared(name).fields],
                    twin,
                    run.sourced_at,
                    filename=register in ("Donations", "Spending"),
                ),
            )
        name = "csv_registrations_descriptions"
        header: list[str] = [f.name for f in declared(name).fields]
        write(name, read_csv(files[name], header, None, run.sourced_at, filename=False))
        write(
            "registrations_emblems",
            read_emblems(files["emblems"], found["Registrations"], run.sourced_at),
        )
    return rows
