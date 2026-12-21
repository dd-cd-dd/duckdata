"""FRED in the lake: ``lake.raw.fred.series`` (from ``dd_scrape``) to ``lake.data.fred.series``.

``_series`` builds ``series.observations``: every published version of every value of the series
the FRED series scrape holds, one row each, typed and labelled with the metadata version in force
at its vintage. The lineage is re-oriented from the API's timestamps to the data's own:
``dd_as_at_date`` is the value's ALFRED vintage (its publication date) at 00:00 America/Chicago,
or FRED's ``Last-Modified`` where ALFRED holds none (``as_at_basis`` says which), and
``dd_effective_date`` the observation's ``date``, as in raw. ``dd_sourced_at`` is carried from raw.

The series metadata tables beside it (``series``, ``_releases``, ``_fred_tags``) are declared by
``incubator/V19__data_fred_series_metadata.sql``, ``_catalog``, ``_categories`` and ``_sources`` by
``incubator/V26__data_fred_series_catalog.sql``. Those three hold every series of FRED's catalog
and flag ``scraped`` (``observations`` holds the series); the others hold scraped series only.
``_meta_series`` builds ``series.series``: one row per series of ``observations``, its current
labels, what its values cover, how often and how recently new ones land (``publications``,
``last_publication``, ``publication_periodicity``) and its ``group_popularity`` from the catalog
crawl; its lineage is the max over the series' observations rows. ``_meta_releases`` builds
``series._releases``: one row per release interval of each series, the release that carried it
over time with ``current`` marking today's, each row with the lineage of the raw row it states.
``_meta_catalog`` builds ``series._catalog``: one row per catalog series, its labels as of the
crawl and the release carrying it today, with the lineage of the catalog row it states.
``_meta_categories`` builds ``series._categories``: one row per category FRED files a catalog
series in, with the category's path from the root over nine level columns and the lineage of the
catalog row it states. ``_meta_sources`` builds ``series._sources``: one row per source of the
release each catalog series is on today, with the source's name and link and the later lineage of
the two catalog rows it joins. ``_meta_fred_tags`` builds ``series._fred_tags``: one row per FRED
tag of a series (its licence class, frequency, place, source and so on, by ``group_id``), with the
lineage of the raw tag row it states.
"""

from dd_clean.fred._meta_catalog import (
    SERIES_CATALOG,
    SERIES_CATALOG_NULLABLE,
    SeriesCatalog,
    SeriesCatalogRows,
    build_series_catalog,
    series_catalog_checks,
    write_series_catalog,
)
from dd_clean.fred._meta_categories import (
    CATEGORIES,
    CATEGORIES_NULLABLE,
    Categories,
    CategoriesRows,
    build_categories,
    categories_checks,
    write_categories,
)
from dd_clean.fred._meta_fred_tags import (
    FRED_TAGS,
    FRED_TAGS_NULLABLE,
    TAG_GROUPS,
    FredTags,
    FredTagsRows,
    TagGroup,
    build_fred_tags,
    fred_tags_checks,
    write_fred_tags,
)
from dd_clean.fred._meta_releases import (
    RELEASES,
    RELEASES_NULLABLE,
    Releases,
    ReleasesRows,
    build_releases,
    releases_checks,
    write_releases,
)
from dd_clean.fred._meta_series import (
    PUBLICATION_PERIODICITIES,
    SERIES,
    SERIES_NULLABLE,
    PublicationPeriodicity,
    Series,
    SeriesRows,
    build_series,
    series_checks,
    write_series,
)
from dd_clean.fred._meta_sources import (
    SOURCES,
    SOURCES_NULLABLE,
    Sources,
    SourcesRows,
    build_sources,
    sources_checks,
    write_sources,
)
from dd_clean.fred._series import (
    AS_AT_BASES,
    OBSERVATIONS,
    OBSERVATIONS_NULLABLE,
    AsAtBasis,
    FredTable,
    Observations,
    ObservationsRows,
    build_observations,
    observations_checks,
    write_observations,
)

__all__ = [
    "AS_AT_BASES",
    "CATEGORIES",
    "CATEGORIES_NULLABLE",
    "FRED_TAGS",
    "FRED_TAGS_NULLABLE",
    "OBSERVATIONS",
    "OBSERVATIONS_NULLABLE",
    "PUBLICATION_PERIODICITIES",
    "RELEASES",
    "RELEASES_NULLABLE",
    "SERIES",
    "SERIES_CATALOG",
    "SERIES_CATALOG_NULLABLE",
    "SERIES_NULLABLE",
    "SOURCES",
    "SOURCES_NULLABLE",
    "TAG_GROUPS",
    "AsAtBasis",
    "Categories",
    "CategoriesRows",
    "FredTable",
    "FredTags",
    "FredTagsRows",
    "Observations",
    "ObservationsRows",
    "PublicationPeriodicity",
    "Releases",
    "ReleasesRows",
    "Series",
    "SeriesCatalog",
    "SeriesCatalogRows",
    "SeriesRows",
    "Sources",
    "SourcesRows",
    "TagGroup",
    "build_categories",
    "build_fred_tags",
    "build_observations",
    "build_releases",
    "build_series",
    "build_series_catalog",
    "build_sources",
    "categories_checks",
    "fred_tags_checks",
    "observations_checks",
    "releases_checks",
    "series_catalog_checks",
    "series_checks",
    "sources_checks",
    "write_categories",
    "write_fred_tags",
    "write_observations",
    "write_releases",
    "write_series",
    "write_series_catalog",
    "write_sources",
]
