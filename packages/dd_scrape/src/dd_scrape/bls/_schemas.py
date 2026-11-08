"""What every BLS database shares: the ``BlsDatabase`` descriptor type and the common schemas.

``BlsDatabase`` is pure data (where a database is listed, where each file lives, its dialect, its
schemas); ``_common`` is the engine that runs on one. The descriptors themselves live with their
dataset: ``_oews.OE``, ``_ces.CE`` and ``_ces.SM`` (``time.series`` databases) and ``_qcew.QCEW``
(the program's zipped CSVs). This module holds only what they share: ``Prefix``,
``TIME_SERIES_URLS``, ``DATA_SCHEMA`` (the five columns of every ``time.series`` data file) and
``NULL_TOKENS``. Imports only polars and typing, so both the dataset modules and ``_common`` import
from here without a cycle. A descriptor's schema dict names the *fixed* tables only (mapping files
and the series file): data files are recognised by name pattern (``BlsDatabase.data``) and listed
nowhere in code (``_common.discover`` finds them and ``_common.is_data_file`` recognises them).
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


class BlsDatabase(NamedTuple):
    """Everything that differs between two BLS databases.

    Data files are not enumerated here: any name matching a ``data`` pattern is one
    (``_common.is_data_file``) and the listing (``_common.discover``) is their universe. (No field
    may be called ``index`` or ``count``: those are tuple methods.)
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
    Empty means there is no superset, so every listed data file is a default
    (``_common.defaults``)."""
    quoted: frozenset[str] = frozenset()
    """Files with RFC-4180 quoted fields (read with ``quote_char='"'``); every other file has no
    quoting at all (unless ``dialect`` is ``csv``)."""
    docs: frozenset[str] = frozenset()
    """Prose files: ``discover`` lists them, nothing sinks them."""
    dialect: Literal["tsv", "csv"] = "tsv"
    """``tsv``: tab-separated, quoting only in ``quoted``. ``csv``: comma-separated with RFC-4180
    quoting in every file."""
    listing: Literal["iis", "links"] = "iis"
    """``iis``: ``index_url`` is an IIS ``<pre>`` directory listing with sizes and times. ``links``:
    an HTML page whose hrefs name the data files, sized and dated by a HEAD per file."""
    index_url: str = "https://download.bls.gov/pub/time.series/{prefix}/"
    """Where ``discover`` lists the database, ``.format(prefix=)``-ed. The trailing slash matters:
    without it the IIS server redirects."""
    urls: Mapping[str, str] = TIME_SERIES_URLS
    """``{full-match name regex: re.Match.expand template}``: the first match is the file's URL."""

    @property
    def defaults(self) -> tuple[str, ...]:
        """Every fixed table and ``all_data``, offline: oe/ce/sm only, kept for ``dd_clean``.

        That is what a bare ``fetch`` pulls when there is an ``all_data`` superset (``dd_clean``
        reads ``OE.defaults`` for its raw contract). Without one (``qcew``) the data files come
        from the listing, which only ``_common.defaults`` (what the CLI uses) reads, so this raises
        ``ValueError`` rather than quietly answer with the fixed tables alone.
        """
        if not self.all_data:
            raise ValueError(
                f"{self.prefix} has no all_data superset: use _common.defaults(db), which reads "
                "the listing"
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
NULL_TOKENS: Final[Mapping[str, str]] = {
    "value": "-",
    "footnote_codes": "",
    "disclosure_code": "",
    "lq_disclosure_code": "",
    "oty_disclosure_code": "",
}
"""``{column: null token}``, by column name, in whatever file the column appears: a ``value`` of
``-`` is a suppressed observation (the footnote says why) and an empty ``footnote_codes`` (data and
series files) is no footnote. An empty QCEW ``*disclosure_code`` is "disclosed, no flag" (these
names occur only in qcew files, so oe/ce/sm reads are untouched); ``N`` (not disclosable, measures
written as ``0``) and ``-`` (no such cell) stay text. No other column may be null;
``ce.industry.naics_code`` keeps its ``-`` sentinel as text.
"""
