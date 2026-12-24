"""One run's files into ``lake.raw.ukec.pef``: sixteen tables replaced in one transaction.

The tables are declared once, in ``incubator/V27__raw_ukec_pef.sql``. A column is a key or header
of the source in lowercase, so a frame keeps the source's spelling and ``insert ... by name`` finds
its columns, nested keys included. The lineage rules are in
``docs/sourcing/ukec/PEF_political_finance.md`` (Lineage columns).
"""

import gzip
from datetime import date
from pathlib import Path
from typing import Final

import polars as pl
from loguru import logger

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Run
from dd_scrape.ukec.pef._source import FIRST_YEAR, REGISTERS, Register, read_pages
from duckdata import EFFECTIVE_DATE, open_lake, table

type Dtype = pl.DataType | pl.datatypes.DataTypeClass

NAME: Final = pl.col("path").str.extract(r"([^/]+)_\d{8}T\d{6}Z\.gz$")
"""The cache name without its stamp: ``search_Loans_000050``, ``csv_Spending_period_3863``."""
LAST: Final = NAME.str.extract(r"_([^_]+)$")
"""What ends the name: a page's ``start``, an emblem's ID, a period list's register."""
AS_AT: Final = (
    pl.col("path").str.extract(r"_(\d{8}T\d{6}Z)\.gz$").str.to_datetime(RUN_STAMP, time_zone="UTC")
)
"""A row's ``dd_as_at_date``: the stamp of the file that held it, the response's ``Date``."""
DATED_BY: Final[dict[Register, list[str]]] = {
    "Loans": ["PublishedDate"],
    "Accounts": ["PublishedDate", "SubmittedDate"],
    "Donations": ["PublishedDate", "ReportedDate"],
    "Spending": ["PublishedDate", "ReturnSubmittedDate"],
}
"""A row's date is the first usable one of these, else the end of its reporting period. The other
registers have no periods: theirs is ``ApprovedDate``."""


def london(text: str) -> pl.Expr:
    """The ``/Date(ms)/`` column ``text`` as Europe/London dates; other text raises."""
    ms: pl.Expr = pl.col(text).str.strip_prefix("/Date(").str.strip_suffix(")/").str.to_integer()
    return (
        pl.from_epoch(ms, "ms")
        .dt.replace_time_zone("UTC")
        .dt.convert_time_zone("Europe/London")
        .dt.date()
    )


def reported(text: str) -> pl.Expr:
    """``london``, null where it is a placeholder: before PPERA's first year (``1900-01-01``)."""
    return pl.when(london(text) >= date(FIRST_YEAR, 1, 1)).then(london(text))


def spelled(lake: Dtype, sent: Dtype, at: str) -> Dtype:
    """``lake``, its lowercase keys spelled as ``sent``, the type polars inferred, spells them.

    A key ``lake`` lacks or a value of another type is a ``ValueError`` naming ``at``. ``Null`` is
    a key null on every row, or a list empty on every row.
    """
    match lake, sent:
        case pl.List(), pl.List():
            return pl.List(spelled(lake.inner, sent.inner, at))
        case pl.Struct(), pl.Struct():
            types: dict[str, Dtype] = {f.name: f.dtype for f in lake.fields}
            if new := [f.name for f in sent.fields if f.name.lower() not in types]:
                raise ValueError(f"{at}: keys {new} are not declared in the lake")
            return pl.Struct(
                {
                    f.name: spelled(types[f.name.lower()], f.dtype, f"{at}.{f.name}")
                    for f in sent.fields
                }
            )
        case _ if sent in (lake, pl.Null):
            return lake
        case _:
            raise ValueError(f"{at}: {sent} sent where the lake holds {lake}")


def land(run: Run) -> dict[str, int]:
    """Replace every table of ``lake.raw.ukec.pef`` with ``run``'s files; the rows of each.

    All of them or none, in one transaction. A register whose pages and CSVs are not one crawl
    (the source changed meanwhile) is a ``ValueError`` and its files are deleted, so that
    ``--resume`` asks for them again. A key the lake does not declare, or one the source no longer
    sends, is a ``ValueError`` too: neither may be lost without a word.
    """
    run_dir: Path = run.dir("ukec.pef")
    rows: dict[str, int] = {}
    with open_lake("write") as con, transaction(con):

        def write(name: str, frame: pl.DataFrame, day: pl.Expr) -> pl.DataFrame:
            """Replace the table ``name`` with ``frame``, stamped, ``day`` its effective date."""
            stamped: pl.DataFrame = (
                stamp(frame.lazy(), effective_date=day, as_at=AS_AT, sourced_at=run.sourced_at)
                .drop("path", "end", strict=False)
                .collect()
            )
            target: str = table("raw", "ukec.pef", name)
            lake: pl.Schema = pl.DataFrame(con.table(target).limit(0)).schema
            if odd := set(lake) ^ {c.lower() for c in stamped.columns}:
                raise ValueError(f"{target}: {sorted(odd)} are not both sent and declared")
            stamped = stamped.cast(
                {c: spelled(lake[c.lower()], t, f"{name}.{c}") for c, t in stamped.schema.items()}
            )
            con.register("pef_src", stamped.lazy().collect_batches(lazy=True))
            con.execute(f"delete from {target}")  # noqa: S608
            wrote: list[tuple[object, ...]] = con.execute(
                f"insert into {target} by name from pef_src"
            ).fetchall()
            if wrote != [(stamped.height,)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, the files hold {stamped.height}")
            logger.info(f"{target}: {stamped.height:,} rows")
            rows[name] = stamped.height
            return stamped

        periods: pl.DataFrame = pl.concat(
            (
                pl.read_json(gzip.decompress(p.read_bytes()), infer_schema_length=None)
                .with_columns(path=pl.lit(str(p)))
                .with_columns(searchtype=LAST)
                for p in sorted(run_dir.glob("ReportingPeriods_*.gz"))
            ),
            how="diagonal_relaxed",
        )
        if empty := set(DATED_BY) - set(periods["searchtype"]):
            raise ValueError(f"{run_dir}/ReportingPeriods_*: no periods for {sorted(empty)}")
        write("reportingperiods", periods, AS_AT.dt.date())
        wrappers: list[pl.DataFrame] = []
        for register in REGISTERS:
            files: list[Path] = sorted(run_dir.glob(f"search_{register}_*.gz"))
            pages: pl.DataFrame = read_pages(files).with_columns(
                searchtype=pl.lit(register), start=LAST.cast(pl.Int64)
            )
            wrappers.append(pages.drop("Result"))
            found: pl.DataFrame = (
                pages.select("path", "start", "Result").explode("Result").unnest("Result")
            )
            # [!d]: not csv_Registrations_descriptions
            csvs: list[Path] = sorted(run_dir.glob(f"csv_{register}_[!d]*.gz"))
            csv: pl.DataFrame = pl.scan_csv(
                csvs, infer_schema=False, include_file_paths="path"
            ).collect()
            # no yearly file holds a donation with no accepted date
            due: pl.DataFrame = (
                found.drop_nulls("AcceptedDate") if register == "Donations" else found
            )
            if (
                pages["Total"].unique().to_list() != [found.height]
                or found["ECRef"].n_unique() != found.height
                or not csv["ECRef"].sort().equals(due["ECRef"].sort())
            ):
                for path in files + csvs:
                    path.unlink()
                raise ValueError(
                    f"{register}: its pages ({found.height:,} rows), their Total and its CSVs "
                    f"({csv.height:,} rows) do not agree, so the source changed during the run: "
                    "its files are deleted, run again with --resume to ask for them again"
                )
            day: pl.Expr = london("ApprovedDate")
            if register in DATED_BY:
                # accounts carry no period ID, but a description is unique among their periods
                on: str = f"ReportingPeriod{'Description' if register == 'Accounts' else 'Id'}"
                found = found.join(
                    periods.filter(pl.col("searchtype") == register).select(
                        on, end=london("ReportingPeriodEndDate")
                    ),
                    on=on,
                    how="left",
                    validate="m:1",
                )
                day = pl.coalesce(*(reported(c) for c in DATED_BY[register]), "end")
            dated: pl.DataFrame = write(f"search_{register.lower()}", found, day)
            if register in ("Donations", "Spending"):  # the exports in parts
                csv = csv.with_columns(filename=NAME)
            write(
                f"csv_{register.lower()}",
                csv.join(dated.select("ECRef", EFFECTIVE_DATE), on="ECRef", how="left"),
                pl.col(EFFECTIVE_DATE),
            )
            if register == "Registrations":
                approved: pl.DataFrame = (
                    found.select("ApprovedDate", "PartyEmblems")
                    .explode("PartyEmblems")
                    .unnest("PartyEmblems")
                    .drop_nulls("PartyEmblemId")
                    .select(
                        "PartyEmblemId",
                        end=pl.coalesce(london("DateEmblemFirstApproved"), london("ApprovedDate")),
                    )
                )
                held: list[Path] = sorted(run_dir.glob("Emblems_*.gz"))
                images: pl.DataFrame = pl.DataFrame(
                    {
                        "path": [str(p) for p in held],
                        "content": [gzip.decompress(p.read_bytes()) for p in held],
                    }
                ).with_columns(PartyEmblemId=LAST.cast(pl.Int64))
                write(
                    "registrations_emblems",
                    approved.join(images, on="PartyEmblemId", how="left", validate="1:1"),
                    pl.col("end"),
                )
        write("search", pl.concat(wrappers, how="diagonal_relaxed"), AS_AT.dt.date())
        write(
            "csv_registrations_descriptions",
            pl.scan_csv(
                sorted(run_dir.glob("csv_Registrations_descriptions_*.gz")),
                infer_schema=False,
                include_file_paths="path",
            ).collect(),
            pl.coalesce(
                pl.col("DateDescriptionFirstApproved").str.to_date("%d/%m/%Y %H:%M:%S"),
                pl.col("ApprovedDate").str.to_date("%d/%m/%Y"),
            ),
        )
    return rows
