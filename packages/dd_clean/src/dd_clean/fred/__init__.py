"""FRED in the lake: ``lake.raw.fred.series`` (from ``dd_scrape``) to ``lake.data.fred.series``.

``_series`` builds ``series.observations``: every published version of every value of the series
the FRED series scrape holds, one row each, typed and labelled with the metadata version in force
at its vintage. The lineage is re-oriented from the API's timestamps to the data's own:
``dd_as_at_date`` is the value's ALFRED vintage (its publication date) at 00:00 America/Chicago,
or FRED's ``Last-Modified`` where ALFRED holds none (``as_at_basis`` says which), and
``dd_effective_date`` the observation's ``date``, as in raw. ``dd_sourced_at`` is carried from raw.

``_series_meta`` builds ``series.meta`` from it, ``lake.raw.fred.series`` and
``lake.raw.fred.catalog`` (required): one row per cleaned series with its current labels, its
metadata versions, notes and releases as nested lists, its sources, categories and tags, the period
its latest values cover and the periodicity of its recent releases. Its lineage is the max of its
observations'.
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
from dd_clean.fred._series_meta import (
    META,
    RELEASE_PERIODICITIES,
    ReleasePeriodicity,
    build_meta,
    meta_checks,
    write_meta,
)

__all__ = [
    "AS_AT_BASES",
    "META",
    "OBSERVATIONS",
    "RELEASE_PERIODICITIES",
    "AsAtBasis",
    "FredTable",
    "ReleasePeriodicity",
    "build_meta",
    "build_observations",
    "meta_checks",
    "observations_checks",
    "write_meta",
    "write_observations",
]
