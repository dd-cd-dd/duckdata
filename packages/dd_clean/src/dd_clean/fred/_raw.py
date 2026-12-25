"""The raw FRED tables the builds read, as ``dd_scrape`` lands them."""

from typing import Annotated, Final, TypedDict

import narwhals as nw

from dd_clean._lake import Declared, LakeFrame, Table, columns
from duckdata import current
from duckdata.registry import table


class RawObservations(TypedDict, closed=True):
    """``lake.raw.fred.series.observations``."""

    series_id: nw.String
    realtime_start: nw.String
    date: nw.String
    value: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class RawSeries(TypedDict, closed=True):
    """``lake.raw.fred.series.series``."""

    id: nw.String
    realtime_start: nw.String
    realtime_end: nw.String
    title: nw.String
    observation_start: nw.String
    observation_end: nw.String
    frequency: nw.String
    frequency_short: nw.String
    units: nw.String
    units_short: nw.String
    seasonal_adjustment: nw.String
    seasonal_adjustment_short: nw.String
    last_updated: nw.String
    popularity: nw.Int64
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class RawRelease(TypedDict, closed=True):
    """``lake.raw.fred.series.release``."""

    series_id: nw.String
    id: nw.Int64
    realtime_start: nw.String
    realtime_end: nw.String
    name: nw.String
    press_release: nw.Boolean
    link: nw.String
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class RawTags(TypedDict, closed=True):
    """``lake.raw.fred.series.tags``."""

    series_id: nw.String
    name: nw.String
    group_id: nw.String
    notes: nw.String
    created: nw.String
    popularity: nw.Int64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CatalogReleases(TypedDict, closed=True):
    """``lake.raw.fred.catalog.releases``."""

    id: nw.Int64
    realtime_start: nw.String
    realtime_end: nw.String
    name: nw.String
    press_release: nw.Boolean
    link: nw.String
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CatalogSources(TypedDict, closed=True):
    """``lake.raw.fred.catalog.sources``."""

    id: nw.Int64
    realtime_start: nw.String
    realtime_end: nw.String
    name: nw.String
    link: nw.String
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CatalogSourceReleases(TypedDict, closed=True):
    """``lake.raw.fred.catalog.source_releases``."""

    source_id: nw.Int64
    id: nw.Int64
    realtime_start: nw.String
    realtime_end: nw.String
    name: nw.String
    press_release: nw.Boolean
    link: nw.String
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CatalogReleaseSeries(TypedDict, closed=True):
    """``lake.raw.fred.catalog.release_series``."""

    release_id: nw.Int64
    id: nw.String
    realtime_start: nw.String
    realtime_end: nw.String
    title: nw.String
    observation_start: nw.String
    observation_end: nw.String
    frequency: nw.String
    frequency_short: nw.String
    units: nw.String
    units_short: nw.String
    seasonal_adjustment: nw.String
    seasonal_adjustment_short: nw.String
    last_updated: nw.String
    popularity: nw.Int64
    group_popularity: nw.Int64
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CatalogCategoryChildren(TypedDict, closed=True):
    """``lake.raw.fred.catalog.category_children``."""

    category_id: nw.Int64
    id: nw.Int64
    name: nw.String
    parent_id: nw.Int64
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CatalogCategorySeries(TypedDict, closed=True):
    """``lake.raw.fred.catalog.category_series``."""

    category_id: nw.Int64
    id: nw.String
    realtime_start: nw.String
    realtime_end: nw.String
    title: nw.String
    observation_start: nw.String
    observation_end: nw.String
    frequency: nw.String
    frequency_short: nw.String
    units: nw.String
    units_short: nw.String
    seasonal_adjustment: nw.String
    seasonal_adjustment_short: nw.String
    last_updated: nw.String
    popularity: nw.Int64
    group_popularity: nw.Int64
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class RAW:
    """Each ``lake.raw.fred.series`` table the builds read, by its ``dd_scrape`` name."""

    observations: Final = Table[Annotated[LakeFrame, RawObservations]](
        table("raw", "fred.series", "observations"), columns(RawObservations)
    )
    series: Final = Table[Annotated[LakeFrame, RawSeries]](
        table("raw", "fred.series", "series"), columns(RawSeries)
    )
    release: Final = Table[Annotated[LakeFrame, RawRelease]](
        table("raw", "fred.series", "release"), columns(RawRelease)
    )
    tags: Final = Table[Annotated[LakeFrame, RawTags]](
        table("raw", "fred.series", "tags"), columns(RawTags)
    )


class CATALOG:
    """Each ``lake.raw.fred.catalog`` table the builds read, by its ``dd_scrape`` name."""

    releases: Final = Table[Annotated[LakeFrame, CatalogReleases]](
        table("raw", "fred.catalog", "releases"), columns(CatalogReleases)
    )
    sources: Final = Table[Annotated[LakeFrame, CatalogSources]](
        table("raw", "fred.catalog", "sources"), columns(CatalogSources)
    )
    source_releases: Final = Table[Annotated[LakeFrame, CatalogSourceReleases]](
        table("raw", "fred.catalog", "source_releases"), columns(CatalogSourceReleases)
    )
    release_series: Final = Table[Annotated[LakeFrame, CatalogReleaseSeries]](
        table("raw", "fred.catalog", "release_series"), columns(CatalogReleaseSeries)
    )
    category_children: Final = Table[Annotated[LakeFrame, CatalogCategoryChildren]](
        table("raw", "fred.catalog", "category_children"), columns(CatalogCategoryChildren)
    )
    category_series: Final = Table[Annotated[LakeFrame, CatalogCategorySeries]](
        table("raw", "fred.catalog", "category_series"), columns(CatalogCategorySeries)
    )


def current_rows(raw: Declared, version: int) -> str:
    """The current landings of ``raw`` at lake snapshot ``version``, as a SQL subquery."""
    return f"(from {current(raw.name, version=version)})"
