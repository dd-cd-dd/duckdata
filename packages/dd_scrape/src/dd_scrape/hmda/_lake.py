"""HMDA into ``lake.hmda.raw``: the streaming sink of one file's partition, and ``fetch``.

Each table (``lar``, ``ts``; ``incubator/V5__hmda_raw.sql``) holds every file of its kind, one
``filename`` partition per file; a sink replaces exactly one partition in one DuckLake transaction.
The lake is the baseline: ``fetch`` compares the ``Last-Modified`` the partition's rows carry with
the one served now, never an earlier run directory.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final, Literal, NamedTuple

import attrs
import polars as pl
from cyclopts import Parameter

from dd_scrape.hmda._files import HmdaFile, RawFile, Run, download, head
from dd_scrape.hmda._schemas import (
    COLUMNS,
    EXTRACTED_AT,
    FILENAME,
    LAR_2018_COLUMNS,
    SCHEMAS,
    SRC_MODIFIED_AT,
    TYPED,
)
from duckdata import open_lake, transaction

HMDA_RAW: Final = "hmda.raw"
"""The lake schema both tables live in: ``raw`` nested in ``hmda``, created by V5."""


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


@Parameter(name="*")
@attrs.frozen(kw_only=True)
class FetchArgs:
    """The flags ``hmda.fetch`` reads, flattened into ``dd-scrape hmda fetch``'s own.

    Attributes
    ----------
    force
        Download and sink even when the lake already holds the file's rows from the upload served
        now (without it such a file is unchanged: one HEAD, no download, no sink).
    """

    force: bool = False


def hmda_table(name: str) -> str:
    """The lake table of the HMDA file ``name``: ``lake.hmda.raw.<kind>``.

    A name outside the grammar is a ``ValueError``.
    """
    return f"lake.{HMDA_RAW}.{HmdaFile.parse(name).kind}"


def replace_file_partition(
    name: str, src: Path, *, extracted_at: datetime, src_modified_at: datetime
) -> int:
    """Replace the ``filename = name`` partition of ``hmda_table(name)`` with ``src``; count it.

    ``src`` is the gzipped member ``download`` wrote.
    polars streams the ``.gz`` (pipe-separated, ``"`` quoting so the 2018/2019 snapshots' ``""``
    reads as the empty string, everything String, empty strings kept, strict UTF-8). The header
    must be the kind's ``COLUMNS`` exactly, or the 2018 snapshot's ``LAR_2018_COLUMNS``, whose
    ``loan_to_value_ratio`` is renamed ``combined_loan_to_value_ratio``; anything else is a
    ``ValueError`` before the lake is opened, as is a naive stamp. ``activity_year`` must be the
    name's year exactly (``replace_strict`` to Int16: anything else fails the stream) and TS
    ``lar_count`` an integer (strict Int64 cast); every other column passes through verbatim, so no
    value can become null. Then in one transaction: register the batch stream, delete the
    partition, insert by name, and commit only if the insert's count equals an independent
    ``pl.len()`` (a stream can be read once; a short one would otherwise commit). A failed cast
    arrives as ``duckdb.InvalidInputException`` and rolls back, leaving the previous partition. The
    table is never created here: a lake not migrated through V5 raises ``duckdb.CatalogException``.
    """
    if extracted_at.utcoffset() is None or src_modified_at.utcoffset() is None:
        raise ValueError(f"{name}: a lineage stamp is naive, it must be tz-aware")
    file: HmdaFile = HmdaFile.parse(name)
    table: str = hmda_table(name)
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
    if not isinstance(rows := lf.select(pl.len()).collect().item(), int):
        raise TypeError(f"{name}: counting the file's rows gave {rows!r}")
    frame: pl.LazyFrame = lf.select(
        *(
            pl.col(c).replace_strict({str(file.year): file.year}, return_dtype=pl.Int16)
            if c == "activity_year"
            else pl.col(c).cast(TYPED.get(c, pl.String), strict=True)
            for c in columns
        ),
        pl.lit(name, pl.String).alias(FILENAME),
        pl.lit(extracted_at.astimezone(UTC), pl.Datetime("us", "UTC")).alias(EXTRACTED_AT),
        pl.lit(src_modified_at.astimezone(UTC), pl.Datetime("us", "UTC")).alias(SRC_MODIFIED_AT),
    )
    if (schema := frame.collect_schema()) != SCHEMAS[file.kind]:
        raise TypeError(f"{name}: the sink's frame is {schema}, not {SCHEMAS[file.kind]}")
    with open_lake("write") as con, transaction(con):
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
    table: str = hmda_table(name)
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


def fetch(run: Run, name: str, args: FetchArgs) -> FetchResult:
    """Download ``name`` and replace its partition, unless the lake holds the upload served now.

    | lake partition | HEAD | action |
    |---|---|---|
    | one stamp | same ``Last-Modified`` | nothing: ``unchanged`` |
    | one stamp | any other instant | download + sink: ``downloaded`` |
    | none (or mixed) | not sent | download + sink |
    | ``args.force`` | not sent | download + sink |

    Equality, not "newer": a rolled-back upload is re-sunk too. A HEAD that is a 404 for a file the
    lake holds is a ``FileNotFoundError``. The sink is one transaction, so a run that died needs
    only rerunning.
    """
    table: str = hmda_table(name)
    if not args.force and (held := partition_modified(name)) is not None:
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
