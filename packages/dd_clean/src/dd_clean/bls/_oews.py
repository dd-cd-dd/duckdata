"""The OEWS tables of ``lake.bls.data``: schemas, the lazy builds, the checks and the write.

``oews_national`` is one row per year x industry x occupation for the nation, ``oews_geo`` one per
year x area x occupation, cross-industry. What each column means:
``docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md``; why the tables look this way:
``docs/dev/oews-clean-schema.md``.
"""

from collections.abc import Callable, Mapping
from typing import Final, Literal, NamedTuple

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, collect, scan
from dd_scrape.bls import EXTRACTED_AT, OE, SRC_MODIFIED_AT, bls_table, file_schema
from duckdata import transaction

type OewsFile = Literal[
    "oe.area",
    "oe.areatype",
    "oe.datatype",
    "oe.footnote",
    "oe.industry",
    "oe.occupation",
    "oe.release",
    "oe.seasonal",
    "oe.sector",
    "oe.series",
    "oe.data.1.AllData",
]
"""A BLS OEWS file ``dd-scrape bls fetch`` lands by default, one ``lake.bls.raw`` table each.
``oe.data.0.Current`` is not one: it is a subset of ``oe.data.1.AllData``."""
type OewsTable = Literal["oews_national", "oews_geo"]
"""A table of ``lake.bls.data``."""
BLS_DATA: Final = "bls.data"
_HOURLY_WAGES: Final[Mapping[str, str]] = {
    "hourly_mean_wage": "03",
    "hourly_p10_wage": "06",
    "hourly_p25_wage": "07",
    "hourly_median_wage": "08",
    "hourly_p75_wage": "09",
    "hourly_p90_wage": "10",
}
"""Hourly wage column -> its OEWS ``datatype_code``: what ``hourly_wages_top_coded`` covers."""
_ANNUAL_WAGES: Final[Mapping[str, str]] = {
    "annual_mean_wage": "04",
    "annual_p10_wage": "11",
    "annual_p25_wage": "12",
    "annual_median_wage": "13",
    "annual_p75_wage": "14",
    "annual_p90_wage": "15",
}
"""Annual wage column -> its OEWS ``datatype_code``: what ``annual_wages_top_coded`` covers."""
OEWS_MEASURES: Final[Mapping[str, str]] = {
    "employment": "01",
    "employment_rse_pct": "02",
    **_HOURLY_WAGES,
    **_ANNUAL_WAGES,
    "mean_wage_rse_pct": "05",
    "employment_per_1000_jobs": "16",  # 16 and 17 are relative to an area: oews_geo only
    "location_quotient": "17",
}
"""Measure column -> its OEWS ``datatype_code``. The only nullable columns: null is "BLS published
none". A table holds the measures its schema names."""


class Table(NamedTuple):
    """A lake table as ``scan`` takes it: ``scan(con, *table)`` opens it lazily, schema verified."""

    name: str
    """Qualified: ``lake.bls.raw.oe_series``, ``lake.bls.data.oews_geo``."""
    schema: nw.Schema
    """Exact, order included."""


OEWS_FILES: Final[Mapping[OewsFile, Table]] = {
    name: Table(
        bls_table(name),
        nw.Schema(
            {  # the file's dd_scrape schema, then the lineage columns
                **nw.Schema.from_polars(file_schema(OE, name)),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    )
    for name in (
        "oe.area",
        "oe.areatype",
        "oe.datatype",
        "oe.footnote",
        "oe.industry",
        "oe.occupation",
        "oe.release",
        "oe.seasonal",
        "oe.sector",
        "oe.series",
        "oe.data.1.AllData",
    )
}
"""Every ``OewsFile``, in fetch order -> its ``lake.bls.raw`` table."""


class _Wages(NamedTuple):
    """The wage and top-code columns both tables hold, just before their lineage.

    Each field's default is its dtype, so ``zip(_Wages._fields, _Wages())`` is their schema.
    """

    hourly_mean_wage: nw.Float64 = nw.Float64()
    hourly_p10_wage: nw.Float64 = nw.Float64()
    hourly_p25_wage: nw.Float64 = nw.Float64()
    hourly_median_wage: nw.Float64 = nw.Float64()
    hourly_p75_wage: nw.Float64 = nw.Float64()
    hourly_p90_wage: nw.Float64 = nw.Float64()
    annual_mean_wage: nw.Float64 = nw.Float64()
    annual_p10_wage: nw.Float64 = nw.Float64()
    annual_p25_wage: nw.Float64 = nw.Float64()
    annual_median_wage: nw.Float64 = nw.Float64()
    annual_p75_wage: nw.Float64 = nw.Float64()
    annual_p90_wage: nw.Float64 = nw.Float64()
    mean_wage_rse_pct: nw.Float64 = nw.Float64()
    hourly_wages_top_coded: nw.Boolean = nw.Boolean()
    annual_wages_top_coded: nw.Boolean = nw.Boolean()


OEWS_TABLES: Final[Mapping[OewsTable, Table]] = {
    "oews_national": Table(
        f"lake.{BLS_DATA}.oews_national",
        nw.Schema(
            {
                "year": nw.Int16(),
                "industry_code": nw.String(),
                "industry_name": nw.String(),
                "industry_level": nw.Int8(),
                "sector_code": nw.String(),
                "sector_name": nw.String(),
                "occupation_code": nw.String(),
                "occupation_name": nw.String(),
                "occupation_level": nw.Int8(),
                "employment": nw.Int64(),
                "employment_rse_pct": nw.Float64(),
                **dict(zip(_Wages._fields, _Wages(), strict=True)),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    ),
    "oews_geo": Table(
        f"lake.{BLS_DATA}.oews_geo",
        nw.Schema(
            {
                "year": nw.Int16(),
                "geo_type": nw.String(),
                "geo_area": nw.String(),
                "geo_name": nw.String(),
                "occupation_code": nw.String(),
                "occupation_name": nw.String(),
                "occupation_level": nw.Int8(),
                "employment": nw.Int64(),
                "employment_rse_pct": nw.Float64(),
                "employment_per_1000_jobs": nw.Float64(),
                "location_quotient": nw.Float64(),
                **dict(zip(_Wages._fields, _Wages(), strict=True)),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    ),
}
"""Every ``OewsTable``, in build order -> its ``lake.bls.data`` table, which
``incubator/V2__bls_data_oews.sql`` must also declare (NOT NULL on all but the measures)."""
_KEYS: Final[Mapping[OewsTable, tuple[str, str, str]]] = {
    "oews_national": ("year", "industry_code", "occupation_code"),
    "oews_geo": ("year", "geo_area", "occupation_code"),
}
"""The unique key of each table: its build sorts by it and, DuckLake having no UNIQUE,
``oews_checks`` asserts it."""


def _observations(con: duckdb.DuckDBPyConnection, table: OewsTable) -> LakeFrame:
    """The ``oe.data.1.AllData`` rows ``table`` is built from, their ``series_id`` codes as columns.

    A ``series_id`` is ``OEU`` + areatype (1) + area (7) + industry (6) + occupation (6) + datatype
    (2), so an observation carries its own key and the 6M-row ``oe.series`` is never joined.
    """
    series_id: nw.Expr = nw.col("series_id")
    return (
        scan(con, *OEWS_FILES["oe.data.1.AllData"])
        .select(
            "year",
            "value",
            "footnote_codes",
            EXTRACTED_AT,
            SRC_MODIFIED_AT,
            areatype_code=series_id.str.slice(3, 1),
            area_code=series_id.str.slice(4, 7),
            industry_code=series_id.str.slice(11, 6),
            occupation_code=series_id.str.slice(17, 6),
            datatype_code=series_id.str.slice(23, 2),
        )
        .filter(
            nw.col("areatype_code") == "N"  # the nation, every industry
            if table == "oews_national"
            else nw.col("industry_code") == "000000"  # every area, cross-industry
        )
    )


def _pivot(observations: LakeFrame, key: tuple[str, ...]) -> LakeFrame:
    """``observations`` as one row per ``key``, one column per ``OEWS_MEASURES`` entry.

    ``key`` is the ``_observations`` columns that identify a row of the table: its year and codes.
    Beside the measures: the two top-code flags and the latest lineage of the row's observations.
    Every measure is pivoted whichever the table: its build selects those its schema names.
    """
    datatype: nw.Expr = nw.col("datatype_code")
    top_coded: nw.Expr = (  # observation footnote 5; null-safe, as bool_or over only nulls is null
        nw.col("footnote_codes").str.contains("5", literal=True).fill_null(value=False)
    )
    return (
        observations.group_by(*key)
        .agg(
            nw.col(EXTRACTED_AT, SRC_MODIFIED_AT).max(),
            hourly_wages_top_coded=(top_coded & datatype.is_in(_HOURLY_WAGES.values())).any(),
            annual_wages_top_coded=(top_coded & datatype.is_in(_ANNUAL_WAGES.values())).any(),
            **{  # a key has one observation per datatype, so max picks it (or null); were there
                # ever two, the values_reconcile check fails rather than one being dropped
                measure: nw.when(datatype == code).then(nw.col("value")).max()
                for measure, code in OEWS_MEASURES.items()
            },
        )
        .with_columns(nw.col("employment").cast(nw.Int64()))  # a whole number of jobs
    )


def build_oews_national(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """The rows of ``oews_national``, lazily.

    Labels are left-joined: a code missing from its mapping table keeps its row with a null label,
    which the ``labels_found`` check reports.
    """
    # Only oe.series says which sector an industry is in. Taking the sector where min == max keeps
    # the join one row per industry whatever oe.series holds: an industry filed under two sectors
    # gets null, which labels_found reports.
    sector_of: LakeFrame = (
        scan(con, *OEWS_FILES["oe.series"])
        .filter(nw.col("areatype_code") == "N")
        .group_by("industry_code")
        .agg(lo=nw.col("sector_code").min(), hi=nw.col("sector_code").max())
        .select(
            "industry_code",
            sector_code=nw.when(nw.col("lo") == nw.col("hi")).then(nw.col("lo")),
        )
    )
    industries: LakeFrame = (
        scan(con, *OEWS_FILES["oe.industry"])
        .select("industry_code", "industry_name", industry_level=nw.col("display_level"))
        .join(sector_of, on="industry_code", how="left")
        .join(
            scan(con, *OEWS_FILES["oe.sector"]).select("sector_code", "sector_name"),
            on="sector_code",
            how="left",
        )
    )
    return (
        _pivot(
            _observations(con, "oews_national"), key=("year", "industry_code", "occupation_code")
        )
        .join(industries, on="industry_code", how="left")
        .join(
            scan(con, *OEWS_FILES["oe.occupation"]).select(
                "occupation_code", "occupation_name", occupation_level=nw.col("display_level")
            ),
            on="occupation_code",
            how="left",
        )
        .select(OEWS_TABLES["oews_national"].schema.names())
        .sort(*_KEYS["oews_national"])
    )


def build_oews_geo(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """The rows of ``oews_geo``, lazily; labels left-joined as in ``build_oews_national``."""
    return (
        _pivot(
            _observations(con, "oews_geo"),
            key=("year", "areatype_code", "area_code", "occupation_code"),
        )
        .join(  # on both: an area filed under another areatype than its series gets no name
            scan(con, *OEWS_FILES["oe.area"]).select(
                "areatype_code", "area_code", geo_name=nw.col("area_name")
            ),
            on=["areatype_code", "area_code"],
            how="left",
        )
        .with_columns(
            geo_area=nw.col("area_code"),
            # A metro's area_code is 00 + its CBSA; a nonmetro's starts with its state FIPS, never
            # 00 (the name is no rule: 3900002 ends "nonmetropolitan area (noncontiguous)").
            # No otherwise: an unknown areatype stays null for labels_found to report.
            geo_type=nw.when(nw.col("areatype_code") == "N")
            .then(nw.lit("national"))
            .when(nw.col("areatype_code") == "S")
            .then(nw.lit("state"))
            .when(nw.col("areatype_code") == "M", nw.col("area_code").str.starts_with("00"))
            .then(nw.lit("metro"))
            .when(nw.col("areatype_code") == "M")
            .then(nw.lit("nonmetro")),
        )
        .join(
            scan(con, *OEWS_FILES["oe.occupation"]).select(
                "occupation_code", "occupation_name", occupation_level=nw.col("display_level")
            ),
            on="occupation_code",
            how="left",
        )
        .select(OEWS_TABLES["oews_geo"].schema.names())
        .sort(*_KEYS["oews_geo"])
    )


OEWS_BUILDS: Final[Mapping[OewsTable, Callable[[duckdb.DuckDBPyConnection], LakeFrame]]] = {
    "oews_national": build_oews_national,
    "oews_geo": build_oews_geo,
}


def oews_checks(con: duckdb.DuckDBPyConnection, table: OewsTable, built: LakeFrame) -> None:
    """Assert the invariants ``built`` must hold to be written to ``table``, one query each.

    ``AssertionError`` names the first invariant broken (``unique_key``, ``labels_found``,
    ``values_reconcile``) with up to five offending rows. Hand in a staged build, as ``write_oews``
    does: over the lazy pipeline every query re-runs it. Being ``assert``s, they need a Python
    that is not run with ``-O``.
    """
    target, schema = OEWS_TABLES[table]
    key: tuple[str, str, str] = _KEYS[table]
    measures: list[str] = [c for c in schema if c in OEWS_MEASURES]
    required: list[str] = [c for c in schema if c not in OEWS_MEASURES]

    duplicated: pl.DataFrame = collect(
        built.group_by(*key).agg(rows=nw.len()).filter(nw.col("rows") > 1).head(5)
    )
    assert duplicated.is_empty(), (  # noqa: S101
        f"{target} failed check unique_key: one row per {key} (a duplicate key in a mapping table "
        f"repeats rows). Offending rows (up to 5):\n{duplicated.write_ndjson()}"
    )

    unlabelled: pl.DataFrame = collect(
        built.filter(nw.any_horizontal(nw.col(*required).is_null(), ignore_nulls=False))
        .select(required)
        .head(5)
    )
    assert unlabelled.is_empty(), (  # noqa: S101
        f"{target} failed check labels_found: only measures are null (a code missing from its "
        "mapping table, an industry under two sectors or an unknown areatype leaves a label "
        f"null). Offending rows (up to 5):\n{unlabelled.write_ndjson()}"
    )

    unreconciled: pl.DataFrame = collect(
        built.group_by("year")
        .agg(built=nw.sum_horizontal(nw.col(*measures).count()))
        .join(
            _observations(con, table).group_by("year").agg(published=nw.col("value").count()),
            on="year",
            how="full",
            suffix="_published",
        )
        .select(  # full join: a year on one side only still shows, counted 0 on the other
            year=nw.coalesce("year", "year_published"),
            built=nw.col("built").fill_null(0),
            published=nw.col("published").fill_null(0),
        )
        .filter(nw.col("built") != nw.col("published"))
        .sort("year")
        .head(5)
    )
    assert unreconciled.is_empty(), (  # noqa: S101
        f"{target} failed check values_reconcile: each year holds as many measure values as "
        "bls.raw publishes for the table's series (fewer: two observations of one key and "
        "datatype, or a datatype with no column). Offending rows (up to 5):\n"
        f"{unreconciled.write_ndjson()}"
    )


def write_oews(con: duckdb.DuckDBPyConnection, table: OewsTable, built: LakeFrame) -> None:
    """Stage ``built`` once, check the stage, then replace its years in ``lake.bls.data.<table>``.

    The swap is one transaction: other years stay, re-runs are idempotent and a failure keeps the
    previous rows. ``AssertionError`` is a failed ``oews_checks`` invariant, ``ValueError`` a
    drifted schema or an empty build.
    """
    target, schema = OEWS_TABLES[table]
    staged: str = f"{table}_stage"
    scan(con, target, schema)  # the migration is applied and agrees with schema: before any work
    con.register("oews_built", built.to_native())
    # CHANGEME: this should use the duckdata transaction helper
    try:
        # Staged outside the transaction: DuckDB lets one write to a single attached database.
        con.execute(f"create or replace temp table {staged} as from oews_built")
        stage: LakeFrame = scan(con, staged, schema)
        if collect(stage.head(1)).is_empty():
            raise ValueError(f"{target}: nothing to write, bls.raw holds no observations for it")
        oews_checks(con, table, stage)
        with transaction(con):  # both names come from an OewsTable literal, never input
            con.execute(f"delete from {target} where year in (select year from {staged})")  # noqa: S608
            con.execute(f"insert into {target} by name from {staged}")
    finally:
        con.execute(f"drop table if exists {staged}")
        con.unregister("oews_built")
