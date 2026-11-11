"""The tables of ``lake.data.bls.oews``: schemas, the lazy build, the checks and the write.

``national`` is one row per year x industry x occupation for the nation, ``geo`` one per
year x area x occupation, cross-industry. Both are built from the yearly all-data workbooks
(``lake.raw.bls.oews.oesm<YY>all``, May 2011 on), one year at a time: ``time.series`` holds the
current release only, and its codes are what the workbook's are translated to, so a year reads the
same whichever BLS file it came from. What each column means:
``docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md``; why the tables look this way:
``docs/knowledge-base/bls/oews/clean_tables.md``.
"""

import re
from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, collect, scan
from dd_scrape.bls import LINEAGE_SCHEMA, OE, bls_table, file_schema, oews
from duckdata import EFFECTIVE_DATE, LINEAGE, table, tables, transaction


class Table(NamedTuple):
    """A lake table as ``scan`` takes it: ``scan(con, *table)`` opens it lazily, schema verified."""

    name: str
    """Qualified: ``lake.raw.bls.oews.series``, ``lake.data.bls.oews.geo``."""
    schema: nw.Schema
    """Exact, order included."""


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
"""A ``time.series`` OEWS file ``dd-scrape bls fetch`` lands by default, one ``lake.raw.bls.oews``
table each: the current release, which ``dd-clean bls describe`` verifies and no build reads (the
builds read the all-data workbooks, see ``oews_years``). ``oe.data.0.Current`` is not one: it is a
subset of ``oe.data.1.AllData``."""
type OewsTable = Literal["oews.national", "oews.geo"]
"""A table of ``lake.data.bls.oews``, as ``dd-clean bls build`` names it: ``<dataset>.<table>``."""
type GeoType = Literal["national", "state", "metro", "metro_division", "nonmetro"]
"""What kind of area an ``oews.geo`` row is for. ``state`` includes DC and the three territories;
``metro_division`` exists through May 2017 only."""
OEWS_FILES: Final[Mapping[OewsFile, Table]] = {
    name: Table(
        bls_table(name),
        nw.Schema(
            {  # the file's dd_scrape schema, then the lineage columns
                **nw.Schema.from_polars(file_schema(OE, name)),
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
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
"""Every ``OewsFile``, in fetch order -> its ``lake.raw.bls.oews`` table."""
_HOURLY_WAGES: Final[Mapping[str, str]] = {
    "hourly_mean_wage": "h_mean",
    "hourly_p10_wage": "h_pct10",
    "hourly_p25_wage": "h_pct25",
    "hourly_median_wage": "h_median",
    "hourly_p75_wage": "h_pct75",
    "hourly_p90_wage": "h_pct90",
}
"""Hourly wage column -> its workbook column: what ``hourly_wages_top_coded`` covers."""
_ANNUAL_WAGES: Final[Mapping[str, str]] = {
    "annual_mean_wage": "a_mean",
    "annual_p10_wage": "a_pct10",
    "annual_p25_wage": "a_pct25",
    "annual_median_wage": "a_median",
    "annual_p75_wage": "a_pct75",
    "annual_p90_wage": "a_pct90",
}
"""Annual wage column -> its workbook column: what ``annual_wages_top_coded`` covers."""
OEWS_MEASURES: Final[Mapping[str, str]] = {
    "employment": "tot_emp",
    "employment_rse_pct": "emp_prse",
    **_HOURLY_WAGES,
    **_ANNUAL_WAGES,
    "mean_wage_rse_pct": "mean_prse",
    "employment_per_1000_jobs": "jobs_1000",  # these two are relative to an area: oews.geo only
    "location_quotient": "loc_quotient",
}
"""Measure column -> the all-data workbook column it is read from. The only nullable columns: null
is "BLS published no number". A table holds the measures its schema names. ``pct_total`` and
``pct_rpt`` have no column: they stay in ``raw.bls.oews``."""
_UNPUBLISHED: Final = ("*", "**", "#")
"""What a workbook measure cell holds instead of a number: ``*`` wage not available, ``**``
employment not available, ``#`` top-coded. All three become null; ``#`` also sets a flag. Any
other text fails the build's cast."""
_WAGES: Final[Mapping[str, nw.dtypes.DType]] = {
    **dict.fromkeys([*_HOURLY_WAGES, *_ANNUAL_WAGES, "mean_wage_rse_pct"], nw.Float64()),
    "hourly_wages_top_coded": nw.Boolean(),
    "annual_wages_top_coded": nw.Boolean(),
}
"""The wage and top-code columns both tables hold, just before their lineage."""
OEWS_TABLES: Final[Mapping[OewsTable, Table]] = {
    "oews.national": Table(
        table("data", "bls.oews", "national"),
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
                **_WAGES,
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    ),
    "oews.geo": Table(
        table("data", "bls.oews", "geo"),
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
                **_WAGES,
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    ),
}
"""Every ``OewsTable``, in build order -> its ``lake.data.bls.oews`` table, which
``incubator/V7__data_bls_oews.sql`` must also declare (NOT NULL on all but the measures)."""
_KEYS: Final[Mapping[OewsTable, tuple[str, ...]]] = {
    "oews.national": ("year", "industry_code", "occupation_code"),
    "oews.geo": ("year", "geo_area", "occupation_code"),
}
"""The unique key of each table: its build groups and sorts by it and, DuckLake having no UNIQUE,
``oews_checks`` asserts it."""
_SECTORS: Final[Mapping[str, str]] = {
    **{
        f"{naics2:02}": f"{first:02}--{last + 1:02}"
        for first, last in (
            (0, 0),  # cross-industry: 000000 and 000001
            *((n, n) for n in (11, 21, 22, 23, 42, 51, 52, 53, 54, 55, 56, 61, 62, 71, 72, 81)),
            (31, 33),
            (44, 45),
            (48, 49),
        )
        for naics2 in range(first, last + 1)
    },
    "99": "99-100",  # government, an OEWS designation
}
"""First two characters of a workbook ``naics`` -> its sector as ``time.series`` codes it: a
half-open range of 2-digit NAICS (``31--34`` is 31, 32 and 33). Also how a sector row itself
(``31-33``, ``11``, ``99``) gets its ``industry_code``. NAICS has had these sectors since 1997."""
_OWNERSHIP_SPLITS: Final[Mapping[str, str]] = {
    "2": ", State Government Owned",
    "3": ", Local Government Owned",
    "5": ", Privately Owned",
}
"""``own_code`` of an ownership split of education (611) or hospitals (622) -> what its
``industry_name`` ends with. The code is also the last character of the split's
``industry_code``."""
_GEO_TYPES: Final[Mapping[str, GeoType]] = {
    "1": "national",
    "2": "state",
    "3": "state",  # a territory: Guam, Puerto Rico, the Virgin Islands
    "4": "metro",
    "5": "metro_division",  # through May 2017
    "6": "nonmetro",
}
"""Workbook ``area_type`` -> ``geo_type``."""
_OCCUPATION_LEVELS: Final[Mapping[str, int]] = {
    "total": 0,
    "major": 0,
    "minor": 1,
    "broad": 2,
    "detail": 3,  # 2012 to 2015
    "detailed": 3,
}
"""Workbook ``o_group`` -> ``occupation_level``."""
_MISSING_TITLES: Final[Mapping[int, Mapping[str, str]]] = {
    2011: {"491100": "Postal Service (federal government)"},  # as the 2012 workbook titles it
    2012: {"722511": "Full-Service Restaurants"},  # as the 2013 workbook titles it
}
"""year -> ``naics`` -> ``naics_title``, for the two industries a workbook left untitled on every
row."""


def oews_years(con: duckdb.DuckDBPyConnection) -> list[int]:
    """The years ``raw.bls.oews`` holds an all-data workbook for, ascending: what can be built.

    One ``lake.raw.bls.oews.oesm<YY>all`` table each (May 2011 on). ``ValueError`` if there is
    none, ``duckdb.CatalogException`` if the lake is not migrated.
    """
    years: list[int] = [
        2000 + int(name[4:6])
        for name in tables(con, "raw", "bls.oews")
        if re.fullmatch(r"oesm[0-9]{2}all", name)
    ]
    if not years:
        raise ValueError(
            "nothing to build: raw.bls.oews holds no oesm<YY>all table (dd-scrape bls fetch)"
        )
    return years


def _rows(con: duckdb.DuckDBPyConnection, table: OewsTable, year: int) -> LakeFrame:
    """The rows of ``year``'s workbook that ``table`` is built from, decoded but not yet merged.

    Every column of ``table``'s schema but ``sector_name``, one row per workbook row: the nation's
    for ``oews.national``, the cross-industry ones (``naics`` ``000000``) of every area for
    ``oews.geo``. A code the rules below do not know is left null, never guessed, for
    ``labels_found`` to report; a measure cell that is neither a number nor one of
    ``_UNPUBLISHED`` fails the cast when the frame is run.
    """
    name: str = f"oe.oesm{year % 100:02}all"
    naics: nw.Expr = nw.col("naics")
    own: nw.Expr = nw.col("own_code")
    area: nw.Expr = nw.col("area")
    geo_type: nw.Expr = nw.col("area_type").replace_strict(
        _GEO_TYPES, default=None, return_dtype=nw.String()
    )
    sector: nw.Expr = naics.str.slice(0, 2).replace_strict(
        _SECTORS, default=None, return_dtype=nw.String()
    )
    # 611 and 622 are published for all owners (own_code 235) and again per owner
    split: nw.Expr = (
        (naics.str.starts_with("611") | naics.str.starts_with("622"))
        & (naics.str.len_chars() == 6)
        & own.is_in(list(_OWNERSHIP_SPLITS))
    )
    title: nw.Expr = (
        nw.coalesce(
            "naics_title",
            naics.replace_strict(_MISSING_TITLES[year], default=None, return_dtype=nw.String()),
        )
        if year in _MISSING_TITLES
        else nw.col("naics_title")
    )
    level: nw.Expr = nw.col("o_group").replace_strict(
        _OCCUPATION_LEVELS, default=None, return_dtype=nw.Int8()
    )
    cells: Mapping[OewsTable, Mapping[str, nw.Expr]] = {
        "oews.national": {
            # as time.series codes an industry: a sector as its range, an ownership split with
            # its owner as the last character (611000 owned by a state is 611002)
            "industry_code": nw.when(naics.str.len_chars() < 6)
            .then(sector)
            .when(split)
            .then(nw.concat_str(naics.str.slice(0, 5), own))
            .otherwise(naics),
            # through 2015 a split's title names its owner already (", State government owned",
            # once " - Privately owned"); after it is the industry's, the same for every owner
            "industry_name": nw.when(split)
            .then(
                nw.concat_str(
                    title.str.replace_all(r"(,| -) \w+( government)? owned$", ""),
                    own.replace_strict(_OWNERSHIP_SPLITS, default=None, return_dtype=nw.String()),
                )
            )
            .otherwise(title),
            # the display_level of time.series: cross-industry, its ownership halves, the sectors
            # and the three governments, then 3-, 4- and 5/6-digit NAICS; a split sits one below
            # its industry, and an OEWS combination of 4-digit industries (3250A1) is a 4
            "industry_level": nw.when(naics == "000000")
            .then(0)
            .when(naics.is_in(["000001", "999001"]))
            .then(1)
            .when((naics.str.len_chars() < 6) | naics.is_in(["999101", "999201", "999301"]))
            .then(2)
            .when(naics.str.ends_with("000"))
            .then(3 + split.cast(nw.Int8()))
            .when(naics.str.ends_with("00") | naics.str.contains("[A-Z]"))
            .then(4 + split.cast(nw.Int8()))
            .otherwise(5)
            .cast(nw.Int8()),
            "sector_code": sector,
        },
        "oews.geo": {
            "geo_type": geo_type,
            # the 7 characters of a time.series area_code: a state is its FIPS + 00000, a metro
            # or division 00 + its 5-digit code, a nonmetro area as written. No otherwise: an
            # unknown area_type stays null
            "geo_area": nw.when(geo_type == "national")
            .then(nw.lit("0000000"))
            .when(geo_type == "state")
            .then(nw.concat_str(area, nw.lit("00000")))
            .when(geo_type.is_in(["metro", "metro_division"]))
            .then(nw.concat_str(nw.lit("00"), area))
            .when(geo_type == "nonmetro")
            .then(area),
            "geo_name": nw.col("area_title"),
        },
    }
    return (
        scan(
            con,
            bls_table(name),
            nw.Schema(
                {  # the workbook's dd_scrape schema, then the lineage columns
                    **nw.Schema.from_polars(oews.file_schema(name)),
                    **nw.Schema.from_polars(LINEAGE_SCHEMA),
                }
            ),
        )
        .filter(nw.col("area_type") == "1" if table == "oews.national" else naics == "000000")
        .select(
            *LINEAGE,
            year=nw.lit(year, nw.Int16()),
            **cells[table],
            occupation_code=nw.col("occ_code").str.replace_all("-", "", literal=True),
            occupation_name=nw.col("occ_title"),
            # the 2011 workbook marks only its total and major rows: the rest are all detailed
            occupation_level=level.fill_null(3) if year == 2011 else level,
            hourly_wages_top_coded=nw.any_horizontal(
                *(nw.col(c) == "#" for c in _HOURLY_WAGES.values()), ignore_nulls=True
            ),
            annual_wages_top_coded=nw.any_horizontal(
                *(nw.col(c) == "#" for c in _ANNUAL_WAGES.values()), ignore_nulls=True
            ),
            **{
                measure: nw.when(~nw.col(raw).is_in(_UNPUBLISHED))
                .then(nw.col(raw))
                .cast(nw.Float64())
                for measure, raw in OEWS_MEASURES.items()
            },
        )
    )


def build_oews(con: duckdb.DuckDBPyConnection, table: OewsTable, year: int) -> LakeFrame:
    """The rows of ``table`` for ``year``, lazily: its workbook rows decoded, one per key.

    From May 2017 a workbook repeats a row under each group it belongs to (an occupation that is
    a ``broad`` group and its only ``detailed`` one, an industry that is both ``3-digit`` and
    ``4-digit``); the repeats share a key and are merged, the detailed level winning. ``max``
    merges them and ``rows_reconcile`` holds it to that: two different values under one key fail
    the check, they are not picked from. The lineage columns are merged by ``max`` too; a
    workbook stamps every row alike, so that is each row's own. A sector's name is its own row's,
    left-joined: a sector without one keeps a null, which ``labels_found`` reports.
    """
    key: tuple[str, ...] = _KEYS[table]
    flags: list[str] = ["hourly_wages_top_coded", "annual_wages_top_coded"]
    rows: LakeFrame = _rows(con, table, year)
    merged: LakeFrame = (
        rows.group_by(*key)
        .agg(
            nw.col(flags).any(),
            nw.col([c for c in rows.collect_schema() if c not in {*key, *flags}]).max(),
        )
        .with_columns(nw.col("employment").cast(nw.Int64()))  # a whole number of jobs
    )
    if table == "oews.national":
        merged = merged.join(
            rows.filter(  # the cross-industry row and the 20 sector rows
                (nw.col("industry_level") == 0) | (nw.col("industry_code") == nw.col("sector_code"))
            )
            .select("sector_code", sector_name=nw.col("industry_name"))
            .unique(),
            on="sector_code",
            how="left",
        )
    return merged.select(OEWS_TABLES[table].schema.names()).sort(*key)


def oews_checks(
    con: duckdb.DuckDBPyConnection, table: OewsTable, year: int, built: LakeFrame
) -> None:
    """Assert the invariants ``built`` must hold to be written as ``year`` of ``table``.

    ``AssertionError`` names the first invariant broken (``unique_key``, ``labels_found``,
    ``effective_matches_period``, ``rows_reconcile``) with up to five offending rows. Hand in a
    staged build, as ``write_oews`` does: over the lazy pipeline every query re-runs it.
    ``effective_matches_period`` holds ``dd_effective_date`` to April 1 of the year after the
    row's, whatever stamped the workbook. ``rows_reconcile`` guards the merge (two
    workbook rows of one key that differ in a name or a value, where a null differs from nothing)
    and the caller (a frame that is not ``build_oews(con, table, year)``: filtered, or another
    year's). Being ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, schema = OEWS_TABLES[table]
    key: tuple[str, ...] = _KEYS[table]
    required: list[str] = [c for c in schema if c not in OEWS_MEASURES]

    duplicated: pl.DataFrame = collect(
        built.group_by(*key).agg(rows=nw.len()).filter(nw.col("rows") > 1).head(5)
    )
    assert duplicated.is_empty(), (  # noqa: S101
        f"{target} failed check unique_key: one row per {key} (a sector with two titles "
        f"repeats rows). Offending rows (up to 5):\n{duplicated.write_ndjson()}"
    )

    unlabelled: pl.DataFrame = collect(
        built.filter(nw.any_horizontal(nw.col(*required).is_null(), ignore_nulls=False))
        .select(required)
        .head(5)
    )
    assert unlabelled.is_empty(), (  # noqa: S101
        f"{target} failed check labels_found: only measures are null (an untitled code, a "
        "sector without a row of its own, or an area_type, o_group or NAICS sector the build "
        f"does not know leaves a label null). Offending rows (up to 5):\n"
        f"{unlabelled.write_ndjson()}"
    )

    effective: nw.Expr = nw.col(EFFECTIVE_DATE)
    misdated: pl.DataFrame = collect(
        built.filter(
            (effective.dt.day() != 1)
            | (effective.dt.year() != nw.col("year").cast(nw.Int32()) + 1)
            | (effective.dt.month() != 4)
        )
        .select(*key, EFFECTIVE_DATE)
        .head(5)
    )
    assert misdated.is_empty(), (  # noqa: S101
        f"{target} failed check effective_matches_period: {EFFECTIVE_DATE} is April 1 of the "
        "year after the row's (May of a year is scheduled for release the next April). "
        f"Offending rows (up to 5):\n{misdated.write_ndjson()}"
    )

    rows: LakeFrame = _rows(con, table, year)
    same: list[str] = [  # what a key's rows must agree on: every name and value
        c for c in rows.collect_schema() if c in OEWS_MEASURES or c.endswith(("_name", "_type"))
    ]
    published: LakeFrame = rows.group_by(*key).agg(
        *(nw.col(c).min().alias(f"{c}_lo") for c in same),
        *(nw.col(c).max().alias(f"{c}_hi") for c in same),
    )
    unreconciled: pl.DataFrame = collect(
        nw.concat(
            [
                published.filter(
                    nw.any_horizontal(
                        *(nw.col(f"{c}_lo") != nw.col(f"{c}_hi") for c in same), ignore_nulls=True
                    )
                ).select(*key, problem=nw.lit("its rows in raw.bls.oews differ")),
                published.join(built, on=list(key), how="anti").select(
                    *key, problem=nw.lit("in raw.bls.oews, not built")
                ),
                built.join(published, on=list(key), how="anti").select(
                    *key, problem=nw.lit("built, not in raw.bls.oews")
                ),
            ]
        )
        .sort("problem", *key)
        .head(5)
    )
    assert unreconciled.is_empty(), (  # noqa: S101
        f"{target} failed check rows_reconcile: {year} holds one row per key of its workbook in "
        "raw.bls.oews, whose rows agree on every name and value (two rows of a key that differ, "
        f"or a frame that is not this year's build). Offending rows (up to 5):\n"
        f"{unreconciled.write_ndjson()}"
    )


def write_oews(
    con: duckdb.DuckDBPyConnection, table: OewsTable, year: int, built: LakeFrame
) -> None:
    """Stage ``built`` once, check the stage, then replace ``year`` in ``lake.data.bls.<table>``.

    All in one transaction: other years stay, re-runs are idempotent, and a failure keeps the
    previous rows and leaves no stage behind. One year at a time is what bounds the stage (one
    workbook, at most 260k rows) and lets a year BLS re-posted be rebuilt alone.
    ``AssertionError`` is a failed ``oews_checks`` invariant, ``ValueError`` a drifted schema or an
    empty build.
    """
    target, schema = OEWS_TABLES[table]
    staged: str = f"{table.replace('.', '_')}_stage"  # a temp table name cannot hold a dot
    scan(con, target, schema)  # the migration is applied and agrees with schema: before any work
    # A temp table is the one thing DuckDB lets a transaction write beside the lake, and a
    # rollback drops it and the registered build with the rows.
    with transaction(con):  # both names come from an OewsTable literal, never input
        con.register("oews_built", built.to_native())
        con.execute(f"create temp table {staged} as from oews_built")
        stage: LakeFrame = scan(con, staged, schema)
        if collect(stage.head(1)).is_empty():
            raise ValueError(
                f"{target}: nothing to write, raw.bls.oews holds no row of {year} for it"
            )
        oews_checks(con, table, year, stage)
        con.execute(f"delete from {target} where year = ?", [year])  # noqa: S608
        con.execute(f"insert into {target} by name from {staged}")
        con.execute(f"drop table {staged}")
        con.unregister("oews_built")
