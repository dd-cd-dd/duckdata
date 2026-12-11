"""``lake.data.bls.oews.series``: the current ``time.series`` release, long, one row per BLS series.

What ``time.series`` adds over the workbooks is the series itself (its ``series_id`` and a status
per value), so the table keeps one row per series rather than pivoting to the workbook's shape:
``series`` joined 1:1 to ``data_1_alldata``, its codes decoded to the workbook tables' (a sector,
an ownership slice, an occupation code with its hyphen) and its names inlined. ``time.series`` is
one release (May 2025, ``A01``, on every row), so the table is replaced whole. The design:
``docs/knowledge-base/bls/oews/clean_tables.md#series-timeseries-current-release``; the columns:
``incubator/V10__data_bls_oews_by_question.sql``.
"""

from collections.abc import Mapping
from typing import Annotated, Final, Literal, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table
from dd_clean._polars import read, refuse, replace, verified
from dd_clean.bls._oews import (
    _CROSS_INDUSTRY_OWNERS,
    _METHODOLOGY_CODE,
    _SPLIT_OWNERS,
    OEWS_FILES,
)
from duckdata import EFFECTIVE_DATE, LINEAGE, table

type OewsSeriesTable = Literal["oews.series"]
"""``oews.series`` as ``dd-clean bls build`` names it."""
type SeriesAreaType = Literal["national", "state", "metro", "nonmetro"]
"""What kind of area a series is for. ``state`` includes DC, Guam, Puerto Rico and the Virgin
Islands; ``time.series`` has no metropolitan division."""
type SeriesOwnership = Literal["all", "private", "government", "federal", "state", "local"]
"""Who owns the establishments a series covers: ``all`` but for an ownership slice, whose values
are the workbook table ``national_ownership``'s (``government`` overlaps the other three)."""
type SeriesMeasure = Literal[
    "employment",
    "employment_rse_pct",
    "hourly_mean_wage",
    "annual_mean_wage",
    "mean_wage_rse_pct",
    "hourly_p10_wage",
    "hourly_p25_wage",
    "hourly_median_wage",
    "hourly_p75_wage",
    "hourly_p90_wage",
    "annual_p10_wage",
    "annual_p25_wage",
    "annual_median_wage",
    "annual_p75_wage",
    "annual_p90_wage",
    "employment_per_1000_jobs",
    "location_quotient",
]
"""The measure a series counts, named as the workbook tables' column holding the same number
(a key of ``OEWS_MEASURES``)."""
type ValueStatus = Literal["published", "not_released", "top_coded", "not_applicable"]
"""Why a series' ``value`` is, or is not, a number."""


class OewsSeries(TypedDict, closed=True):
    """The columns of ``lake.data.bls.oews.series``."""

    series_id: nw.String
    year: nw.Int16
    methodology_code: nw.String
    area_type: nw.String
    area_code: nw.String
    area_name: nw.String
    industry_code: nw.String
    industry_name: nw.String
    naics_code: nw.String
    ownership: nw.String
    occupation_code: nw.String
    occupation_name: nw.String
    measure: nw.String
    value: nw.Float64
    value_status: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type OewsSeriesLazy = Annotated[pl.LazyFrame, OewsSeries]
type OewsSeriesRows = Annotated[pl.DataFrame, OewsSeries]

OEWS_SERIES: Final = Table[OewsSeries, LakeFrame, OewsSeriesRows](
    table("data", "bls.oews", "series"),
    {
        "series_id": nw.String(),
        "year": nw.Int16(),
        "methodology_code": nw.String(),
        "area_type": nw.String(),
        "area_code": nw.String(),
        "area_name": nw.String(),
        "industry_code": nw.String(),
        "industry_name": nw.String(),
        "naics_code": nw.String(),
        "ownership": nw.String(),
        "occupation_code": nw.String(),
        "occupation_name": nw.String(),
        "measure": nw.String(),
        "value": nw.Float64(),
        "value_status": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("series_id", "year"),
)
"""``lake.data.bls.oews.series``, which ``incubator/V10__data_bls_oews_by_question.sql`` must
declare in this order, NOT NULL on all but ``value``. Its key is ``series_id`` alone in practice:
``data_1_alldata`` holds one year."""
_DATATYPES: Final[Mapping[str, SeriesMeasure]] = {
    "01": "employment",
    "02": "employment_rse_pct",
    "03": "hourly_mean_wage",
    "04": "annual_mean_wage",
    "05": "mean_wage_rse_pct",
    "06": "hourly_p10_wage",
    "07": "hourly_p25_wage",
    "08": "hourly_median_wage",
    "09": "hourly_p75_wage",
    "10": "hourly_p90_wage",
    "11": "annual_p10_wage",
    "12": "annual_p25_wage",
    "13": "annual_median_wage",
    "14": "annual_p75_wage",
    "15": "annual_p90_wage",
    "16": "employment_per_1000_jobs",  # 16 and 17 exist for the areas below the nation only
    "17": "location_quotient",
}
"""``series.datatype_code`` -> ``measure``, as ``oe.datatype`` names them."""
_VALUE_STATUS: Final[Mapping[str, ValueStatus]] = {
    "8": "not_released",  # estimate not released
    "5": "top_coded",  # wage of $239,200 a year ($115.00 an hour) or more
    "4": "not_applicable",  # a wage of an occupation paid in the other unit only
}
"""``data_1_alldata.footnote_codes`` -> ``value_status``, as ``oe.footnote`` words them; a row
with no footnote is ``published``. ``value`` is null exactly on the footnoted rows."""


def build_oews_series(con: duckdb.DuckDBPyConnection) -> pl.LazyFrame:
    """The rows of ``oews.series``, lazily: one per ``data_1_alldata`` row, its series decoded.

    Each observation is left-joined to its series and the series to the names of its area,
    industry and occupation, so an observation without a series, or a code without a name, keeps
    its row with nulls for ``labels_found``. ``naics_code`` and ``ownership`` undo what
    ``time.series`` folds into ``industry_code``, so the table joins the workbook ones:

    - a sector is an end-exclusive range of 2-digit NAICS: ``31--34`` is ``31-33``, ``11--12`` is
      ``11``, ``99-100`` is ``99``; owned by ``all``;
    - ``000001``, ``999001``, ``999101``, ``999201``, ``999301`` are ownership slices of all
      industries (``_CROSS_INDUSTRY_OWNERS``), ``naics_code`` ``000000``;
    - a 611 or 622 code with ``0`` then 2, 3 or 5 as its last two characters is that industry's
      slice for one owner (``_SPLIT_OWNERS``): ``611002`` is ``611000`` owned by a state;
    - any other 6-character code (``000000``, ``541500``, ``3250A1``, ``999200``) is itself,
      owned by ``all``.

    A code no rule takes is left null, never guessed. The lineage is the observation's. The five
    raw tables are read when this is called.
    """
    industry: pl.Expr = pl.col("industry_code")
    sector: pl.Expr = industry.str.contains(r"^[0-9]{2}-{1,2}[0-9]{2,3}$")
    first: pl.Expr = industry.str.slice(0, 2)
    last: pl.Expr = (industry.str.extract(r"-([0-9]+)$").str.to_integer() - 1).cast(pl.String)
    cross: pl.Expr = industry.is_in(list(_CROSS_INDUSTRY_OWNERS))
    split: pl.Expr = industry.str.contains(f"^(611|622)[0-9]0[{''.join(_SPLIT_OWNERS)}]$")
    whole: pl.Expr = industry.str.contains(r"^[0-9]{4}[0-9A-Z][0-9]$")
    occupation: pl.Expr = pl.col("occupation_code")
    return (
        read(
            con,
            OEWS_FILES["oe.data.1.AllData"],
            columns=["series_id", "year", "value", "footnote_codes", *LINEAGE],
        )
        .join(
            read(
                con,
                OEWS_FILES["oe.series"],
                columns=[
                    *("series_id", "areatype_code", "area_code", "industry_code"),
                    *("occupation_code", "datatype_code"),
                ],
            ),
            on="series_id",
            how="left",
        )
        .join(
            read(con, OEWS_FILES["oe.area"], columns=["areatype_code", "area_code", "area_name"]),
            on=["areatype_code", "area_code"],
            how="left",
        )
        .join(
            read(con, OEWS_FILES["oe.industry"], columns=["industry_code", "industry_name"]),
            on="industry_code",
            how="left",
        )
        .join(
            read(con, OEWS_FILES["oe.occupation"], columns=["occupation_code", "occupation_name"]),
            on="occupation_code",
            how="left",
        )
        .select(
            "series_id",
            "year",
            methodology_code=_METHODOLOGY_CODE,
            # under areatype M a metro's code is 00 and its CBSA, a nonmetro area's its state FIPS
            area_type=pl.when(pl.col("areatype_code") == "N")
            .then(pl.lit("national"))
            .when(pl.col("areatype_code") == "S")
            .then(pl.lit("state"))
            .when((pl.col("areatype_code") == "M") & pl.col("area_code").str.starts_with("00"))
            .then(pl.lit("metro"))
            .when(pl.col("areatype_code") == "M")
            .then(pl.lit("nonmetro")),
            area_code="area_code",
            area_name="area_name",
            industry_code="industry_code",
            industry_name="industry_name",
            naics_code=pl.when(sector & (last == first))
            .then(first)
            .when(sector)
            .then(pl.concat_str(first, pl.lit("-"), last))
            .when(cross)
            .then(pl.lit("000000"))
            .when(split)
            .then(pl.concat_str(industry.str.slice(0, 5), pl.lit("0")))
            .when(whole)
            .then(industry),
            ownership=pl.when(cross)
            .then(
                industry.replace_strict(
                    _CROSS_INDUSTRY_OWNERS, default=None, return_dtype=pl.String
                )
            )
            .when(split)
            .then(
                industry.str.slice(5).replace_strict(
                    _SPLIT_OWNERS, default=None, return_dtype=pl.String
                )
            )
            .when(sector | whole)
            .then(pl.lit("all")),
            occupation_code=pl.when(occupation.str.contains(r"^[0-9]{6}$")).then(
                pl.concat_str(occupation.str.slice(0, 2), pl.lit("-"), occupation.str.slice(2))
            ),
            occupation_name="occupation_name",
            measure=pl.col("datatype_code").replace_strict(
                _DATATYPES, default=None, return_dtype=pl.String
            ),
            value="value",
            value_status=pl.when(pl.col("footnote_codes").is_null())
            .then(pl.lit("published"))
            .otherwise(
                pl.col("footnote_codes").replace_strict(
                    _VALUE_STATUS, default=None, return_dtype=pl.String
                )
            ),
            **{column: pl.col(column) for column in LINEAGE},
        )
        .sort(OEWS_SERIES.key)
    )


def oews_series_checks(con: duckdb.DuckDBPyConnection, built: OewsSeriesRows) -> None:
    """Assert the invariants ``built`` must hold to be written as ``oews.series``.

    ``AssertionError`` names the first invariant broken with up to five offending rows:
    ``unique_key`` (one row per ``series_id``: a label table that repeats a code repeats rows),
    ``labels_found`` (only ``value`` is null: an observation without a series, a code without a
    name, a year past the last verified one, or an area type, industry, occupation, datatype or
    footnote the build does not know leaves a label null), ``value_matches_status`` (``value`` is
    null exactly when ``value_status`` is not ``published``), ``effective_matches_period``
    (``dd_effective_date`` is April 1 of the year after the row's), ``single_period``
    (``data_1_alldata`` holds one ``(year, period)``, the annual ``A01``: one release) and
    ``rows_reconcile`` (the rows are exactly the series of ``raw.bls.oews.series`` and the
    observations of ``data_1_alldata``, one to one). Being ``assert``s, they need a Python that is
    not run with ``-O``.
    """
    _, schema, key = OEWS_SERIES
    labels: list[str] = [c for c in schema if c != "value"]
    lf: OewsSeriesLazy = built.lazy()
    refuse(
        OEWS_SERIES.name,
        "unique_key",
        "one row per series_id (a label table that repeats a code repeats rows).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        OEWS_SERIES.name,
        "labels_found",
        "only value is null (an observation without a series, a code without a name, a year "
        "after the last verified one, or an area type, industry, occupation, datatype or "
        "footnote the build does not know leaves a label null).",
        lf.filter(pl.any_horizontal(pl.col(labels).is_null())).select(labels),
    )
    refuse(
        OEWS_SERIES.name,
        "value_matches_status",
        "value is null exactly when value_status is not published.",
        lf.filter(pl.col("value").is_null() != (pl.col("value_status") != "published")).select(
            *key, "value", "value_status"
        ),
    )
    refuse(
        OEWS_SERIES.name,
        "effective_matches_period",
        f"{EFFECTIVE_DATE} is April 1 of the year after the row's (May of a year is scheduled "
        "for release the next April).",
        lf.filter(pl.col(EFFECTIVE_DATE) != pl.date(pl.col("year") + 1, 4, 1)).select(
            *key, EFFECTIVE_DATE
        ),
    )
    observed: pl.LazyFrame = read(
        con, OEWS_FILES["oe.data.1.AllData"], columns=["series_id", "year", "period"]
    )
    refuse(
        OEWS_SERIES.name,
        "single_period",
        "data_1_alldata holds one (year, period), the annual A01 (time.series is the current "
        "release only).",
        observed.group_by("year", "period")
        .agg(rows=pl.len())
        .filter((pl.len() > 1) | pl.col("period").ne_missing(pl.lit("A01")))
        .sort("year", "period"),
    )
    listed: pl.LazyFrame = read(con, OEWS_FILES["oe.series"], columns=["series_id"])
    refuse(
        OEWS_SERIES.name,
        "rows_reconcile",
        "the rows are the series of raw.bls.oews.series and the observations of "
        "data_1_alldata, one to one.",
        pl.concat(
            [
                listed.join(lf, on="series_id", how="anti").select(
                    "series_id", problem=pl.lit("in raw.bls.oews.series, not built")
                ),
                listed.group_by("series_id")
                .agg(rows=pl.len())
                .filter(pl.col("rows") > 1)
                .select("series_id", problem=pl.lit("twice in raw.bls.oews.series")),
                observed.join(lf, on=key, how="anti").select(
                    "series_id", problem=pl.lit("in raw.bls.oews.data_1_alldata, not built")
                ),
                lf.join(observed, on=key, how="anti").select(
                    "series_id", problem=pl.lit("built, not in raw.bls.oews.data_1_alldata")
                ),
            ]
        ).sort("problem", "series_id"),
    )


def write_oews_series(con: duckdb.DuckDBPyConnection, built: pl.LazyFrame) -> int:
    """Collect ``built`` once, check it, then replace every row of ``oews.series``; return its rows.

    The whole table in one transaction, not ``write_oews``'s years, because ``time.series`` is
    one release: rows kept from an earlier build would mix releases. A failure keeps the previous
    rows. ``AssertionError`` is a failed ``oews_series_checks`` invariant, ``ValueError`` a
    drifted schema or an empty build.
    """
    target, schema, _ = OEWS_SERIES
    verified(con, OEWS_SERIES)  # the migration is applied and agrees with schema: before work
    if (got := built.collect_schema()) != nw.Schema(schema).to_polars():
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = built.collect()
    if not OEWS_SERIES.staged(staged):
        raise ValueError(f"{target}: the rows have drifted from its schema: {dict(staged.schema)}")
    if staged.is_empty():
        raise ValueError(f"{target}: nothing to write, raw.bls.oews holds no observations for it")
    oews_series_checks(con, staged)
    return replace(con, OEWS_SERIES, staged)
