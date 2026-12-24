"""HMDA into ``lake.raw.ffiec.hmda``: the streaming sink of one file's partition, and ``fetch``.

Each table (``lar``, ``ts``; ``incubator/V6__raw_ffiec_hmda.sql``) holds every file of its kind, one
``filename`` partition per file; a sink inserts one upload into one partition in one DuckLake
transaction, beside the uploads it holds, and readers take the current one (``duckdata.current``).
The lake is the baseline: ``fetch`` compares the ``Last-Modified`` the partition's rows carry with
the one served now, never an earlier run directory.
"""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import polars as pl

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import FetchResult, RawFile, Run
from dd_scrape.ffiec.hmda._files import HmdaFile, download, head
from dd_scrape.ffiec.hmda._schemas import (
    COLUMNS,
    FILENAME,
    LAR_2018_COLUMNS,
    TYPED,
)
from duckdata import AS_AT_DATE, SOURCED_AT, exclusive, open_lake


def sink_file(
    name: str, src: Path, *, as_at: datetime, sourced_at: datetime, force: bool = False
) -> int:
    """Insert ``src`` into the ``filename = name`` partition of ``name``'s table; count it.

    ``src`` is the gzipped member ``download`` wrote. Every row is stamped by ``stamp``:
    ``dd_as_at_date`` is ``as_at`` (the zip's ``Last-Modified``), ``dd_sourced_at`` is
    ``sourced_at`` (the run's start) and ``dd_effective_date`` is March 1 of the year after the
    file's activity year, the filing deadline (12 CFR 1003.5(a)), so the snapshot and the dynamic
    file of one year share it and differ only in ``dd_as_at_date``. The line pass below proves the
    file name's year is every row's ``activity_year``.

    Before the lake is opened (each a ``ValueError``): a header that is not the kind's ``COLUMNS``
    exactly, or the 2018 snapshot's ``LAR_2018_COLUMNS``, whose ``loan_to_value_ratio`` is renamed
    ``combined_loan_to_value_ratio``; a naive stamp (``stamp`` refuses it); and, in one pass over
    the physical lines (no quoting, so it is independent of the parser), any row without exactly
    ``len(columns) - 1`` pipes or not starting ``<year>|`` (``activity_year`` is the first column
    of both kinds). A short row is
    caught here because polars pads a missing trailing field with ``""``, which would otherwise
    commit invented empty strings; a ``|`` inside a quoted field is refused the same way (none
    seen). That pass also counts the rows the insert must equal.

    polars then streams the ``.gz`` (pipe-separated, ``"`` quoting so the 2018/2019 snapshots'
    ``""`` reads as the empty string, everything String, empty strings kept, strict UTF-8):
    ``activity_year`` strict to Int16, TS ``lar_count`` strict to Int64, every other column
    verbatim, so no value can become null. In one transaction: make it exclusive
    (``duckdata.exclusive``: of two landings in the table at once, one fails its commit); land
    nothing and return 0 if the partition holds the upload ``as_at`` already, unless ``force``
    (another run landed it since ``fetch`` looked); refuse (``ValueError``, nothing written) a
    partition holding rows of this run already (``sourced_at``), since one run lands a file at
    most once and two landings of one run would read as one; register the batch stream; insert by
    name; and commit only if the insert's count equals the line count. Nothing is
    deleted: the uploads the partition held stay, and readers take the current one
    (``duckdata.current``: the latest ``dd_as_at_date``, then the latest ``dd_sourced_at``). A
    failed cast arrives as ``duckdb.InvalidInputException`` and rolls back, leaving the partition
    as it was. The connection runs with 2 threads and a 65,536-row partitioned-write flush: at
    DuckDB's defaults (16 threads x 524,288 rows buffered per partition) the partitioned insert
    holds about 6 GB per million rows (``docs/dev/lake-patterns.md``). The table is never
    created here: a lake not migrated through V6 raises ``duckdb.CatalogException``.
    """
    file: HmdaFile = HmdaFile.parse(name)
    table: str = file.table
    columns: tuple[str, ...] = COLUMNS[file.kind]
    lf: pl.LazyFrame = pl.scan_csv(
        src,
        separator="|",
        quote_char='"',
        infer_schema=False,
        encoding="utf8",
        empty_string_is_null=False,
        raise_if_empty=True,
    )
    got: tuple[str, ...] = tuple(lf.collect_schema().names())
    if file.kind == "lar" and got == LAR_2018_COLUMNS:
        lf = lf.rename({"loan_to_value_ratio": "combined_loan_to_value_ratio"})
    elif got != columns:
        raise ValueError(f"{name}: columns {list(got)} != expected {list(columns)}")
    line: pl.Expr = pl.col("line")
    match (
        pl.scan_csv(
            src,
            separator="\x1f",
            quote_char=None,
            infer_schema=False,
            encoding="utf8",
            new_columns=["line"],
        )
        .select(
            pl.len().alias("rows"),
            (line.str.count_matches("|", literal=True) != len(columns) - 1).sum().alias("ragged"),
            line.str.starts_with(f"{file.year}|").not_().sum().alias("other_year"),
        )
        .collect()
        .rows()
    ):
        case [(int(rows), 0, 0)]:
            pass
        case [(int(rows), int(ragged), int(other_year))]:
            raise ValueError(
                f"{name}: of {rows:,} rows, {ragged:,} have not {len(columns)} fields and "
                f"{other_year:,} are not activity_year {file.year}"
            )
        case counted:
            raise ValueError(f"{name}: counting the file's lines gave {counted!r}")
    frame: pl.LazyFrame = stamp(
        lf.select(
            *(pl.col(c).cast(TYPED.get(c, pl.String), strict=True) for c in columns),
            pl.lit(name, pl.String).alias(FILENAME),
        ),
        effective_date=pl.lit(date(file.year + 1, 3, 1), pl.Date),
        as_at=as_at,
        sourced_at=sourced_at,
    )
    with open_lake("write") as con:
        con.execute("set threads = 2")
        con.execute("set partitioned_write_flush_threshold = 65536")
        with transaction(con):
            exclusive(con, table)
            match con.execute(  # (holds the upload, holds this run's rows); null when empty
                f"select bool_or({AS_AT_DATE} = $as_at), bool_or({SOURCED_AT} = $run) "  # noqa: S608
                f"from {table} where {FILENAME} = $name",
                {"as_at": as_at, "run": sourced_at, "name": name},
            ).fetchall():
                case [(True, _)] if not force:
                    return 0
                case [(_, True)]:
                    raise ValueError(f"{name}: the run of {sourced_at} landed it already")
                case [(bool() | None, False | None)]:
                    pass
                case got:
                    raise ValueError(f"{name}: the lake answered {got!r} for its landings")
            con.register("hmda_src", frame.collect_batches(engine="streaming", lazy=True))
            wrote: list[tuple[object, ...]] = con.execute(
                f"insert into {table} by name from hmda_src"
            ).fetchall()
            # raising inside the transaction rolls it back
            if wrote != [(rows,)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, counted {rows}")
    return rows


def held_uploads(name: str) -> frozenset[datetime]:
    """The ``dd_as_at_date`` of every upload of ``name`` its partition holds, on a read-only attach.

    One stamp per landing (a sink writes one upload per ``dd_sourced_at``); empty if the partition
    is absent. Read as ``epoch_us``, which skips the pytz round trip DuckDB makes to hand a
    ``timestamptz`` to Python. A lake without the table raises ``duckdb.CatalogException``.
    """
    table: str = HmdaFile.parse(name).table
    uploads: set[datetime] = set()
    with open_lake("read") as con:
        for row in con.execute(
            f"select distinct epoch_us({AS_AT_DATE}) from {table} where {FILENAME} = ?",  # noqa: S608
            [name],
        ).fetchall():
            match row:
                case (int(us),):
                    uploads.add(datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us))
                case got:
                    raise ValueError(f"{name}: the lake answered {got!r} for its {AS_AT_DATE}")
    return frozenset(uploads)


def fetch(run: Run, name: str, *, force: bool = False) -> FetchResult:
    """Download ``name`` and land it beside the uploads its partition holds, unless it holds this.

    | lake partition | HEAD | action |
    |---|---|---|
    | holds the upload served | its ``Last-Modified`` | nothing: ``unchanged`` |
    | holds only other uploads | any other instant | download + sink: ``downloaded`` |
    | empty | not sent | download + sink |
    | ``force`` | not sent | download + sink: a second copy, which readers take |

    The upload served is held when its ``Last-Modified`` is any held upload's, the latest or an
    older one (so a rollback to it lands nothing). A HEAD that is a 404 for a file the lake holds
    is a ``FileNotFoundError``. The lake is read first even under ``force``, so a lake not
    migrated through V6 fails before any request. ``downloaded`` with 0 rows: another run landed
    the upload between the HEAD and the sink. The sink is one transaction, so a run that died
    needs only rerunning.
    """
    table: str = HmdaFile.parse(name).table
    held: frozenset[datetime] = held_uploads(name)
    if not force and held:
        if (served := head(name)) is None:
            raise FileNotFoundError(f"{name}: HTTP 404, no longer published")
        if served.modified in held:
            return FetchResult(name, "unchanged", served.modified, 0, 0, table)
    raw: RawFile = download(name, run)
    return FetchResult(
        name,
        "downloaded",
        raw.as_at,
        raw.path.stat().st_size,
        sink_file(name, raw.path, as_at=raw.as_at, sourced_at=run.sourced_at, force=force),
        table,
    )
