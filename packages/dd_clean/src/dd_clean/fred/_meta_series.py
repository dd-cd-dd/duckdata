"""``lake.data.fred.series.series``: one row per cleaned series, to pick it and use it as a series.

One row per ``series_id`` of ``lake.data.fred.series.observations`` (the series downloaded and
cleaned): what it is, how its values are spaced and measured, what it covers in FRED and in the
lake, how often and how recently new values land, how popular it is, and our own tags. What FRED
states about it comes from ``lake.raw.fred.series.series``, the current metadata version (the
catalog crawl lists the same items, pulled per series and fresher there) and from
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

from typing import Annotated, Final, Literal, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table, scan
from dd_clean._polars import read, refuse, verified
from dd_clean.fred._raw import CATALOG, RAW
from dd_clean.fred._series import (
    AS_AT_BASES,
    OBSERVATIONS,
    VINTAGE_ZONE,
    ObservationsLake,
    write_built,
)
from dd_scrape.fred import series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, current, table

type PublicationPeriodicity = Literal[
    "none",
    "daily",
    "weekly",
    "biweekly",
    "monthly",
    "quarterly",
    "semiannual",
    "annual",
    "multiyear",
]
"""How often new values of a series landed lately: the band of the lower median of the gaps, in
days, between its recent publications (``_PERIODICITY_DAYS``); ``none`` for fewer than two."""
PUBLICATION_PERIODICITIES: Final[tuple[PublicationPeriodicity, ...]] = (
    "none", "daily", "weekly", "biweekly", "monthly", "quarterly", "semiannual", "annual",
    "multiyear",
)  # fmt: skip
_RECENT_PUBLICATIONS: Final = 13
"""What "recent" means: a series' own last 13 publications, so 12 gaps: a year of a monthly series,
three of a quarterly, twelve of an annual. Relative to its own last publication, so a discontinued
series is measured over its final ones; a definition, not a cap: every vintage stays in
``observations``. A 365-day window would leave an annual series one gap or none."""
_PERIODICITY_DAYS: Final[tuple[tuple[int, PublicationPeriodicity], ...]] = (
    (3, "daily"),
    (10, "weekly"),
    (20, "biweekly"),
    (45, "monthly"),
    (135, "quarterly"),
    (250, "semiannual"),
    (450, "annual"),
)
"""The first band whose bound, in days, the lower median gap is no more than; ``multiyear`` past
the last. A business-day series (gaps of 1 and 3, median 1) and a 7-day one are both ``daily``."""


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


type SeriesLake = Annotated[LakeFrame, Series]
type SeriesLazy = Annotated[pl.LazyFrame, Series]
type SeriesRows = Annotated[pl.DataFrame, Series]
"""Frames of ``Series``, which pyrefly 1.5.3 reads as bare frames: it follows no schema that holds
a list column (``dd_tags``), so a column name on one of these three is not checked. ``Series``
itself is: the ``SERIES`` literal below must match it key for key."""

SERIES: Final = Table[Series, SeriesLake, SeriesRows](
    table("data", "fred.series", "series"),
    {
        "series_id": nw.String(),
        "title": nw.String(),
        "units": nw.String(),
        "units_short": nw.String(),
        "frequency": nw.String(),
        "frequency_short": nw.String(),
        "seasonal_adjustment": nw.String(),
        "seasonal_adjustment_short": nw.String(),
        "observation_start": nw.Date(),
        "observation_end": nw.Date(),
        "first_date": nw.Date(),
        "last_date": nw.Date(),
        "latest_values": nw.Int64(),
        "publications": nw.Int64(),
        "last_publication": nw.Date(),
        "publication_periodicity": nw.String(),
        "last_updated": nw.Datetime("us", "UTC"),
        "popularity": nw.Int64(),
        "group_popularity": nw.Int64(),
        "notes": nw.String(),
        "dd_tags": nw.List(nw.String()),
        "as_at_basis": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("series_id",),
)
SERIES_NULLABLE: Final[frozenset[str]] = frozenset({"last_publication", "notes"})
"""The columns where null is FRED's silence: no notes, no publication after ALFRED's first."""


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
    observations: ObservationsLake = scan(con, OBSERVATIONS, version=version)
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
            scan(con, RAW["series"], version=version)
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
            scan(con, CATALOG["release_series"], version=version).select(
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

    First what the build relies on: ``catalog_found`` (each series has exactly one
    ``release_series`` row, the source of ``group_popularity``: fetch the catalog first). Then the
    build: ``unique_key``, ``nulls_where_documented`` (no null but in ``SERIES_NULLABLE``;
    ``last_publication`` null exactly where ``publications`` is 0; no text is ``''``;
    ``as_at_basis`` and ``publication_periodicity`` are known) and ``effective_matches_period``
    (``dd_effective_date``, the last period FRED dates, is no earlier than ``last_date``). Last,
    against DuckDB SQL restating the build: ``lineage_reconcile`` (each series' lineage and
    ``as_at_basis`` from raw observations, and exactly raw's series: a stale ``observations``
    fails), ``coverage_reconcile``, ``publications_reconcile`` and ``labels_reconcile``. Being
    ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, _, key = SERIES
    lf: SeriesLazy = built.lazy()
    refuse(
        target,
        "catalog_found",
        "each series has exactly one row in lake.raw.fred.catalog.release_series, the source of "
        "group_popularity. Fetch it: uv run --env-file .env dd-scrape fred catalog fetch.",
        lf.select(key)
        .join(
            read(con, CATALOG["release_series"], columns=["id"], version=version)
            .group_by(series_id="id")
            .agg(release_series=pl.len()),
            on="series_id",
            how="left",
        )
        .filter(pl.col("release_series").fill_null(0) != 1)
        .sort(key),
    )
    refuse(
        target,
        "unique_key",
        f"one row per {key} (two current metadata versions or two release_series rows would "
        "make two).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        target,
        "nulls_where_documented",
        f"no column is null but {sorted(SERIES_NULLABLE)}; last_publication is null exactly where "
        f"publications is 0; no text is ''; as_at_basis is one of {AS_AT_BASES} and "
        f"publication_periodicity one of {PUBLICATION_PERIODICITIES}.",
        lf.filter(
            pl.any_horizontal(
                pl.exclude(SERIES_NULLABLE).is_null(),
                pl.col("last_publication").is_null() != (pl.col("publications") == 0),
                pl.col(pl.String) == "",
                ~pl.col("as_at_basis").is_in(AS_AT_BASES),
                ~pl.col("publication_periodicity").is_in(PUBLICATION_PERIODICITIES),
            )
        ),
    )
    refuse(
        target,
        "effective_matches_period",
        "dd_effective_date, the last period FRED dates for the series, is no earlier than "
        "last_date, the last it holds a value for.",
        lf.filter(pl.col(EFFECTIVE_DATE) < pl.col("last_date")).select(
            "series_id", "last_date", EFFECTIVE_DATE
        ),
    )
    lineage: tuple[str, ...] = ("as_at_basis", *LINEAGE)
    refuse(
        target,
        "lineage_reconcile",
        "each series' lineage is the max of its raw observations' (the vintage at 00:00 "
        f"{VINTAGE_ZONE} or Last-Modified as dd_as_at_date, date as dd_effective_date) and its "
        "as_at_basis that of its vintages (none, one, more), and the series are exactly raw's: "
        "a stale observations table fails (side: where the series is).",
        lf.select(*key, *lineage)
        .join(
            pl.DataFrame(
                verified(con, RAW["observations"], version=version).query(
                    "o",
                    "select series_id, case when count(realtime_start) = 0 then "  # noqa: S608
                    "'last_modified' when max(realtime_start) = min(realtime_start) then "
                    f"'first_vintage' else 'vintage' end as as_at_basis, max(date::date) as "
                    f"{EFFECTIVE_DATE}, max(coalesce((realtime_start::date)::timestamp at time "
                    f"zone '{VINTAGE_ZONE}', {AS_AT_DATE})) as {AS_AT_DATE}, max({SOURCED_AT}) "
                    f"as {SOURCED_AT} from o group by series_id",
                )
            ).lazy(),
            on=key,
            how="full",
            suffix="_raw",
        )
        .filter(
            pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_raw")) for c in (*key, *lineage))
        )
        .with_columns(
            side=pl.when(pl.col("series_id").is_null())
            .then(pl.lit("raw"))
            .when(pl.col("series_id_raw").is_null())
            .then(pl.lit("build"))
            .otherwise(pl.lit("both"))
        )
        .sort("series_id", "series_id_raw"),
    )
    clean: duckdb.DuckDBPyRelation = verified(con, OBSERVATIONS, version=version)
    for check, invariant, sql in (
        (
            "coverage_reconcile",
            (
                "first_date, last_date and latest_values are the min, max and count of date over "
                "the series' latest non-null values."
            ),
            (
                "select series_id, min(date) filter (where latest and value is not null) as "
                "first_date, max(date) filter (where latest and value is not null) as last_date, "
                "count(*) filter (where latest and value is not null) as latest_values from o "
                "group by series_id"
            ),
        ),
        (
            "publications_reconcile",
            (
                f"publications counts the distinct {VINTAGE_ZONE} dates of a series' vintage "
                "rows, last_publication is the latest and publication_periodicity bands the "
                f"lower median gap between the last {_RECENT_PUBLICATIONS}, the first band of "
                f"{dict(_PERIODICITY_DAYS)} days it is no more than (none under two "
                "publications, multiyear past the last band)."
            ),
            f"with r as (select distinct series_id, ({AS_AT_DATE} at time zone "  # noqa: S608
            f"'{VINTAGE_ZONE}')::date as d from o where as_at_basis = 'vintage'), n as (select "
            "series_id, d, row_number() over (partition by series_id order by d desc) as k, "
            "count(*) over (partition by series_id) as publications from r), g as (select "
            "series_id, d, publications, d - lag(d) over (partition by series_id order by d) as "
            f"gap from n where k <= {_RECENT_PUBLICATIONS}), m as (select series_id, "
            "any_value(publications) as publications, max(d) as last_publication, "
            "quantile_disc(gap, 0.5) as gap from g group by series_id) select s.series_id, "
            "coalesce(m.publications, 0) as publications, m.last_publication, case when m.gap is "
            "null then 'none' "
            + " ".join(f"when m.gap <= {d} then '{b}'" for d, b in _PERIODICITY_DAYS)
            + " else 'multiyear' end as publication_periodicity from (select distinct series_id "
            "from o) s left join m using (series_id)",
        ),
    ):
        restated: pl.LazyFrame = pl.DataFrame(clean.query("o", sql)).lazy()
        compared: list[str] = restated.collect_schema().names()
        refuse(
            target,
            check,
            invariant,
            lf.select(compared)
            .join(restated, on=key, how="full", suffix="_restated")
            .filter(
                pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_restated")) for c in compared)
            )
            .sort("series_id", "series_id_restated"),
        )
    for raw in (RAW["series"], CATALOG["release_series"]):
        verified(con, raw, version=version)
    at: str = f"at (version => {version:d})"
    held: str = (  # the current landing of each series: one pull's rows
        f"(from {RAW['series'].name} {at} where {current(RAW['series'].name, version=version)})"
    )
    restated = pl.DataFrame(
        con.sql(
            "select s.id as series_id, s.title, s.units, s.units_short, s.frequency, "  # noqa: S608
            "s.frequency_short, s.seasonal_adjustment, s.seasonal_adjustment_short, "
            "s.observation_start::date as observation_start, s.observation_end::date as "
            "observation_end, strptime(s.last_updated, '%Y-%m-%d %H:%M:%S%z') as last_updated, "
            "s.popularity, c.group_popularity, nullif(s.notes, '') as notes "
            f"from {held} as s "
            f"left join {CATALOG['release_series'].name} as c {at} on "
            f"c.id = s.id where coalesce(s.realtime_end, '{series.LAST}') = '{series.LAST}'"
        )
    ).lazy()
    compared = restated.collect_schema().names()
    refuse(
        target,
        "labels_reconcile",
        "the labels are those of the series' current raw metadata version (notes '' read as "
        "null) and its catalog release_series row.",
        lf.select(compared)
        .join(restated, on=key, how="left", suffix="_restated")
        .filter(
            pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_restated")) for c in compared[1:])
        )
        .sort(key),
    )


def write_series(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``SERIES``; return the rows written.

    ``write_built`` of ``build_series`` and ``series_checks``: one transaction, from one lake
    snapshot every read is pinned to; a failure keeps the previous rows. ``AssertionError`` is a
    failed ``series_checks`` invariant, ``ValueError`` a drifted schema or an empty build (build
    ``series.observations`` first).
    """
    return write_built(con, SERIES, build_series, series_checks)
