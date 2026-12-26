"""The workbook tables of ``lake.data.bls.oews``: schemas, the lazy polars builds, checks, writes.

One table per question an analyst asks, so that a query over one table cannot double count across
geographies or ownerships. Seven are built from the yearly all-data workbooks
(``lake.raw.bls.oews.oesm<YY>all``, May 2011 on), one year at a time: ``national_occupation``,
``national_industry`` and ``national_ownership`` split the nation's rows, ``state``, ``metro``,
``metro_division`` and ``nonmetro`` the rows of every other area. The eighth, ``series``, is the
current ``time.series`` release (``dd_clean.bls._oews_series``), which reuses ``_METHODOLOGY_CODE``,
the two ownership maps and ``OEWS_FILES`` from here. The design:
``docs/knowledge-base/bls/oews/clean_tables.md``; the columns:
``incubator/V10__data_bls_oews_by_question.sql``.

DuckDB is only the lake's IO (``dd_clean._polars``): every rule here is a polars expression over a
``pl.LazyFrame``. A code a rule does not know is left null, never guessed, and ``labels_found``
then refuses the build.
"""

import re
from collections.abc import Mapping
from typing import Final, Literal, NamedTuple, get_args

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, Columns, Table, landed, verified
from dd_clean._polars import read, refuse, replace, unique_key
from dd_scrape.bls import bls_table, oews
from duckdata import EFFECTIVE_DATE, LINEAGE, tables
from duckdata.registry import table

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
"""In landing order, less ``oe.data.0.Current``: it is a subset of the last."""
type OewsYearTable = Literal[
    "oews.national_occupation",
    "oews.national_industry",
    "oews.national_ownership",
    "oews.state",
    "oews.metro",
    "oews.metro_division",
    "oews.nonmetro",
]
type MethodologyCode = Literal["D11", "D12", "D16", "D17", "D19", "M21", "M22", "M25"]
"""Only years that share one compare: see ``methodology_and_comparability.md`` in the OEWS docs."""
type Ownership = Literal["private", "government", "federal", "state", "local"]
"""``government`` is ``federal`` + ``state`` + ``local``: a sum over all five double counts."""


class Vintage(NamedTuple):
    """How one May was estimated and which areas it was published for."""

    methodology_code: MethodologyCode
    area_vintage: int
    """The first May the year's metropolitan and nonmetropolitan area definitions applied."""


OEWS_FILES: Final[Mapping[OewsFile, Table]] = {
    name: landed(bls_table("bls.oews", name), oews.schema(name))
    for name in get_args(OewsFile.__value__)
}
OEWS_VINTAGES: Final[Mapping[int, Vintage]] = {
    2011: Vintage("D11", 2011),
    2012: Vintage("D12", 2011),
    2013: Vintage("D12", 2011),
    2014: Vintage("D12", 2011),
    2015: Vintage("D12", 2015),
    2016: Vintage("D16", 2015),
    2017: Vintage("D17", 2015),
    2018: Vintage("D17", 2018),
    2019: Vintage("D19", 2018),
    2020: Vintage("D19", 2018),
    2021: Vintage("M21", 2018),
    2022: Vintage("M22", 2018),
    2023: Vintage("M22", 2018),
    2024: Vintage("M22", 2024),
    2025: Vintage("M25", 2024),
}
"""Add a year once a person has read its release notes: until then ``labels_found`` refuses it."""
DIVISIONS_THROUGH: Final = 2017
"""The last May BLS published metropolitan divisions (workbook ``area_type`` ``5``) for."""
_HOURLY_WAGES: Final[Mapping[str, str]] = {
    "hourly_mean_wage": "h_mean",
    "hourly_p10_wage": "h_pct10",
    "hourly_p25_wage": "h_pct25",
    "hourly_median_wage": "h_median",
    "hourly_p75_wage": "h_pct75",
    "hourly_p90_wage": "h_pct90",
}
_ANNUAL_WAGES: Final[Mapping[str, str]] = {
    "annual_mean_wage": "a_mean",
    "annual_p10_wage": "a_pct10",
    "annual_p25_wage": "a_pct25",
    "annual_median_wage": "a_median",
    "annual_p75_wage": "a_pct75",
    "annual_p90_wage": "a_pct90",
}
OEWS_MEASURES: Final[Mapping[str, str]] = {
    "employment": "tot_emp",
    "employment_rse_pct": "emp_prse",
    "pct_of_industry_employment": "pct_total",  # the two national tables with an industry
    "employment_per_1000_jobs": "jobs_1000",  # these two are relative to an area: the area tables
    "location_quotient": "loc_quotient",
    **_HOURLY_WAGES,
    **_ANNUAL_WAGES,
    "mean_wage_rse_pct": "mean_prse",
}
"""The only nullable columns of the workbook tables: null is "BLS published no number"."""
_TOP_CODED: Final[Mapping[str, Mapping[str, str]]] = {
    "hourly_wages_top_coded": _HOURLY_WAGES,
    "annual_wages_top_coded": _ANNUAL_WAGES,
}
"""A null wage does not say whether it is the highest or was withheld: these flags do."""
_CROSS_INDUSTRY_OWNERS: Final[Mapping[str, Ownership]] = {
    "000001": "private",
    "999001": "government",
    "999101": "federal",  # with the Postal Service
    "999201": "state",  # with state schools and hospitals
    "999301": "local",
}
"""BLS codes an owner's slice of all industries as an industry, in ``time.series`` too."""
_SPLIT_OWNERS: Final[Mapping[str, Ownership]] = {"2": "state", "3": "local", "5": "private"}
"""Of 611 (education) and 622 (hospitals) only: elsewhere ``own_code`` is not the owner."""
_MISSING_TITLES: Final[Mapping[int, Mapping[str, str]]] = {
    2011: {"491100": "Postal Service (federal government)"},  # as the 2012 workbook titles it
    2012: {"722511": "Full-Service Restaurants"},  # as the 2013 workbook titles it
}
"""The two industries a workbook left untitled on every row: ``labels_found`` refuses a third."""
_AREA_TYPES: Final[Mapping[OewsYearTable, tuple[str, ...]]] = {
    "oews.national_occupation": ("1",),
    "oews.national_industry": ("1",),
    "oews.national_ownership": ("1",),
    "oews.state": ("2", "3"),  # 3 is a territory: Guam, Puerto Rico, the Virgin Islands
    "oews.metro": ("4",),
    "oews.metro_division": ("5",),
    "oews.nonmetro": ("6",),
}
_OCCUPATION: Final[Columns] = {
    "occupation_code": nw.String(),
    "occupation_name": nw.String(),
    "occupation_group": nw.String(),
    "employment": nw.Int64(),
    "employment_rse_pct": nw.Float64(),
}
_WAGES: Final[Columns] = {
    **dict.fromkeys([*_HOURLY_WAGES, *_ANNUAL_WAGES, "mean_wage_rse_pct"], nw.Float64()),
    **dict.fromkeys(_TOP_CODED, nw.Boolean()),
    **LINEAGE_COLUMNS,
}
_AREA_MEASURES: Final[Columns] = {
    "employment_per_1000_jobs": nw.Float64(),
    "location_quotient": nw.Float64(),
}
_YEAR: Final[Columns] = {"year": nw.Int16(), "methodology_code": nw.String()}
OEWS_TABLES: Final[Mapping[OewsYearTable, Table]] = {
    "oews.national_occupation": Table(
        table("data", "bls.oews", "national_occupation"),
        nw.Schema({**_YEAR, **_OCCUPATION, **_WAGES}),
        ("year", "occupation_code"),
    ),
    "oews.national_industry": Table(
        table("data", "bls.oews", "national_industry"),
        nw.Schema(
            {
                **_YEAR,
                "naics_code": nw.String(),
                "industry_name": nw.String(),
                "industry_level": nw.String(),
                "sector_code": nw.String(),
                "sector_name": nw.String(),
                **_OCCUPATION,
                "pct_of_industry_employment": nw.Float64(),
                **_WAGES,
            }
        ),
        ("year", "naics_code", "occupation_code"),
    ),
    "oews.national_ownership": Table(
        table("data", "bls.oews", "national_ownership"),
        nw.Schema(
            {
                **_YEAR,
                "naics_code": nw.String(),
                "industry_name": nw.String(),
                "ownership": nw.String(),
                **_OCCUPATION,
                "pct_of_industry_employment": nw.Float64(),
                **_WAGES,
            }
        ),
        ("year", "naics_code", "ownership", "occupation_code"),
    ),
    "oews.state": Table(
        table("data", "bls.oews", "state"),
        nw.Schema(
            {
                **_YEAR,
                "state_fips": nw.String(),
                "state_name": nw.String(),
                **_OCCUPATION,
                **_AREA_MEASURES,
                **_WAGES,
            }
        ),
        ("year", "state_fips", "occupation_code"),
    ),
    "oews.metro": Table(
        table("data", "bls.oews", "metro"),
        nw.Schema(
            {
                **_YEAR,
                "area_vintage": nw.Int16(),
                "metro_code": nw.String(),
                "metro_name": nw.String(),
                **_OCCUPATION,
                **_AREA_MEASURES,
                **_WAGES,
            }
        ),
        ("year", "metro_code", "occupation_code"),
    ),
    "oews.metro_division": Table(
        table("data", "bls.oews", "metro_division"),
        nw.Schema(
            {
                **_YEAR,
                "area_vintage": nw.Int16(),
                "division_code": nw.String(),
                "division_name": nw.String(),
                **_OCCUPATION,
                **_AREA_MEASURES,
                **_WAGES,
            }
        ),
        ("year", "division_code", "occupation_code"),
    ),
    "oews.nonmetro": Table(
        table("data", "bls.oews", "nonmetro"),
        nw.Schema(
            {
                **_YEAR,
                "area_vintage": nw.Int16(),
                "nonmetro_code": nw.String(),
                "nonmetro_name": nw.String(),
                "state_fips": nw.String(),
                **_OCCUPATION,
                **_AREA_MEASURES,
                **_WAGES,
            }
        ),
        ("year", "nonmetro_code", "occupation_code"),
    ),
}
"""``incubator/V10__data_bls_oews_by_question.sql`` must declare the same columns."""
_METHODOLOGY_CODE: Final = pl.col("year").replace_strict(
    {year: vintage.methodology_code for year, vintage in OEWS_VINTAGES.items()},
    default=None,
    return_dtype=pl.String,
)


def _workbook(year: int) -> Table:
    """The lake table of ``year``'s all-data workbook, as ``read`` takes it."""
    name: str = f"oe.oesm{year % 100:02}all"
    return landed(bls_table("bls.oews", name), oews.schema(name))


def oews_years(con: duckdb.DuckDBPyConnection, table: OewsYearTable) -> list[int]:
    """The years ``table`` can be built for, ascending: those ``raw.bls.oews`` holds a workbook of.

    One ``lake.raw.bls.oews.oesm<YY>all`` table each (May 2011 on); ``oews.metro_division`` stops
    at ``DIVISIONS_THROUGH``. ``ValueError`` if there is none, ``duckdb.CatalogException`` if the
    lake is not migrated.
    """
    years: list[int] = [
        year
        for name in tables(con, "raw", "bls.oews")
        if re.fullmatch(r"oesm[0-9]{2}all", name)
        for year in [2000 + int(name[4:6])]
        if table != "oews.metro_division" or year <= DIVISIONS_THROUGH
    ]
    if not years:
        raise ValueError(
            f"nothing to build: raw.bls.oews holds no oesm<YY>all table for {table} "
            "(just scrape --from-scratch bls oews)"
        )
    return years


def _rows(con: duckdb.DuckDBPyConnection, table: OewsYearTable, year: int) -> pl.LazyFrame:
    """The rows of ``year``'s workbook that ``table`` is built from, decoded but not yet merged.

    Every column of ``table``'s schema, one row per workbook row (``occupation_group`` still an
    ordered ``pl.Enum``). DuckDB reads the rows of ``table``'s ``area_type`` (``_AREA_TYPES``) when
    this is called; everything else is lazy. The nation's rows (``area_type`` ``1``) go to exactly
    one national table: ``naics`` ``000000`` is ``national_occupation``, an ownership slice (one of
    ``_CROSS_INDUSTRY_OWNERS``, or a 611xxx / 622xxx industry with an ``own_code`` of
    ``_SPLIT_OWNERS``) ``national_ownership``, anything else ``national_industry``. The slice rule
    is by shape because ``own_code`` is the owner only there: elsewhere it is the industry's scope
    and drifts (``5`` for ``1235`` in 2012, null on ``999000`` in 2016). An area row is
    cross-industry (``naics`` ``000000``): any other leaves its code null. A code the rules below
    do not know is left null for ``labels_found``; a measure cell that is neither a number nor
    one of ``*``, ``**`` and ``#`` (or ``-100`` in ``mean_prse``) fails the cast when the frame is
    collected (``pl.exceptions.InvalidOperationError``).
    """
    naics: pl.Expr = pl.col("naics")
    own: pl.Expr = pl.col("own_code")
    area: pl.Expr = pl.col("area")
    title: pl.Expr = (
        pl.coalesce(
            "naics_title",
            naics.replace_strict(_MISSING_TITLES[year], default=None, return_dtype=pl.String),
        )
        if year in _MISSING_TITLES
        else pl.col("naics_title")
    )
    # 611 and 622 are published for all owners (own_code 235) and again per owner
    split: pl.Expr = (
        naics.str.contains(r"^(611|622)[0-9]{3}$") & own.is_in(list(_SPLIT_OWNERS))
    ).fill_null(value=False)
    cross: pl.Expr = naics.is_in(list(_CROSS_INDUSTRY_OWNERS)).fill_null(value=False)
    sector: pl.Expr = naics.str.contains(r"^[0-9]{2}(-[0-9]{2})?$")  # 11, 31-33, 99

    def area_code(pattern: str) -> pl.Expr:
        """``area`` where it has the shape ``pattern`` on a cross-industry row, else null."""
        return pl.when(area.str.contains(pattern) & naics.eq(pl.lit("000000"))).then(area)

    area_vintage: pl.Expr = pl.col("year").replace_strict(
        {year: vintage.area_vintage for year, vintage in OEWS_VINTAGES.items()},
        default=None,
        return_dtype=pl.Int16,
    )
    group: pl.Expr = pl.col("o_group").replace("detail", "detailed")  # 2012 to 2015 say detail
    workbook: pl.LazyFrame = read(
        con,
        _workbook(year),
        columns=[
            *("area", "area_title", "area_type", "naics", "naics_title", "own_code"),
            *("occ_code", "occ_title", "o_group"),
            *OEWS_MEASURES.values(),
            *LINEAGE,
        ],
        where=f"area_type in ({', '.join(f"'{t}'" for t in _AREA_TYPES[table])})",
    )
    # the 20 sector rows of the year, once per 2-digit NAICS they hold: 31-33 is 31, 32 and 33
    sectors: pl.LazyFrame = (
        workbook.filter(sector)
        .select(sector_code=naics, sector_name=title)
        .unique()
        .with_columns(
            naics2=pl.int_ranges(
                pl.col("sector_code").str.slice(0, 2).cast(pl.Int32),
                pl.col("sector_code").str.slice(-2).cast(pl.Int32) + 1,
            )
        )
        .explode("naics2")
        .with_columns(pl.col("naics2").cast(pl.String))
    )
    # what an industry is called when no owner is singled out: the title of its all-owner rows
    all_owners: pl.LazyFrame = (
        workbook.filter(~cross & ~split)
        .select(all_owner_naics=naics, all_owner_title=title)
        .unique()
    )
    owned_naics: pl.Expr = pl.when(split).then(naics).when(cross).then(pl.lit("000000"))
    selected: Mapping[OewsYearTable, pl.LazyFrame] = {
        "oews.national_occupation": workbook.filter(naics == "000000"),
        "oews.national_industry": workbook.filter(
            ~cross & ~split & naics.ne_missing(pl.lit("000000"))
        ).join(sectors, left_on=naics.str.slice(0, 2), right_on="naics2", how="left"),
        "oews.national_ownership": workbook.filter(cross | split).join(
            all_owners, left_on=owned_naics, right_on="all_owner_naics", how="left"
        ),
        "oews.state": workbook,
        "oews.metro": workbook,
        "oews.metro_division": workbook,
        "oews.nonmetro": workbook,
    }
    cells: Mapping[OewsYearTable, Mapping[str, pl.Expr]] = {
        "oews.national_occupation": {},
        "oews.national_industry": {
            "naics_code": naics,
            "industry_name": title,
            # by the shape of the code, which i_group (2017 on) agrees with except where one
            # industry is listed as both 3- and 4-digit; 3250A1 is an OEWS group of 4-digit ones
            "industry_level": pl.when(sector)
            .then(pl.lit("sector"))
            .when(naics.str.contains(r"^[0-9]{3}000$"))
            .then(pl.lit("naics3"))
            .when(naics.str.contains(r"^[0-9]{4}00$|^[0-9]{4}[A-Z][0-9]$"))
            .then(pl.lit("naics4"))
            .when(naics.str.contains(r"^[0-9]{5}0$"))
            .then(pl.lit("naics5"))
            .when(naics.str.contains(r"^[0-9]{6}$"))
            .then(pl.lit("naics6")),
            "sector_code": pl.col("sector_code"),
            "sector_name": pl.col("sector_name"),
        },
        "oews.national_ownership": {
            "naics_code": owned_naics,
            # through 2015 a split's own title names its owner; the all-owner one never does
            "industry_name": pl.col("all_owner_title"),
            "ownership": pl.when(split)
            .then(own.replace_strict(_SPLIT_OWNERS, default=None, return_dtype=pl.String))
            .otherwise(
                naics.replace_strict(_CROSS_INDUSTRY_OWNERS, default=None, return_dtype=pl.String)
            ),
        },
        "oews.state": {"state_fips": area_code(r"^[0-9]{2}$"), "state_name": pl.col("area_title")},
        "oews.metro": {
            "area_vintage": area_vintage,
            "metro_code": area_code(r"^[0-9]{5}$"),
            "metro_name": pl.col("area_title"),
        },
        "oews.metro_division": {
            "area_vintage": area_vintage,
            "division_code": area_code(r"^[0-9]{5}$"),
            "division_name": pl.col("area_title"),
        },
        "oews.nonmetro": {  # a nonmetro area is its state's FIPS and a serial: 3900002
            "area_vintage": area_vintage,
            "nonmetro_code": area_code(r"^[0-9]{7}$"),
            "nonmetro_name": pl.col("area_title"),
            "state_fips": area_code(r"^[0-9]{7}$").str.slice(0, 2),
        },
    }
    return (
        selected[table]
        .with_columns(year=pl.lit(year, pl.Int16))
        .select(
            "year",
            *LINEAGE,
            methodology_code=_METHODOLOGY_CODE,
            **cells[table],
            occupation_code=pl.when(pl.col("occ_code").str.contains(r"^[0-9]{2}-[0-9]{4}$")).then(
                pl.col("occ_code")
            ),
            occupation_name=pl.col("occ_title"),
            # the 2011 workbook marks only its total and major rows: the rest are all detailed
            occupation_group=(group.fill_null("detailed") if year == 2011 else group).cast(
                # in order, so that the max of a key's rows is its most detailed group
                pl.Enum(["total", "major", "minor", "broad", "detailed"]),
                strict=False,
            ),
            **{
                flag: pl.any_horizontal(pl.col(*wages.values()).eq_missing(pl.lit("#")))
                for flag, wages in _TOP_CODED.items()
            },
            # -100 is how 2011, 2012 and 2014 mark some RSEs as not published
            **{
                measure: pl.when(
                    ~pl.col(raw).is_in(["*", "**", "#", *(["-100"] if raw == "mean_prse" else [])])
                )
                .then(pl.col(raw))
                .cast(pl.Int64 if measure == "employment" else pl.Float64)  # a whole number of jobs
                for measure, raw in OEWS_MEASURES.items()
                if measure in OEWS_TABLES[table].schema
            },
        )
    )


def build_oews(con: duckdb.DuckDBPyConnection, table: OewsYearTable, year: int) -> pl.LazyFrame:
    """The rows of ``table`` for ``year``, lazily: its workbook rows decoded, one per key.

    From May 2017 a workbook repeats a row under each group it belongs to (an occupation that is
    a ``broad`` group and its only ``detailed`` one, an industry that is both ``3-digit`` and
    ``4-digit``; once, May 2022 metro 33460 43-5053, an exact copy); the repeats share a key and
    are merged, the detailed group winning. ``max`` merges them and ``rows_reconcile`` holds it to
    that: two different values under one key fail the check, they are not picked from. A number
    against an unpublished cell is not a difference: the number is kept (May 2017 999201 15-2090,
    ``**`` and 290). The lineage columns are merged by ``max`` too; a workbook stamps every row
    alike, so that is each row's own. The workbook's rows are read when this is called; the
    decoding and the merge run when the frame is collected.
    """
    key: tuple[str, ...] = OEWS_TABLES[table].key
    return (
        _rows(con, table, year)
        .group_by(key)
        .agg(pl.col(*_TOP_CODED).any(), pl.exclude(*key, *_TOP_CODED).max())
        .with_columns(pl.col("occupation_group").cast(pl.String))
        .select(OEWS_TABLES[table].schema.names())
        .sort(key)
    )


def oews_checks(
    con: duckdb.DuckDBPyConnection, table: OewsYearTable, year: int, built: pl.DataFrame
) -> None:
    """Assert the invariants ``built`` must hold to be written as ``year`` of ``table``.

    ``AssertionError`` names the first invariant broken (``unique_key``, ``labels_found``,
    ``effective_matches_period``, ``rows_reconcile``) with up to five offending rows.
    ``labels_found`` is also the guard on ``OEWS_VINTAGES``: a year past its last has no
    ``methodology_code``. ``effective_matches_period`` holds ``dd_effective_date`` to April 1 of
    the year after the row's, whatever stamped the workbook. ``rows_reconcile`` guards the merge
    (two workbook rows of one key that differ in a name, a value or a top-code flag, where a null
    value differs from nothing), the caller (a frame that is not ``build_oews(con, table, year)``:
    filtered, or another year's) and the split into tables (a workbook row whose ``area_type`` no
    table takes).
    """
    target, schema, key = OEWS_TABLES[table].name, OEWS_TABLES[table].schema, OEWS_TABLES[table].key
    required: list[str] = [c for c in schema if c not in OEWS_MEASURES]
    unique_key(target, key, built.lazy())
    refuse(
        target,
        "labels_found",
        "only measures are null (a year after the last verified one, an untitled code, a sector "
        "or an all-owner industry without a row of its own, or an o_group, NAICS or area code "
        "the build does not know leaves a label null).",
        built.lazy().filter(pl.any_horizontal(pl.col(required).is_null())).select(required),
    )
    refuse(
        target,
        "effective_matches_period",
        f"{EFFECTIVE_DATE} is April 1 of the year after the row's (May of a year is scheduled "
        "for release the next April).",
        built.lazy()
        .filter(pl.col(EFFECTIVE_DATE) != pl.date(pl.col("year") + 1, 4, 1))
        .select(*key, EFFECTIVE_DATE),
    )
    rows: pl.LazyFrame = _rows(con, table, year)
    same: list[str] = [  # what a key's rows must agree on: every name, value and flag
        c
        for c in rows.collect_schema()
        if c in OEWS_MEASURES or c in _TOP_CODED or c.endswith("_name")
    ]
    published: pl.LazyFrame = (
        rows.group_by(key)
        .agg(pl.col(same).min().name.suffix("_lo"), pl.col(same).max().name.suffix("_hi"))
        .collect()
        .lazy()
    )
    area_types: list[str] = sorted(
        area_type
        for types in _AREA_TYPES.values()
        for area_type in types
        if area_type != "5" or year <= DIVISIONS_THROUGH
    )
    refuse(
        target,
        "rows_reconcile",
        f"{year} holds one row per key of its workbook in raw.bls.oews, whose rows agree on "
        "every name, value and flag and each belong to one table (two rows of a key that differ, "
        "a frame that is not this year's build, or an area_type no table takes).",
        pl.concat(
            [
                published.filter(
                    pl.any_horizontal(*(pl.col(f"{c}_lo") != pl.col(f"{c}_hi") for c in same))
                ).select(*key, problem=pl.lit("its rows in raw.bls.oews differ")),
                published.join(built.lazy(), on=key, how="anti").select(
                    *key, problem=pl.lit("in raw.bls.oews, not built")
                ),
                built.lazy()
                .join(published, on=key, how="anti")
                .select(*key, problem=pl.lit("built, not in raw.bls.oews")),
                read(
                    con,
                    _workbook(year),
                    columns=["area_type", "area", "occ_code"],
                    where="area_type is null or area_type not in "
                    f"({', '.join(f"'{t}'" for t in area_types)})",
                ).select(
                    year=pl.lit(year, pl.Int16),
                    **{
                        column: pl.format("area {} of area_type {}", "area", "area_type")
                        if column != "occupation_code"
                        else pl.col("occ_code")
                        for column in key[1:]
                    },
                    problem=pl.lit("in raw.bls.oews, of an area_type no table takes"),
                ),
            ]
        ).sort("problem", *key),
    )


def write_oews(con: duckdb.DuckDBPyConnection, table: OewsYearTable, year: int) -> int:
    """Build ``year`` of ``table``, check it, then replace ``year`` in ``table``; return its rows.

    The delete and the insert are one transaction: other years stay, re-runs are idempotent and
    a failure keeps the previous rows. One year at a time is what bounds the memory (one
    workbook, at most 260k rows) and lets a year BLS re-posted be rebuilt alone.
    ``AssertionError`` is a failed ``oews_checks`` invariant, ``ValueError`` a drifted schema or
    an empty build, ``pl.exceptions.InvalidOperationError`` a cell that is not a number.
    """
    # the migration is applied and agrees with schema: before work
    verified(con, OEWS_TABLES[table])
    staged: pl.DataFrame = build_oews(con, table, year).collect()
    oews_checks(con, table, year, staged)
    return replace(con, OEWS_TABLES[table], staged, where=f"year = {year:d}")
