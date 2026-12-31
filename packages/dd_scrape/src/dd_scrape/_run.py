"""What a scrape is, shared by every source: the run, its tasks, and how a task lands.

A run's raw downloads land in ``.cache/raw/<source>/<dataset>/<sourced_at>/<name>_<as_at>.gz``:
the cache mirrors the lake path of what it feeds (``lake.raw.<source>.<dataset>``), the directory
stamp is the rows' ``dd_sourced_at`` and the file stamp their ``dd_as_at_date``. It is lineage
only: nothing reads an earlier run, change detection compares against the lake. The exceptions
are ``dd_scrape.fred``, ``dd_scrape.orcl.rcl``, ``dd_scrape.ukec.pef`` and any dataset's documents
(``dd_scrape._documents``), whose ``--resume`` continues a run from the responses it holds.
``dd_scrape.gleif.golden_copy`` keeps its zips as sent, ``.zip``.
"""

import zipfile
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final, Literal, NamedTuple, Self

import duckdb
import niquests
import polars as pl

from duckdata import AS_AT_DATE, SOURCED_AT, open_lake
from duckdata.registry import KnownDatasetName

CACHE_ROOT: Final = Path(".cache")
"""Relative to the working directory; untrusted data that only polars ever reads."""
RUN_STAMP: Final = "%Y%m%dT%H%M%SZ"
"""ISO 8601 basic, UTC: run directories and raw files sort by time and carry no ``:``."""


class Run(NamedTuple):
    """One extraction: its start and the cache root its directories live in."""

    sourced_at: datetime
    """Whole UTC seconds: every row's ``dd_sourced_at`` and the stamp of every ``dir``."""
    cache: Path

    @classmethod
    def latest(cls, dataset: KnownDatasetName, cache: Path) -> Self:
        """The run ``--resume`` continues: the last started, in either mode, or a ``ValueError``."""
        runs: Path = cls(datetime.now(UTC), cache).dir(dataset).parent
        if not (stamp := max((p.name for p in runs.glob("*T*Z")), default="")):
            raise ValueError(f"no run to resume under {runs}")
        return cls(datetime.strptime(stamp, RUN_STAMP).replace(tzinfo=UTC), cache)

    def dir(self, dataset: KnownDatasetName) -> Path:
        """Where this run's raw downloads of ``dataset`` land.

        ``raw/<source>/<dataset>/<stamp>`` under ``cache``: one run over several datasets shares
        one stamp across their directories.
        """
        return self.cache.joinpath("raw", *dataset.split("."), f"{self.sourced_at:{RUN_STAMP}}")


class RawFile(NamedTuple):
    """What a ``download`` returns: the raw bytes to read and their lineage."""

    path: Path
    """``run.dir(dataset) / "<name>_<as_at stamp>.gz"``, freshly written."""
    as_at: datetime
    """The response's ``Last-Modified`` in UTC: the stamp in ``path``'s name and every sunk row's
    ``dd_as_at_date``."""


type Mode = Literal["from-scratch", "if-changed"]
"""``from-scratch`` reads no file of the lake; ``if-changed`` must, to leave out what it holds."""


class Landed(NamedTuple):
    """The rows one committed transaction added to one table."""

    table: str
    rows: int


class Task(NamedTuple):
    """What one transaction lands: a source file, or a crawl of all that was asked."""

    name: str
    """The subset token that selects this task alone; empty for a crawl."""
    scrape: Callable[[Run, Mode], list[Landed]]
    """Downloads into the run's directory and lands; empty where there is nothing new."""
    fresh: Callable[[], bool] = lambda: True
    """Whether ``if-changed`` would land it; only BLS's tasks tell, any other says true."""


class Listed(NamedTuple):
    """One file a source publishes: a line of ``discover``."""

    name: str
    size: int
    modified: datetime
    note: str = ""


class Subset(NamedTuple):
    """The tokens that name parts of a dataset."""

    grammar: str
    """For ``--help``."""
    check: Callable[[str], object]
    """A token outside the grammar is its ``ValueError``; offline, called before anything else."""
    one: bool = False
    """A run takes one at most."""


class Dataset(NamedTuple):
    """One row of ``dd_scrape.cli.DATASETS``: how ``scrape`` and ``discover`` treat a dataset."""

    about: str
    """What it is and what a whole scrape costs, for ``--help``."""
    tasks: Callable[[tuple[str, ...]], Iterable[Task]]
    """The tasks that checked tokens select, all of them for ``()``: distinct, in the order to
    scrape. The one place that may ask the source what it publishes."""
    subset: Subset | None = None
    """``None`` where the dataset is only ever scraped whole."""
    modes: tuple[Mode, ...] = ("from-scratch", "if-changed")
    clean: bool = True
    """Whether ``lake.data`` has tables built from it."""
    discover: Callable[[], Iterable[Listed]] | None = None
    env: tuple[str, ...] = ()
    """The environment variables it cannot run without."""
    resumes: bool = False
    """A crawl: ``--resume`` continues its latest run from the responses it holds."""
    stops: bool = False
    """The first failure ends the dataset's run, whatever it was."""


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


def landed(name: str, run: Run) -> bool:
    """Whether the lake holds rows of ``run`` in the table ``name``.

    For a crawl of several transactions: ``--resume`` leaves out those already committed.
    """
    with open_lake() as con:
        return bool(
            con.execute(
                f"from {name} where {SOURCED_AT} = ? limit 1",
                [run.sourced_at],
            ).fetchall()
        )


def uploads(mode: Mode, name: str, /, **unit: str) -> frozenset[datetime]:
    """The ``dd_as_at_date`` of every upload the lake holds of one file.

    ``unit`` names the file in a table that holds several. Empty for ``from-scratch``, which reads
    no file of the lake, and where the table is not there: a BLS file never landed. Read as
    ``epoch_us``, which skips DuckDB's pytz round trip.
    """
    if mode == "from-scratch":
        return frozenset()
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
