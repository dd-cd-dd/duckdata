"""One extraction run and what it leaves behind, shared by every source's ``fetch``.

A run's raw downloads land in ``.cache/raw/<source>/<dataset>/<sourced_at>/<name>_<as_at>.gz``:
the cache mirrors the lake path of what it feeds (``lake.raw.<source>.<dataset>``), the directory
stamp is the rows' ``dd_sourced_at`` and the file stamp their ``dd_as_at_date``. It is lineage
only: nothing reads an earlier run, change detection compares against the lake. The exceptions
are ``dd_scrape.fred``, ``dd_scrape.orcl.rcl`` and ``dd_scrape.ukec.pef``, whose ``--resume``
continues a run from the responses it holds.
"""

from datetime import datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple

from duckdata import DataSet

CACHE_ROOT: Final = Path(".cache")
"""The default ``Run.cache``, relative to the working directory: untrusted data that only polars
ever reads."""
RUN_STAMP: Final = "%Y%m%dT%H%M%SZ"
"""ISO 8601 basic format, UTC, whole seconds: run directories and raw files sort by time and carry
no ``:``."""


class Run(NamedTuple):
    """One extraction: its start and the cache root its directories live in."""

    sourced_at: datetime
    """Whole UTC seconds: every row's ``dd_sourced_at`` and the stamp of every ``dir``."""
    cache: Path

    def dir(self, dataset: DataSet) -> Path:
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


class FetchResult(NamedTuple):
    """What ``fetch`` did for one source file."""

    name: str
    status: Literal["downloaded", "unchanged"]
    """``downloaded`` (a fresh raw file in the run's directory, sunk: ``rows`` is 0 where another
    run landed the same upload between the lookup and the sink), or ``unchanged`` (the lake
    already holds the file's rows from the very upload the source serves now, so nothing was
    downloaded or sunk: ``bytes`` and ``rows`` are 0)."""
    as_at: datetime
    """The ``Last-Modified`` of the upload the lake now holds: its rows' ``dd_as_at_date``."""
    bytes: int
    """Size of the gzipped raw file on disk, not of the body the server sent; 0 when ``unchanged``
    (no file)."""
    rows: int
    """Rows written to ``table``; 0 when ``unchanged`` (nothing written)."""
    table: str
    """Where the rows went: ``lake.raw.<source>.<dataset>.<table>``."""
