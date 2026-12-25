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

from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime
from typing import Annotated, Final, Literal, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, Table, collect, columns, verified
from dd_clean._polars import read, refuse, replace, snapshot, unique_key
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
AS_AT_BASES: Final = ("vintage", "first_vintage", "last_modified")

VINTAGE_ZONE: Final = "America/Chicago"
"""ALFRED's vintages are US Central calendar dates: a vintage is dated from its midnight there."""
_PERIOD_MONTHS: Final[Mapping[str, tuple[int, ...]]] = {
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
"""An unlisted code fails the build, so no date is taken for a period label unchecked."""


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


type ObservationsRows = Annotated[pl.DataFrame, Observations]

OBSERVATIONS: Final = Table[Annotated[LakeFrame, Observations], ObservationsRows](
    table("data", "fred.series", "observations"),
    columns(Observations),
    ("series_id", "date", AS_AT_DATE),
    # a value FRED withdrew, sent as "."
    nullable=frozenset({"value"}),
)


def value_versions(version: int) -> str:
    """The rows of ``raw.observations`` that ``build_observations`` keeps, restated in SQL."""
    o, s = RAW.observations.name, RAW.series.name
    at = f"at (version => {version:d})"
    return (  # the tables are RAW's
        "from (select series_id, date, realtime_start, "  # noqa: S608
        f"arg_max(value, {SOURCED_AT}) as value, max({SOURCED_AT}) as {SOURCED_AT}, {AS_AT_DATE} "
        f"from {o} {at} where (series_id, realtime_start is not null) not in (select id, "
        f"realtime_start is null from {current(s, version=version)}) group by all) "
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
    before_any: pl.Expr = pl.lit(date(1, 1, 1))  # so an older vintage takes the first version
    versions: pl.LazyFrame = (
        read(
            con,
            RAW.series,
            columns=["id", "realtime_start", "units", "seasonal_adjustment_short"],
            version=version,
        )
        .select(
            series_id="id",
            start=pl.when(vintage.is_null() | (vintage == vintage.min().over("id")))
            .then(before_any)
            .otherwise(vintage),
            units="units",
            seasonal_adjustment_short="seasonal_adjustment_short",
        )
        .sort("series_id", "start")
    )
    as_at: pl.Expr = pl.col(AS_AT_DATE)
    other: pl.LazyFrame = (  # the rows left from before ALFRED took a series up, or dropped it
        read(con, RAW.series, columns=["id", "realtime_start"], version=version)
        .select(series_id="id", dated=pl.col("realtime_start").is_null())
        .unique()
    )
    return (
        read(
            con,
            RAW.observations,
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
            start=pl.col("vintage").fill_null(before_any),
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


def unlike(
    built: pl.LazyFrame,
    restated: pl.DataFrame,
    key: Sequence[str],
    how: Literal["full", "left"] = "full",
) -> pl.LazyFrame:
    """The rows of ``built`` that ``restated`` lacks or has otherwise and, if ``full``, its others.

    Compares the columns of ``restated``; ``side`` says which of the two has the row.
    """
    compared: list[str] = restated.columns
    ours, theirs = pl.col(key[0]), pl.col(f"{key[0]}_restated")
    return (
        built.select(compared)
        .join(
            restated.lazy(),
            on=key,
            how=how,
            nulls_equal=True,
            coalesce=False,
            suffix="_restated",
        )
        .filter(pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_restated")) for c in compared))
        .with_columns(
            side=pl.when(ours.is_null())
            .then(pl.lit("raw"))
            .when(theirs.is_null())
            .then(pl.lit("build"))
            .otherwise(pl.lit("both"))
        )
        .sort(ours, theirs)
    )


def observations_checks(
    con: duckdb.DuckDBPyConnection, built: ObservationsRows, version: int
) -> None:
    """``AssertionError`` naming the first invariant raw at ``version`` or ``built`` breaks.

    What the build relies on in raw comes first, and what restates it in DuckDB SQL last. The
    inventory: ``docs/knowledge-base/fred/series/clean_tables.md``.
    """
    lf: Annotated[pl.LazyFrame, Observations] = built.lazy()
    refuse(
        OBSERVATIONS.name,
        "values_numeric",
        "every raw value but '.' is a number to the build's own cast (one that is not would be a "
        "null value here, read as a withdrawal).",
        read(
            con,
            RAW.observations,
            columns=["series_id", "date", "realtime_start", "value"],
            where=r"value <> '.' and not regexp_full_match(value, '-?[0-9]+(\.[0-9]+)?')",
            version=version,
        ).filter(pl.col("value").cast(pl.Float64, strict=False).is_null()),
    )
    refuse(
        OBSERVATIONS.name,
        "vintages_or_none",
        "in the current landing of raw.fred.series.series, a series' rows all have a "
        "realtime_start or none do (as_at_basis and the labels' as-of join take a series whole).",
        read(con, RAW.series, columns=["id", "realtime_start"], version=version)
        .group_by(series_id="id")
        .agg(vintaged=pl.col("realtime_start").count(), rows=pl.len())
        .filter(pl.col("vintaged").is_between(1, pl.col("rows") - 1))
        .sort("series_id"),
    )
    start, end = pl.col("realtime_start").str.to_date(), pl.col("realtime_end").str.to_date()
    following: pl.Expr = start.shift(-1).over("id", order_by=start)
    refuse(
        OBSERVATIONS.name,
        "versions_contiguous",
        "each metadata version of a series starts the day after the previous one ends and the "
        f"last ends {series.LAST} (a gap would label its vintages with the previous version).",
        read(
            con,
            RAW.series,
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
    unique_key(
        OBSERVATIONS.name,
        OBSERVATIONS.key,
        lf,
        " (two raw rows of one value version sourced by one run)",
    )
    refuse(
        OBSERVATIONS.name,
        "labels_found",
        f"only {sorted(OBSERVATIONS.nullable)} is ever null (a vintage with no metadata version, "
        f"a series with no metadata, leave a label null) and as_at_basis is one of {AS_AT_BASES}.",
        lf.filter(
            pl.any_horizontal(pl.exclude(OBSERVATIONS.nullable).is_null())
            | ~pl.col("as_at_basis").is_in(AS_AT_BASES)
        ),
    )
    periods: pl.LazyFrame = (
        read(
            con,
            RAW.series,
            columns=["id", "frequency_short", "frequency"],
            version=version,
        )
        .group_by(series_id="id")
        .agg(
            frequency_shorts=pl.col("frequency_short").unique().sort(),
            # the one exception to _PERIOD_MONTHS: dated at the fiscal year's last day
            fiscal=(pl.col("frequency") == "Annual, Fiscal Year").any(),
        )
    )
    refuse(
        OBSERVATIONS.name,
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
        OBSERVATIONS.name,
        "effective_matches_period",
        f"dd_effective_date is date, the period label of the series' frequency_short: day 1 "
        f"of a month {dict(_PERIOD_MONTHS)} lists, any day where none is listed, the last day "
        "of a month for a series with an Annual, Fiscal Year version (FRED dates it at the fiscal "
        "year's end); a series with no frequency, or one not listed, fails.",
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
        OBSERVATIONS.name,
        "as_at_not_after_snapshot",
        f"dd_as_at_date <= {committed.isoformat()}, when snapshot {version} of raw was committed: "
        "the lake holds a value only once it is published (a later vintage is no date FRED "
        "states, or its America/Chicago midnight is wrong). Not dd_sourced_at: a run, and a "
        "--resume of it, keeps its start for responses fetched hours later.",
        lf.filter(pl.col(AS_AT_DATE) > pl.lit(committed)).select(
            *OBSERVATIONS.key, SOURCED_AT, "as_at_basis"
        ),
    )
    verified(con, RAW.observations, version=version)
    observations: duckdb.DuckDBPyRelation = con.sql(value_versions(version))
    refuse(
        OBSERVATIONS.name,
        "rows_reconcile",
        "the build's keys are raw's, each once: every raw value version is a row and every row "
        "a raw value version (side: the one that has the key).",
        unlike(
            lf,
            pl.DataFrame(
                observations.query(
                    "o",
                    "select distinct series_id, date::date as date, "  # noqa: S608 constants, never input
                    f"coalesce((realtime_start::date)::timestamp at time zone '{VINTAGE_ZONE}', "
                    f"{AS_AT_DATE}) as {AS_AT_DATE} from o",
                )
            ),
            OBSERVATIONS.key,
        ),
    )
    refuse(
        OBSERVATIONS.name,
        "values_reconcile",
        "each latest value is raw's last published value of its date: by its vintage (raw's "
        "dd_as_at_date where it has none), then dd_sourced_at, '.' as null.",
        unlike(
            lf.filter("latest"),
            pl.DataFrame(
                observations.query(
                    "o",
                    "select series_id, date::date as date, nullif(arg_max(value, (coalesce("  # noqa: S608
                    f"(realtime_start::date)::timestamp at time zone '{VINTAGE_ZONE}', "
                    f"{AS_AT_DATE}), {SOURCED_AT})), '.')::double as value from o group by all",
                )
            ),
            ["series_id", "date"],
        ),
    )


def carried_checks[F: LakeFrame, D: pl.DataFrame](
    con: duckdb.DuckDBPyConnection,
    target: Table[F, D],
    built: pl.DataFrame,
    version: int,
    sql: str,
) -> None:
    """The checks every metadata table but ``series`` carries, ``sql`` restating its build.

    Call this last, once a table's own checks have named what they can.
    """
    name, key, lf = target.name, target.key, built.lazy()
    if "scraped" in target.schema:
        observed: pl.LazyFrame = (
            read(con, OBSERVATIONS, columns=["series_id"], version=version)
            .unique()
            .with_columns(observed=pl.lit(value=True))
        )
        refuse(
            name,
            "scraped_exact",
            "scraped is true exactly where lake.data.fred.series.observations holds the series.",
            lf.join(observed, on="series_id", how="left")
            .filter(pl.col("scraped") != pl.col("observed").fill_null(value=False))
            .select(*key, "scraped")
            .sort(key),
        )
    unique_key(name, key, lf)
    refuse(
        name,
        "nulls_where_documented",
        f"no column is null but {sorted(target.nullable)} and no text is ''. A null "
        "release_name of _catalog or source_name of _sources is one the catalog's releases or "
        "sources lacks: crawl the catalog.",
        lf.filter(
            pl.any_horizontal(pl.exclude(target.nullable).is_null(), pl.col(pl.String) == "")
        ),
    )
    refuse(
        name,
        "effective_matches_period",
        f"{EFFECTIVE_DATE}, which dates no period, is the UTC day of {AS_AT_DATE}.",
        lf.filter(pl.col(EFFECTIVE_DATE).ne_missing(pl.col(AS_AT_DATE).dt.date())).select(
            *key, EFFECTIVE_DATE, AS_AT_DATE
        ),
    )
    refuse(
        name,
        "rows_reconcile",
        f"the rows are those SQL makes of the same raw tables, one for one, joined on {key} "
        "(side: where the row is).",
        unlike(lf, pl.DataFrame(con.sql(sql)), key),
    )


def writer[F: LakeFrame, D: pl.DataFrame](
    target: Table[F, D],
    build: Callable[[duckdb.DuckDBPyConnection, int], LakeFrame | pl.LazyFrame],
    checks: Callable[[duckdb.DuckDBPyConnection, D, int], None],
) -> Callable[[duckdb.DuckDBPyConnection], int]:
    """How to ``build``, check and replace every row of ``target``, from one lake snapshot."""

    def write(con: duckdb.DuckDBPyConnection) -> int:
        version: int = snapshot(con)  # one for the build and the checks, whatever lands meanwhile
        verified(con, target)  # the migration is applied and agrees with schema: before work
        built: LakeFrame | pl.LazyFrame = build(con, version)
        rows: pl.DataFrame = built.collect() if isinstance(built, pl.LazyFrame) else collect(built)
        if not target.staged(rows):
            raise ValueError(
                f"{target.name}: the rows have drifted from its schema: {dict(rows.schema)}"
            )
        checks(con, rows, version)  # before the empty test: a missing input names its scrape
        if rows.is_empty():
            raise ValueError(
                f"{target.name}: nothing to write: scrape fred series, then build "
                "series.observations first"
            )
        return replace(con, target, rows)

    return write
