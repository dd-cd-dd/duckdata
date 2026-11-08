"""What every BLS database shares: the ``BlsDatabase`` descriptor type and the common schemas.

``BlsDatabase`` is pure data (the prefix, where each file lives, its schemas); the code that lists,
downloads and sinks one lives with its dataset: ``_oews`` (``OE``), ``_ces`` (``CE`` and ``SM``, the
``time.series`` databases) and ``_qcew`` (``QCEW``, the program's zipped CSVs), over the primitives
of ``_common``. This module holds only what they share: ``Prefix`` and the ``time.series`` defaults
of a descriptor, ``TIME_SERIES_URLS``, ``TIME_SERIES_NULL_TOKENS`` and ``DATA_SCHEMA`` (the five
columns of every ``time.series`` data file). Imports only polars and typing, so both the dataset
modules and ``_common`` import from here without a cycle. A descriptor's schema dict names the
*fixed* tables only (mapping files and the series file): data files are recognised by name pattern
(``BlsDatabase.data``) and listed nowhere in code (each dataset's ``discover`` finds them and
``_common.is_data_file`` recognises them).
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

import polars as pl

type Prefix = Literal["oe", "ce", "sm", "qcew"]
"""The directory/listing and file-name prefix."""

TIME_SERIES_URLS: Final[Mapping[str, str]] = {
    r"(?P<prefix>[a-z]+)\..+": r"https://download.bls.gov/pub/time.series/\g<prefix>/\g<0>"
}
"""A ``time.series`` file lives in the directory named after its prefix, under its own name."""
TIME_SERIES_NULL_TOKENS: Final[Mapping[str, str]] = {"value": "-", "footnote_codes": ""}
"""``{column: null token}`` of every ``time.series`` database, by column name in whatever file the
column appears: a ``value`` of ``-`` is a suppressed observation (the footnote says why) and an
empty ``footnote_codes`` (data and series files) is no footnote. No other column may be null;
``ce.industry.naics_code`` keeps its ``-`` sentinel as text."""


class BlsDatabase(NamedTuple):
    """Everything that differs between two BLS databases and is data: names, schemas, URLs.

    How a database is listed, downloaded and read (an IIS directory or a page of links, a plain
    stream or a zip, TSV or CSV) is code in its dataset module, not a field here. Data files are
    not enumerated here: any name matching a ``data`` pattern is one (``_common.is_data_file``) and
    the dataset's listing (its ``discover``) is their universe. (No field may be called ``index``
    or ``count``: those are tuple methods.)
    """

    prefix: Prefix
    schemas: Mapping[str, pl.Schema]
    """Exact output schema of every fixed table, in fetch order. Codes stay String (leading zeros,
    ``11--12``)."""
    data: Mapping[str, pl.Schema]
    """``{full-match name regex: schema}`` of the data files. Every pattern admits only
    ``[A-Za-z0-9._]``, spelt out (never ``\\d`` or ``\\w``, which match any Unicode digit or
    letter), so a data-file name is ASCII and can never escape a URL or a cache path."""
    all_data: tuple[str, ...]
    """The data files that are the union of every other: the only data files in a bare ``fetch``.
    Empty means there is no superset, so every listed data file is a default (``_qcew.defaults``
    reads the listing)."""
    docs: frozenset[str] = frozenset()
    """Prose files: ``discover`` lists them, nothing sinks them."""
    urls: Mapping[str, str] = TIME_SERIES_URLS
    """``{full-match name regex: re.Match.expand template}``: the first match is the file's URL."""
    null_tokens: Mapping[str, str] = TIME_SERIES_NULL_TOKENS
    """``{column: token}``: the only columns of this database's files that can be null, each null
    exactly where its stripped field equals the token (``_common.typed_file``). Every other column
    is cast strictly and never null."""

    @property
    def defaults(self) -> tuple[str, ...]:
        """Every fixed table and ``all_data``, offline: oe/ce/sm only, kept for ``dd_clean``.

        That is what a bare ``fetch`` pulls when there is an ``all_data`` superset (``dd_clean``
        reads ``OE.defaults`` for its raw contract; ``_oews.defaults`` and ``_ces.defaults`` return
        it). Without one (``qcew``) the data files come from the listing, which only
        ``_qcew.defaults`` reads, so this raises ``ValueError`` rather than quietly answer with the
        fixed tables alone.
        """
        if not self.all_data:
            raise ValueError(
                f"{self.prefix} has no all_data superset: use _qcew.defaults(), which reads the "
                "listing"
            )
        return (*self.schemas, *self.all_data)


# Shared by every database

DATA_SCHEMA: Final = pl.Schema(
    {
        "series_id": pl.String,
        "year": pl.Int16,
        "period": pl.String,
        "value": pl.Float64,
        "footnote_codes": pl.String,
    }
)
"""Every ``<prefix>.data.*`` file in every ``time.series`` database has exactly these five
columns."""
