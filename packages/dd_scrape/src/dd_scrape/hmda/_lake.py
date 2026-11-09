"""HMDA into ``lake.hmda.raw``: the streaming sink of one file's partition, and ``fetch``.

Each table (``lar``, ``ts``; ``incubator/V5__hmda_raw.sql``) holds every file of its kind, one
``filename`` partition per file; a sink replaces exactly one partition in one DuckLake transaction.
The lake is the baseline: ``fetch`` compares the ``Last-Modified`` the partition's rows carry with
the one served now, never an earlier run directory.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, NamedTuple

import polars as pl

from dd_scrape.hmda._files import HmdaFile, RawFile, Run, download, head
from dd_scrape.hmda._schemas import (
    COLUMNS,
    EXTRACTED_AT,
    FILENAME,
    LAR_2018_COLUMNS,
    SRC_MODIFIED_AT,
    TYPED,
)
from duckdata import open_lake, transaction


class FetchResult(NamedTuple):
    name: str
    status: Literal["downloaded", "unchanged"]
    """``downloaded`` (a fresh ``.gz`` in ``run.dir``, sunk) or ``unchanged`` (the partition
    already holds the upload served now: nothing downloaded or sunk, ``bytes`` and ``rows`` 0)."""
    src_modified_at: datetime
    bytes: int
    """Size of the gzipped member on disk (not of the zip); 0 when ``unchanged``."""
    rows: int
    """Rows written to ``table``; 0 when ``unchanged``."""
    table: str
    """``lake.hmda.raw.lar`` or ``lake.hmda.raw.ts``."""


def replace_file_partition(
    name: str, src: Path, *, extracted_at: datetime, src_modified_at: datetime
) -> int:
    """Replace the ``filename = name`` partition of ``name``'s table with ``src``; count it.

    ``src`` is the gzipped member ``download`` wrote. Before the lake is opened (each a
    ``ValueError``): a naive stamp; a header that is not the kind's ``COLUMNS`` exactly, or the
    2018 snapshot's ``LAR_2018_COLUMNS``, whose ``loan_to_value_ratio`` is renamed
    ``combined_loan_to_value_ratio``; and, in one pass over the physical lines (no quoting, so it
    is independent of the parser), any row without exactly ``len(columns) - 1`` pipes or not
    starting ``<year>|`` (``activity_year`` is the first column of both kinds). A short row is
    caught here because polars pads a missing trailing field with ``""``, which would otherwise
    commit invented empty strings; a ``|`` inside a quoted field is refused the same way (none
    seen). That pass also counts the rows the insert must equal.

    polars then streams the ``.gz`` (pipe-separated, ``"`` quoting so the 2018/2019 snapshots'
    ``""`` reads as the empty string, everything String, empty strings kept, strict UTF-8):
    ``activity_year`` strict to Int16, TS ``lar_count`` strict to Int64, every other column
    verbatim, so no value can become null. In one transaction: register the batch stream, delete
    the partition, insert by name, and commit only if the insert's count equals the line count. A
    failed cast arrives as ``duckdb.InvalidInputException`` and rolls back, leaving the previous
    partition. The connection runs with 2 threads and a 65,536-row partitioned-write flush: at
    DuckDB's defaults (16 threads x 524,288 rows buffered per partition) the partitioned insert
    holds about 6 GB per million rows (``docs/dev/ducklake-streaming-sink.md``). The table is never
    created here: a lake not migrated through V5 raises ``duckdb.CatalogException``.
    """
    if extracted_at.utcoffset() is None or src_modified_at.utcoffset() is None:
        raise ValueError(f"{name}: a lineage stamp is naive, it must be tz-aware")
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
    frame: pl.LazyFrame = lf.select(
        *(pl.col(c).cast(TYPED.get(c, pl.String), strict=True) for c in columns),
        pl.lit(name, pl.String).alias(FILENAME),
        pl.lit(extracted_at.astimezone(UTC), pl.Datetime("us", "UTC")).alias(EXTRACTED_AT),
        pl.lit(src_modified_at.astimezone(UTC), pl.Datetime("us", "UTC")).alias(SRC_MODIFIED_AT),
    )
    with open_lake("write") as con:
        con.execute("set threads = 2")
        con.execute("set partitioned_write_flush_threshold = 65536")
        with transaction(con):
            con.register("hmda_src", frame.collect_batches(engine="streaming", lazy=True))
            con.execute(f"delete from {table} where {FILENAME} = ?", [name])  # noqa: S608
            wrote: list[tuple[object, ...]] = con.execute(
                f"insert into {table} by name from hmda_src"
            ).fetchall()
            # raising inside the transaction rolls back the delete too
            if wrote != [(rows,)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, counted {rows}")
    return rows


def partition_modified(name: str) -> datetime | None:
    """The one ``dd_src_modified_at`` of ``name``'s partition, on a read-only attach.

    ``None`` if the partition is absent or its rows carry more than one stamp (one sink writes one
    upload, so that should not happen; if it does, no single upload is what the lake holds and
    ``fetch`` must treat it as changed). Read as ``epoch_us``: DuckDB hands a ``timestamptz`` to
    Python only through pytz. A lake without the table raises ``duckdb.CatalogException``.
    """
    table: str = HmdaFile.parse(name).table
    with open_lake("read") as con:
        match con.execute(
            f"select epoch_us(min({SRC_MODIFIED_AT})), epoch_us(max({SRC_MODIFIED_AT})) "  # noqa: S608
            f"from {table} where {FILENAME} = ?",
            [name],
        ).fetchall():
            case [(int(first), int(last))]:
                return (
                    datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=last)
                    if first == last
                    else None
                )
            case [(None, None)]:
                return None
            case got:
                raise ValueError(f"{name}: the lake answered {got!r} for its {SRC_MODIFIED_AT}")


def fetch(run: Run, name: str, *, force: bool = False) -> FetchResult:
    """Download ``name`` and replace its partition, unless the lake holds the upload served now.

    | lake partition | HEAD | action |
    |---|---|---|
    | one stamp | same ``Last-Modified`` | nothing: ``unchanged`` |
    | one stamp | any other instant | download + sink: ``downloaded`` |
    | none (or mixed) | not sent | download + sink |
    | ``force`` | not sent | download + sink |

    Equality, not "newer": a rolled-back upload is re-sunk too. A HEAD that is a 404 for a file the
    lake holds is a ``FileNotFoundError``. The lake is read first even under ``force``, so a lake
    not migrated through V5 fails before any request. The sink is one transaction, so a run that
    died needs only rerunning.
    """
    table: str = HmdaFile.parse(name).table
    held: datetime | None = partition_modified(name)
    if not force and held is not None:
        if (served := head(name)) is None:
            raise FileNotFoundError(f"{name}: HTTP 404, no longer published")
        if served.modified == held:
            return FetchResult(name, "unchanged", held, 0, 0, table)
    raw: RawFile = download(name, run)
    return FetchResult(
        name,
        "downloaded",
        raw.src_modified_at,
        raw.path.stat().st_size,
        replace_file_partition(
            name, raw.path, extracted_at=run.extracted_at, src_modified_at=raw.src_modified_at
        ),
        table,
    )
