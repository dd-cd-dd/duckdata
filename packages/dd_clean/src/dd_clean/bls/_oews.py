"""The friendly OEWS tables of ``lake.bls.data``: their schemas, how they are built, how they land.

Two tables, declared by ``incubator/V2__bls_data_oews.sql`` and described column by column under
``OEWS_SCHEMAS`` (the design and its reasons: ``docs/oews-clean-schema.md``):

- ``oews_national``: one row per year x industry x occupation for the nation, every one of the
  444 industries, the OEWS datatypes as typed measure columns.
- ``oews_geo``: one row per year x area x occupation, cross-industry only (all BLS publishes below
  the nation), the same measures plus ``geo_type`` / ``geo_area`` / ``geo_name``.

``build_oews`` is a lazy narwhals pipeline over ``scan_raw`` frames: it filters ``oe.series`` to
the table's series, inner-joins ``oe.data.1.AllData`` to them, and pivots the six million
observations to one row per key in a single group-by (one conditional ``max`` of ``value`` per
``_MEASURES`` datatype, the top-code flags, the lineage), then left-joins the names on (so a code
missing from its mapping table gives a null name, which the NOT NULL of V2 refuses, instead of a
dropped row). It only reads the catalog; ``write_oews`` runs it once in DuckDB, checks the staged
rows (schema, unique key, and that every value BLS published reached a measure column) and swaps
the years it holds into the lake table in one transaction. Nothing passes through Python but
schemas and a few counts.
"""

from collections.abc import Mapping
from typing import Final, Literal

import duckdb
import narwhals as nw

from dd_clean.bls._raw import LINEAGE_DTYPE, LakeFrame, check_schema, collect, scan, scan_raw
from dd_scrape.bls import EXTRACTED_AT, SRC_MODIFIED_AT

type OewsTable = Literal["oews_national", "oews_geo"]
"""A table of ``lake.bls.data`` that ``dd_clean`` builds."""
OEWS_TABLES: Final[tuple[OewsTable, ...]] = ("oews_national", "oews_geo")
"""Every ``OewsTable``, in build order."""
type GeoType = Literal["national", "state", "metro", "nonmetro"]
"""The level of an ``oews_geo`` row's area. There is no ``county``: OEWS publishes no county
level. ``metro`` is a metropolitan statistical area (CBSA), ``nonmetro`` one of BLS's own
nonmetropolitan areas, which group a state's counties outside any metro."""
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
"""A measure column: one OEWS datatype, pivoted out of ``oe.data.1.AllData``. The only nullable
columns of ``bls.data``, where a null means BLS published no number."""
BLS_DATA: Final = "bls.data"
"""The lake schema ``dd_clean`` writes: DuckLake schema ``data`` nested in ``bls``, beside
``bls.raw``, created with its tables by ``incubator/V2__bls_data_oews.sql``."""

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
"""``datatype_code`` -> measure column: the only place the 17 OEWS datatypes are spelled out. A
table holds the measures its schema names (16 and 17 never exist nationally, so ``oews_national``
has 15). A datatype BLS adds (or 16/17 published nationally) fails ``write_oews``'s reconciliation
until it is added here, to ``OEWS_SCHEMAS`` and to a V3+. The reconciliation only counts, so it
cannot see two entries swapped; a test pins each entry to a real value instead."""
_HOURLY: Final[frozenset[str]] = frozenset(
    c for c, m in _MEASURES.items() if m.startswith("hourly_")
)
"""The datatypes of the ``hourly_*`` measures (03, 06-10), whose footnote 5 sets
``hourly_wages_top_coded``. Derived from ``_MEASURES`` so a renamed or added wage cannot leave the
flag behind."""
_ANNUAL: Final[frozenset[str]] = frozenset(
    c for c, m in _MEASURES.items() if m.startswith("annual_")
)
"""The datatypes of the ``annual_*`` measures (04, 11-15), whose footnote 5 sets
``annual_wages_top_coded``."""
_GEO_TYPES: Final[tuple[tuple[GeoType, nw.Expr], ...]] = (
    ("national", nw.col("areatype_code") == "N"),
    ("state", nw.col("areatype_code") == "S"),
    ("metro", (nw.col("areatype_code") == "M") & nw.col("area_code").str.starts_with("00")),
    ("nonmetro", nw.col("areatype_code") == "M"),
)
"""The first condition an ``oe.series`` row meets gives its ``geo_type``; one that meets none gets
no value (the last ``when`` has no ``otherwise``), which V2's NOT NULL refuses, rather than a guess.
A metro's ``area_code`` is ``00`` + its 5-digit CBSA; a nonmetro's starts with its state FIPS, and
no FIPS is ``00``. (The area name is no rule: ``3900002`` is "North Northeastern Ohio
nonmetropolitan area (noncontiguous)".)"""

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
            EXTRACTED_AT: LINEAGE_DTYPE,
            SRC_MODIFIED_AT: LINEAGE_DTYPE,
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
            EXTRACTED_AT: LINEAGE_DTYPE,
            SRC_MODIFIED_AT: LINEAGE_DTYPE,
        }
    ),
}
"""The exact schema, column order included, of each ``lake.bls.data`` table, and of what
``build_oews`` returns and ``scan_data`` reads. V2 declares the same columns, NOT NULL on all but
the measures.

Keys (unique, never null): ``(year, industry_code, occupation_code)`` in ``oews_national``,
``(year, geo_area, occupation_code)`` in ``oews_geo``. The tables join on
``(year, occupation_code)``; the ``geo_type = 'national'`` rows of ``oews_geo`` are the
``industry_code = '000000'`` rows of ``oews_national``.

- ``year``: the OEWS reference year; the estimates are for May of it.
- ``industry_code``: BLS OEWS industry code, verbatim: ``000000`` cross-industry, ``000001``
  private, ``999001`` all government, ``31--34``, ``113300``, ``221111``. ``industry_name`` beside.
- ``industry_level``: ``oe.industry.display_level``. 0 cross-industry; 1 ownership (private / all
  government); 2 sector-style (with 999101/201/301 Federal/State/Local); 3, 4, 5 are 3-, 4- and
  5/6-digit. Filter to one level before summing.
- ``sector_code`` / ``sector_name``: the parent sector, 1:1 with the industry (``00--01``,
  ``31--34``, ``99-100``, ...).
- ``occupation_code``: 6-char SOC without the hyphen; ``000000`` is All Occupations.
  ``occupation_name`` beside. ``occupation_level``: 0 the total and the 22 major groups, 1 minor,
  2 broad, 3 detailed. Filter to one level before summing.
- ``geo_type``: a ``GeoType``. ``geo_area``: the 7-char BLS ``area_code``, unique across every
  area (``0000000`` the nation, ``0600000`` = state FIPS + ``00000``, ``0010180`` = ``00`` + CBSA,
  ``0100001`` a nonmetro = FIPS + ``0000X``). ``geo_name``: ``oe.area.area_name``.
- ``employment`` (datatype 01): jobs, excluding the self-employed. Totals include occupations not
  shown separately (series footnote 1). ``employment_rse_pct`` (02) and ``mean_wage_rse_pct`` (05):
  relative standard error of the estimate, percent (series footnote 3).
- ``employment_per_1000_jobs`` (16) and ``location_quotient`` (17, area share of the occupation
  over the national share; 1.0 is average): ``oews_geo`` only, and null on its national rows.
- ``hourly_*_wage`` (03, 06-10), USD per hour; ``annual_*_wage`` (04, 11-15), USD per year: hourly
  x 2,080 where an hourly wage exists, else reported directly (series footnote 2).
- ``hourly_wages_top_coded`` / ``annual_wages_top_coded``: some measure of that unit in the row
  carries observation footnote 5, so each null one is at or above the cap ($115.00/h,
  $239,200/yr in 2025). Never null.
- ``dd_extracted_at`` / ``dd_src_modified_at``: the latest lineage of the row's observations in
  ``oe.data.1.AllData``.

A null measure is always "BLS published no number" (never imputed): both employment columns null
is "not released" (footnote 8), all wages null and no flag is wages not released (8), every
``hourly_*`` or every ``annual_*`` null is a wage reported in only the other unit (footnote 4).
"""
_KEYS: Final[Mapping[OewsTable, tuple[str, str, str]]] = {
    "oews_national": ("year", "industry_code", "occupation_code"),
    "oews_geo": ("year", "geo_area", "occupation_code"),
}
"""The key of each table (see ``OEWS_SCHEMAS``): the order ``build_oews`` sorts by, and what
``write_oews`` checks is unique before it writes. DuckLake cannot enforce UNIQUE, and a mapping
table with a duplicate key would fan the left joins out into duplicate rows that pass every other
check."""
_SERIES: Final[Mapping[OewsTable, tuple[nw.Expr, tuple[str, str, str]]]] = {
    "oews_national": (
        nw.col("areatype_code") == "N",
        ("industry_code", "sector_code", "occupation_code"),
    ),
    "oews_geo": (
        nw.col("industry_code") == "000000",
        ("areatype_code", "area_code", "occupation_code"),
    ),
}
"""The ``oe.series`` rows that feed each table (national: areatype ``N``, every industry; geo:
cross-industry, every area) and the series columns that key its pivot. ``build_oews`` pivots
exactly these series and ``write_oews`` counts their published values, so both read the same
ones."""


def build_oews(con: duckdb.DuckDBPyConnection, table: OewsTable) -> LakeFrame:
    """The rows of ``lake.bls.data.<table>`` from ``bls.raw``, as a lazy frame over DuckDB.

    One row per key (see ``OEWS_SCHEMAS``) that has at least one observation, each measure the
    ``value`` of the key's observation of that datatype (null where BLS published none). Nothing
    runs: only the catalog is read.

    Parameters
    ----------
    con
        A connection from ``open_lake``.
    table
        The table to build.

    Returns
    -------
    LakeFrame
        Exactly ``OEWS_SCHEMAS[table]``, sorted by the key.

    Raises
    ------
    ValueError
        A raw table has drifted from ``RAW_SCHEMAS``, or the result from ``OEWS_SCHEMAS[table]``.
    duckdb.CatalogException
        A raw table was never landed.
    """
    schema: nw.Schema = OEWS_SCHEMAS[table]
    where, keys = _SERIES[table]
    wide: LakeFrame = (
        scan_raw(con, "oe.series")
        .filter(where)
        .select("series_id", "datatype_code", *keys)
        .join(
            scan_raw(con, "oe.data.1.AllData").select(
                "series_id", "year", "value", "footnote_codes", EXTRACTED_AT, SRC_MODIFIED_AT
            ),
            on="series_id",
            how="inner",
        )
        .with_columns(
            (
                nw.col("footnote_codes").str.contains("5", literal=True)
                & nw.col("datatype_code").is_in(codes)
            )
            .fill_null(value=False)
            .alias(flag)
            for flag, codes in (
                ("hourly_wages_top_coded", _HOURLY),
                ("annual_wages_top_coded", _ANNUAL),
            )
        )
        .group_by("year", *keys)
        .agg(
            *(  # a key has at most one value per datatype: max picks it, or null if there is none
                nw.when(nw.col("datatype_code") == code).then(nw.col("value")).max().alias(column)
                for code, column in _MEASURES.items()
                if column in schema
            ),
            nw.col("hourly_wages_top_coded", "annual_wages_top_coded").any(),
            nw.col(EXTRACTED_AT, SRC_MODIFIED_AT).max(),
        )
        .with_columns(nw.col("employment").cast(nw.Int64()))  # a whole number of jobs
    )
    occupations: LakeFrame = scan_raw(con, "oe.occupation").select(
        "occupation_code", "occupation_name", nw.col("display_level").alias("occupation_level")
    )
    labelled: LakeFrame
    match table:
        case "oews_national":
            labelled = (
                wide.join(
                    scan_raw(con, "oe.industry").select(
                        "industry_code",
                        "industry_name",
                        nw.col("display_level").alias("industry_level"),
                    ),
                    on="industry_code",
                    how="left",
                )
                .join(
                    scan_raw(con, "oe.sector").select("sector_code", "sector_name"),
                    on="sector_code",
                    how="left",
                )
                .join(occupations, on="occupation_code", how="left")
                .select(schema.names())
                .sort(*_KEYS[table])
            )
        case "oews_geo":
            *outer, (last, last_condition) = _GEO_TYPES
            geo_type: nw.Expr = nw.when(last_condition).then(nw.lit(last))
            for name, condition in reversed(outer):
                geo_type = nw.when(condition).then(nw.lit(name)).otherwise(geo_type)
            labelled = (
                wide.join(  # on both: an area whose series disagree on its areatype gets no name
                    scan_raw(con, "oe.area").select("areatype_code", "area_code", "area_name"),
                    on=["areatype_code", "area_code"],
                    how="left",
                )
                .join(occupations, on="occupation_code", how="left")
                .with_columns(
                    geo_type.alias("geo_type"),
                    nw.col("area_code").alias("geo_area"),
                    nw.col("area_name").alias("geo_name"),
                )
                .select(schema.names())
                .sort(*_KEYS[table])
            )
    return check_schema(labelled, schema, f"build_oews({table!r})")


def scan_data(con: duckdb.DuckDBPyConnection, table: OewsTable) -> LakeFrame:
    """The lake table ``lake.bls.data.<table>`` as a lazy frame over DuckDB.

    Parameters
    ----------
    con
        A connection from ``open_lake``.
    table
        The table to read.

    Returns
    -------
    LakeFrame
        Exactly ``OEWS_SCHEMAS[table]``.

    Raises
    ------
    ValueError
        The table has drifted from ``OEWS_SCHEMAS[table]`` (V2+ and the schema disagree).
    duckdb.CatalogException
        The lake was never migrated to V2.
    """
    return scan(con, f"lake.{BLS_DATA}.{table}", OEWS_SCHEMAS[table])


def write_oews(con: duckdb.DuckDBPyConnection, table: OewsTable, lf: LakeFrame) -> int:
    """Replace the years ``lf`` holds in ``lake.bls.data.<table>`` with its rows.

    ``lf`` (normally ``build_oews(con, table)``) must be exactly ``OEWS_SCHEMAS[table]``; it is
    checked before anything runs. It is then run once, into a temp table, outside the lake
    transaction (DuckDB lets one transaction write to one attached database only), and the staged
    table is checked again, its key (``_KEYS[table]``) included: it must be unique, since a
    duplicate key in a mapping table fans the joins out into rows no other check catches. Then the
    pivot is reconciled: per year, the non-null measure cells staged must equal the non-null
    ``value`` rows ``bls.raw`` holds for the table's series (``_SERIES[table]``), so no published
    number was merged away or left behind by ``_MEASURES``. One transaction then deletes the staged
    years from the lake table and inserts the stage by name, and commits only if the insert wrote
    every staged row: readers see one DuckLake snapshot, never a half-written year, re-runs are
    idempotent and other years stay. On any error it rolls back and the previous rows stay. A null
    in a NOT NULL column (a code missing from its mapping table, an unknown areatype) fails the
    insert with a ``duckdb.ConstraintException``.

    Parameters
    ----------
    con
        A connection from ``open_lake(mode="write")``.
    table
        The table to write.
    lf
        Its rows, on ``con``: ``build_oews(con, table)``, or a frame that keeps every value it
        pivoted (the reconciliation counts them against ``bls.raw``).

    Returns
    -------
    int
        The rows written.

    Raises
    ------
    ValueError
        ``lf`` or its staged rows are not ``OEWS_SCHEMAS[table]``, the staged key is not unique,
        the staged measure values of a year do not reconcile with ``bls.raw`` (the message has both
        counts), or the insert wrote a different number of rows than were staged.
    duckdb.Error
        DuckDB failed to run ``lf`` or to write it (``ConstraintException`` for a null in a NOT
        NULL column; the lake attached read-only).
    """
    target: str = f"lake.{BLS_DATA}.{table}"
    expected: nw.Schema = OEWS_SCHEMAS[table]
    con.register(
        "oews_build", check_schema(lf, expected, f"the frame to write to {target}").to_native()
    )
    try:
        con.execute("create or replace temp table oews_stage as from oews_build")
        stage: LakeFrame = scan(con, "oews_stage", expected)
        match (
            collect(stage.select(nw.len())).rows(),
            collect(stage.unique(list(_KEYS[table])).select(nw.len())).rows(),
        ):
            case [(int(staged),)], [(int(keys),)] if keys == staged:
                pass
            case other:
                raise ValueError(
                    f"{target}: staged (rows, distinct keys) {other!r}: "
                    "a mapping table has a duplicate key"
                )
        measures: list[str] = [m for m in _MEASURES.values() if m in expected]
        where, _ = _SERIES[table]
        staged_values: list[tuple[object, ...]] = collect(  # (year, non-null measure cells)
            stage.group_by("year")
            .agg(nw.col(measures).count())
            .select("year", nw.sum_horizontal(measures).alias("values"))
            .sort("year")
        ).rows()
        published_values: list[tuple[object, ...]] = collect(  # (year, non-null raw values)
            scan_raw(con, "oe.series")
            .filter(where)
            .select("series_id")
            .join(
                scan_raw(con, "oe.data.1.AllData")
                .filter(~nw.col("value").is_null())
                .select("series_id", "year"),
                on="series_id",
                how="inner",
            )
            .group_by("year")
            .agg(nw.len().alias("values"))
            .sort("year")
        ).rows()
        if staged_values != published_values:
            raise ValueError(
                f"{target}: staged (year, measure values) {staged_values!r}, but bls.raw "
                f"published (year, values) {published_values!r} for its series: the pivot lost "
                "values (two observations of one key and datatype, or a datatype not in _MEASURES)"
            )
        con.begin()
        try:  # target is lake.bls.data + an OewsTable literal, never outside input
            con.execute(f"delete from {target} where year in (select year from oews_stage)")  # noqa: S608
            inserted: list[tuple[object, ...]] = con.execute(
                f"insert into {target} by name from oews_stage"
            ).fetchall()
        except BaseException:
            con.rollback()
            raise
        match inserted:
            case [(int(written),)] if written == staged:
                con.commit()
            case other:
                con.rollback()
                raise ValueError(f"{target}: inserted {other!r} rows, staged {staged}")
    finally:
        con.execute("drop table if exists oews_stage")
        con.unregister("oews_build")
    return written
