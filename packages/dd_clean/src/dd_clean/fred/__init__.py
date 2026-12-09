"""FRED in the lake: ``lake.raw.fred.series`` (from ``dd_scrape``) to ``lake.data.fred.series``.

``_series`` builds ``series.observations``: every published version of every value of the series
the FRED series scrape holds, one row each, typed and labelled with the metadata version in force
at its vintage. The lineage is re-oriented from the API's timestamps to the data's own:
``dd_as_at_date`` is the value's ALFRED vintage (its publication date) at 00:00 America/Chicago,
or FRED's ``Last-Modified`` where ALFRED holds none (``as_at_basis`` says which), and
``dd_effective_date`` the observation's ``date``, as in raw. ``dd_sourced_at`` is carried from raw.

The series metadata tables beside it (``_series``, ``_releases``, ``_categories``, ``_sources``,
``_fred_tags``, declared by ``incubator/V19__data_fred_series_metadata.sql``) have no build yet.
"""

from dd_clean.fred._series import (
    AS_AT_BASES,
    OBSERVATIONS,
    AsAtBasis,
    FredTable,
    build_observations,
    observations_checks,
    write_observations,
)

__all__ = [
    "AS_AT_BASES",
    "OBSERVATIONS",
    "AsAtBasis",
    "FredTable",
    "build_observations",
    "observations_checks",
    "write_observations",
]
