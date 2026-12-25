"""FRED in the lake: ``lake.raw.fred.series`` (from ``dd_scrape``) to ``lake.data.fred.series``.

``_series`` builds ``observations``: every published version of every value of the series the FRED
series scrape holds. The metadata tables beside it are built one a module: ``series`` in
``_meta_series``, ``_releases`` in ``_meta_releases``, ``_catalog`` in ``_meta_catalog``,
``_categories`` in ``_meta_categories``, ``_sources`` in ``_meta_sources`` and ``_fred_tags`` in
``_meta_fred_tags``. ``_catalog``, ``_categories`` and ``_sources`` hold every series of
``lake.raw.fred.catalog``, the others those of ``observations`` only.
"""

from collections.abc import Callable, Mapping
from typing import Final

import duckdb

from dd_clean.fred._meta_catalog import SERIES_CATALOG, build_series_catalog, series_catalog_checks
from dd_clean.fred._meta_categories import CATEGORIES, build_categories, categories_checks
from dd_clean.fred._meta_fred_tags import FRED_TAGS, build_fred_tags, fred_tags_checks
from dd_clean.fred._meta_releases import RELEASES, build_releases, releases_checks
from dd_clean.fred._meta_series import SERIES, build_series, series_checks
from dd_clean.fred._meta_sources import SOURCES, build_sources, sources_checks
from dd_clean.fred._series import (
    OBSERVATIONS,
    FredTable,
    build_observations,
    observations_checks,
    writer,
)

__all__ = ["CATEGORIES", "OBSERVATIONS", "SERIES_CATALOG", "SOURCES", "WRITERS", "FredTable"]

WRITERS: Final[Mapping[FredTable, Callable[[duckdb.DuckDBPyConnection], int]]] = {
    "series.observations": writer(OBSERVATIONS, build_observations, observations_checks),
    "series.series": writer(SERIES, build_series, series_checks),
    "series._releases": writer(RELEASES, build_releases, releases_checks),
    "series._catalog": writer(SERIES_CATALOG, build_series_catalog, series_catalog_checks),
    "series._categories": writer(CATEGORIES, build_categories, categories_checks),
    "series._sources": writer(SOURCES, build_sources, sources_checks),
    "series._fred_tags": writer(FRED_TAGS, build_fred_tags, fred_tags_checks),
}
"""In build order: the series tables are checked against ``observations``."""
