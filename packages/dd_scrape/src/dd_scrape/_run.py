"""What the commands of a scrape pass on, and how rows land: shared by every source.

``Run``, ``RawFile``, ``Landed`` and ``Listed`` are what a ``dd_scrape._dataset.DucklakeCommand``
takes and gives. Each prints as one line (``str``), and a ``Run`` and a ``RawFile`` are read back
from theirs, the path in the cache, so what one command prints the next can be given.

A run's raw downloads land in ``.cache/raw/<source>/<dataset>/<sourced_at>/<name>_<as_at>.gz``:
the cache mirrors the lake path of what it feeds (``lake.raw.<source>.<dataset>``), the directory
stamp is the rows' ``dd_sourced_at`` and the file stamp their ``dd_as_at_date``. It is lineage
only: a scrape reads no earlier run, and change detection compares against the lake. The exceptions
are the command ``land``, which is given a file, and a crawl's ``--resume``, which continues a run
from the responses it holds.
"""

import re
import zipfile
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final, NamedTuple, Self, override

import duckdb
import niquests
import polars as pl

from duckdata import AS_AT_DATE, open_lake
from duckdata.registry import DATASETS, KnownDatasetName

CACHE_ROOT: Final = Path(".cache")
"""Relative to the working directory; untrusted data that only polars ever reads."""
RUN_STAMP: Final = "%Y%m%dT%H%M%SZ"
"""ISO 8601 basic, UTC: run directories and raw files sort by time and carry no ``:``."""


class Run(NamedTuple):
    """What is asked of one dataset at one time, and the directory in the cache that holds it."""

    dataset: KnownDatasetName
    sourced_at: datetime
    """Whole UTC seconds: every row's ``dd_sourced_at`` and the stamp of ``dir``. The datasets of
    one scrape of a source share it."""
    cache: Path = CACHE_ROOT
    subset: tuple[str, ...] = ()
    """The parts asked for, as the dataset names them; ``()`` for all of it."""
    if_changed: bool = False
    """Whether to leave out what the lake holds already."""

    @classmethod
    def read(cls, path: Path) -> Self:
        """The run whose ``dir`` is ``path``, else a ``ValueError``; no path says what was asked."""
        *cache, raw, source, name, stamp = ("", "", "", "", *path.parts)
        for dataset in DATASETS:
            if (raw, f"{source}.{name}") == ("raw", dataset):
                at = datetime.strptime(stamp, RUN_STAMP).replace(tzinfo=UTC)
                return cls(dataset, at, Path(*cache))
        raise ValueError(f"{str(path)!r} is not CACHE/raw/SOURCE/DATASET/TIMESTAMP")

    @property
    def dir(self) -> Path:
        """``<cache>/raw/<source>/<dataset>/<stamp>``: where its raw downloads land."""
        return self.cache.joinpath(
            "raw", *self.dataset.split("."), f"{self.sourced_at:{RUN_STAMP}}"
        )

    def split(self, names: Iterable[str]) -> list[Self]:
        """The run of each of ``names`` alone, a name that repeats taken once."""
        return [self._replace(subset=(name,)) for name in dict.fromkeys(names)]

    @override
    def __str__(self) -> str:
        return str(self.dir)


class RawFile(NamedTuple):
    """One file a run downloaded: the raw bytes to land, and their lineage."""

    run: Run
    name: str
    """The source's name for it, which is also the subset token that selects it alone."""
    as_at: datetime
    """The response's ``Last-Modified`` in UTC: every row's ``dd_as_at_date``."""

    @classmethod
    def read(cls, path: str) -> Self:
        """The file whose ``path`` is ``path``, else a ``ValueError``."""
        file = Path(path)
        if (m := re.fullmatch(r"(.+)_([0-9]{8}T[0-9]{6}Z)\.gz", file.name)) is None:
            raise ValueError(f"{path!r} is not RUN/NAME_TIMESTAMP.gz")
        at = datetime.strptime(m[2], RUN_STAMP).replace(tzinfo=UTC)
        return cls(Run.read(file.parent), m[1], at)

    @property
    def path(self) -> Path:
        """``<run dir>/<name>_<as_at stamp>.gz``."""
        return self.run.dir / f"{self.name}_{self.as_at:{RUN_STAMP}}.gz"

    @override
    def __str__(self) -> str:
        return str(self.path)


class Landed(NamedTuple):
    """The rows one committed transaction added to one table."""

    table: str
    rows: int

    @override
    def __str__(self) -> str:
        return f"{self.rows:>13,} rows -> {self.table}"


class Listed(NamedTuple):
    """One file a source publishes: a line of ``discover``."""

    name: str
    size: int
    modified: datetime
    note: str = ""

    @override
    def __str__(self) -> str:
        at = f"{self.modified:%Y-%m-%dT%H:%M:%SZ}"
        return f"{self.name:<45} {self.size:>15,} B  {at}  {self.note}"


FAILURES: Final = (
    OSError,
    LookupError,
    ValueError,
    duckdb.Error,
    pl.exceptions.PolarsError,
    zipfile.BadZipFile,
)
"""What one task can fail with and the next still run; niquests' errors are ``OSError``s."""


def refused(e: BaseException) -> bool:
    """The source turned us away: asking it anything more before the cause is fixed risks a ban."""
    return isinstance(e, PermissionError) or (
        isinstance(e, niquests.exceptions.HTTPError)
        and e.response is not None
        and e.response.status_code in (401, 403, 429)
    )


def told(e: BaseException) -> str:
    """``e`` for the log; DuckLake's words for a conflict name neither the table nor the cause."""
    lost: bool = isinstance(e, duckdb.TransactionException) and "Transaction conflict" in str(e)
    return f"{'another process landed in the same table meanwhile: ' * lost}{e!r}"


def insert(con: duckdb.DuckDBPyConnection, name: str, frame: pl.LazyFrame, rows: int) -> Landed:
    """Append ``frame`` to the lake table ``name`` by column name, streamed.

    ``rows`` is the caller's own count of it: a ``ValueError``, which rolls the transaction back,
    unless the lake wrote as many, since an Arrow stream can be read only once and a short one
    would otherwise commit.
    """
    con.register("landing", frame.collect_batches(engine="streaming", lazy=True))
    wrote: list[tuple[object, ...]] = con.execute(
        f"insert into {name} by name from landing"
    ).fetchall()
    if wrote != [(rows,)]:
        raise ValueError(f"{name}: the lake wrote {wrote}, the source holds {rows}")
    return Landed(name, rows)


def uploads(name: str, /, **unit: str) -> frozenset[datetime]:
    """The ``dd_as_at_date`` of every upload the lake holds of one file: for ``--if-changed`` alone.

    ``unit`` names the file in a table that holds several. Empty where the table is not there: a
    BLS file never landed. Read as ``epoch_us``, which skips DuckDB's pytz round trip.
    """
    with open_lake() as con:
        try:
            found: list[tuple[int]] = con.execute(
                f"select distinct epoch_us({AS_AT_DATE}) from {name} "  # noqa: S608
                f"where {' and '.join(['true', *(f'{column} = ?' for column in unit)])}",
                [*unit.values()],
            ).fetchall()
        except duckdb.CatalogException:
            return frozenset()
    return frozenset(
        datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us) for (us,) in found
    )
