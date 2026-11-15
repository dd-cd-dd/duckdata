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
    "naics_sector",
    "naics3",
    "naics4",
    "naics5_6",
]
"""What an ``industry_code`` is, which says which rows add up: within one area and period the
rows of ``supersector`` sum to ``total``, those of ``government_ownership`` to ``90000000``,
those of ``supersector_part`` and the four NAICS levels to less than their parent, and
``aggregate`` and ``government_detail`` rows nest and are never summed."""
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
that every series of ``sm.series`` passes exactly one."""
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
_AREAS: Final[Mapping[SaeRoute, tuple[str, str] | None]] = {
    "state": ("state_fips", "state_name"),
    "metro": ("metro_code", "metro_name"),
    "metro_division": ("division_code", "division_name"),
    "new_york_city": None,
    "diffusion": None,
}
"""Route -> its area code and name columns; none where the table holds one area (or none)."""
_INDUSTRY: Final[Mapping[str, pl.DataType]] = {
    "industry_code": pl.String(),
    "industry_name": pl.String(),
    "industry_level": pl.String(),
    "supersector_code": pl.String(),
    "supersector_name": pl.String(),
}
"""The industry columns every area table holds after its area."""


def _schema(route: SaeRoute, grain: SaeGrain) -> pl.Schema:
    """The exact columns of the area table of ``route`` and ``grain``, in order."""
    area: tuple[str, str] | None = _AREAS[route]
    return pl.Schema(
        {
            "year": pl.Int16(),
            **({"date": pl.Date()} if grain == "monthly" else {}),
            **({area[0]: pl.String(), area[1]: pl.String()} if area is not None else {}),
            **_INDUSTRY,
            **{
                measure: pl.Int64() if measure in SAE_COUNTS else pl.Float64()
                for measure, code in SAE_MEASURES.items()
                if grain == "monthly" or code.startswith("U")
            },
            **({"preliminary": pl.Boolean()} if grain == "monthly" else {}),
            **LINEAGE_SCHEMA,
        }
    )


def _key(route: SaeRoute, grain: SaeGrain) -> tuple[str, ...]:
    """The unique key of the area table of ``route`` and ``grain``."""
    area: tuple[str, str] | None = _AREAS[route]
    return (
        "date" if grain == "monthly" else "year",
        *((area[0],) if area is not None else ()),
        "industry_code",
    )


SAE_TABLES: Final[Mapping[SaeTable, DataTable]] = {
    **{
        name: DataTable(
            table("data", "bls.sae", name.removeprefix("sae.")),
            _schema(route, grain),
            _key(route, grain),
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
``incubator/V13__data_bls_sae_by_question.sql`` must also declare (NOT NULL on all but the
measures other than ``employment_not_seasonally_adjusted``)."""
SAE_NULLABLE: Final[frozenset[str]] = frozenset(SAE_MEASURES) - {
    "employment_not_seasonally_adjusted"
}
"""The only nullable columns of any table: a measure BLS did not publish for the cell (or, on
an annual row, averaged over fewer than 12 months)."""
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
    "43400089": "naics_sector",  # Transportation and Warehousing, NAICS 48-49
}
"""``industry_code`` -> ``industry_level``, for the codes that are not levelled by shape."""


def _raw(name: SaeFile) -> tuple[str, pl.Schema]:
    """The lake table of the ``sm`` file ``name`` and its exact schema, as ``read`` takes them."""
    return bls_table(name), pl.Schema({**file_schema(SM, name), **LINEAGE_SCHEMA})


def industry_level(code: pl.Expr) -> pl.Expr:
    """The ``industry_level`` of an 8-digit SAE ``industry_code``, null for a code of no rule.

    In order: a code of ``_LEVELS``; any other ``90`` code ``government_detail``; any other
    ``xx000000`` null (a new supersector fails the build); ``xxNN0000`` ``naics_sector``;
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
        .then(pl.lit("naics_sector"))
        .when(code.str.contains(r"^[0-9]{5}000$"))
        .then(pl.lit("naics3"))
        .when(code.str.contains(r"^[0-9]{6}00$"))
        .then(pl.lit("naics4"))
        .when(code.str.contains(r"^[0-9]{8}$"))
        .then(pl.lit("naics5_6"))
    )


def _observations(con: duckdb.DuckDBPyConnection, name: SaeTable) -> pl.LazyFrame:
    """The ``sm.data.1.AllData`` rows ``name`` is built from, their ``series_id`` decoded.

    DuckDB reads the rows of the table's route (``_ROUTES``) when this is called. An area table
    reads its non-null values that are not type ``26`` (the 65 null observations are fillers);
    ``diffusion_index`` reads every row of its route, so a null fails ``labels_found``. A
    monthly table keeps the periods that are not ``M13``; an annual one keeps ``M13``, its
    ``value`` null where the series has fewer than 12 monthly values in that year (a
    partial-year average). Columns: ``year``, ``period``, ``value``, ``footnote_codes``, the
    lineage, then ``seasonal``, ``state_code``, ``area_code``, ``industry_code``,
    ``data_type_code`` and ``measure`` (the ``SAE_MEASURES`` column, or ``diffusion_index``,
    the row feeds; null for a type no column takes).
    """
    route, grain = _SHAPES[name]
    series_id: pl.Expr = pl.col("series_id")
    observed: pl.LazyFrame = read(
        con,
        *_raw("sm.data.1.AllData"),
        columns=["series_id", "year", "period", "value", "footnote_codes", *LINEAGE],
        where=_ROUTES[route]
        if route == "diffusion"
        else f"{_ROUTES[route]} and value is not null and substr(series_id, 19, 2) <> '26'",
    ).with_columns(
        seasonal=series_id.str.slice(2, 1),
        state_code=series_id.str.slice(3, 2),
        area_code=series_id.str.slice(5, 5),
        industry_code=series_id.str.slice(10, 8),
        data_type_code=series_id.str.slice(18, 2),
    )
    measure: pl.Expr = (
        pl.when(pl.col("data_type_code").is_in(list(_SPANS))).then(pl.lit("diffusion_index"))
        if route == "diffusion"
        else pl.concat_str("seasonal", "data_type_code").replace_strict(
            {code: measure for measure, code in SAE_MEASURES.items()},
            default=None,
            return_dtype=pl.String,
        )
    )
    observed = observed.with_columns(measure=measure)
    if grain == "monthly":
        return observed.filter(pl.col("period") != "M13")
    return (
        observed.with_columns(months=(pl.col("period") != "M13").sum().over("series_id", "year"))
        .filter(pl.col("period") == "M13")
        .with_columns(value=pl.when(pl.col("months") >= 12).then(pl.col("value")))
        .drop("months")
    )


def build_sae(con: duckdb.DuckDBPyConnection, name: SaeTable) -> pl.LazyFrame:
    """The rows of ``name``, lazily: its observations pivoted to one row per key, labelled.

    An area table groups its observations by period, area and industry and takes each measure
    from the one observation of its seasonal code and data type (``max`` of one value, or null;
    two would fail ``values_reconcile``), ``preliminary`` from footnote ``P`` on any of them and
    the lineage as their ``max``. Jobs become whole jobs; names are left-joined from
    ``sm.state``, ``sm.area``, ``sm.industry`` and ``sm.supersector``, so a code without a name
    keeps its row with a null for ``labels_found``. ``diffusion_index`` is one row per
    observation. The raw rows are read when this is called; the rest runs when the frame is
    collected. A period that is not a month fails the date parse.
    """
    route, grain = _SHAPES[name]
    target: DataTable = SAE_TABLES[name]
    prelim: pl.Expr = (
        pl.col("footnote_codes").str.contains("P", literal=True).fill_null(value=False)
    )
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
                preliminary=prelim,
                **{column: pl.col(column) for column in LINEAGE},
            )
            .select(target.schema.names())
            .sort(target.key)
        )
    area: tuple[str, str] | None = _AREAS[route]
    area_code: tuple[str, ...] = () if area is None else (area[0],)
    measures: list[str] = [m for m in SAE_MEASURES if m in target.schema]
    pivoted: pl.LazyFrame = (
        observed.with_columns(
            **(
                {}
                if area is None
                else {area[0]: pl.col("state_code" if route == "state" else "area_code")}
            )
        )
        .group_by("year", "period", *area_code, "industry_code")
        .agg(
            *(pl.col(column).max() for column in LINEAGE),
            preliminary=prelim.any(),
            **{
                measure: pl.when(pl.col("measure") == measure).then(pl.col("value")).max()
                for measure in measures
            },
        )
        .with_columns(
            # thousands to whole jobs; value * 1000 is integral only to within float error
            *((pl.col(m) * 1000).round().cast(pl.Int64) for m in measures if m in SAE_COUNTS),
            industry_level=industry_level(pl.col("industry_code")),
            supersector_code=pl.col("industry_code").str.slice(0, 2).replace(_SUPERSECTOR_PARENTS),
            **({"date": date} if grain == "monthly" else {}),
        )
        .join(
            read(con, *_raw("sm.industry"), columns=["industry_code", "industry_name"]),
            on="industry_code",
            how="left",
        )
        .join(
            read(con, *_raw("sm.supersector"), columns=["supersector_code", "supersector_name"]),
            on="supersector_code",
            how="left",
        )
    )
    if area is not None:  # a state is named by sm.state, a metro or division by sm.area
        code, label = area
        pivoted = pivoted.join(
            read(con, *_raw("sm.state"), columns=["state_code", "state_name"]).rename(
                {"state_code": code, "state_name": label}
            )
            if route == "state"
            else read(con, *_raw("sm.area"), columns=["area_code", "area_name"]).rename(
                {"area_code": code, "area_name": label}
            ),
            on=code,
            how="left",
        )
    return pivoted.select(target.schema.names()).sort(target.key)


def sae_checks(con: duckdb.DuckDBPyConnection, name: SaeTable, built: pl.DataFrame) -> None:
    """Assert the invariants ``built`` must hold to be written as ``name``.

    ``AssertionError`` names the first invariant broken with up to five offending rows:
    ``unique_key`` (one row per key: a label table repeating a code fans rows out),
    ``labels_found`` (only the nullable measures are null: an unknown code, area, state,
    industry, span or universe, or a cell with a measure but no unadjusted employment),
    ``effective_matches_period`` (``dd_effective_date`` is the first of the month after
    ``date``, January 1 of ``year + 1`` on annual rows), ``annual_unadjusted`` (no seasonally
    adjusted ``M13``), ``values_reconcile`` (per year and measure, the table holds as many
    non-null values as raw publishes on the table's route, type ``26`` and partial-year
    averages aside: fewer is two observations on one key and measure, or a data type no column
    takes), ``levels_disjoint`` (no two codes of one NAICS level nest, and no area and period
    has ``90940000`` beside ``90920000`` or ``90930000``), ``routed`` (every series of
    ``sm.series`` is on exactly one route), ``counts_whole`` (every jobs value is a whole
    number of jobs), ``one_vintage`` (one ``dd_as_at_date`` over the rows read) and
    ``footnote_whole_row`` (no row mixes ``P`` and unfootnoted observations). Being
    ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, schema, key = SAE_TABLES[name]
    route, grain = _SHAPES[name]
    frame: pl.LazyFrame = built.lazy()
    required: list[str] = [c for c in schema if c not in SAE_NULLABLE]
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
    observed: pl.LazyFrame = _observations(con, name).collect().lazy()
    if grain == "annual":  # before values_reconcile, which an adjusted M13 also fails
        _refuse(
            target,
            "annual_unadjusted",
            "no seasonally adjusted series has an M13 (an annual table has no adjusted column).",
            observed.filter(pl.col("seasonal") != "U").select("series_id", "year", "period"),
        )
    measures: list[str] = [c for c in schema if c in SAE_MEASURES or c == "diffusion_index"]
    _refuse(
        target,
        "values_reconcile",
        "per year and measure, the table holds as many non-null values as raw.bls.sae "
        "publishes on its route (type 26 and partial-year averages aside).",
        frame.unpivot(on=measures, index="year", variable_name="measure")
        .group_by("year", "measure")
        .agg(built=pl.col("value").count())
        .join(
            observed.group_by("year", "measure").agg(published=pl.col("value").count()),
            on=["year", "measure"],
            how="full",
            coalesce=True,
            nulls_equal=True,
        )
        .with_columns(pl.col("built", "published").fill_null(0))
        .filter(pl.col("built") != pl.col("published"))
        .sort("year", "measure"),
    )
    if route != "diffusion":
        level: pl.Expr = industry_level(pl.col("industry_code"))
        stem: pl.Expr = pl.col("industry_code").str.slice(2).str.strip_chars_end("0")
        codes: pl.LazyFrame = (
            read(con, *_raw("sm.industry"), columns=["industry_code"])
            .select(
                "industry_code", level=level, stem=stem, digits=pl.col("industry_code").str.slice(2)
            )
            .filter(pl.col("level").is_in(["naics_sector", "naics3", "naics4", "naics5_6"]))
            .collect()
            .lazy()
        )
        area_key: list[str] = [c for c in key if c != "industry_code"]
        government: pl.LazyFrame = (
            frame.group_by(area_key)
            .agg(
                ownership=(pl.col("industry_code") == "90940000").any(),
                split=pl.col("industry_code").is_in(["90920000", "90930000"]).any(),
            )
            .filter(pl.col("ownership") & pl.col("split"))
        )
        _refuse(
            target,
            "levels_disjoint",
            "no two industry codes of one of naics_sector, naics3, naics4, naics5_6 nest (the "
            "last six digits of one, trailing zeros removed, a prefix of the other's), and no "
            "area and period publishes 90940000 beside 90920000 or 90930000.",
            pl.concat(
                [
                    codes.join(codes, on="level", suffix="_other")
                    .filter(
                        (pl.col("industry_code") != pl.col("industry_code_other"))
                        & pl.col("digits_other").str.starts_with(pl.col("stem"))
                    )
                    .select(
                        problem=pl.format("{} nests {}", "industry_code", "industry_code_other")
                    ),
                    government.select(
                        problem=pl.format(
                            "90940000 beside the state/local split in {}",
                            pl.concat_str(
                                [pl.col(c).cast(pl.String) for c in area_key], separator=" "
                            ),
                        )
                    ),
                ]
            ),
        )
    routes: pl.LazyFrame = pl.concat(
        [
            read(con, *_raw("sm.series"), columns=["series_id"], where=predicate).with_columns(
                route=pl.lit(route_name)
            )
            for route_name, predicate in _ROUTES.items()
        ]
    )
    _refuse(
        target,
        "routed",
        "every series of raw.bls.sae.series is on exactly one route (a new area-code kind or "
        "pseudo-state is on none).",
        read(con, *_raw("sm.series"), columns=["series_id"])
        .join(routes.group_by("series_id").agg(routes=pl.len()), on="series_id", how="left")
        .filter(pl.col("routes").fill_null(0) != 1)
        .sort("series_id"),
    )
    thousands: pl.Expr = pl.col("value") * 1000
    _refuse(
        target,
        "counts_whole",
        "every jobs value (types 01, 06) is a whole number of jobs, so the bigint loses nothing.",
        observed.filter(
            pl.col("data_type_code").is_in(["01", "06"])
            & ((thousands - thousands.round()).abs() > 1e-3)
        ).select("series_id", "year", "period", "value"),
    )
    vintages: pl.DataFrame = observed.select(AS_AT_DATE).unique().sort(AS_AT_DATE).collect()
    assert len(vintages) <= 1, (  # noqa: S101
        f"{target} failed check one_vintage: every observation read is from one upload of "
        "sm.data.1.AllData (each upload restates every series, so two would mix revisions). "
        f"Offending rows (up to 5):\n{vintages.head(5).write_ndjson()}"
    )
    _refuse(
        target,
        "footnote_whole_row",
        "footnote P is on all or none of a row's observations, so preliminary is exact.",
        observed.with_columns(
            p=pl.col("footnote_codes").str.contains("P", literal=True).fill_null(value=False)
        )
        .group_by("year", "period", "state_code", "area_code", "industry_code")
        .agg(any=pl.col("p").any(), all=pl.col("p").all())
        .filter(pl.col("any") != pl.col("all"))
        .sort("year", "period", "state_code", "area_code", "industry_code"),
    )


def write_sae(con: duckdb.DuckDBPyConnection, name: SaeTable, built: pl.LazyFrame) -> int:
    """Collect ``built`` once, check it, then replace every row of ``name``; return its rows.

    The whole table in one transaction, because each upload of ``sm.data.1.AllData`` restates
    every series: rows kept from an earlier build would mix vintages. A failure keeps the
    previous rows. ``AssertionError`` is a failed ``sae_checks`` invariant, ``ValueError`` a
    drifted schema or an empty build, ``pl.exceptions.InvalidOperationError`` a period that is
    not a month.
    """
    target, schema, _ = SAE_TABLES[name]
    verified(con, target, schema)  # the migration is applied and agrees with schema: before work
    if (got := built.collect_schema()) != schema:
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = built.collect()
    if staged.is_empty():
        raise ValueError(f"{target}: nothing to write, raw.bls.sae holds no observations for it")
    sae_checks(con, name, staged)
    return replace(con, target, schema, staged)
