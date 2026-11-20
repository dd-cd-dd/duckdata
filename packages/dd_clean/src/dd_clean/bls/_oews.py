"""The workbook tables of ``lake.data.bls.oews``: schemas, the lazy polars builds, checks, writes.

One table per question an analyst asks, so that a query over one table cannot double count across
geographies or ownerships. Seven are built from the yearly all-data workbooks
(``lake.raw.bls.oews.oesm<YY>all``, May 2011 on), one year at a time: ``national_occupation``,
``national_industry`` and ``national_ownership`` split the nation's rows, ``state``, ``metro``,
``metro_division`` and ``nonmetro`` the rows of every other area. The eighth, ``series``, is the
current ``time.series`` release (``dd_clean.bls._oews_series``), which reuses ``_METHODOLOGY_CODE``,
the two ownership maps, ``_raw`` and ``_refuse`` from here. The design:
``docs/knowledge-base/bls/oews/clean_tables.md``; the columns:
``incubator/V10__data_bls_oews_by_question.sql``.

DuckDB is only the lake's IO (``dd_clean._polars``): every rule here is a polars expression over a
``pl.LazyFrame``. A code a rule does not know is left null, never guessed, and ``labels_found``
then refuses the build.
"""

import re
from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._polars import read, replace, verified
from dd_scrape.bls import LINEAGE_SCHEMA, OE, bls_table, file_schema, oews
from duckdata import EFFECTIVE_DATE, LINEAGE, table, tables


class Table(NamedTuple):
    """A lake table as ``scan`` takes it: ``scan(con, *table)`` opens it lazily, schema verified."""

    name: str
    """Qualified: ``lake.raw.bls.oews.series``, ``lake.data.bls.ces.monthly``."""
    schema: nw.Schema
    """Exact, order included."""


class DataTable(NamedTuple):
    """A table of ``lake.data.bls.oews`` as the polars builds write it."""

    name: str
    """Qualified: ``lake.data.bls.oews.state``."""
    schema: pl.Schema
    """Exact, order included: what the migration declares and a build returns."""
    key: tuple[str, ...]
    """Its unique key: a build merges and sorts by it and, DuckLake having no UNIQUE, the checks
    assert it."""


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
table each: the current release, which ``dd-clean bls describe`` verifies and ``oews.series`` is
built from. ``oe.data.0.Current`` is not one: it is a subset of ``oe.data.1.AllData``."""
type OewsYearTable = Literal[
    "oews.national_occupation",
    "oews.national_industry",
    "oews.national_ownership",
    "oews.state",
    "oews.metro",
    "oews.metro_division",
    "oews.nonmetro",
]
"""A table built from the workbooks, one year per build, as ``dd-clean bls build`` names it:
``<dataset>.<table>``. ``oews.metro_division`` exists through May 2017 only."""
type MethodologyCode = Literal["D11", "D12", "D16", "D17", "D19", "M21", "M22", "M25"]
"""The estimator (``D`` before the model-based MB3, ``M`` from it) and the first May its bundle of
method, wage collection and classifications applied:
``docs/knowledge-base/bls/oews/methodology_and_comparability.md``."""
type OccupationGroup = Literal["total", "major", "minor", "broad", "detailed"]
"""The level of an occupation code, least to most detailed."""
type OewsIndustryLevel = Literal["sector", "naics3", "naics4", "naics5", "naics6"]
"""The level of a ``naics_code``, by its shape."""
type Ownership = Literal["private", "government", "federal", "state", "local"]
"""Who owns the establishments of a ``national_ownership`` row. ``government`` is ``federal`` +
``state`` + ``local`` and exists for all industries (``000000``) only."""


class Vintage(NamedTuple):
    """How one May was estimated and which areas it was published for."""

    methodology_code: MethodologyCode
    area_vintage: int
    """The first May the year's metropolitan and nonmetropolitan area definitions applied."""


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
"""year -> its ``methodology_code`` and ``area_vintage``, for every May a person has verified
against BLS's release notes: its last key (2025) is the last verified year. A later year has no
entry on purpose, so its rows get a null code and ``labels_found`` refuses them: a new method is
never silently labelled ``M25``. Add the year here once its notes are read."""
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
    "pct_of_industry_employment": "pct_total",  # the two national tables with an industry
    "employment_per_1000_jobs": "jobs_1000",  # these two are relative to an area: the area tables
    "location_quotient": "loc_quotient",
    **_HOURLY_WAGES,
    **_ANNUAL_WAGES,
    "mean_wage_rse_pct": "mean_prse",
}
"""Measure column -> the all-data workbook column it is read from. With ``series.value`` the only
nullable columns: null is "BLS published no number". A table holds the measures its schema names.
``pct_rpt`` has no column: it stays in ``raw.bls.oews``."""
_TOP_CODED: Final[Mapping[str, Mapping[str, str]]] = {
    "hourly_wages_top_coded": _HOURLY_WAGES,
    "annual_wages_top_coded": _ANNUAL_WAGES,
}
"""Top-code flag -> the wages it covers: true when one of them is ``#`` in a row of the key."""
_UNPUBLISHED: Final = ("*", "**", "#")
"""What a workbook measure cell holds instead of a number: ``*`` wage not available, ``**``
employment not available, ``#`` top-coded. All three become null; ``#`` also sets a flag. Any
other text fails the build's cast."""
_NO_RSE: Final = "-100"
"""What ``mean_prse`` holds instead of ``*`` on 1,332 rows of May 2011, 2012 and 2014 (Postal
Service and TSA occupations, both means published): null too, since a relative standard error is
never negative and the next year's workbook prints ``*`` in the same cells. No other measure
column of any workbook holds a negative number."""
_OCCUPATION_GROUPS: Final[Mapping[str, OccupationGroup]] = {
    "total": "total",
    "major": "major",
    "minor": "minor",
    "broad": "broad",
    "detail": "detailed",  # 2012 to 2015
    "detailed": "detailed",
}
"""Workbook ``o_group`` -> ``occupation_group``."""
_GROUP: Final = pl.Enum(["total", "major", "minor", "broad", "detailed"])
"""``OccupationGroup`` in order, so that the ``max`` of a key's rows is its most detailed group."""
_CROSS_INDUSTRY_OWNERS: Final[Mapping[str, Ownership]] = {
    "000001": "private",
    "999001": "government",
    "999101": "federal",  # with the Postal Service
    "999201": "state",  # with state schools and hospitals
    "999301": "local",
}
"""Workbook ``naics`` (and ``time.series`` ``industry_code``) of an ownership slice of all
industries -> its ``ownership``; its ``naics_code`` is ``000000``."""
_SPLIT_OWNERS: Final[Mapping[str, Ownership]] = {"2": "state", "3": "local", "5": "private"}
"""``own_code`` of an ownership slice of education (611) or hospitals (622) -> its ``ownership``.
In ``time.series`` the code is the last character of the slice's ``industry_code``."""
_MISSING_TITLES: Final[Mapping[int, Mapping[str, str]]] = {
    2011: {"491100": "Postal Service (federal government)"},  # as the 2012 workbook titles it
    2012: {"722511": "Full-Service Restaurants"},  # as the 2013 workbook titles it
}
"""year -> ``naics`` -> ``naics_title``, for the two industries a workbook left untitled on every
row."""
_AREA_TYPES: Final[Mapping[OewsYearTable, tuple[str, ...]]] = {
    "oews.national_occupation": ("1",),
    "oews.national_industry": ("1",),
    "oews.national_ownership": ("1",),
    "oews.state": ("2", "3"),  # 3 is a territory: Guam, Puerto Rico, the Virgin Islands
    "oews.metro": ("4",),
    "oews.metro_division": ("5",),
    "oews.nonmetro": ("6",),
}
"""Table -> the workbook ``area_type`` values its rows have: the row filter DuckDB applies."""
_WORKBOOK_COLUMNS: Final = (
    *("area", "area_title", "area_type", "naics", "naics_title", "own_code"),
    *("occ_code", "occ_title", "o_group"),
    *OEWS_MEASURES.values(),
    *LINEAGE,
)
"""The workbook columns a build reads, all of them in every year's workbook."""
_OCCUPATION: Final[Mapping[str, pl.DataType]] = {
    "occupation_code": pl.String(),
    "occupation_name": pl.String(),
    "occupation_group": pl.String(),
    "employment": pl.Int64(),
    "employment_rse_pct": pl.Float64(),
}
"""The columns every workbook table holds after its own dimensions."""
_WAGES: Final[Mapping[str, pl.DataType]] = {
    **dict.fromkeys([*_HOURLY_WAGES, *_ANNUAL_WAGES, "mean_wage_rse_pct"], pl.Float64()),
    **dict.fromkeys(_TOP_CODED, pl.Boolean()),
    **LINEAGE_SCHEMA,
}
"""The columns every workbook table ends with, after its own measures."""
_AREA_MEASURES: Final[Mapping[str, pl.DataType]] = {
    "employment_per_1000_jobs": pl.Float64(),
    "location_quotient": pl.Float64(),
}
"""The two measures that are relative to an area: the four area tables' own."""
_YEAR: Final[Mapping[str, pl.DataType]] = {"year": pl.Int16(), "methodology_code": pl.String()}
"""The columns every workbook table starts with."""
OEWS_TABLES: Final[Mapping[OewsYearTable, DataTable]] = {
    "oews.national_occupation": DataTable(
        table("data", "bls.oews", "national_occupation"),
        pl.Schema({**_YEAR, **_OCCUPATION, **_WAGES}),
        ("year", "occupation_code"),
    ),
    "oews.national_industry": DataTable(
        table("data", "bls.oews", "national_industry"),
        pl.Schema(
            {
                **_YEAR,
                "naics_code": pl.String(),
                "industry_name": pl.String(),
                "industry_level": pl.String(),
                "sector_code": pl.String(),
                "sector_name": pl.String(),
                **_OCCUPATION,
                "pct_of_industry_employment": pl.Float64(),
                **_WAGES,
            }
        ),
        ("year", "naics_code", "occupation_code"),
    ),
    "oews.national_ownership": DataTable(
        table("data", "bls.oews", "national_ownership"),
        pl.Schema(
            {
                **_YEAR,
                "naics_code": pl.String(),
                "industry_name": pl.String(),
                "ownership": pl.String(),
                **_OCCUPATION,
                "pct_of_industry_employment": pl.Float64(),
                **_WAGES,
            }
        ),
        ("year", "naics_code", "ownership", "occupation_code"),
    ),
    "oews.state": DataTable(
        table("data", "bls.oews", "state"),
        pl.Schema(
            {
                **_YEAR,
                "state_fips": pl.String(),
                "state_name": pl.String(),
                **_OCCUPATION,
                **_AREA_MEASURES,
                **_WAGES,
            }
        ),
        ("year", "state_fips", "occupation_code"),
    ),
    "oews.metro": DataTable(
        table("data", "bls.oews", "metro"),
        pl.Schema(
            {
                **_YEAR,
                "area_vintage": pl.Int16(),
                "metro_code": pl.String(),
                "metro_name": pl.String(),
                **_OCCUPATION,
                **_AREA_MEASURES,
                **_WAGES,
            }
        ),
        ("year", "metro_code", "occupation_code"),
    ),
    "oews.metro_division": DataTable(
        table("data", "bls.oews", "metro_division"),
        pl.Schema(
            {
                **_YEAR,
                "area_vintage": pl.Int16(),
                "division_code": pl.String(),
                "division_name": pl.String(),
                **_OCCUPATION,
                **_AREA_MEASURES,
                **_WAGES,
            }
        ),
        ("year", "division_code", "occupation_code"),
    ),
    "oews.nonmetro": DataTable(
        table("data", "bls.oews", "nonmetro"),
        pl.Schema(
            {
                **_YEAR,
                "area_vintage": pl.Int16(),
                "nonmetro_code": pl.String(),
                "nonmetro_name": pl.String(),
                "state_fips": pl.String(),
                **_OCCUPATION,
                **_AREA_MEASURES,
                **_WAGES,
            }
        ),
        ("year", "nonmetro_code", "occupation_code"),
    ),
}
"""Every ``OewsYearTable``, in build order -> its ``lake.data.bls.oews`` table, which
``incubator/V10__data_bls_oews_by_question.sql`` must also declare (NOT NULL on all but the
``OEWS_MEASURES``)."""
_METHODOLOGY_CODE: Final = pl.col("year").replace_strict(
    {year: vintage.methodology_code for year, vintage in OEWS_VINTAGES.items()},
    default=None,
    return_dtype=pl.String,
)
"""``methodology_code`` of a frame's ``year``; null for a year ``OEWS_VINTAGES`` does not hold."""
_AREA_VINTAGE: Final = pl.col("year").replace_strict(
    {year: vintage.area_vintage for year, vintage in OEWS_VINTAGES.items()},
    default=None,
    return_dtype=pl.Int16,
)
"""``area_vintage`` of a frame's ``year``; null for a year ``OEWS_VINTAGES`` does not hold."""


def _raw(name: str) -> tuple[str, pl.Schema]:
    """The lake table of the ``oe`` file ``name`` and its exact schema, as ``read`` takes them."""
    return bls_table(name), pl.Schema({**oews.file_schema(name), **LINEAGE_SCHEMA})


def _refuse(target: str, check: str, invariant: str, offending: pl.LazyFrame) -> None:
    """``AssertionError`` naming ``check`` and up to five ``offending`` rows, if there is any."""
    sample: pl.DataFrame = offending.head(5).collect()
    assert sample.is_empty(), (  # noqa: S101
        f"{target} failed check {check}: {invariant} Offending rows (up to 5):\n"
        f"{sample.write_ndjson()}"
    )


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
            "(dd-scrape bls fetch)"
        )
    return years


def _rows(con: duckdb.DuckDBPyConnection, table: OewsYearTable, year: int) -> pl.LazyFrame:
    """The rows of ``year``'s workbook that ``table`` is built from, decoded but not yet merged.

    Every column of ``table``'s schema, one row per workbook row (``occupation_group`` still the
    ordered ``_GROUP``). DuckDB reads the rows of ``table``'s ``area_type`` (``_AREA_TYPES``) when
    this is called; everything else is lazy. The nation's rows (``area_type`` ``1``) go to exactly
    one national table: ``naics`` ``000000`` is ``national_occupation``, an ownership slice (one of
    ``_CROSS_INDUSTRY_OWNERS``, or a 611xxx / 622xxx industry with an ``own_code`` of
    ``_SPLIT_OWNERS``) ``national_ownership``, anything else ``national_industry``. The slice rule
    is by shape because ``own_code`` is the owner only there: elsewhere it is the industry's scope
    and drifts (``5`` for ``1235`` in 2012, null on ``999000`` in 2016). An area row is
    cross-industry (``naics`` ``000000``): any other leaves its code null. A code the rules below
    do not know is left null for ``labels_found``; a measure cell that is neither a number nor one
    of ``_UNPUBLISHED`` fails the cast when the frame is collected
    (``pl.exceptions.InvalidOperationError``).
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

    group: pl.Expr = pl.col("o_group").replace_strict(
        _OCCUPATION_GROUPS, default=None, return_dtype=_GROUP
    )
    workbook: pl.LazyFrame = read(
        con,
        *_raw(f"oe.oesm{year % 100:02}all"),
        columns=_WORKBOOK_COLUMNS,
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
            "area_vintage": _AREA_VINTAGE,
            "metro_code": area_code(r"^[0-9]{5}$"),
            "metro_name": pl.col("area_title"),
        },
        "oews.metro_division": {
            "area_vintage": _AREA_VINTAGE,
            "division_code": area_code(r"^[0-9]{5}$"),
            "division_name": pl.col("area_title"),
        },
        "oews.nonmetro": {  # a nonmetro area is its state's FIPS and a serial: 3900002
            "area_vintage": _AREA_VINTAGE,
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
            occupation_group=pl.when(pl.col("o_group").is_null())
            .then(pl.lit("detailed", _GROUP))
            .otherwise(group)
            if year == 2011
            else group,
            **{
                flag: pl.any_horizontal(pl.col(*wages.values()).eq_missing(pl.lit("#")))
                for flag, wages in _TOP_CODED.items()
            },
            **{
                measure: pl.when(
                    ~pl.col(raw).is_in(
                        (*_UNPUBLISHED, _NO_RSE) if raw == "mean_prse" else _UNPUBLISHED
                    )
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
    table takes). Being ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, schema, key = OEWS_TABLES[table]
    required: list[str] = [c for c in schema if c not in OEWS_MEASURES]
    _refuse(
        target,
        "unique_key",
        f"one row per {key}.",
        built.lazy().group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    _refuse(
        target,
        "labels_found",
        "only measures are null (a year after the last verified one, an untitled code, a sector "
        "or an all-owner industry without a row of its own, or an o_group, NAICS or area code "
        "the build does not know leaves a label null).",
        built.lazy().filter(pl.any_horizontal(pl.col(required).is_null())).select(required),
    )
    _refuse(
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
    _refuse(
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
                    *_raw(f"oe.oesm{year % 100:02}all"),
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


def write_oews(
    con: duckdb.DuckDBPyConnection, table: OewsYearTable, year: int, built: pl.LazyFrame
) -> int:
    """Collect ``built`` once, check it, then replace ``year`` in ``table``; return its rows.

    The delete and the insert are one transaction: other years stay, re-runs are idempotent and
    a failure keeps the previous rows. One year at a time is what bounds the memory (one
    workbook, at most 260k rows) and lets a year BLS re-posted be rebuilt alone.
    ``AssertionError`` is a failed ``oews_checks`` invariant, ``ValueError`` a drifted schema or
    an empty build, ``pl.exceptions.InvalidOperationError`` a cell that is not a number.
    """
    target, schema, _ = OEWS_TABLES[table]
    verified(con, target, schema)  # the migration is applied and agrees with schema: before work
    if (got := built.collect_schema()) != schema:
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = built.collect()
    if staged.is_empty():
        raise ValueError(f"{target}: nothing to write, raw.bls.oews holds no row of {year} for it")
    oews_checks(con, table, year, staged)
    return replace(con, target, schema, staged, where="year = ?", parameters=[year])
