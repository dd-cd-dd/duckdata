"""What every BLS database shares: the ``BlsDatabase`` descriptor type and the common schemas.

``BlsDatabase`` is pure data (the prefix, its schemas, its null tokens); the code that lists,
downloads and sinks one lives with its dataset: ``_oews`` (``OE``), ``_ces`` (``CE`` and ``SM``, the
``time.series`` databases) and ``_qcew`` (``QCEW``, the program's zipped CSVs), over the primitives
of ``_common``. This module holds only what they share: ``Prefix``, the descriptor (whose
``null_tokens`` default to the ``time.series`` ones) and ``DATA_SCHEMA`` (the five columns of every
``time.series`` data file). Imports only polars and typing, so both the dataset modules and
``_common`` import from here without a cycle. A descriptor's schema dict names the *fixed* tables
only (mapping files and the series file).
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

import polars as pl

type Prefix = Literal["oe", "ce", "sm", "qcew"]
"""The directory/listing and file-name prefix."""


# CHANGEME: make this a attrs dataclass
# simplify all of the docstrings here, they ought ot be much shorter - and only explain things which are non-obvious or counter-intuitive
class BlsDatabase(NamedTuple):
    """Everything that differs between two BLS databases and is data: names, schemas, nulls.

    How a database is listed, downloaded and read (an IIS directory or a page of links, a plain
    stream or a zip, TSV or CSV) is code in its dataset module, not a field here, and so is how
    a data file is recognised and where a file lives (``is_data_file``, ``file_url``). (No field may
    be called ``index`` or ``count``: those are tuple methods.)
    """

    prefix: Prefix
    schemas: Mapping[str, pl.Schema]
    """Exact output schema of every fixed table, in fetch order. Codes stay String (leading zeros,
    ``11--12``)."""
    all_data: tuple[str, ...]
    """The data files that are the union of every other: the only data files in a bare ``fetch``.
    Empty means there is no superset, so every listed data file is a default (``_qcew.defaults``
    reads the listing)."""
    docs: frozenset[str] = frozenset()
    """Prose files: ``discover`` lists them, nothing sinks them."""
    null_tokens: Mapping[str, str] = {"value": "-", "footnote_codes": ""}
    """``{column: token}``: the only columns of this database's files that can be null, each null
    exactly where its stripped field equals the token (``_common.replace_raw_table``,
    ``_qcew.replace_file_partition``). Every other column is cast strictly and never null. By
    default the ``time.series`` tokens, by column name in whatever file the column appears: a
    ``value`` of ``-`` is a suppressed observation (the footnote says why) and an empty
    ``footnote_codes`` (data and series files) is no footnote; ``ce.industry.naics_code`` keeps its
    ``-`` sentinel as text."""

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
