"""The SAE tables of ``lake.data.bls.sae``: schemas, the lazy polars builds, checks and writes.

CES State and Area (BLS ``sm``) as one table per geography and grain, so that no table holds two
geographies that overlap: ``state``, ``metro``, ``metro_division`` and ``new_york_city``, each
``_monthly`` and ``_annual`` (BLS's own ``M13`` averages), plus ``diffusion_index``. A monthly or
annual row is one (period, area, industry) cell with every measure BLS publishes for it as a
column: employment unadjusted and seasonally adjusted, production employment and the six hours
and earnings. The design: ``docs/knowledge-base/bls/sae/wip/target_schema.md``; the columns:
``incubator/V13__data_bls_sae_by_question.sql``.

Every table is built from ``sm.data.1.AllData`` alone: a ``series_id`` is ``SM`` + seasonal (1) +
state (2) + area (5) + industry (8) + data type (2), so it carries its own route and key and
``sm.series`` is read only by the ``routed`` check. BLS restates every series at each release,
so each table is replaced whole from one raw vintage. DuckDB is only the lake's IO
(``dd_clean._polars``): every rule is a polars expression. A code a rule does not know is left
null, never guessed, and ``labels_found`` then refuses the build.

Memory: a table's route is read once, then pivoted and checked a slice of years at a time
(``sae_bands``), because a pivot's peak grows with its observations; only the built rows are held
whole, to be written in one transaction. What bounds a build is in ``write_sae``.
"""

from collections.abc import Mapping
from typing import Final, Literal

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._polars import read, replace, verified
from dd_clean.bls._oews import DataTable, Table, _refuse
from dd_scrape.bls import LINEAGE_SCHEMA, SM, bls_table, file_schema
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, table

type SaeFile = Literal[
    "sm.area",
    "sm.data_type",
    "sm.footnote",
    "sm.industry",
    "sm.period",
    "sm.seasonal",
    "sm.state",
    "sm.supersector",
    "sm.series",
    "sm.data.1.AllData",
]
"""A BLS SAE file ``dd-scrape bls fetch`` lands by default, one ``lake.raw.bls.sae`` table each.
The other 85 ``sm.data.*`` files are not: each is a subset of ``sm.data.1.AllData``."""
type SaeTable = Literal[
    "sae.state_monthly",
    "sae.state_annual",
    "sae.metro_monthly",
    "sae.metro_annual",
    "sae.metro_division_monthly",
    "sae.metro_division_annual",
    "sae.new_york_city_monthly",
    "sae.new_york_city_annual",
    "sae.diffusion_index",
]
"""An SAE table of ``lake.data.bls``, as ``dd-clean bls build`` names it."""
type SaeRoute = Literal["state", "metro", "metro_division", "new_york_city", "diffusion"]
"""Which table family a series feeds: a pure function of its ``series_id``."""
type SaeGrain = Literal["monthly", "annual"]
"""``M01``-``M12`` (a ``date``) or ``M13`` (BLS's annual average, a ``year``)."""
type SaeIndustryLevel = Literal[
    "total",
    "aggregate",
    "supersector",
    "supersector_part",
    "government_ownership",
    "government_detail",
    "sector",
    "naics3",
    "naics4",
    "naics5_6",
]
"""What an ``industry_code`` is, which says which rows add up: within one area and period the
rows of ``supersector`` sum to ``total`` and those of ``government_ownership`` to ``90000000``
(each where all its parts are published), those of ``supersector_part`` and the four NAICS
levels to less than their parent, and ``aggregate`` and ``government_detail`` rows nest and are
never summed."""
type Universe = Literal["states", "msas"]
"""What a diffusion index is computed over: the 50 states + DC, or the 387 U.S. MSAs."""

SAE_FILES: Final[Mapping[SaeFile, Table]] = {
    name: Table(
        bls_table(name),
        nw.Schema(
            {  # the file's dd_scrape schema, then the lineage columns
                **nw.Schema.from_polars(file_schema(SM, name)),
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    )
    for name in (
        "sm.area",
        "sm.data_type",
        "sm.footnote",
        "sm.industry",
        "sm.period",
        "sm.seasonal",
        "sm.state",
        "sm.supersector",
        "sm.series",
        "sm.data.1.AllData",
    )
}
"""Every ``SaeFile``, in fetch order -> its ``lake.raw.bls.sae`` table."""
SAE_MEASURES: Final[Mapping[str, str]] = {
    "employment_not_seasonally_adjusted": "U01",
    "employment_seasonally_adjusted": "S01",
    "production_employment": "U06",
    "avg_weekly_hours": "U02",
    "avg_hourly_earnings": "U03",
    "avg_weekly_earnings": "U11",
    "production_avg_weekly_hours": "U07",
    "production_avg_hourly_earnings": "U08",
    "production_avg_weekly_earnings": "U30",
}
"""Measure column of an area table -> the seasonal code and data type of the series it is read
from, in column order. Only type ``01`` is ever seasonally adjusted; an annual table has no
``S01`` column (BLS averages unadjusted series only). Type ``26`` stays in raw: it recomputes
exactly from ``S01``."""
SAE_COUNTS: Final[frozenset[str]] = frozenset(
    {
        "employment_not_seasonally_adjusted",
        "employment_seasonally_adjusted",
        "production_employment",
    }
)
"""The ``SAE_MEASURES`` BLS publishes in thousands of jobs, stored as whole jobs:
``round(value * 1000)`` as ``Int64``, exact because no value has more than one decimal."""
SAE_NULLABLE: Final[frozenset[str]] = frozenset(SAE_MEASURES) - {
    "employment_not_seasonally_adjusted"
}
"""The only nullable columns of any table: a measure BLS did not publish for the cell (or, on
an annual row, averaged over fewer than 12 months)."""
_SPANS: Final[Mapping[str, int]] = {"21": 1, "22": 3, "23": 6, "24": 12}
"""Data type of a diffusion index -> its span in months."""
_UNIVERSES: Final[Mapping[str, Universe]] = {"00": "states", "99": "msas"}
"""``state_code`` of a diffusion index series -> ``universe``."""
_ROUTES: Final[Mapping[SaeRoute, str]] = {
    "state": "substr(series_id, 4, 2) not in ('00', '99') and substr(series_id, 6, 5) = '00000'",
    "metro": "substr(series_id, 4, 2) not in ('00', '99') and substr(series_id, 6, 5) <> '00000' "
    "and substr(series_id, 10, 1) = '0'",
    "metro_division": "substr(series_id, 4, 2) not in ('00', '99') "
    "and substr(series_id, 10, 1) = '4'",
    "new_york_city": "substr(series_id, 4, 2) not in ('00', '99') "
    "and substr(series_id, 6, 5) = '93561'",
    "diffusion": "substr(series_id, 4, 2) in ('00', '99')",
}
"""Route -> the DuckDB predicate over ``series_id`` that selects its series. ``routed`` asserts
that every series of ``sm.series`` and ``sm.data.1.AllData`` passes exactly one."""
_SHAPES: Final[Mapping[SaeTable, tuple[SaeRoute, SaeGrain]]] = {
    "sae.state_monthly": ("state", "monthly"),
    "sae.state_annual": ("state", "annual"),
    "sae.metro_monthly": ("metro", "monthly"),
    "sae.metro_annual": ("metro", "annual"),
    "sae.metro_division_monthly": ("metro_division", "monthly"),
    "sae.metro_division_annual": ("metro_division", "annual"),
    "sae.new_york_city_monthly": ("new_york_city", "monthly"),
    "sae.new_york_city_annual": ("new_york_city", "annual"),
    "sae.diffusion_index": ("diffusion", "monthly"),
}
"""Table -> the route its series come from and the periods it holds."""
_AREAS: Final[Mapping[SaeRoute, tuple[str, ...]]] = {
    "state": ("state_fips", "state_name"),
    "metro": ("metro_code", "metro_name"),
    "metro_division": ("division_code", "division_name"),
    "new_york_city": (),
    "diffusion": (),
}
"""Route -> its area code and name columns: none where the table holds one area (or none). A
state is named by ``sm.state``, a metro or a division by ``sm.area``."""
SAE_TABLES: Final[Mapping[SaeTable, DataTable]] = {
    **{
        name: DataTable(
            table("data", "bls.sae", name.removeprefix("sae.")),
            pl.Schema(
                {
                    "year": pl.Int16(),
                    **({"date": pl.Date()} if grain == "monthly" else {}),
                    **{column: pl.String() for column in _AREAS[route]},
                    "industry_code": pl.String(),
                    "industry_name": pl.String(),
                    "industry_level": pl.String(),
                    "supersector_code": pl.String(),
                    "supersector_name": pl.String(),
                    **{
                        measure: pl.Int64() if measure in SAE_COUNTS else pl.Float64()
                        for measure, code in SAE_MEASURES.items()
                        if grain == "monthly" or code.startswith("U")
                    },
                    **({"preliminary": pl.Boolean()} if grain == "monthly" else {}),
                    **LINEAGE_SCHEMA,
                }
            ),
            ("date" if grain == "monthly" else "year", *_AREAS[route][:1], "industry_code"),
        )
        for name, (route, grain) in _SHAPES.items()
        if route != "diffusion"
    },
    "sae.diffusion_index": DataTable(
        table("data", "bls.sae", "diffusion_index"),
        pl.Schema(
            {
                "year": pl.Int16(),
                "date": pl.Date(),
                "universe": pl.String(),
                "span_months": pl.Int64(),
                "diffusion_index": pl.Float64(),
                "preliminary": pl.Boolean(),
                **LINEAGE_SCHEMA,
            }
        ),
        ("date", "universe", "span_months"),
    ),
}
"""Every ``SaeTable``, in build order -> its ``lake.data.bls.sae`` table, which
``incubator/V13__data_bls_sae_by_question.sql`` must also declare (NOT NULL on all but
``SAE_NULLABLE``). Every key starts with the period, so a year of rows is a slice of the key."""
_SUPERSECTOR_PARENTS: Final[Mapping[str, str]] = {
    "10": "15",
    "20": "15",
    "31": "30",
    "32": "30",
    "41": "40",
    "42": "40",
    "43": "40",
}
"""The first two digits of an industry code that are not one of the ten summing supersectors ->
the supersector it falls under; any other two digits are their own ``supersector_code``."""
_LEVELS: Final[Mapping[str, SaeIndustryLevel]] = {
    "00000000": "total",
    "05000000": "aggregate",
    "06000000": "aggregate",
    "07000000": "aggregate",
    "08000000": "aggregate",
    "15000000": "supersector",
    "30000000": "supersector",
    "40000000": "supersector",
    "50000000": "supersector",
    "55000000": "supersector",
    "60000000": "supersector",
    "65000000": "supersector",
    "70000000": "supersector",
    "80000000": "supersector",
    "90000000": "supersector",
    "10000000": "supersector_part",  # under 15
    "20000000": "supersector_part",  # under 15
    "31000000": "supersector_part",  # under 30
    "32000000": "supersector_part",  # under 30
    "41000000": "supersector_part",  # under 40
    "42000000": "supersector_part",  # under 40
    "43000000": "supersector_part",  # under 40
    "90910000": "government_ownership",
    "90920000": "government_ownership",
    "90930000": "government_ownership",
    "90940000": "government_ownership",
    "43400089": "sector",  # Transportation and Warehousing, NAICS 48-49
}
"""``industry_code`` -> ``industry_level``, for the codes that are not levelled by shape."""
_BAND: Final = 150_000
"""About how many raw observations of its grain a slice of ``sae_bands`` holds: a year of metro
months, 15 years of metro annual averages. A pivot peaks at about 1 KB per row it builds,
measured on ``metro_monthly`` (2026-11-15): 0.12 GB for one year (119,724 rows), 1.2 GB for 16
(1,915,584), 2.2 GB for the whole table at once. In ``dd-clean bls build``, slices of 50k
observations peaked as high as 150k, 300k 1.2 GB higher. An annual slice also holds its years'
monthly observations, to count them: counted by those, its slices took 30% longer and peaked
0.5 GB lower, still under ``metro_monthly``'s peak."""
_PRELIMINARY: Final = (
    pl.col("footnote_codes").str.contains("P", literal=True).fill_null(value=False)
)
"""Whether an observation carries BLS's footnote ``P``: the latest month, preliminary. A row is
preliminary when any of its observations is, which ``footnote_whole_row`` makes all of them."""


def _raw(name: SaeFile) -> tuple[str, pl.Schema]:
    """The lake table of the ``sm`` file ``name`` and its exact schema, as ``read`` takes them."""
    return bls_table(name), pl.Schema({**file_schema(SM, name), **LINEAGE_SCHEMA})


def industry_level(code: pl.Expr) -> pl.Expr:
    """The ``industry_level`` of an 8-digit SAE ``industry_code``, null for a code of no rule.

    In order: a code of ``_LEVELS``; any other ``90`` code ``government_detail``; any other
    ``xx000000`` null (a new supersector fails the build); ``xxNN0000`` ``sector``;
    ending ``000`` ``naics3``; ending ``00`` ``naics4``; any other 8 digits ``naics5_6``.
    """
    return (
        pl.when(code.is_in(list(_LEVELS)))
        .then(code.replace_strict(_LEVELS, default=None, return_dtype=pl.String))
        .when(code.str.contains(r"^90[0-9]{6}$"))
        .then(pl.lit("government_detail"))
        .when(code.str.contains(r"^[0-9]{2}000000$"))
        .then(pl.lit(None, pl.String))
        .when(code.str.contains(r"^[0-9]{4}0000$"))
        .then(pl.lit("sector"))
        .when(code.str.contains(r"^[0-9]{5}000$"))
        .then(pl.lit("naics3"))
        .when(code.str.contains(r"^[0-9]{6}00$"))
        .then(pl.lit("naics4"))
        .when(code.str.contains(r"^[0-9]{8}$"))
        .then(pl.lit("naics5_6"))
    )


def supersector_code(code: pl.Expr) -> pl.Expr:
    """The ``supersector_code`` of an 8-digit SAE ``industry_code``: one of the ten that sum.

    Its first two digits, mapped by ``_SUPERSECTOR_PARENTS``; totals and aggregates keep theirs.
    """
    return code.str.slice(0, 2).replace(_SUPERSECTOR_PARENTS)


def sae_bands(con: duckdb.DuckDBPyConnection, name: SaeTable) -> list[tuple[int, int]]:
    """Spans of years ``(first, last)`` that ``write_sae`` builds and checks ``name`` in, in order.

    Each starts at a year of ``name``'s route in ``raw.bls.sae`` and holds about ``_BAND``
    observations of its grain (``M13`` on an annual table, any other period on a monthly one):
    those of the years before it reached ``_BAND`` when it started. Together the spans cover
    every ``Int16`` year, so no row of a frame falls between two.
    """
    route, grain = _SHAPES[name]
    starts: list[int] = (
        read(
            con,
            *_raw("sm.data.1.AllData"),
            columns=["year"],
            where=f"{_ROUTES[route]} and period {'<>' if grain == 'monthly' else '='} 'M13'",
        )
        .group_by("year")
        .len()
        .sort("year")
        .filter(((pl.col("len").cum_sum() - pl.col("len")) // _BAND).is_first_distinct())
        .collect()["year"]
        .to_list()
    )
    return list(
        zip([-(2**15), *starts[1:]], [*(s - 1 for s in starts[1:]), 2**15 - 1], strict=True)
    )


def _observations(con: duckdb.DuckDBPyConnection, name: SaeTable) -> pl.LazyFrame:
    """The ``sm.data.1.AllData`` rows ``name`` is built from, their ``series_id`` decoded.

    DuckDB reads the rows of the table's route (``_ROUTES``) when this is called; the decoding
    runs when the frame is collected, and a filter on ``year`` reaches the rows read. An area
    table reads its non-null values that are not type ``26`` (the 65 null observations are
    fillers); ``diffusion_index`` reads every row of its route, so a null fails
    ``labels_found``. A monthly table keeps the periods that are not ``M13``; an annual one keeps
    ``M13``, its ``value`` null where the series has fewer than 12 monthly values in that year (a
    partial-year average). Columns: ``year``, ``period``, ``value``, ``footnote_codes``, the
    lineage, then ``seasonal``, ``state_code``, ``area_code``, ``industry_code``,
    ``data_type_code`` and ``measure`` (the ``SAE_MEASURES`` column, or ``diffusion_index``, the
    row feeds; null for a type no column takes).
    """
    route, grain = _SHAPES[name]
    series_id: pl.Expr = pl.col("series_id")
    observed: pl.LazyFrame = read(
        con,
        *_raw("sm.data.1.AllData"),
        columns=["series_id", "year", "period", "value", "footnote_codes", *LINEAGE],
        where=_ROUTES[route]
        + (
            ""
            if route == "diffusion"
            else " and value is not null and substr(series_id, 19, 2) <> '26'"
        ),
    ).with_columns(
        seasonal=series_id.str.slice(2, 1),
        state_code=series_id.str.slice(3, 2),
        area_code=series_id.str.slice(5, 5),
        industry_code=series_id.str.slice(10, 8),
        data_type_code=series_id.str.slice(18, 2),
    )
    observed = observed.with_columns(
        measure=pl.when(pl.col("data_type_code").is_in(list(_SPANS))).then(
            pl.lit("diffusion_index")
        )
        if route == "diffusion"
        else pl.concat_str("seasonal", "data_type_code").replace_strict(
            {code: measure for measure, code in SAE_MEASURES.items()},
            default=None,
            return_dtype=pl.String,
        )
    )
    if grain == "monthly":
        return observed.filter(pl.col("period") != "M13")
    return (
        observed.with_columns(months=(pl.col("period") != "M13").sum().over("series_id", "year"))
        .filter(pl.col("period") == "M13")
        .with_columns(value=pl.when(pl.col("months") >= 12).then(pl.col("value")))
        .drop("months")
    )


def build_sae(con: duckdb.DuckDBPyConnection, name: SaeTable) -> pl.LazyFrame:
    """The rows of ``name``, lazily: its observations pivoted to one row per key.

    An area table groups its observations by period, area and industry and takes each measure
    from the one observation of its seasonal code and data type (``max`` of one value, or null;
    two would fail ``values_reconcile``), ``preliminary`` from footnote ``P`` on any of them and
    the lineage as their ``max``. Jobs become whole jobs; names are left-joined from
    ``sm.state``, ``sm.area``, ``sm.industry`` and ``sm.supersector``, so a code without a name
    keeps its row with a null for ``labels_found``. ``diffusion_index`` is one row per
    observation. The raw rows are read when this is called; the rest runs when the frame is
    collected, and a filter on ``year`` reaches the rows read, so ``write_sae`` collects one year
    at a time from the one read. A period that is not a month fails the date parse.
    """
    route, grain = _SHAPES[name]
    target: DataTable = SAE_TABLES[name]
    date: pl.Expr = pl.concat_str(pl.col("year").cast(pl.String), pl.col("period")).str.to_date(
        "%YM%m"
    )
    observed: pl.LazyFrame = _observations(con, name)
    if route == "diffusion":
        return (
            observed.select(
                "year",
                date=date,
                universe=pl.col("state_code").replace_strict(
                    _UNIVERSES, default=None, return_dtype=pl.String
                ),
                span_months=pl.col("data_type_code").replace_strict(
                    _SPANS, default=None, return_dtype=pl.Int64
                ),
                diffusion_index=pl.col("value"),
                preliminary=_PRELIMINARY,
                **{column: pl.col(column) for column in LINEAGE},
            )
            .select(target.schema.names())
            .sort(target.key)
        )
    area: tuple[str, ...] = _AREAS[route]
    measures: list[str] = [m for m in SAE_MEASURES if m in target.schema]
    kind, source = ("state", "sm.state") if route == "state" else ("area", "sm.area")
    labels: list[pl.LazyFrame] = [  # each keyed by its first column, named as in the table
        read(con, *_raw("sm.industry"), columns=["industry_code", "industry_name"]),
        read(con, *_raw("sm.supersector"), columns=["supersector_code", "supersector_name"]),
        *(
            [
                read(con, *_raw(source), columns=[f"{kind}_code", f"{kind}_name"]).rename(
                    {f"{kind}_code": area[0], f"{kind}_name": area[1]}
                )
            ]
            if area
            else []
        ),
    ]
    pivoted: pl.LazyFrame = (
        observed.with_columns(**({area[0]: pl.col(f"{kind}_code")} if area else {}))
        .group_by("year", "period", *area[:1], "industry_code")
        .agg(
            *(pl.col(column).max() for column in LINEAGE),
            preliminary=_PRELIMINARY.any(),
            **{
                measure: pl.when(pl.col("measure") == measure).then(pl.col("value")).max()
                for measure in measures
            },
        )
        .with_columns(
            # thousands to whole jobs; value * 1000 is integral only to within float error
            *((pl.col(m) * 1000).round().cast(pl.Int64) for m in measures if m in SAE_COUNTS),
            industry_level=industry_level(pl.col("industry_code")),
            supersector_code=supersector_code(pl.col("industry_code")),
            **({"date": date} if grain == "monthly" else {}),
        )
    )
    for label in labels:
        pivoted = pivoted.join(label, on=label.collect_schema().names()[0], how="left")
    return pivoted.select(target.schema.names()).sort(target.key)


def sae_checks(con: duckdb.DuckDBPyConnection, name: SaeTable, built: pl.DataFrame) -> None:
    """Assert the invariants ``built`` must hold to be written as ``name``.

    ``AssertionError`` names the first invariant broken with up to five offending rows. First
    those read straight from raw: ``routed`` (every series of ``sm.series`` and of
    ``sm.data.1.AllData`` is on exactly one route, so none is dropped unseen),
    ``annual_unadjusted`` (no seasonally adjusted ``M13`` on the table's route: a monthly table
    drops ``M13`` and an annual one has no adjusted column) and, on an area table, the half of
    ``levels_disjoint`` over ``sm.industry`` (no two codes of one NAICS level nest). Then, a slice
    of ``sae_bands`` at a time (the year is in every key), against its observations read again:
    ``unique_key`` (one row per key: a label table repeating a code fans rows out),
    ``labels_found`` (only the nullable measures are null: an unknown code, area, state,
    industry, span or universe, or a cell with a measure but no unadjusted employment),
    ``effective_matches_period`` (``dd_effective_date`` is the first of the month after
    ``date``, January 1 of ``year + 1`` on annual rows), ``values_reconcile`` (per year and
    measure, the table holds as many non-null values as raw publishes on the table's route, type
    ``26`` aside, and they sum to raw's, jobs as ``round(value * 1000)``: fewer is two
    observations on one key and measure, or a data type no column takes; another sum a lost
    rounding or a moved value; on an annual table the ``M13`` values counted are those whose
    series has all of ``M01``-``M12`` that year, counted here from raw apart from the build's
    rule), the other half of ``levels_disjoint`` (no area and period has ``90940000`` beside
    ``90920000`` or ``90930000``), ``counts_whole`` (every jobs value is a whole number of jobs)
    and ``footnote_whole_row`` (no row mixes ``P`` and unfootnoted observations). Last
    ``one_vintage``: one ``dd_as_at_date`` over every observation read (each upload restates
    every series, so two would mix revisions). Being ``assert``s, they need a Python that is not
    run with ``-O``.
    """
    target, schema, key = SAE_TABLES[name]
    route, grain = _SHAPES[name]
    routes: str = " + ".join(f"coalesce(({p})::integer, 0)" for p in _ROUTES.values())
    _refuse(
        target,
        "routed",
        "every series of raw.bls.sae.series and raw.bls.sae.data_1_alldata is on exactly one "
        "route (a new area-code kind or pseudo-state is on none, and its rows in no table).",
        pl.concat(
            [
                read(con, *_raw(file), columns=["series_id"], where=f"{routes} <> 1")
                .unique()
                .with_columns(file=pl.lit(file))
                for file in ("sm.series", "sm.data.1.AllData")
            ]
        ).sort("file", "series_id"),
    )
    _refuse(
        target,
        "annual_unadjusted",
        "no seasonally adjusted series of the route has an M13 (BLS averages unadjusted series "
        "only: a monthly table drops M13 and an annual table has no adjusted column).",
        read(
            con,
            *_raw("sm.data.1.AllData"),
            columns=["series_id", "year", "period"],
            where=f"{_ROUTES[route]} and period = 'M13' and substr(series_id, 3, 1) <> 'U'",
        ).sort("series_id", "year"),
    )
    nesting: str = (
        "no two industry codes of one of sector, naics3, naics4, naics5_6 nest (the last "
        "six digits of one, trailing zeros removed, a prefix of the other's), and no area and "
        "period publishes 90940000 beside 90920000 or 90930000."
    )
    if route != "diffusion":
        codes: pl.LazyFrame = (
            read(con, *_raw("sm.industry"), columns=["industry_code"])
            .select(
                "industry_code",
                level=industry_level(pl.col("industry_code")),
                stem=pl.col("industry_code").str.slice(2).str.strip_chars_end("0"),
                digits=pl.col("industry_code").str.slice(2),
            )
            .filter(pl.col("level").is_in(["sector", "naics3", "naics4", "naics5_6"]))
        )
        _refuse(
            target,
            "levels_disjoint",
            nesting,
            codes.join(codes, on="level", suffix="_other")
            .filter(
                (pl.col("industry_code") != pl.col("industry_code_other"))
                & pl.col("digits_other").str.starts_with(pl.col("stem"))
            )
            .select(problem=pl.format("{} nests {}", "industry_code", "industry_code_other")),
        )
    required: list[str] = [c for c in schema if c not in SAE_NULLABLE]
    measures: list[str] = [c for c in schema if c in SAE_MEASURES or c == "diffusion_index"]
    area_key: list[str] = [c for c in key if c != "industry_code"]
    thousands: pl.Expr = pl.col("value") * 1000
    vintages: list[pl.DataFrame] = []
    published: pl.LazyFrame = _observations(con, name)  # read again, sliced below
    for first, last in sae_bands(con, name):
        frame: pl.LazyFrame = built.filter(pl.col("year").is_between(first, last)).lazy()
        observed: pl.LazyFrame = (
            published.filter(pl.col("year").is_between(first, last)).collect().lazy()
        )
        _refuse(
            target,
            "unique_key",
            f"one row per {key} (a label table that repeats a code repeats rows).",
            frame.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
        )
        _refuse(
            target,
            "labels_found",
            "only the nullable measures are null (an unknown industry, supersector, state, area, "
            "span or universe leaves a label null, and a cell with a measure but no unadjusted "
            "employment leaves employment_not_seasonally_adjusted null).",
            frame.filter(pl.any_horizontal(pl.col(required).is_null())).select(required),
        )
        _refuse(
            target,
            "effective_matches_period",
            f"{EFFECTIVE_DATE} is the first of the month after date (January 1 of year + 1 on an "
            "annual row): the month BLS schedules its first release in.",
            frame.filter(
                pl.col(EFFECTIVE_DATE)
                != (
                    pl.col("date").dt.offset_by("1mo")
                    if grain == "monthly"
                    else pl.date(pl.col("year").cast(pl.Int32) + 1, 1, 1)
                )
            ).select(*key, EFFECTIVE_DATE),
        )
        published_per_measure: pl.LazyFrame = (
            observed
            if grain == "monthly"
            else observed.join(  # M13 of series with all twelve months, apart from the build's rule
                read(
                    con,
                    *_raw("sm.data.1.AllData"),
                    columns=["series_id", "year", "period"],
                    where=f"{_ROUTES[route]} and value is not null and year between {first} "
                    f"and {last}",
                )
                .filter(pl.col("period").is_in([f"M{m:02}" for m in range(1, 13)]))
                .group_by("series_id", "year")
                .agg(months=pl.col("period").n_unique())
                .filter(pl.col("months") == 12),
                on=["series_id", "year"],
                how="semi",
            )
        )
        _refuse(
            target,
            "values_reconcile",
            "per year and measure, the table holds as many non-null values as raw.bls.sae "
            "publishes on its route (type 26 and partial-year averages aside), summing to raw's "
            "(jobs as round(value * 1000)).",
            frame.select("year", *(pl.col(m).cast(pl.Float64) for m in measures))
            .unpivot(index="year", variable_name="measure", value_name="value")
            .group_by("year", "measure")
            .agg(built=pl.col("value").count(), built_sum=pl.col("value").sum())
            .join(
                published_per_measure.with_columns(
                    value=pl.when(pl.col("measure").is_in(list(SAE_COUNTS)))
                    .then(thousands.round())
                    .otherwise(pl.col("value"))
                )
                .group_by("year", "measure")
                .agg(published=pl.len(), published_sum=pl.col("value").sum()),
                on=["year", "measure"],
                how="full",
                coalesce=True,
                nulls_equal=True,
            )
            .with_columns(pl.col("built", "published", "built_sum", "published_sum").fill_null(0))
            .filter(
                (pl.col("built") != pl.col("published"))
                | (
                    (pl.col("built_sum") - pl.col("published_sum")).abs()
                    > pl.when(pl.col("measure").is_in(list(SAE_COUNTS)))
                    .then(0.0)  # whole jobs, exact in a Float64 sum
                    .otherwise(1e-9 * pl.col("published_sum").abs())  # summed in another order
                )
            )
            .select("year", "measure", "built", "published", "built_sum", "published_sum")
            .sort("year", "measure"),
        )
        if route != "diffusion":
            _refuse(
                target,
                "levels_disjoint",
                nesting,
                frame.group_by(area_key)
                .agg(
                    ownership=(pl.col("industry_code") == "90940000").any(),
                    split=pl.col("industry_code").is_in(["90920000", "90930000"]).any(),
                )
                .filter(pl.col("ownership") & pl.col("split"))
                .select(
                    problem=pl.format(
                        "90940000 beside the state/local split in {}",
                        pl.concat_str([pl.col(c).cast(pl.String) for c in area_key], separator=" "),
                    )
                ),
            )
        _refuse(
            target,
            "counts_whole",
            "every jobs value (types 01, 06) is a whole number of jobs, so the bigint loses "
            "nothing.",
            observed.filter(
                pl.col("data_type_code").is_in(["01", "06"])
                & ((thousands - thousands.round()).abs() > 1e-3)
            ).select("series_id", "year", "period", "value"),
        )
        _refuse(
            target,
            "footnote_whole_row",
            "footnote P is on all or none of a row's observations, so preliminary is exact.",
            observed.with_columns(p=_PRELIMINARY)
            .group_by("year", "period", "state_code", "area_code", "industry_code")
            .agg(any=pl.col("p").any(), all=pl.col("p").all())
            .filter(pl.col("any") != pl.col("all"))
            .sort("year", "period", "state_code", "area_code", "industry_code"),
        )
        vintages.append(observed.select(AS_AT_DATE).unique().collect())
    _refuse(
        target,
        "one_vintage",
        "every observation read is from one upload of sm.data.1.AllData (each upload restates "
        "every series, so two would mix revisions).",
        pl.concat([pl.DataFrame(schema={AS_AT_DATE: LINEAGE_SCHEMA[AS_AT_DATE]}), *vintages])
        .lazy()
        .unique()
        .filter(pl.len() > 1)
        .sort(AS_AT_DATE),
    )


def write_sae(con: duckdb.DuckDBPyConnection, name: SaeTable) -> int:
    """Build, check and replace every row of ``name``; return its rows.

    The whole table in one transaction, because each upload of ``sm.data.1.AllData`` restates
    every series: rows kept from an earlier build would mix vintages. A failure keeps the
    previous rows. ``AssertionError`` is a failed ``sae_checks`` invariant, ``ValueError`` a
    drifted schema or an empty build, ``pl.exceptions.InvalidOperationError`` a period that is
    not a month.

    ``build_sae`` reads the route once and is collected a slice of ``sae_bands`` at a time;
    polars pushes the slice's ``year`` filter down to the rows read, and every key starts with
    the period, so the slices concatenate into the table in key order. Its raw rows are dropped
    before the slices are copied into one chunk: the checks' per-slice filters over one chunk
    took 1.8 s on ``metro_monthly`` against 4.5 s over a chunk per year, and the lake insert
    peaked 0.7 GB lower. What remains bounds the memory: the route's raw rows (``metro_monthly``:
    4,861,317 x 8 columns, 0.65 GB), the table's rows (4,353,969 x 22, 0.83 GB, twice while
    copied into one chunk) and the insert, which reads the Arrow stream as a copy and writes a
    parquet file per DuckDB thread. Peak RSS of ``dd-clean bls build`` (2026-11-15, every check
    and the insert included, against 4.19 GB and 9.9 s pivoting whole tables): ``metro_monthly``
    2.8-3.1 GB in 7-8 s, every other table 1.7 GB or less (one run of all nine: 3.2 GB, 19 s,
    against 4.5 GB, 18.5 s).
    """
    target, schema, _ = SAE_TABLES[name]
    verified(con, target, schema)  # the migration is applied and agrees with schema: before work
    built: pl.LazyFrame = build_sae(con, name)
    if (got := built.collect_schema()) != schema:
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    bands: list[pl.DataFrame] = [
        built.filter(pl.col("year").is_between(first, last)).collect()
        for first, last in sae_bands(con, name)
    ]
    del built  # and the raw rows it holds, before the copy into one chunk
    rows: pl.DataFrame = pl.concat(bands, rechunk=True)
    del bands
    if rows.is_empty():
        raise ValueError(f"{target}: nothing to write, raw.bls.sae holds no observations for it")
    sae_checks(con, name, rows)
    return replace(con, target, schema, rows)
