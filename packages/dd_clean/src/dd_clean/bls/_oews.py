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
OEWS_FILES: Final[tuple[OewsFile, ...]] = (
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
type OewsTable = Literal["oews_national", "oews_geo"]
"""A table of ``lake.bls.data``."""
OEWS_TABLES: Final[tuple[OewsTable, ...]] = ("oews_national", "oews_geo")
type OewsMeasure = Literal[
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
"""A measure column: one OEWS datatype. The only nullable columns; null is "BLS published none"."""
BLS_DATA: Final = "bls.data"

_MEASURES: Final[Mapping[str, OewsMeasure]] = {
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
    "16": "employment_per_1000_jobs",
    "17": "location_quotient",
}
"""OEWS ``datatype_code`` -> measure column. A table holds the measures its schema names."""
OEWS_MEASURES: Final[tuple[OewsMeasure, ...]] = tuple(_MEASURES.values())

_LINEAGE: Final = nw.Datetime("us", "UTC")
RAW_SCHEMAS: Final[Mapping[OewsFile, nw.Schema]] = {
    name: nw.Schema(
        {
            **nw.Schema.from_polars(file_schema(OE, name)),
            EXTRACTED_AT: _LINEAGE,
            SRC_MODIFIED_AT: _LINEAGE,
        }
    )
    for name in OEWS_FILES
}
"""The exact schema of each raw table: the file's ``dd_scrape`` schema plus the lineage columns."""
OEWS_SCHEMAS: Final[Mapping[OewsTable, nw.Schema]] = {
    "oews_national": nw.Schema(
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
            "hourly_mean_wage": nw.Float64(),
            "hourly_p10_wage": nw.Float64(),
            "hourly_p25_wage": nw.Float64(),
            "hourly_median_wage": nw.Float64(),
            "hourly_p75_wage": nw.Float64(),
            "hourly_p90_wage": nw.Float64(),
            "annual_mean_wage": nw.Float64(),
            "annual_p10_wage": nw.Float64(),
            "annual_p25_wage": nw.Float64(),
            "annual_median_wage": nw.Float64(),
            "annual_p75_wage": nw.Float64(),
            "annual_p90_wage": nw.Float64(),
            "mean_wage_rse_pct": nw.Float64(),
            "hourly_wages_top_coded": nw.Boolean(),
            "annual_wages_top_coded": nw.Boolean(),
            EXTRACTED_AT: _LINEAGE,
            SRC_MODIFIED_AT: _LINEAGE,
        }
    ),
    "oews_geo": nw.Schema(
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
            "hourly_mean_wage": nw.Float64(),
            "hourly_p10_wage": nw.Float64(),
            "hourly_p25_wage": nw.Float64(),
            "hourly_median_wage": nw.Float64(),
            "hourly_p75_wage": nw.Float64(),
            "hourly_p90_wage": nw.Float64(),
            "annual_mean_wage": nw.Float64(),
            "annual_p10_wage": nw.Float64(),
            "annual_p25_wage": nw.Float64(),
            "annual_median_wage": nw.Float64(),
            "annual_p75_wage": nw.Float64(),
            "annual_p90_wage": nw.Float64(),
            "mean_wage_rse_pct": nw.Float64(),
            "hourly_wages_top_coded": nw.Boolean(),
            "annual_wages_top_coded": nw.Boolean(),
            EXTRACTED_AT: _LINEAGE,
            SRC_MODIFIED_AT: _LINEAGE,
        }
    ),
}
"""The exact schema of each ``lake.bls.data`` table, which ``incubator/V2__bls_data_oews.sql``
must also declare (NOT NULL on all but the measures)."""
OEWS_KEYS: Final[Mapping[OewsTable, tuple[str, str, str]]] = {
    "oews_national": ("year", "industry_code", "occupation_code"),
    "oews_geo": ("year", "geo_area", "occupation_code"),
}
"""The unique key of each table. DuckLake has no UNIQUE, so ``oews_checks`` checks it."""


class Check(NamedTuple):
    """A named invariant of a built table and, lazily, the rows that break it."""

    name: str
    invariant: str
    violations: LakeFrame


def scan_oews(con: duckdb.DuckDBPyConnection, name: OewsFile | OewsTable) -> LakeFrame:
    """A raw OEWS file's table, or a built OEWS table, as a lazy frame with its schema verified."""
    match name:
        case "oews_national" | "oews_geo":
            return scan(con, f"lake.{BLS_DATA}.{name}", OEWS_SCHEMAS[name])
        case _:
            return scan(con, bls_table(name), RAW_SCHEMAS[name])


def _observations(con: duckdb.DuckDBPyConnection, table: OewsTable) -> LakeFrame:
    """The ``oe.data.1.AllData`` rows ``table`` is built from, their ``series_id`` codes as columns.

    A ``series_id`` is ``OEU`` + areatype (1) + area (7) + industry (6) + occupation (6) + datatype
    (2), so an observation carries its own key and the 6M-row ``oe.series`` is never joined.
    """
    series_id: nw.Expr = nw.col("series_id")
    return (
        scan_oews(con, "oe.data.1.AllData")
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


def _pivot(con: duckdb.DuckDBPyConnection, table: OewsTable, *keys: str) -> LakeFrame:
    """``table``'s observations as one row per year and ``keys``, one column per measure.

    Beside the measures: the two top-code flags and the latest lineage of the row's observations.
    """
    schema: nw.Schema = OEWS_SCHEMAS[table]
    top_coded: nw.Expr = (  # observation footnote 5; null-safe, as bool_or over only nulls is null
        nw.col("footnote_codes").str.contains("5", literal=True).fill_null(value=False)
    )
    return (
        _observations(con, table)
        .group_by("year", *keys)
        .agg(
            *(  # a key has one observation per datatype, so max picks it (or null); were there
                # ever two, the values_reconcile check fails rather than one being dropped
                nw.when(nw.col("datatype_code") == code)
                .then(nw.col("value"))
                .max()
                .cast(schema[measure])  # employment is a whole number of jobs: Int64
                .alias(measure)
                for code, measure in _MEASURES.items()
                if measure in schema
            ),
            *(
                (
                    top_coded
                    & nw.col("datatype_code").is_in(
                        [code for code, measure in _MEASURES.items() if measure.startswith(unit)]
                    )
                )
                .any()
                .alias(f"{unit}_wages_top_coded")
                for unit in ("hourly", "annual")
            ),
            nw.col(EXTRACTED_AT, SRC_MODIFIED_AT).max(),
        )
    )


def build_oews_national(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """The rows of ``oews_national`` from ``lake.bls.raw``, lazily: nothing runs until collected.

    Labels are left-joined, so a code missing from its mapping table gives a null label for the
    ``labels_found`` check to report, not a dropped row.
    """
    # Only oe.series says which sector an industry is in. Taking the sector where min == max keeps
    # the join one row per industry whatever oe.series holds: an industry filed under two sectors
    # gets null, which labels_found reports.
    sector_of: LakeFrame = (
        scan_oews(con, "oe.series")
        .filter(nw.col("areatype_code") == "N")
        .group_by("industry_code")
        .agg(lo=nw.col("sector_code").min(), hi=nw.col("sector_code").max())
        .select(
            "industry_code",
            sector_code=nw.when(nw.col("lo") == nw.col("hi")).then(nw.col("lo")),
        )
    )
    industries: LakeFrame = (
        scan_oews(con, "oe.industry")
        .select("industry_code", "industry_name", industry_level=nw.col("display_level"))
        .join(sector_of, on="industry_code", how="left")
        .join(
            scan_oews(con, "oe.sector").select("sector_code", "sector_name"),
            on="sector_code",
            how="left",
        )
    )
    return (
        _pivot(con, "oews_national", "industry_code", "occupation_code")
        .join(industries, on="industry_code", how="left")
        .join(
            scan_oews(con, "oe.occupation").select(
                "occupation_code", "occupation_name", occupation_level=nw.col("display_level")
            ),
            on="occupation_code",
            how="left",
        )
        .select(OEWS_SCHEMAS["oews_national"].names())
        .sort(*OEWS_KEYS["oews_national"])
    )


def build_oews_geo(con: duckdb.DuckDBPyConnection) -> LakeFrame:
    """The rows of ``oews_geo`` from ``lake.bls.raw``, lazily: nothing runs until collected.

    Labels are left-joined, so a code missing from its mapping table gives a null label for the
    ``labels_found`` check to report, not a dropped row.
    """
    return (
        _pivot(con, "oews_geo", "areatype_code", "area_code", "occupation_code")
        .join(  # on both: an area filed under another areatype than its series gets no name
            scan_oews(con, "oe.area").select(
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
            scan_oews(con, "oe.occupation").select(
                "occupation_code", "occupation_name", occupation_level=nw.col("display_level")
            ),
            on="occupation_code",
            how="left",
        )
        .select(OEWS_SCHEMAS["oews_geo"].names())
        .sort(*OEWS_KEYS["oews_geo"])
    )


OEWS_BUILDS: Final[Mapping[OewsTable, Callable[[duckdb.DuckDBPyConnection], LakeFrame]]] = {
    "oews_national": build_oews_national,
    "oews_geo": build_oews_geo,
}


def oews_checks(
    con: duckdb.DuckDBPyConnection, table: OewsTable, built: LakeFrame
) -> tuple[Check, ...]:
    """The invariants ``built`` must hold to be written to ``table``; nothing runs here.

    Each ``violations`` frame is one small query over ``built``, so hand in a staged (materialised)
    build, as ``write_oews`` does, not the lazy pipeline.
    """
    key: tuple[str, str, str] = OEWS_KEYS[table]
    measures: list[str] = [c for c in OEWS_SCHEMAS[table] if c in OEWS_MEASURES]
    required: list[str] = [c for c in OEWS_SCHEMAS[table] if c not in OEWS_MEASURES]
    return (
        Check(
            "unique_key",
            f"one row per {key} (a duplicate key in a mapping table repeats rows)",
            built.group_by(*key).agg(rows=nw.len()).filter(nw.col("rows") > 1),
        ),
        Check(
            "labels_found",
            "only measures are null (a code missing from its mapping table, an industry under "
            "two sectors or an unknown areatype leaves a label null)",
            built.filter(nw.any_horizontal(nw.col(*required).is_null(), ignore_nulls=False)).select(
                required
            ),
        ),
        Check(
            "values_reconcile",
            "each year holds as many measure values as bls.raw publishes for the table's series "
            "(fewer: two observations of one key and datatype, or a datatype with no column)",
            built.group_by("year")
            .agg(built=nw.sum_horizontal(nw.col(*measures).count()))
            .join(
                _observations(con, table).group_by("year").agg(published=nw.col("value").count()),
                on="year",
                how="full",
                suffix="_published",
            )
            .filter(nw.col("built").fill_null(0) != nw.col("published").fill_null(0)),
        ),
    )


def write_oews(con: duckdb.DuckDBPyConnection, table: OewsTable, built: LakeFrame) -> None:
    """Stage ``built`` once, check the stage, then replace its years in ``lake.bls.data.<table>``.

    The swap is one transaction: other years stay, re-runs are idempotent and a failure keeps the
    previous rows. ``ValueError`` names the failed check with up to five offending rows.
    """
    target: str = f"lake.{BLS_DATA}.{table}"
    scan_oews(con, table)  # the migration is applied and agrees with OEWS_SCHEMAS: before any work
    con.register("oews_built", built.to_native())
    try:
        # Staged outside the transaction: DuckDB lets one write to a single attached database.
        con.execute(f"create or replace temp table {table}_stage as from oews_built")
        stage: LakeFrame = scan(con, f"{table}_stage", OEWS_SCHEMAS[table])
        if collect(stage.head(1)).is_empty():
            raise ValueError(f"{target}: nothing to write, bls.raw holds no observations for it")
        for check in oews_checks(con, table, stage):
            broken: pl.DataFrame = collect(check.violations.head(5))
            if not broken.is_empty():
                raise ValueError(
                    f"{target} failed check {check.name}: {check.invariant}. "
                    f"Offending rows (up to 5):\n{broken.write_ndjson()}"
                )
        with transaction(con):  # table is an OewsTable literal, never input
            con.execute(f"delete from {target} where year in (select year from {table}_stage)")  # noqa: S608
            con.execute(f"insert into {target} by name from {table}_stage")
    finally:
        con.execute(f"drop table if exists {table}_stage")
        con.unregister("oews_built")
