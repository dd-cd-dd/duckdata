"""``BlsDatabase``, the descriptor each ``time.series`` module fills in, and ``DATA_SCHEMA``.

Imports nothing from ``dd_scrape``, so ``_common`` and the dataset modules can both import it
without a cycle.
"""

from collections.abc import Mapping
from typing import Final, Literal

import attrs
import polars as pl

type Prefix = Literal["oe", "ce", "sm", "qcew"]
"""The directory and file-name prefix."""


@attrs.frozen(kw_only=True)
class BlsDatabase:
    """The data that differs between BLS ``time.series`` databases (QCEW is not one).

    How each one is listed, downloaded and parsed is code in its dataset module, not a field.
    """

    prefix: Literal["oe", "ce", "sm"]
    schemas: Mapping[str, pl.Schema]
    """The fixed tables (mappings and series file), not the data files; in the order to scrape."""
    all_data: tuple[str, ...]
    """The data files whose union is every other one: all that a scrape without a subset takes."""
    docs: frozenset[str]
    """Prose files: listed, never sunk."""

    @property
    def defaults(self) -> tuple[str, ...]:
        """Every fixed table, then ``all_data``: what a scrape without a subset takes; offline."""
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
"""The five columns of every ``time.series`` data file."""
