"""The three lineage columns as a polars schema, and the one function that stamps a frame.

``duckdata`` names the columns (``LINEAGE``); it has no polars dependency, so the frame dtypes and
``stamp`` live here. Every sink calls ``stamp`` and every schema that ends with the lineage
columns ends with ``LINEAGE_SCHEMA``, so nothing else here spells the names or the dtypes.
``dd_clean._lake.LINEAGE_COLUMNS`` restates them in narwhals dtypes, which its closed schemas need,
and ``test_the_lineage_columns_are_the_ones_dd_scrape_stamps`` holds the two equal.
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
"""The lineage columns' dtypes, in ``duckdata.LINEAGE`` order: the tail of every raw and data
schema."""


def stamp(
    frame: pl.LazyFrame, *, effective_date: pl.Expr, as_at: datetime | pl.Expr, sourced_at: datetime
) -> pl.LazyFrame:
    """``frame`` plus the three lineage columns, last, in ``LINEAGE`` order.

    ``effective_date`` may read ``frame``'s (already typed) columns. A naive ``as_at`` or
    ``sourced_at`` is a ``ValueError`` (polars would read it as UTC).

    Parameters
    ----------
    frame
        The rows of one source file, cast to their final dtypes, without lineage columns.
    effective_date
        A ``pl.Date`` expression, per row or a literal; whatever it is named, it lands as
        ``dd_effective_date``.
    as_at
        The server's ``Last-Modified`` of the file that delivered the rows, tz-aware; a
        ``Datetime("us", "UTC")`` expression where the frame's rows came from several files.
    sourced_at
        The start of the run that downloaded the rows, tz-aware.

    Returns
    -------
    pl.LazyFrame
        ``frame`` with ``dd_effective_date``, ``dd_as_at_date`` and ``dd_sourced_at`` appended,
        the two stamps converted to UTC.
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
