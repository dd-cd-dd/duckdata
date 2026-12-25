"""The three lineage columns as a polars schema, and the one function that stamps a frame.

``duckdata`` names the columns (``LINEAGE``); it has no polars dependency, so the frame dtypes and
``stamp`` live here. Every sink calls ``stamp`` and every raw schema ends with
``LINEAGE_SCHEMA``. ``dd_clean._lake.LINEAGE_COLUMNS`` restates it in narwhals dtypes, which its
closed schemas need.
"""

from datetime import UTC, datetime
from typing import Final

import polars as pl

from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT

LINEAGE_SCHEMA: Final = pl.Schema(
    {
        EFFECTIVE_DATE: pl.Date,
        AS_AT_DATE: pl.Datetime("us", "UTC"),
        SOURCED_AT: pl.Datetime("us", "UTC"),
    }
)
"""In ``duckdata.LINEAGE`` order: the tail of every raw schema."""


def stamp(
    frame: pl.LazyFrame, *, effective_date: pl.Expr, as_at: datetime | pl.Expr, sourced_at: datetime
) -> pl.LazyFrame:
    """``frame`` plus the three lineage columns, last, in ``LINEAGE`` order.

    ``frame`` is one source file's rows in their final dtypes. ``effective_date`` may read its
    columns, and lands as ``dd_effective_date`` whatever it is named. ``as_at`` is the server's
    ``Last-Modified``, or a ``Datetime("us", "UTC")`` expression where the rows came from several
    files. Both stamps land in UTC; a naive one is a ``ValueError`` (polars would read it as UTC).
    """
    if any(isinstance(s, datetime) and s.utcoffset() is None for s in (as_at, sourced_at)):
        raise ValueError(f"a lineage stamp is naive, it must be tz-aware: {as_at=}, {sourced_at=}")
    if isinstance(as_at, datetime):
        as_at = pl.lit(as_at.astimezone(UTC), LINEAGE_SCHEMA[AS_AT_DATE])
    return frame.with_columns(
        effective_date.alias(EFFECTIVE_DATE),
        as_at.alias(AS_AT_DATE),
        pl.lit(sourced_at.astimezone(UTC), LINEAGE_SCHEMA[SOURCED_AT]).alias(SOURCED_AT),
    )
