"""``lake.data.fred.series.observations``: every published version of every value, dated by its own.

One row per value version (``series_id``, ``date``, ``dd_as_at_date``), built from
``lake.raw.fred.series.observations`` and labelled from ``lake.raw.fred.series.series``. Raw dates
each row by the API: ``dd_as_at_date`` is FRED's ``Last-Modified`` of the response. Here the
lineage is the data's own: ``dd_as_at_date`` is the value's ALFRED vintage (``realtime_start``) at
00:00 America/Chicago, and FRED's ``Last-Modified`` only where ALFRED holds none (``as_at_basis``);
``dd_effective_date`` is FRED's ``date``, the period label raw already carries. ``latest`` marks the
one version per (``series_id``, ``date``) a query of today's values reads. The design:
``docs/knowledge-base/fred/series/clean_tables.md``; the columns:
``incubator/V18__data_fred_series.sql``.

DuckDB is only the lake's IO (``dd_clean._polars``): the build is a polars expression over a
``pl.LazyFrame``. The checks' reconciles restate the build in DuckDB SQL over the same snapshot,
so a rule the build gets wrong is not checked against itself.

``OBSERVATIONS`` is a typed ``Table``: pyrefly checks the columns of every frame of it against the
closed ``Observations`` schema, and ``Table.staged`` is the gate that gives the checks their rows.
"""

from collections.abc import Callable, Mapping
from datetime import date, datetime
from typing import Annotated, Final, Literal, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, Columns, LakeFrame, Table, collect
from dd_clean._polars import read, refuse, replace, snapshot, verified
from dd_clean.fred._raw import RAW
from dd_scrape.fred import series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, current
from duckdata.registry import table

type FredTable = Literal[
    "series.observations",
    "series.series",
    "series._releases",
    "series._catalog",
    "series._categories",
    "series._sources",
    "series._fred_tags",
]
type AsAtBasis = Literal["vintage", "first_vintage", "last_modified"]
"""What ``dd_as_at_date`` is: ``vintage``, the ALFRED vintage the value was published in;
``first_vintage``, the series' earliest ALFRED vintage, from when ALFRED tracked it, so the value
was published no later; ``last_modified``, FRED's ``Last-Modified`` of the response, ALFRED
holding no vintage."""
AS_AT_BASES: Final[tuple[AsAtBasis, ...]] = ("vintage", "first_vintage", "last_modified")

VINTAGE_ZONE: Final = "America/Chicago"
"""ALFRED's vintages are US Central calendar dates: a vintage is dated from its midnight there."""
_BEFORE_ANY: Final = date(1, 1, 1)
"""The ``start`` of a series' earliest metadata version, so a vintage older than it takes it."""
type FrequencyShort = Literal["D", "W", "BW", "M", "Q", "SA", "A", "5Y", "10Y", "10 Year"]
"""The ``frequency_short`` codes FRED's catalog uses (raw holds them as free text)."""
_PERIOD_MONTHS: Final[Mapping[FrequencyShort, tuple[int, ...]]] = {
    "D": (),
    "W": (),
    "BW": (),
    "M": tuple(range(1, 13)),
    "Q": (1, 4, 7, 10),
    "SA": (1, 7),
    "A": (1,),
    "5Y": (1,),
    "10Y": (1,),
    "10 Year": (1,),
}
"""``frequency_short`` to the months a period may start in, on day 1; ``()`` means any day. An
unlisted code (NA) fails. ``_FISCAL`` series are the one exception."""
_FISCAL: Final = "Annual, Fiscal Year"
"""The ``frequency`` of the annual (``A``) series FRED dates at their fiscal year's last day, not
its first: the last day of a month (US federal: June 30 to 1976, September 30 since; 8 catalog
series, FYFSD and its siblings)."""


class Observations(TypedDict, closed=True):
    """The columns of ``lake.data.fred.series.observations``."""

    series_id: nw.String
    date: nw.Date
    units: nw.String
    seasonal_adjustment_short: nw.String
    value: nw.Float64
    latest: nw.Boolean
    as_at_basis: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ObservationsLake = Annotated[LakeFrame, Observations]
type ObservationsLazy = Annotated[pl.LazyFrame, Observations]
type ObservationsRows = Annotated[pl.DataFrame, Observations]

OBSERVATIONS: Final = Table[Observations, ObservationsLake, ObservationsRows](
    table("data", "fred.series", "observations"),
    {
        "series_id": nw.String(),
        "date": nw.Date(),
        "units": nw.String(),
        "seasonal_adjustment_short": nw.String(),
        "value": nw.Float64(),
        "latest": nw.Boolean(),
        "as_at_basis": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("series_id", "date", AS_AT_DATE),
)
OBSERVATIONS_NULLABLE: Final[frozenset[str]] = frozenset({"value"})
"""The column where null is FRED's: a value withdrawn, sent as ``.``."""


def value_versions(version: int) -> str:
    """The rows of ``raw.observations`` that ``build_observations`` keeps, restated in SQL."""
    o, s = RAW["observations"].name, RAW["series"].name
    at = f"at (version => {version:d})"
    return (  # the tables are RAW's
        "from (select series_id, date, realtime_start, "  # noqa: S608
        f"arg_max(value, {SOURCED_AT}) as value, max({SOURCED_AT}) as {SOURCED_AT}, {AS_AT_DATE} "
        f"from {o} {at} where (series_id, realtime_start is not null) not in (select id, "
        f"realtime_start is null from {s} {at} where {current(s, version=version)}) group by all) "
        "qualify realtime_start is not null or value is distinct from "
        f"lag(value) over (partition by series_id, date, realtime_start order by {AS_AT_DATE})"
    )


def build_observations(con: duckdb.DuckDBPyConnection, version: int) -> pl.LazyFrame:
    """Every value version raw holds at lake snapshot ``version``, typed, labelled and dated.

    ``dd_as_at_date`` is the vintage at 00:00 ``VINTAGE_ZONE`` as UTC, or raw's (FRED's
    ``Last-Modified``) where the series has no vintage; raw rows of one (``series_id``, ``date``,
    ``dd_as_at_date``) collapse to those last sourced (a tie survives, for ``unique_key``). Where
    there is no vintage, a value equal to the one before it is no new version: the first row of it
    stays. A series is read as its current ``raw.fred.series.series`` landing states it, with
    vintages or without: rows of the other kind, from before ALFRED took it up or dropped it, are
    ignored. The labels are those of the metadata version in force at the vintage (as-of join on its
    ``realtime_start``; a series' earliest version also covers every older vintage), null for a
    series raw holds no metadata of, for ``labels_found``. ``value`` is null where FRED sent
    ``.``. The raw rows are read now; the rest runs when the frame is collected.
    """
    vintage: pl.Expr = pl.col("realtime_start").str.to_date()
    versions: pl.LazyFrame = (
        read(
            con,
            RAW["series"],
            columns=["id", "realtime_start", "units", "seasonal_adjustment_short"],
            version=version,
        )
        .select(
            series_id="id",
            start=pl.when(vintage.is_null() | (vintage == vintage.min().over("id")))
            .then(pl.lit(_BEFORE_ANY))
            .otherwise(vintage),
            units="units",
            seasonal_adjustment_short="seasonal_adjustment_short",
        )
        .sort("series_id", "start")
    )
    as_at: pl.Expr = pl.col(AS_AT_DATE)
    other: pl.LazyFrame = (  # the rows left from before ALFRED took a series up, or dropped it
        read(con, RAW["series"], columns=["id", "realtime_start"], version=version)
        .select(series_id="id", dated=pl.col("realtime_start").is_null())
        .unique()
    )
    return (
        read(
            con,
            RAW["observations"],
            columns=["series_id", "realtime_start", "date", "value", *LINEAGE],
            version=version,
        )
        .with_columns(vintage=vintage, dated=pl.col("realtime_start").is_not_null())
        .join(other, on=["series_id", "dated"], how="anti")
        .with_columns(
            pl.coalesce(
                pl.col("vintage")
                .cast(pl.Datetime("us"))
                .dt.replace_time_zone(VINTAGE_ZONE)
                .dt.convert_time_zone("UTC"),
                as_at,
            ).alias(AS_AT_DATE),
            as_at_basis=pl.when(pl.col("vintage").is_null())
            .then(pl.lit("last_modified"))
            .when(pl.col("vintage") == pl.col("vintage").min().over("series_id"))
            .then(pl.lit("first_vintage"))
            .otherwise(pl.lit("vintage")),
            start=pl.col("vintage").fill_null(pl.lit(_BEFORE_ANY)),
        )
        .filter(pl.col(SOURCED_AT) == pl.col(SOURCED_AT).max().over("series_id", "date", as_at))
        .filter(
            pl.col("vintage").is_not_null()
            | pl.col("value").ne_missing(
                pl.col("value").shift().over("series_id", "date", order_by=as_at)
            )
        )
        .sort("series_id", "start")
        .join_asof(versions, on="start", by="series_id", strategy="backward")
        .with_columns(
            date=pl.col("date").str.to_date(),
            value=pl.when(pl.col("value") != ".")
            .then(pl.col("value"))
            .cast(pl.Float64, strict=False),
            latest=as_at == as_at.max().over("series_id", "date"),
        )
        .select(list(OBSERVATIONS.schema))
        .sort(OBSERVATIONS.key)
    )


def observations_checks(
    con: duckdb.DuckDBPyConnection, built: ObservationsRows, version: int
) -> None:
    """``AssertionError`` naming the first invariant raw at ``version`` or ``built`` breaks.

    First what the build relies on in raw: ``values_numeric`` (every value but ``.`` is a number
    to the build's own cast; DuckDB passes over only the plain decimals),
    ``vintages_or_none`` (a series' current metadata versions all have a vintage or none
    do: ``as_at_basis`` and the as-of join take it whole) and ``versions_contiguous`` (each metadata
    version starts the day after the previous one ends, the last never ends: a gap would keep the
    previous units). Then the build: ``unique_key``, ``labels_found`` (only ``value`` is ever
    null, and every basis is an ``AsAtBasis``), ``effective_matches_period`` (``dd_effective_date``
    is ``date``, which labels a period of the series' one ``frequency_short``: day 1 of a month
    ``_PERIOD_MONTHS`` lists, any day of a daily or weekly series, the last day of a month for a
    series any version of which is ``_FISCAL``, dated at its fiscal year's end; the ``frequency``
    text alone may change between versions) and
    ``as_at_not_after_snapshot`` (no value is published after the raw snapshot read was
    committed; not after ``dd_sourced_at``, which a long or resumed run keeps from its start). Last,
    against DuckDB SQL restating raw: ``rows_reconcile`` (the build's keys are exactly raw's) and
    ``values_reconcile`` (each ``latest`` value is raw's last published value of its date).
    """
    target, _, key = OBSERVATIONS
    lf: ObservationsLazy = built.lazy()
    refuse(
        target,
        "values_numeric",
        "every raw value but '.' is a number to the build's own cast (one that is not would be a "
        "null value here, read as a withdrawal).",
        read(
            con,
            RAW["observations"],
            columns=["series_id", "date", "realtime_start", "value"],
            where=r"value <> '.' and not regexp_full_match(value, '-?[0-9]+(\.[0-9]+)?')",
            version=version,
        ).filter(pl.col("value").cast(pl.Float64, strict=False).is_null()),
    )
    refuse(
        target,
        "vintages_or_none",
        "in the current landing of raw.fred.series.series, a series' rows all have a "
        "realtime_start or none do (as_at_basis and the labels' as-of join take a series whole).",
        read(con, RAW["series"], columns=["id", "realtime_start"], version=version)
        .group_by(series_id="id")
        .agg(vintaged=pl.col("realtime_start").count(), rows=pl.len())
        .filter(pl.col("vintaged").is_between(1, pl.col("rows") - 1))
        .sort("series_id"),
    )
    start, end = pl.col("realtime_start").str.to_date(), pl.col("realtime_end").str.to_date()
    following: pl.Expr = start.shift(-1).over("id", order_by=start)
    refuse(
        target,
        "versions_contiguous",
        "each metadata version of a series starts the day after the previous one ends and the "
        f"last ends {series.LAST} (a gap would label its vintages with the previous version).",
        read(
            con,
            RAW["series"],
            columns=["id", "realtime_start", "realtime_end"],
            where="realtime_start is not null",
            version=version,
        )
        .filter(
            pl.when(following.is_null())
            .then(pl.col("realtime_end").ne_missing(pl.lit(series.LAST)))
            .otherwise(following.ne_missing(end.dt.offset_by("1d")))
        )
        .sort("id", "realtime_start"),
    )
    refuse(
        target,
        "unique_key",
        f"one row per {key} (two raw rows of one value version sourced by one run).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        target,
        "labels_found",
        f"only {sorted(OBSERVATIONS_NULLABLE)} is ever null (a vintage with no metadata version, "
        f"a series with no metadata, leave a label null) and as_at_basis is one of {AS_AT_BASES}.",
        lf.filter(
            pl.any_horizontal(pl.exclude(OBSERVATIONS_NULLABLE).is_null())
            | ~pl.col("as_at_basis").is_in(AS_AT_BASES)
        ),
    )
    periods: pl.LazyFrame = (
        read(
            con,
            RAW["series"],
            columns=["id", "frequency_short", "frequency"],
            version=version,
        )
        .group_by(series_id="id")
        .agg(
            frequency_shorts=pl.col("frequency_short").unique().sort(),
            fiscal=(pl.col("frequency") == _FISCAL).any(),
        )
    )
    refuse(
        target,
        "effective_matches_period",
        "a series has one frequency_short over every metadata version (else its dates are not "
        "one period's; the frequency text may change, as Z.1's 'Quarterly' became 'Quarterly, "
        "End of Period' on 2026-01-09).",
        periods.filter(pl.col("frequency_shorts").list.len() > 1).sort("series_id"),
    )
    frequencies: pl.LazyFrame = periods.select(
        "series_id", "fiscal", frequency_short=pl.col("frequency_shorts").list.first()
    )
    months: pl.Expr = pl.col("frequency_short").replace_strict(
        {code: list(m) for code, m in _PERIOD_MONTHS.items()},
        default=None,
        return_dtype=pl.List(pl.Int8),
    )
    refuse(
        target,
        "effective_matches_period",
        f"dd_effective_date is date, the period label of the series' frequency_short: day 1 "
        f"of a month {dict(_PERIOD_MONTHS)} lists, any day where none is listed, the last day "
        f"of a month for a series with an {_FISCAL} version (FRED dates it at the fiscal year's "
        "end); a series "
        "with no frequency, or one not listed, fails.",
        lf.join(frequencies, on="series_id", how="left")
        .filter(
            (pl.col(EFFECTIVE_DATE) != pl.col("date"))
            | months.is_null()
            | pl.when(pl.col("fiscal"))
            .then(pl.col("date").dt.month_end() != pl.col("date"))
            .otherwise(
                (months.list.len() > 0)
                & (
                    (pl.col("date").dt.day() != 1)
                    | ~months.list.contains(pl.col("date").dt.month())
                )
            )
        )
        .select("series_id", "date", "frequency_short", "fiscal", EFFECTIVE_DATE),
    )
    match con.execute(
        "select snapshot_time from lake.snapshots() where snapshot_id = ?", [version]
    ).fetchall():
        case [(datetime() as committed,)]:
            pass
        case other:
            raise ValueError(f"lake.snapshots() has no snapshot {version}: {other}")
    refuse(
        target,
        "as_at_not_after_snapshot",
        f"dd_as_at_date <= {committed.isoformat()}, when snapshot {version} of raw was committed: "
        "the lake holds a value only once it is published (a later vintage is no date FRED "
        "states, or its America/Chicago midnight is wrong). Not dd_sourced_at: a run, and a "
        "--resume of it, keeps its start for responses fetched hours later.",
        lf.filter(pl.col(AS_AT_DATE) > pl.lit(committed)).select(*key, SOURCED_AT, "as_at_basis"),
    )
    verified(con, RAW["observations"], version=version)
    observations: duckdb.DuckDBPyRelation = con.sql(value_versions(version))
    restated: pl.LazyFrame = pl.DataFrame(
        observations.query(
            "o",
            "select distinct series_id, date::date as date, "  # noqa: S608 constants, never input
            f"coalesce((realtime_start::date)::timestamp at time zone '{VINTAGE_ZONE}', "
            f"{AS_AT_DATE}) as {AS_AT_DATE} from o",
        )
    ).lazy()
    refuse(
        target,
        "rows_reconcile",
        "the build's keys are raw's, each once: every raw value version is a row and every row "
        "a raw value version (side: the one that has the key).",
        pl.concat(
            [
                lf.select(key)
                .join(restated, on=key, how="anti")
                .with_columns(side=pl.lit("build")),
                restated.join(lf.select(key), on=key, how="anti").with_columns(side=pl.lit("raw")),
            ]
        ).sort(key),
    )
    refuse(
        target,
        "values_reconcile",
        "each latest value is raw's last published value of its date: by its vintage (raw's "
        "dd_as_at_date where it has none), then dd_sourced_at, '.' as null.",
        lf.filter("latest")
        .select("series_id", "date", "value")
        .join(
            pl.DataFrame(
                observations.query(
                    "o",
                    "select series_id, date::date as date, nullif(arg_max(value, (coalesce("  # noqa: S608
                    f"(realtime_start::date)::timestamp at time zone '{VINTAGE_ZONE}', "
                    f"{AS_AT_DATE}), {SOURCED_AT})), '.')::double as raw from o group by all",
                )
            ).lazy(),
            on=["series_id", "date"],
            how="full",
            coalesce=True,
        )
        .filter(pl.col("value").ne_missing(pl.col("raw")))
        .sort("series_id", "date"),
    )


def write_observations(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``OBSERVATIONS``; return the rows written.

    The whole table in one transaction, from one lake snapshot that every read (the checks'
    included) is pinned to, so a scrape landing meanwhile cannot make the checks' raw disagree with
    the build's. A failure keeps the previous rows. ``AssertionError`` is a failed
    ``observations_checks`` invariant, ``ValueError`` a drifted schema or an empty build.
    """
    target: str = OBSERVATIONS.name
    version: int = snapshot(con)
    built: pl.LazyFrame = build_observations(con, version)
    verified(con, OBSERVATIONS)  # the migration is applied and agrees with schema: before work
    if (got := built.collect_schema()) != nw.Schema(OBSERVATIONS.schema).to_polars():
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = built.collect()
    if not OBSERVATIONS.staged(staged):
        raise ValueError(f"{target}: the rows have drifted from its schema: {dict(staged.schema)}")
    if staged.is_empty():
        raise ValueError(f"{target}: nothing to write, raw.fred.series holds no observations")
    observations_checks(con, staged, version)
    return replace(con, OBSERVATIONS, staged)


def write_built[S: Columns, F: LakeFrame, D: pl.DataFrame](
    con: duckdb.DuckDBPyConnection,
    target: Table[S, F, D],
    build: Callable[[duckdb.DuckDBPyConnection, int], LakeFrame],
    checks: Callable[[duckdb.DuckDBPyConnection, D, int], None],
) -> int:
    """Build, check and replace every row of ``target``; return the rows written.

    The body of the ``write_*`` of each table beside ``OBSERVATIONS``, given its ``build`` and its
    ``checks``. As ``write_observations``: one transaction, from one lake snapshot every read is
    pinned to; a failure keeps the previous rows. The checks run before the empty test, so a
    missing raw or catalog input fails the check that names the scrape to run, and an empty build
    that passes them can only be an empty ``OBSERVATIONS``. ``AssertionError`` is a failed
    invariant of ``checks``, ``ValueError`` a drifted schema or an empty build (build
    ``series.observations`` first).
    """
    name: str = target.name
    version: int = snapshot(con)
    built: LakeFrame = build(con, version)
    verified(con, target)  # the migration is applied and agrees with schema: before work
    if (got := built.collect_schema().to_polars()) != nw.Schema(target.schema).to_polars():
        raise ValueError(f"{name}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = collect(built)
    if not target.staged(staged):
        raise ValueError(f"{name}: the rows have drifted from its schema: {dict(staged.schema)}")
    checks(con, staged, version)
    if staged.is_empty():
        raise ValueError(
            f"{name}: nothing to write, {OBSERVATIONS.name} holds no rows: build "
            "series.observations first"
        )
    return replace(con, target, staged)
