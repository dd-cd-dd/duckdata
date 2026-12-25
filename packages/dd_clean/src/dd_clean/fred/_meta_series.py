"""``lake.data.fred.series.series``: one row per cleaned series, to pick it and use it as a series.

One row per ``series_id`` of ``lake.data.fred.series.observations`` (the series downloaded and
cleaned): what it is, how its values are spaced and measured, what it covers in FRED and in the
lake, how often and how recently new values land, how popular it is, and our own tags. What FRED
states about it comes from ``lake.raw.fred.series.series``, the current metadata version (the
catalog crawl lists the same items; the series scrape's are fresher) and from
``lake.raw.fred.catalog.release_series`` (``group_popularity``, which the catalog crawl alone
holds, so it is required). What the lake measured comes from the cleaned observations: the period
its latest values cover and the dates and periodicity of its publications. The current release and
the licence are rows of ``_releases`` and ``_fred_tags``, not columns here.

The lineage is aggregated, as every aggregating clean build's: the max of each lineage column over
the series' rows in ``observations``, so ``dd_as_at_date`` is its latest publication and
``dd_effective_date`` the last period FRED dates. Metadata and catalog rows are labels: they move
no lineage column. The columns: ``incubator/V19__data_fred_series_metadata.sql``.

DuckDB runs the build (``dd_clean._lake``): a lazy narwhals expression over relations pinned to one
lake snapshot, collected once. The checks restate it in DuckDB SQL over the same snapshot.
"""

from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, Table, columns, scan, verified
from dd_clean._polars import read, refuse, unique_key
from dd_clean.fred._raw import CATALOG, RAW, current_rows
from dd_clean.fred._series import (
    AS_AT_BASES,
    OBSERVATIONS,
    VINTAGE_ZONE,
    unlike,
    value_versions,
)
from dd_scrape.fred import series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT
from duckdata.registry import table

_RECENT_PUBLICATIONS: Final = 13
"""A count, as a 365-day window would leave an annual series one gap or none."""
_PERIODICITY_DAYS: Final = (
    (3, "daily"),
    (10, "weekly"),
    (20, "biweekly"),
    (45, "monthly"),
    (135, "quarterly"),
    (250, "semiannual"),
    (450, "annual"),
)


class Series(TypedDict, closed=True):
    """The columns of ``lake.data.fred.series.series``."""

    series_id: nw.String
    title: nw.String
    units: nw.String
    units_short: nw.String
    frequency: nw.String
    frequency_short: nw.String
    seasonal_adjustment: nw.String
    seasonal_adjustment_short: nw.String
    observation_start: nw.Date
    observation_end: nw.Date
    first_date: nw.Date
    last_date: nw.Date
    latest_values: nw.Int64
    publications: nw.Int64
    last_publication: nw.Date
    publication_periodicity: nw.String
    last_updated: nw.Datetime
    popularity: nw.Int64
    group_popularity: nw.Int64
    notes: nw.String
    dd_tags: nw.List
    as_at_basis: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type SeriesRows = Annotated[pl.DataFrame, Series]
"""pyrefly follows no schema with a list (``dd_tags``), so it checks no column name on these."""

SERIES: Final = Table[Annotated[LakeFrame, Series], SeriesRows](
    table("data", "fred.series", "series"),
    columns(Series, last_updated=nw.Datetime("us", "UTC"), dd_tags=nw.List(nw.String())),
    ("series_id",),
    # no publication after ALFRED's first; no notes
    nullable=frozenset({"last_publication", "notes"}),
)


def build_series(con: duckdb.DuckDBPyConnection, version: int) -> LakeFrame:
    """One row per series of ``OBSERVATIONS`` at lake snapshot ``version``, sorted by it; lazy.

    Facts from its observations: ``first_date``, ``last_date`` and ``latest_values`` over its
    ``latest`` non-null values; its publications, the distinct days of its ``vintage`` rows (the
    UTC date of a vintage's midnight in Chicago is its Chicago date), of which the last
    ``_RECENT_PUBLICATIONS`` give ``publication_periodicity``, the band of their lower median gap;
    ``as_at_basis``, ``vintage`` for a series with any publication, else ``first_vintage`` for one
    with a first vintage, else ``last_modified``; the max of each lineage column. Labels from raw:
    the series' current metadata version (``realtime_end`` ``series.LAST``, or null where ALFRED
    holds none), its notes (``''`` read as null) and the catalog's ``group_popularity``. A label
    raw or the catalog lacks is null, for the checks. ``dd_tags`` is ``[]``: a placeholder for
    tags of our own. Every read is pinned to ``version``; nothing runs until the frame is
    collected.
    """
    kept: nw.Expr = nw.col("latest") & ~nw.col("value").is_null()
    at: nw.Expr = nw.col("day").cast(nw.Datetime("us"))
    observations = scan(con, OBSERVATIONS, version=version)
    days = (
        observations.filter(nw.col("as_at_basis") == "vintage")
        .select("series_id", day=nw.col(AS_AT_DATE).dt.date())
        .unique()
    )
    median = (
        days.with_columns(k=nw.col("day").rank("ordinal", descending=True).over("series_id"))
        .filter(nw.col("k") <= _RECENT_PUBLICATIONS)
        .with_columns(gap=(at - at.shift(1)).over("series_id", order_by="day"))
        .filter(~nw.col("gap").is_null())
        .with_columns(gap=nw.col("gap").dt.total_seconds() // 86400)
        .with_columns(
            r=nw.col("gap").rank("ordinal").over("series_id"), n=nw.len().over("series_id")
        )
        .filter(nw.col("r") == (nw.col("n") + 1) // 2)
        .select("series_id", median_gap="gap")
    )
    band: nw.Expr = nw.lit("multiyear")
    for days_at_most, name in reversed(_PERIODICITY_DAYS):
        band = nw.when(nw.col("median_gap") <= days_at_most).then(nw.lit(name)).otherwise(band)
    return (
        observations.group_by("series_id")
        .agg(
            first_date=nw.when(kept).then(nw.col("date")).min(),
            last_date=nw.when(kept).then(nw.col("date")).max(),
            latest_values=kept.cast(nw.Int64).sum().cast(nw.Int64),
            has_first_vintage=(nw.col("as_at_basis") == "first_vintage").any(),
            **{c: nw.col(c).max() for c in LINEAGE},
        )
        .join(
            days.group_by("series_id").agg(
                publications=nw.len().cast(nw.Int64), last_publication=nw.col("day").max()
            ),
            on="series_id",
            how="left",
        )
        .join(median, on="series_id", how="left")
        .join(
            scan(con, RAW.series, version=version)
            .filter(nw.col("realtime_end").fill_null(nw.lit(series.LAST)) == series.LAST)
            .select(
                "title",
                "units",
                "units_short",
                "frequency",
                "frequency_short",
                "seasonal_adjustment",
                "seasonal_adjustment_short",
                "popularity",
                series_id="id",
                observation_start=nw.col("observation_start").str.to_date("%Y-%m-%d"),
                observation_end=nw.col("observation_end").str.to_date("%Y-%m-%d"),
                last_updated=nw.col("last_updated").str.to_datetime("%Y-%m-%d %H:%M:%S%z"),
                notes=nw.when(nw.col("notes") != "").then(nw.col("notes")),
            ),
            on="series_id",
            how="left",
        )
        .join(
            scan(con, CATALOG.release_series, version=version).select(
                "group_popularity", series_id="id"
            ),
            on="series_id",
            how="left",
        )
        .with_columns(
            publications=nw.col("publications").fill_null(0),
            publication_periodicity=nw.when(nw.col("median_gap").is_null())
            .then(nw.lit("none"))
            .otherwise(band),
            dd_tags=nw.lit([], dtype=nw.List(nw.String)),
        )
        .with_columns(
            as_at_basis=nw.when(nw.col("publications") > 0)
            .then(nw.lit("vintage"))
            .when(nw.col("has_first_vintage"))
            .then(nw.lit("first_vintage"))
            .otherwise(nw.lit("last_modified"))
        )
        .select(*SERIES.schema)
        .sort(*SERIES.key)
    )


def series_checks(con: duckdb.DuckDBPyConnection, built: SeriesRows, version: int) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    ``catalog_found``: crawl the catalog. ``lineage_reconcile``, which restates raw: rebuild
    ``series.observations`` first, as it is older than the latest scrape.
    """
    lf: Annotated[pl.LazyFrame, Series] = built.lazy()
    periodicities = ("none", *(band for _, band in _PERIODICITY_DAYS), "multiyear")
    refuse(
        SERIES.name,
        "catalog_found",
        "each series has exactly one row in lake.raw.fred.catalog.release_series, the source of "
        "group_popularity. Crawl it: just scrape --from-scratch fred catalog.",
        lf.select(SERIES.key)
        .join(
            read(con, CATALOG.release_series, columns=["id"], version=version)
            .group_by(series_id="id")
            .agg(release_series=pl.len()),
            on="series_id",
            how="left",
        )
        .filter(pl.col("release_series").fill_null(0) != 1)
        .sort(SERIES.key),
    )
    unique_key(
        SERIES.name,
        SERIES.key,
        lf,
        " (two current metadata versions or two release_series rows would make two)",
    )
    refuse(
        SERIES.name,
        "nulls_where_documented",
        f"no column is null but {sorted(SERIES.nullable)}; last_publication is null exactly where "
        f"publications is 0; no text is ''; as_at_basis is one of {AS_AT_BASES} and "
        f"publication_periodicity one of {periodicities}.",
        lf.filter(
            pl.any_horizontal(
                pl.exclude(SERIES.nullable).is_null(),
                pl.col("last_publication").is_null() != (pl.col("publications") == 0),
                pl.col(pl.String) == "",
                ~pl.col("as_at_basis").is_in(AS_AT_BASES),
                ~pl.col("publication_periodicity").is_in(periodicities),
            )
        ),
    )
    refuse(
        SERIES.name,
        "effective_matches_period",
        "dd_effective_date, the last period FRED dates for the series, is no earlier than "
        "last_date, the last it holds a value for.",
        lf.filter(pl.col(EFFECTIVE_DATE) < pl.col("last_date")).select(
            "series_id", "last_date", EFFECTIVE_DATE
        ),
    )
    refuse(
        SERIES.name,
        "lineage_reconcile",
        "each series' lineage is the max of its raw observations' (the vintage at 00:00 "
        f"{VINTAGE_ZONE} or Last-Modified as dd_as_at_date, date as dd_effective_date) and its "
        "as_at_basis that of its vintages (none, one, more), and the series are exactly raw's: "
        "a stale observations table fails (side: where the series is).",
        unlike(
            lf,
            pl.DataFrame(
                con.sql(value_versions(version)).query(
                    "o",
                    "select series_id, case when count(realtime_start) = 0 then "  # noqa: S608
                    "'last_modified' when max(realtime_start) = min(realtime_start) then "
                    f"'first_vintage' else 'vintage' end as as_at_basis, max(date::date) as "
                    f"{EFFECTIVE_DATE}, max(coalesce((realtime_start::date)::timestamp at time "
                    f"zone '{VINTAGE_ZONE}', {AS_AT_DATE})) as {AS_AT_DATE}, max({SOURCED_AT}) "
                    f"as {SOURCED_AT} from o group by series_id",
                )
            ),
            SERIES.key,
        ),
    )
    clean: duckdb.DuckDBPyRelation = verified(con, OBSERVATIONS, version=version)
    refuse(
        SERIES.name,
        "coverage_reconcile",
        "first_date, last_date and latest_values are the min, max and count of date over the "
        "series' latest non-null values.",
        unlike(
            lf,
            pl.DataFrame(
                clean.query(
                    "o",
                    "select series_id, min(date) filter (where latest and value is not null) as "
                    "first_date, max(date) filter (where latest and value is not null) as "
                    "last_date, count(*) filter (where latest and value is not null) as "
                    "latest_values from o group by series_id",
                )
            ),
            SERIES.key,
        ),
    )
    refuse(
        SERIES.name,
        "publications_reconcile",
        f"publications counts the distinct {VINTAGE_ZONE} dates of a series' vintage rows, "
        "last_publication is the latest and publication_periodicity bands the lower median gap "
        f"between the last {_RECENT_PUBLICATIONS}, the first band of {dict(_PERIODICITY_DAYS)} "
        "days it is no more than (none under two publications, multiyear past the last band).",
        unlike(
            lf,
            pl.DataFrame(
                clean.query(
                    "o",
                    f"with r as (select distinct series_id, ({AS_AT_DATE} at time zone "  # noqa: S608
                    f"'{VINTAGE_ZONE}')::date as d from o where as_at_basis = 'vintage'), n as "
                    "(select series_id, d, row_number() over (partition by series_id order by d "
                    "desc) as k, count(*) over (partition by series_id) as publications from r), "
                    "g as (select series_id, d, publications, d - lag(d) over (partition by "
                    "series_id order by d) as gap from n where k <= "
                    f"{_RECENT_PUBLICATIONS}), m as (select series_id, any_value(publications) as "
                    "publications, max(d) as last_publication, quantile_disc(gap, 0.5) as gap "
                    "from g group by series_id) select s.series_id, coalesce(m.publications, 0) "
                    "as publications, m.last_publication, case when m.gap is null then 'none' "
                    + " ".join(f"when m.gap <= {d} then '{b}'" for d, b in _PERIODICITY_DAYS)
                    + " else 'multiyear' end as publication_periodicity from (select distinct "
                    "series_id from o) s left join m using (series_id)",
                )
            ),
            SERIES.key,
        ),
    )
    for raw in (RAW.series, CATALOG.release_series):
        verified(con, raw, version=version)
    refuse(
        SERIES.name,
        "labels_reconcile",
        "the labels are those of the series' current raw metadata version (notes '' read as "
        "null) and its catalog release_series row.",
        unlike(
            lf,
            pl.DataFrame(
                con.sql(
                    "select s.id as series_id, s.title, s.units, s.units_short, s.frequency, "  # noqa: S608
                    "s.frequency_short, s.seasonal_adjustment, s.seasonal_adjustment_short, "
                    "s.observation_start::date as observation_start, s.observation_end::date as "
                    "observation_end, strptime(s.last_updated, '%Y-%m-%d %H:%M:%S%z') as "
                    "last_updated, s.popularity, c.group_popularity, nullif(s.notes, '') as notes "
                    f"from {current_rows(RAW.series, version)} as s left join "
                    f"{current_rows(CATALOG.release_series, version)} as c on "
                    f"c.id = s.id where coalesce(s.realtime_end, '{series.LAST}') = '{series.LAST}'"
                )
            ),
            SERIES.key,
            how="left",
        ),
    )
