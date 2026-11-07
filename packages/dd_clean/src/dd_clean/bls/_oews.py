"""The friendly OEWS tables of ``lake.bls.data``: their schemas, how they are built, how they land.

Two tables, declared by ``incubator/V2__bls_data_oews.sql`` and described column by column under
``OEWS_SCHEMAS`` (the design and its reasons: ``docs/oews-clean-schema.md``):

- ``oews_national``: one row per year x industry x occupation for the nation, every one of the
  444 industries, the OEWS datatypes as typed measure columns.
- ``oews_geo``: one row per year x area x occupation, cross-industry only (all BLS publishes below
  the nation), the same measures plus ``geo_type`` / ``geo_area`` / ``geo_name``.

``build_oews`` is a lazy pivot of ``oe.data.1.AllData`` keyed by its ``series_id``, with the
names left-joined on (a missing code gives a null name, which V2's NOT NULL refuses, rather than a
dropped row); ``write_oews`` runs it once in DuckDB, checks it and swaps its years into the lake
table in one transaction. Nothing passes through Python but schemas and a few counts.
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
OEWS_MEASURES: Final[tuple[OewsMeasure, ...]] = tuple(_MEASURES.values())
"""Every ``OewsMeasure``, in datatype_code order (01-17): the only nullable columns of
``bls.data``. A table's measures are ``[c for c in OEWS_SCHEMAS[t] if c in OEWS_MEASURES]``."""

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

Counts and code lists below are for the May 2025 release.

- ``year``: the OEWS reference year; the estimates are for May of it.
- ``industry_code``: BLS OEWS industry code, verbatim: ``000000`` cross-industry, ``000001``
  private, ``999001`` all government, ``31--34``, ``113300``, ``221111``. ``industry_name`` beside.
- ``industry_level``: ``oe.industry.display_level``. 0 cross-industry (``000000``); 1 ownership
  (``000001`` private, ``999001`` all government), which sums to the total; 2 the 20 sectors
  (``11--12`` ... ``81--82``, ``99-100``) plus ``999101``/``201``/``301`` (Federal/State/Local by
  ownership, which overlap ``99-100`` and sectors 48-49, 61 and 62): drop those three and level 2
  sums to the total; 3 the 3-digit NAICS plus ``999000``, which sums to the total (levels 2 and 3
  only to within BLS rounding: +10 and +100 jobs); 4 the 4-digit NAICS plus
  ``999100``/``200``/``300`` plus 6 ownership splits of 611 and 622 (``611002``/``003``/``005``,
  ``622002``/``003``/``005``; a last digit of 2 is state, 3 local, 5 private); 5 the 62 published
  5/6-digit NAICS plus 24 ownership splits of 6111-6117 and 6221-6223 (``611102`` ...). Levels 4
  and 5 are partial, and their ownership splits overlap their NAICS siblings, so drop codes
  starting 611 or 622 whose last digit is 2, 3 or 5 before summing them.
- ``sector_code`` / ``sector_name``: the parent sector, 1:1 with the industry (``00--01``,
  ``31--34``, ``99-100``, ...).
- ``occupation_code``: 6-char SOC without the hyphen; ``000000`` is All Occupations.
  ``occupation_name`` beside. ``occupation_level`` (``oe.occupation.display_level``): 0 All
  Occupations (``000000``) and the 22 major groups, so exclude ``000000`` before summing level 0;
  1 the 88 published minor groups, partial; 11 of them carry the code of their only broad group
  (``195010`` is minor group 19-5000; likewise ``351010``, ``371010``, ``373010``, ``396010``,
  ``411010``, ``414010``, ``436010``, ``473010``, ``515110``, ``531040``); 2 the 163 broad groups
  that have more than one detailed occupation, partial (a broad group with a single detailed
  occupation is published only under the detailed code); 3 the 830 detailed occupations, 7 of them
  broad groups published without detail (``131020``, ``132020``, ``292010``, ``311120``,
  ``397010``, ``474090``, ``512090``): the only other complete partition. These are BLS display
  levels, not the xlsx ``O_GROUP``.
- ``geo_type``: ``national``, ``state``, ``metro`` (a metropolitan statistical area, CBSA) or
  ``nonmetro`` (one of BLS's own nonmetropolitan areas, which group a state's counties outside any
  metro). There is no ``county``: OEWS publishes no county level.
- ``geo_area``: the 7-char BLS ``area_code``, unique across every area (``0000000`` the nation,
  ``0600000`` = state FIPS + ``00000``, ``0010180`` = ``00`` + CBSA, a nonmetro = state FIPS + a
  5-digit nonmetro number (``0100001``; Utah has ``4900010``, ``4900011``)). ``geo_name``:
  ``oe.area.area_name``. A metro has no state code (``substr(geo_area, 1, 2)`` is ``00``). Its
  states are the postal codes after the last ``, `` in ``geo_name``, split on ``-``
  (``New York-Newark-Jersey City, NY-NJ``; all 393 metros, 43 of them multi-state).
  ``bls.raw.oe_area.state_code`` is only BLS's primary state, so a rollup on it drops multi-state
  metros from every other state.
- ``employment`` (datatype 01): jobs, excluding the self-employed. Totals include occupations not
  shown separately (series footnote 1). ``employment_rse_pct`` (02) and ``mean_wage_rse_pct`` (05):
  relative standard error of the estimate, percent (series footnote 3).
- ``employment_per_1000_jobs`` (16) and ``location_quotient`` (17, area share of the occupation
  over the national share; 1.0 is average): ``oews_geo`` only, and null on its national rows.
- ``hourly_*_wage`` (03, 06-10), USD per hour; ``annual_*_wage`` (04, 11-15), USD per year:
  BLS's unrounded hourly x 2,080 rounded to $10 where an hourly wage exists (so up to about $15 off
  the published hourly x 2,080; keep both units), else reported directly (series footnote 2).
- ``hourly_wages_top_coded`` / ``annual_wages_top_coded``: some measure of that unit in the row
  carries observation footnote 5, and the null ones are those cells. BLS words footnote 5 as
  ">= $115.00 per hour or $239,200 per year" (2025), but that is its wording, not a fill value:
  published, unflagged wages go well above it (up to $467.53/h). Never null.
- ``dd_extracted_at`` / ``dd_src_modified_at``: the latest lineage of the row's observations in
  ``oe.data.1.AllData``.

A null measure is always "BLS published no number" (never imputed): both employment columns null
is "not released" (footnote 8), all wages null and no flag is wages not released (8), all twelve
wages null with both flags true (``mean_wage_rse_pct`` still published) is a wholly top-coded
distribution (5), every ``hourly_*`` or every ``annual_*`` null is a wage reported in only the
other unit (footnote 4).
"""
_KEYS: Final[Mapping[OewsTable, tuple[str, str, str]]] = {
    "oews_national": ("year", "industry_code", "occupation_code"),
    "oews_geo": ("year", "geo_area", "occupation_code"),
}
"""The key of each table (see ``OEWS_SCHEMAS``): the order ``build_oews`` sorts by, and what
``write_oews`` checks is unique before it writes. DuckLake cannot enforce UNIQUE. A mapping
table with a duplicate key fans the left joins out, and so does an industry with two
``sector_code``s in ``oe.series``; the reconciliation sees the extra measure cells, but not a
fanned row whose measures are all null, and it cannot say which key."""
_SERIES_ID: Final[Mapping[str, nw.Expr]] = {
    "areatype_code": nw.col("series_id").str.slice(3, 1),
    "area_code": nw.col("series_id").str.slice(4, 7),
    "industry_code": nw.col("series_id").str.slice(11, 6),
    "occupation_code": nw.col("series_id").str.slice(17, 6),
    "datatype_code": nw.col("series_id").str.slice(23, 2),
}
"""The codes in an observation's ``series_id``: ``OEU`` + areatype (1) + area (7) + industry (6) +
occupation (6) + datatype (2), 25 chars (``docs/oews-program.md``), so no join to ``oe.series`` is
needed to know an observation's key. Declared once: ``_SERIES`` filters on these and
``build_oews`` keys on them."""
_SERIES: Final[Mapping[OewsTable, tuple[nw.Expr, tuple[str, ...]]]] = {
    "oews_national": (
        _SERIES_ID["areatype_code"] == "N",
        ("industry_code", "occupation_code"),
    ),
    "oews_geo": (
        _SERIES_ID["industry_code"] == "000000",
        ("areatype_code", "area_code", "occupation_code"),
    ),
}
"""The observations of ``oe.data.1.AllData`` that feed each table, by its own ``series_id``
(national: areatype ``N``, every industry; geo: cross-industry, every area), and the
``_SERIES_ID`` codes that key its pivot. ``build_oews`` pivots exactly these observations and
``write_oews`` counts their published values, so both read the same ones. ``sector_code`` is no
pivot key: ``build_oews`` labels it on afterwards, like the names."""


def build_oews(con: duckdb.DuckDBPyConnection, table: OewsTable) -> LakeFrame:
    """The rows of ``lake.bls.data.<table>`` from ``bls.raw``, as a lazy frame over DuckDB.

    One row per key (see ``OEWS_SCHEMAS``) that has at least one observation, each measure the
    ``value`` of the key's observation of that datatype (null where BLS published none). The key
    and datatype come out of each observation's ``series_id``, so ``oe.data.1.AllData`` is
    pivoted without joining the 6M-row ``oe.series``, which supplies only the national
    ``sector_code`` (a 444-row distinct, joined after the pivot). Nothing runs: only the catalog
    is read.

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
    top_coded: nw.Expr = (  # observation footnote 5: top-coded, so BLS published no value
        nw.col("footnote_codes").str.contains("5", literal=True).fill_null(value=False)
    )
    wide: LakeFrame = (
        scan_raw(con, "oe.data.1.AllData")
        .filter(where)
        .select("year", "value", "footnote_codes", EXTRACTED_AT, SRC_MODIFIED_AT, **_SERIES_ID)
        .group_by("year", *keys)
        .agg(
            *(  # a key has at most one value per datatype: max picks it, or null if there is none
                nw.when(nw.col("datatype_code") == code).then(nw.col("value")).max().alias(column)
                for code, column in _MEASURES.items()
                if column in schema
            ),
            *(  # hourly: 03, 06-10; annual: 04, 11-15. Derived from _MEASURES, so a renamed or
                # added wage cannot leave its flag behind
                (
                    top_coded
                    & nw.col("datatype_code").is_in(
                        [c for c, m in _MEASURES.items() if m.startswith(f"{unit}_")]
                    )
                )
                .any()
                .alias(f"{unit}_wages_top_coded")
                for unit in ("hourly", "annual")
            ),
            nw.col(EXTRACTED_AT, SRC_MODIFIED_AT).max(),
        )
    )
    labelled: LakeFrame
    match table:
        case "oews_national":
            labelled = (
                wide.join(  # 444 rows; an industry with two sectors fans out, which the dupes
                    # check in write_oews names
                    scan_raw(con, "oe.series")
                    .filter(nw.col("areatype_code") == "N")
                    .select("industry_code", "sector_code")
                    .unique(),
                    on="industry_code",
                    how="left",
                )
                .join(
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
            )
        case "oews_geo":
            # A metro's area_code is 00 + its 5-digit CBSA; a nonmetro's starts with its state
            # FIPS, and no FIPS is 00. (The area name is no rule: 3900002 is "North Northeastern
            # Ohio nonmetropolitan area (noncontiguous)".)
            labelled = (
                wide.join(  # on both: an area whose series disagree on its areatype gets no name
                    scan_raw(con, "oe.area").select("areatype_code", "area_code", "area_name"),
                    on=["areatype_code", "area_code"],
                    how="left",
                )
                .with_columns(  # no otherwise: an unknown areatype stays null, which V2 refuses
                    geo_type=nw.when(nw.col("areatype_code") == "N")
                    .then(nw.lit("national"))
                    .when(nw.col("areatype_code") == "S")
                    .then(nw.lit("state"))
                    .when(nw.col("areatype_code") == "M", nw.col("area_code").str.starts_with("00"))
                    .then(nw.lit("metro"))
                    .when(nw.col("areatype_code") == "M")
                    .then(nw.lit("nonmetro"))
                )
                .rename({"area_code": "geo_area", "area_name": "geo_name"})
            )
    return check_schema(
        labelled.join(
            scan_raw(con, "oe.occupation").select(
                "occupation_code",
                "occupation_name",
                nw.col("display_level").alias("occupation_level"),
            ),
            on="occupation_code",
            how="left",
        )
        .with_columns(nw.col("employment").cast(nw.Int64()))  # a whole number of jobs
        .select(schema.names())
        .sort(*_KEYS[table]),
        schema,
        f"build_oews({table!r})",
    )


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


def write_oews(con: duckdb.DuckDBPyConnection, table: OewsTable, lf: LakeFrame) -> None:
    """Replace the years ``lf`` holds in ``lake.bls.data.<table>`` with its rows.

    ``lf`` is run once into a temp table, outside the lake transaction (DuckDB lets a transaction
    write to one attached database only). Nothing reaches the lake unless the lake table and the
    stage are exactly ``OEWS_SCHEMAS[table]``, the stage is unique on its key (DuckLake has no
    UNIQUE, and a duplicate key in a mapping table fans the label joins out) and, per year, holds
    as many non-null measure cells as ``bls.raw`` holds non-null values for the table's series
    (the pivot merged or dropped nothing). That raw-side count reads ``oe.data.1.AllData`` alone,
    filtered on its ``series_id`` by ``_SERIES`` exactly as the build is, with no join, so it
    stays an independent recount of the pivot for a fraction of its cost. One transaction then
    deletes the staged years and inserts the stage: readers see one snapshot, re-runs are
    idempotent, other years stay, and any failure keeps the previous rows.

    Parameters
    ----------
    con
        A connection from ``open_lake(mode="write")``.
    table
        The table to write.
    lf
        Its rows, on ``con``: ``build_oews(con, table)``, or a frame that keeps every value it
        pivoted (the reconciliation counts them against ``bls.raw``).

    Raises
    ------
    ValueError
        The lake table, ``lf`` or the stage has drifted from ``OEWS_SCHEMAS[table]``; a key is
        repeated (the message names up to five); ``bls.raw`` holds no observations of the table's
        series; or a year's staged measure cells do not reconcile with ``bls.raw`` (the message
        has both counts).
    duckdb.Error
        ``ConstraintException`` for a null in a NOT NULL column (a code missing from its mapping
        table, an unknown areatype), ``CatalogException`` when V2 is not applied, or a failure to
        write because the lake is attached read-only.
    """
    target: str = f"lake.{BLS_DATA}.{table}"
    expected: nw.Schema = OEWS_SCHEMAS[table]
    scan_data(con, table)  # the lake table is exactly `expected` too (so V2 is applied): first
    con.register(
        "oews_build", check_schema(lf, expected, f"the frame to write to {target}").to_native()
    )
    try:
        con.execute("create or replace temp table oews_stage as from oews_build")
        stage: LakeFrame = scan(con, "oews_stage", expected)
        dupes: list[tuple[object, ...]] = collect(  # (key..., rows) of up to five repeated keys
            stage.group_by(*_KEYS[table])
            .agg(nw.len().alias("rows"))
            .filter(nw.col("rows") > 1)
            .head(5)
        ).rows()
        if dupes:
            raise ValueError(
                f"{target}: repeated keys {_KEYS[table]} + rows {dupes!r}: "
                "a mapping table has a duplicate key (or an industry with two sector_codes in "
                "oe.series)"
            )
        measures: list[str] = [m for m in OEWS_MEASURES if m in expected]
        where, _ = _SERIES[table]
        staged: list[tuple[object, ...]] = collect(  # (year, non-null measure cells)
            stage.group_by("year")
            .agg(nw.sum_horizontal(nw.col(measures).count()).alias("values"))
            .sort("year")
        ).rows()
        published: list[tuple[object, ...]] = collect(  # (year, non-null values of its series)
            scan_raw(con, "oe.data.1.AllData")
            .filter(where)
            .group_by("year")
            .agg(nw.col("value").count().alias("values"))
            .sort("year")
        ).rows()
        if not published:
            raise ValueError(f"{target}: bls.raw holds no observations of its series")
        if staged != published:
            raise ValueError(
                f"{target}: staged (year, measure values) {staged!r}, but bls.raw "
                f"published (year, values) {published!r} for its series: the pivot lost "
                "values (two observations of one key and datatype, or a datatype not in _MEASURES)"
            )
        con.begin()
        try:  # target is lake.bls.data + an OewsTable literal, never outside input
            con.execute(f"delete from {target} where year in (select year from oews_stage)")  # noqa: S608
            con.execute(f"insert into {target} by name from oews_stage")
        except BaseException:
            con.rollback()
            raise
        con.commit()
    finally:
        con.execute("drop table if exists oews_stage")
        con.unregister("oews_build")
