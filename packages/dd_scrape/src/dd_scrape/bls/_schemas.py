"""``BlsDatabase``, the descriptor each dataset module fills in, and the schemas they share.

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
    """The data that differs between BLS databases.

    How each one is listed, downloaded and parsed is code in its dataset module, not a field.
    """

    prefix: Prefix
    schemas: Mapping[str, pl.Schema]
    """The fixed tables (mappings and series file), not the data files; key order is fetch order."""
    all_data: tuple[str, ...]
    """The data files whose union is every other one: a bare fetch pulls only these. Empty when
    there is no superset (qcew)."""
    docs: frozenset[str] = frozenset()
    """Prose files: listed, never sunk."""
    null_tokens: Mapping[str, str] = {"value": "-", "footnote_codes": ""}
    """``{column: token}``: the only nullable columns, null exactly where the stripped field equals
    the token; every other column is never null. Matched by column name in any file. Defaults to
    ``time.series``, where a ``value`` of ``-`` is a suppressed observation."""

    @property
    def defaults(self) -> tuple[str, ...]:
        """Every fixed table, then ``all_data``; offline.

        Here only because ``dd_clean`` reads ``OE.defaults``. Raises for qcew, whose defaults come
        from the listing (``_qcew.defaults``).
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
"""The five columns of every ``time.series`` data file."""
