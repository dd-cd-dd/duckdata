"""The QCEW tables of ``lake.data.bls.qcew``: schemas, the lazy polars builds, checks, the write.

One table per geography the single files publish (national, state, county, MSA, MicroSA, CSA) and
per grain (quarterly, annual): twelve tables that share one rule set, parameterised by geography.
Within one table the areas are disjoint and the only thing that nests is ``aggregation_level``
(all ownerships > each ownership > domain > supersector > sector > NAICS3-6), so fixing it never
double counts; ``microsa_*`` and ``csa_*`` hold area totals only. A raw row lands in the table its
``agglvl_code`` names (``QCEW_LEVELS``) or, for the rollups ``91``-``96``, in none.

The rules hold on every yearly file of 1990-2026 as measured on raw
(``docs/knowledge-base/bls/qcew/measured_file_facts.md#all-years-1990-2026``). MSA, MicroSA and CSA
rows are on their data year's delineation (Dec 2003 to 2012, Feb 2013 to 2023, Jul 2023 from 2024),
so a ``C`` or ``CS`` code is one area only within one delineation. ``area_name`` is BLS's current or
last title for the code, whatever the year.

The design and the measurements behind it: ``docs/knowledge-base/bls/qcew/clean_tables.md`` (the raw
facts the rules rest on: ``measured_file_facts.md`` beside it); the columns:
``incubator/V14__data_bls_qcew_by_geography.sql``.

DuckDB is only the lake's IO (``dd_clean._polars``): every rule here is a polars expression over a
``pl.LazyFrame``, and DuckDB SQL only selects the rows a read takes (the checks restate the
fillers there, so a build is reconciled against a second formulation of its rows). A quarterly
table is built one ``(year, quarter)`` at a time and an annual one a ``year`` at a time; a yearly
file restates all its quarters, so a year is built as its quarters in order. A code a rule does
not know is left null, never guessed, and ``labels_found`` then refuses the build. What depends on
more than one period is settled per table after its periods are written (``settle_qcew``):
``preliminary`` of every table, and a period raw no longer holds.

Memory is bounded by the largest period, a county quarter: 2.9M rows read as 18 raw columns
(292 MB) and built as 25 (528 MB). A year of county rows from the quarterly file would be 11.6M
rows, 4 times that: a quarter at a time keeps one ``dd-clean bls build qcew.county_quarterly``
over all 5 loaded quarters at a peak of 4.1 GB RSS (measured 2026-11-15), of which DuckDB's
parquet write of the period (``dd_clean._polars.replace``) is 1.9 GB.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._polars import read, refuse, replace, verified
from dd_clean.bls._oews import Table
from dd_scrape.bls import LINEAGE_SCHEMA, bls_table, qcew
from duckdata import EFFECTIVE_DATE, LINEAGE, table, transaction

type QcewFile = Literal[
    "qcew.qtrly_singlefile",
    "qcew.annual_singlefile",
    "qcew.area_titles",
    "qcew.industry_titles",
    "qcew.ownership_titles",
]
"""A ``lake.raw.bls.qcew`` table ``dd-clean bls describe`` verifies, named as its BLS file without
the year: every ``qcew.<year>_qtrly_singlefile`` lands in the one table ``qcew.qtrly_singlefile``
names, a yearly file's rows being those of its ``year``. The builds read the two single files and
the area and industry titles; ownership is a ``QcewOwnership`` label, so
``qcew.ownership_titles`` is described only. ``qcew.size_titles`` and ``qcew.agglevel_titles`` are
neither: size is constant and ``QCEW_LEVELS`` spells the levels."""
type QcewGeography = Literal["national", "state", "county", "msa", "microsa", "csa"]
"""The area type of a table. ``county`` includes each state's ``SS999`` "unknown or undefined"
row, which a state's counties need to add up to it. ``microsa`` and ``csa`` are totals only."""
type QcewGrain = Literal["quarterly", "annual"]
"""Which single file a table is built from: the quarterly levels or BLS's annual averages."""
type QcewTable = Literal[
    "qcew.national_quarterly",
    "qcew.state_quarterly",
    "qcew.county_quarterly",
    "qcew.msa_quarterly",
    "qcew.microsa_quarterly",
    "qcew.csa_quarterly",
    "qcew.national_annual",
    "qcew.state_annual",
    "qcew.county_annual",
    "qcew.msa_annual",
    "qcew.microsa_annual",
    "qcew.csa_annual",
]
"""A QCEW table of ``lake.data.bls``, as ``<dataset>.<table>``: ``<geography>_<grain>``."""
type QcewOwnership = Literal["all", "federal", "state", "local", "private"]
"""Who owns the establishments of a row: ``all`` is the all-ownership total (``own_code`` 0)."""
type AggregationLevel = Literal[
    "total",
    "ownership_total",
    "domain",
    "supersector",
    "sector",
    "naics3",
    "naics4",
    "naics5",
    "naics6",
]
"""How deep in BLS's chain of levels a row is: the area's total over every ownership and industry
(``x0``), one ownership's total (``x1``), then that ownership's domains, supersectors, sectors and
3- to 6-digit NAICS industries (``x2``-``x8``). Each level partitions the one above."""
type Qtr = Literal["1", "2", "3", "4", "A"]
"""A single file's ``qtr``: a quarter, or ``A`` on every row of an annual file."""


class QcewPeriod(NamedTuple):
    """One period of one yearly file: what a build reads and a write replaces."""

    year: int
    qtr: Qtr
    """``1``-``4`` for a quarterly table, ``A`` for an annual one."""

    @property
    def label(self) -> str:
        """As the CLI prints it: ``2025 Q1``, or ``2025`` for an annual period."""
        return f"{self.year}" if self.qtr == "A" else f"{self.year} Q{self.qtr}"


class QcewDataTable(NamedTuple):
    """A table of ``lake.data.bls.qcew`` as the polars build writes it."""

    name: str
    """Qualified: ``lake.data.bls.qcew.county_quarterly``."""
    schema: pl.Schema
    """Exact, order included: what V14 declares and a build returns."""
    key: tuple[str, ...]
    """Its unique key, in the order a build sorts by; DuckLake having no UNIQUE, the checks assert
    it."""
    geography: QcewGeography
    grain: QcewGrain


QCEW_FILES: Final[Mapping[QcewFile, Table]] = {
    name: Table(
        bls_table(name),
        nw.Schema(
            {  # the file's dd_scrape schema, then the lineage columns
                **nw.Schema.from_polars(schema),
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    )
    for name, schema in (
        ("qcew.qtrly_singlefile", qcew.QCEW_QTRLY_SCHEMA),
        ("qcew.annual_singlefile", qcew.QCEW_ANNUAL_SCHEMA),
        ("qcew.area_titles", qcew.QCEW_SCHEMAS["qcew.area_titles"]),
        ("qcew.industry_titles", qcew.QCEW_SCHEMAS["qcew.industry_titles"]),
        ("qcew.ownership_titles", qcew.QCEW_SCHEMAS["qcew.ownership_titles"]),
    )
}
"""Every ``QcewFile`` -> its ``lake.raw.bls.qcew`` table (``incubator/V5__raw_bls_qcew.sql``)."""
QCEW_SOURCES: Final[Mapping[QcewGrain, QcewFile]] = {
    "quarterly": "qcew.qtrly_singlefile",
    "annual": "qcew.annual_singlefile",
}
"""Each grain -> the raw table its rows come from, one period of one yearly file at a time."""
QCEW_MEASURES: Final[Mapping[QcewGrain, Mapping[str, str]]] = {
    "quarterly": {
        "establishments": "qtrly_estabs",
        "employment_month1": "month1_emplvl",
        "employment_month2": "month2_emplvl",
        "employment_month3": "month3_emplvl",
        "total_wages": "total_qtrly_wages",
        "ui_taxable_wages": "taxable_qtrly_wages",
        "ui_contributions": "qtrly_contributions",
        "avg_weekly_wage": "avg_wkly_wage",
    },
    "annual": {
        "avg_establishments": "annual_avg_estabs",
        "avg_employment": "annual_avg_emplvl",
        "total_wages": "total_annual_wages",
        "ui_taxable_wages": "taxable_annual_wages",
        "ui_contributions": "annual_contributions",
        "avg_weekly_wage": "annual_avg_wkly_wage",
        "avg_annual_pay": "avg_annual_pay",
    },
}
"""Each grain's measure columns, in schema order -> the raw column each is read from. All whole
numbers (Int64): counts of establishments and jobs, whole U.S. dollars. A null is "BLS published
no number", never a 0. Nullable in every table but ``csa_*``: no CSA total of the 1990-2026 files is
suppressed, but a MicroSA total is (Safford, AZ, ``C4094``, 2001 Q1-2003 Q4 but 2003 Q1). BLS's
``lq_*`` and ``oty_*`` columns are left in ``lake.raw.bls.qcew``: each is recomputable from
these."""
QCEW_RATIOS: Final[Mapping[QcewGrain, tuple[str, ...]]] = {
    "quarterly": ("avg_weekly_wage",),
    "annual": ("avg_weekly_wage", "avg_annual_pay"),
}
"""The measures that are wages divided by employment. BLS writes 0 for a division by zero; these
are also null on a published row with no employment."""
ESTABLISHMENTS_DISCLOSED_FROM: Final = 2004
"""The first year BLS discloses the establishment count of a suppressed cell. Before it the count
is zero-filled with every other measure of the row (every suppressed row of the 2001-2003 annual
and 2003 quarterly files), so it is null there; from it on, a suppressed row keeps its real count
(2,140,574 of the 2,179,369 suppressed rows of the 2004 annual file are above 0)."""
_DEPTHS: Final[tuple[AggregationLevel, ...]] = (
    "total",
    "ownership_total",
    "domain",
    "supersector",
    "sector",
    "naics3",
    "naics4",
    "naics5",
    "naics6",
)
"""``aggregation_level`` by the second digit of an ``agglvl_code`` with industry detail."""
_DETAILED: Final[tuple[tuple[str, QcewGeography], ...]] = (
    ("1", "national"),
    ("5", "state"),
    ("7", "county"),
    ("4", "msa"),
)
"""The first digit of an ``agglvl_code`` with industry detail -> its geography."""
QCEW_LEVELS: Final[Mapping[str, tuple[QcewGeography, AggregationLevel]]] = {
    **{
        f"{digit}{depth}": (geography, level)
        for digit, geography in _DETAILED
        for depth, level in enumerate(_DEPTHS)
    },
    "80": ("microsa", "total"),
    "30": ("csa", "total"),
}
"""``agglvl_code`` -> the table's geography and the row's ``aggregation_level``: the 38 levels the
tables hold. Looked up whole, never by digit or code length: ``industry_code`` ``10`` is the
total and ``11`` a sector, and a ``C`` area code is an MSA or a MicroSA."""
QCEW_LEFT_OUT: Final = ("91", "92", "93", "94", "95", "96")
"""The ``agglvl_code``s of the single files no table holds: USMSA, USCMS and USNMS, ownership 9 at
US000 and ownership 8 at US000 and by state. Each is a sum of rows the tables hold (recipes:
``docs/knowledge-base/bls/qcew/clean_tables.md#what-is-not-carried-and-how-to-recompute-it``);
kept, they would be a second chain beside ``aggregation_level``."""
_OWNERSHIPS: Final[Mapping[str, QcewOwnership]] = {
    "0": "all",
    "1": "federal",
    "2": "state",
    "3": "local",
    "5": "private",
}
"""``own_code`` -> ``ownership``. The rollups ``8`` and ``9`` are only at the left-out levels."""
_PERIOD: Final[Mapping[QcewGrain, Mapping[str, pl.DataType]]] = {
    "quarterly": {
        "year": pl.Int16(),
        "quarter": pl.Int8(),
        "date": pl.Date(),
        "preliminary": pl.Boolean(),
    },
    "annual": {"year": pl.Int16(), "preliminary": pl.Boolean()},
}
"""The columns every table of a grain starts with."""
_TABLES: Final[Mapping[QcewTable, tuple[QcewGeography, QcewGrain]]] = {
    "qcew.national_quarterly": ("national", "quarterly"),
    "qcew.state_quarterly": ("state", "quarterly"),
    "qcew.county_quarterly": ("county", "quarterly"),
    "qcew.msa_quarterly": ("msa", "quarterly"),
    "qcew.microsa_quarterly": ("microsa", "quarterly"),
    "qcew.csa_quarterly": ("csa", "quarterly"),
    "qcew.national_annual": ("national", "annual"),
    "qcew.state_annual": ("state", "annual"),
    "qcew.county_annual": ("county", "annual"),
    "qcew.msa_annual": ("msa", "annual"),
    "qcew.microsa_annual": ("microsa", "annual"),
    "qcew.csa_annual": ("csa", "annual"),
}
"""Every ``QcewTable``, in build order -> its geography and grain."""
QCEW_TABLES: Final[Mapping[QcewTable, QcewDataTable]] = {
    name: QcewDataTable(
        table("data", "bls.qcew", name.removeprefix("qcew.")),
        pl.Schema(
            {
                **_PERIOD[grain],
                **(
                    {}
                    if geography == "national"
                    else {
                        "area_code": pl.String(),
                        **({"metro_code": pl.String()} if geography == "msa" else {}),
                        "area_name": pl.String(),
                        **({"state_fips": pl.String()} if geography in ("state", "county") else {}),
                        "in_us_total": pl.Boolean(),
                    }
                ),
                **(
                    {}
                    if geography in ("microsa", "csa")
                    else {
                        "ownership_code": pl.String(),
                        "ownership": pl.String(),
                        "industry_code": pl.String(),
                        "industry_name": pl.String(),
                        "aggregation_level": pl.String(),
                        "agglvl_code": pl.String(),
                    }
                ),
                **dict.fromkeys(QCEW_MEASURES[grain], pl.Int64()),
                **LINEAGE_SCHEMA,
            }
        ),
        (
            *(("year", "quarter") if grain == "quarterly" else ("year",)),
            *(() if geography == "national" else ("area_code",)),
            *(() if geography in ("microsa", "csa") else ("ownership_code", "industry_code")),
        ),
        geography,
        grain,
    )
    for name, (geography, grain) in _TABLES.items()
}
"""Every ``QcewTable``, in build order -> its ``lake.data.bls.qcew`` table, which
``incubator/V14__data_bls_qcew_by_geography.sql`` must also declare: NOT NULL on all but the
measures, and on every column of ``csa_*``."""
QCEW_COMPACTED: Final[tuple[QcewTable, ...]] = tuple(
    name for name, (geography, _) in _TABLES.items() if geography != "county"
)
"""The ten tables ``incubator/V24`` lays out as merged files across periods (state and MSA a file
set per ``aggregation_level``, the small ones one file), which every build of any QCEW table
compacts (``dd_clean._polars.compact``) after its periods: ``settle_qcew`` may update rows of any
of them. Not county: a period of it is a file or more of its own already."""


def qcew_periods(con: duckdb.DuckDBPyConnection, grain: QcewGrain) -> list[QcewPeriod]:
    """The periods ``raw.bls.qcew`` holds of ``grain``'s single file, in order: what to build.

    ``ValueError`` if there is none: QCEW is opt-in (``dd-scrape bls fetch --db qcew``). The
    current year has quarterly rows before it has an annual file, so the grains differ. Only the
    distinct ``(year, qtr)`` cross from DuckDB.
    """
    source: Table = QCEW_FILES[QCEW_SOURCES[grain]]
    periods: list[QcewPeriod] = []
    for year, qtr in (
        pl.DataFrame(
            verified(con, source.name, source.schema.to_polars())
            .select(duckdb.ColumnExpression("year"), duckdb.ColumnExpression("qtr"))
            .distinct()
        )
        .sort("year", "qtr")
        .iter_rows()
    ):
        match qtr:
            case "1" | "2" | "3" | "4" | "A":
                periods.append(QcewPeriod(year, qtr))
            case _:
                raise ValueError(f"{source.name}: {year} has a qtr {qtr!r} that is not 1-4 or A")
    if not periods:
        raise ValueError(f"qcew {grain}: nothing to build, {source.name} is empty")
    return periods


def _latest(con: duckdb.DuckDBPyConnection, target: QcewDataTable) -> int:
    """The latest year of the quarterly single file, from which ``preliminary`` of ``target`` is.

    ``ValueError`` when the file is empty, saying that annual tables need it too.
    """
    try:
        return max(p.year for p in qcew_periods(con, "quarterly"))
    except ValueError as e:
        raise ValueError(
            f"{target.name}: preliminary is read from the quarterly single file, which every "
            f"QCEW table needs, the annual ones too: {e}"
        ) from e


def _cells(
    con: duckdb.DuckDBPyConnection,
    table: QcewDataTable,
    period: QcewPeriod,
    columns: list[str],
    where: str,
) -> pl.LazyFrame:
    """The ``columns`` of ``period``'s raw rows at ``table``'s ``agglvl_code``s that pass ``where``.

    The period, the levels and ``where`` (a DuckDB predicate written from literals only) are
    pushed into the lake's scan, so only those rows cross: a county quarter is 2.9M of the 2025
    quarterly file's 14.6M rows, an MSA quarter with industry detail 0.6M, the others 0.14M or
    fewer.
    """
    source: Table = QCEW_FILES[QCEW_SOURCES[table.grain]]
    levels: str = ", ".join(f"'{c}'" for c, (g, _) in QCEW_LEVELS.items() if g == table.geography)
    return read(
        con,
        source.name,
        source.schema.to_polars(),
        columns=columns,
        where=f"year = {period.year} and qtr = '{period.qtr}' and agglvl_code in ({levels}) "
        f"and {where}",
    )


def _titles(con: duckdb.DuckDBPyConnection, name: QcewFile, columns: list[str]) -> pl.LazyFrame:
    """The ``columns`` of every row of the title file ``name``."""
    return read(con, QCEW_FILES[name].name, QCEW_FILES[name].schema.to_polars(), columns=columns)


def build_qcew(
    con: duckdb.DuckDBPyConnection, table: QcewTable, period: QcewPeriod
) -> pl.LazyFrame:
    """The rows of ``table`` for ``period``, lazily: its raw rows read now, decoded on collect.

    The rows are those of the table's ``agglvl_code``s in the period, without the fillers: a
    ``disclosure_code`` of ``-`` (the cell did not exist) and, quarterly only, a published row
    whose 8 measures are all 0 (the 2,060 MSA rows of 2025 Q1); an annual all-zero row is real,
    its means round to 0. A suppressed row (``N``) keeps its key and its establishment count (from
    ``ESTABLISHMENTS_DISCLOSED_FROM``) with every other measure null; a wage per job is also null
    on a published row with no employment. ``preliminary`` is true when ``period.year`` is the
    latest year of the quarterly single file (``ValueError`` when it is empty, annual tables too);
    ``settle_qcew`` keeps it so on the periods a run does not rebuild. Names and levels are looked
    up, not required: a code without a title or a label keeps its row with a null, which
    ``labels_found`` refuses. The three lineage columns are the raw data row's, never a title
    table's or the build's clock.
    ``ValueError`` for a period of the other grain.

    Memory: only the table's levels of the period cross from the lake, 18 columns at most; the
    rows are decoded and sorted before the names are joined on, and a name is decoded once per
    title (4,649 areas, 2,678 industries), not once per row. The largest build, a county quarter
    (2026 Q1: 2,908,274 raw rows, 292 MB; 25 columns built, 528 MB), collects at a peak of
    2.9 GB RSS (3.3 GB when the 25 built columns were sorted and the names decoded per row).
    """
    target: QcewDataTable = QCEW_TABLES[table]
    geography: QcewGeography = target.geography
    grain: QcewGrain = target.grain
    if (period.qtr == "A") != (grain == "annual"):
        raise ValueError(f"{target.name}: {period} is not a period of its {grain} single file")
    measures: Mapping[str, str] = QCEW_MEASURES[grain]
    latest: int = _latest(con, target)
    published: pl.Expr = pl.col("disclosure_code").is_null()
    area: pl.Expr = pl.col("area_fips")
    quarter: pl.Expr = pl.col("qtr").cast(pl.Int8)
    has_jobs: pl.Expr = (
        pl.sum_horizontal("month1_emplvl", "month2_emplvl", "month3_emplvl") != 0
        if grain == "quarterly"
        # no 12-month sum in the annual file, and pay is real where the rounded average is 0
        else (pl.col("annual_avg_emplvl") != 0) | (pl.col("avg_annual_pay") != 0)
    )
    # a state's or county's place in the U.S. total is in its code, a CBSA's or CSA's in its title
    by_code: bool = geography in ("state", "county")
    cells: Mapping[str, pl.Expr] = {  # a row's columns from its own raw cell
        "year": pl.col("year"),
        "quarter": quarter,
        "date": pl.date(pl.col("year"), quarter * 3 - 2, 1),
        "preliminary": pl.lit(period.year >= latest),
        "area_code": area,
        "metro_code": pl.when(area.str.contains(r"^C[0-9]{4}$")).then(
            area.str.slice(1) + pl.lit("0")
        ),
        "state_fips": area.str.slice(0, 2),
        **({"in_us_total": ~area.str.slice(0, 2).is_in(["72", "78"])} if by_code else {}),
        "ownership_code": pl.col("own_code"),
        "ownership": pl.col("own_code").replace_strict(
            _OWNERSHIPS, default=None, return_dtype=pl.String
        ),
        "industry_code": pl.col("industry_code"),
        "aggregation_level": pl.col("agglvl_code").replace_strict(
            {c: level for c, (g, level) in QCEW_LEVELS.items() if g == geography},
            default=None,
            return_dtype=pl.String,
        ),
        "agglvl_code": pl.col("agglvl_code"),
        **{
            measure: pl.when(published, has_jobs).then(pl.col(raw))
            if measure in QCEW_RATIOS[grain]
            # BLS zero-fills a suppressed row, its establishment count too before 2004
            else pl.col(raw)
            if raw.endswith("_estabs") and period.year >= ESTABLISHMENTS_DISCLOSED_FROM
            else pl.when(published).then(pl.col(raw))
            for measure, raw in measures.items()
        },
        **{c: pl.col(c) for c in LINEAGE},  # the data row's own: the titles contribute none
    }
    titled: Mapping[str, pl.Expr] = {  # an area's columns from its title
        "area_name": pl.col("area_title").str.replace_all(
            " -- Statewide$|, not unknown$| MSA$| MicroSA$| CSA$| Combined Statistical$", ""
        ),
        **(
            {}
            if by_code
            # the postal codes of a CBSA or CSA title: "Abilene, TX MSA" -> TX, "..., GA-AL CSA"
            else {
                "in_us_total": ~pl.col("area_title")
                .str.extract(
                    r", ([A-Z]{2}(?:-[A-Z]{2})*) (?:MSA|MicroSA|CSA|Combined Statistical)$", 1
                )
                .str.contains(r"(?:^|-)(?:PR|VI)(?:-|$)")
            }
        ),
    }
    rows: pl.LazyFrame = _cells(
        con,
        target,
        period,
        [
            "area_fips",
            "own_code",
            "industry_code",
            "agglvl_code",
            "year",
            "qtr",
            "disclosure_code",
            *measures.values(),
            *LINEAGE,
        ],
        "disclosure_code is distinct from '-'",
    )
    return (
        (
            rows.filter(~(published & pl.all_horizontal(pl.col(*measures.values()) == 0)))
            if grain == "quarterly"
            else rows
        )
        # every table keeps the joins' keys to the last select, national and CSA tables too
        .select(
            **{
                c: e
                for c, e in cells.items()
                if c in (*target.schema, "area_code", "industry_code")
            }
        )
        .sort(target.key)
        .join(
            _titles(con, "qcew.area_titles", ["area_fips", "area_title"]).select(
                area_code=area, **{c: e for c, e in titled.items() if c in target.schema}
            ),
            on="area_code",
            how="left",
            maintain_order="left",
        )
        .join(
            _titles(con, "qcew.industry_titles", ["industry_code", "industry_title"]).select(
                "industry_code",
                # "10 Total, all industries", "NAICS 31-33 Manufacturing", "NAICS12 21111 Oil ..."
                industry_name=pl.col("industry_title").str.replace_all(
                    r"^(NAICS\d* )?[0-9-]+ ", ""
                ),
            ),
            on="industry_code",
            how="left",
            maintain_order="left",
        )
        .select(target.schema.names())
    )


def qcew_checks(
    con: duckdb.DuckDBPyConnection, table: QcewTable, period: QcewPeriod, built: pl.DataFrame
) -> None:
    """Assert the invariants ``built`` must hold to be written as ``period`` of ``table``.

    ``AssertionError`` names the first invariant broken with up to five offending rows:
    ``unique_key``; ``labels_found`` (only measures are null, and nothing in ``csa_*``);
    ``effective_matches_period`` (``dd_effective_date`` is the first of August, December, March
    and June of the next year for Q1-Q4, June of the next year for an annual row);
    ``rows_reconcile`` (the frame's keys are exactly the period's raw keys of the table's
    ``agglvl_code``s without the fillers, told apart in DuckDB SQL rather than by the build's
    polars, with as many employment values as raw publishes there). Then three assumptions about
    raw in the period: ``levels_known`` (every ``agglvl_code`` is in ``QCEW_LEVELS`` or
    ``QCEW_LEFT_OUT``), ``disclosure_domain`` (``disclosure_code`` is null, ``N`` or ``-``) and
    ``suppressed_zero`` (an ``N`` row holds 0 in every measure but its establishments, and in
    those too before ``ESTABLISHMENTS_DISCLOSED_FROM``, where the build nulls them). Being
    ``assert``s, they need a Python that is not run with ``-O``.

    Memory: on a county quarter the checks add 0.4 GB RSS to the built frame; the raw keys of
    ``rows_reconcile`` are 4 columns, the fillers being dropped in the lake's scan.
    """
    target, schema, key, geography, grain = QCEW_TABLES[table]
    measures: Mapping[str, str] = QCEW_MEASURES[grain]
    required: list[str] = [c for c in schema if geography == "csa" or c not in measures]
    employment: list[str] = [c for c in measures if "employment" in c]
    refuse(
        target,
        "unique_key",
        f"one row per {key}.",
        built.lazy().group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        target,
        "labels_found",
        "only measures are null, and nothing in a CSA table (an own_code outside QcewOwnership, "
        "an untitled code, a CBSA title whose state list does not parse, an MSA code that is not "
        "C + 4 digits, or a suppressed or zero-employment CSA total).",
        built.lazy().filter(pl.any_horizontal(pl.col(required).is_null())).select(required),
    )
    year: pl.Expr = pl.col("year").cast(pl.Int32)
    refuse(
        target,
        "effective_matches_period",
        f"{EFFECTIVE_DATE} is the first day of the month BLS schedules the period's first release "
        "in (quarters 1-4: August and December of the year, March and June of the next; an annual "
        "row: June of the next year).",
        built.lazy()
        .filter(
            pl.col(EFFECTIVE_DATE)
            != (
                pl.date(
                    year + (pl.col("quarter") >= 3).cast(pl.Int32),
                    pl.col("quarter").replace_strict(
                        {1: 8, 2: 12, 3: 3, 4: 6}, return_dtype=pl.Int8
                    ),
                    1,
                )
                if grain == "quarterly"
                else pl.date(year + 1, 6, 1)
            )
        )
        .select(*key, EFFECTIVE_DATE),
    )
    zero: str = " and ".join(f"{c} = 0" for c in measures.values())
    keyed: Mapping[str, pl.Expr] = {  # the period's raw cells under the table's key
        "year": pl.lit(period.year, pl.Int16),
        **({"quarter": pl.lit(int(period.qtr), pl.Int8)} if grain == "quarterly" else {}),
        "area_code": pl.col("area_fips"),
        "ownership_code": pl.col("own_code"),
        "industry_code": pl.col("industry_code"),
    }
    raw: pl.LazyFrame = _cells(
        con,
        QCEW_TABLES[table],
        period,
        ["area_fips", "own_code", "industry_code", "disclosure_code"],
        "disclosure_code is distinct from '-'"
        + (f" and (disclosure_code is not null or not ({zero}))" if grain == "quarterly" else ""),
    ).select(
        **{c: e for c, e in keyed.items() if c in key},
        published=pl.col("disclosure_code").is_null(),
    )
    refuse(
        target,
        "rows_reconcile",
        f"{period} holds one row per cell of its single file in raw.bls.qcew (a row lost or "
        "extra, or a frame that is not this period's build).",
        pl.concat(
            [
                raw.join(built.lazy(), on=key, how="anti").select(
                    *key, problem=pl.lit("in raw.bls.qcew, not built")
                ),
                built.lazy()
                .join(raw, on=key, how="anti")
                .select(*key, problem=pl.lit("built, not in raw.bls.qcew")),
            ]
        ),
    )
    refuse(
        target,
        "rows_reconcile",
        f"{period} holds as many employment values as raw.bls.qcew publishes there (a disclosed "
        "value nulled).",
        pl.concat(
            [
                built.lazy().select(
                    built=pl.sum_horizontal(pl.col(employment).count()).cast(pl.Int64)
                ),
                raw.select(published=(pl.col("published").sum() * len(employment)).cast(pl.Int64)),
            ],
            how="horizontal",
        ).filter(pl.col("built") != pl.col("published")),
    )
    source: Table = QCEW_FILES[QCEW_SOURCES[grain]]
    every: str = ", ".join(f"'{c}'" for c in (*QCEW_LEVELS, *QCEW_LEFT_OUT))
    refuse(
        target,
        "levels_known",
        "every agglvl_code of the period is in QCEW_LEVELS or QCEW_LEFT_OUT (a new BLS level "
        "would otherwise be left out of every table).",
        read(
            con,
            source.name,
            source.schema.to_polars(),
            columns=["agglvl_code"],
            where=f"year = {period.year} and qtr = '{period.qtr}' and agglvl_code not in ({every})",
        ).unique(),
    )
    refuse(
        target,
        "disclosure_domain",
        "disclosure_code is null (published), N (suppressed) or - (no cell).",
        _cells(
            con,
            QCEW_TABLES[table],
            period,
            ["area_fips", "own_code", "industry_code", "agglvl_code", "disclosure_code"],
            "disclosure_code not in ('N', '-')",
        ),
    )
    zeroed: list[str] = [  # before 2004 the build nulls the establishments of an N row too
        c
        for c in measures.values()
        if period.year < ESTABLISHMENTS_DISCLOSED_FROM or not c.endswith("_estabs")
    ]
    refuse(
        target,
        "suppressed_zero",
        "a suppressed (N) row holds 0 in every measure the build nulls (all but its "
        f"establishments, and those too before {ESTABLISHMENTS_DISCLOSED_FROM}), so nulling them "
        "discards nothing.",
        _cells(
            con,
            QCEW_TABLES[table],
            period,
            ["area_fips", "own_code", "industry_code", "agglvl_code", *zeroed],
            f"disclosure_code = 'N' and ({' or '.join(f'{c} <> 0' for c in zeroed)})",
        ),
    )


def write_qcew(
    con: duckdb.DuckDBPyConnection, table: QcewTable, period: QcewPeriod, built: pl.LazyFrame
) -> int:
    """Collect ``built`` once, check it, then replace ``period`` in ``table``; return its rows.

    The delete and the insert are one transaction: other periods stay, re-runs are idempotent and
    a failure keeps the previous rows. One period at a time is what bounds the memory (the module
    docstring). ``AssertionError`` is a failed ``qcew_checks`` invariant, ``ValueError`` a
    drifted schema or an empty build.
    """
    target, schema, _, _, grain = QCEW_TABLES[table]
    verified(con, target, schema)  # the migration is applied and agrees with schema: before work
    if (got := built.collect_schema()) != schema:
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = built.collect()
    if staged.is_empty():
        raise ValueError(
            f"{target}: nothing to write, raw.bls.qcew holds no cell of {period} for it"
        )
    qcew_checks(con, table, period, staged)
    return replace(
        con,
        target,
        schema,
        staged,
        where="year = ? and quarter = ?" if grain == "quarterly" else "year = ?",
        parameters=[period.year, int(period.qtr)] if grain == "quarterly" else [period.year],
    )


def settle_qcew(con: duckdb.DuckDBPyConnection, table: QcewTable) -> list[tuple[str, int]]:
    """Make what a period's build cannot see hold for ``table``, and ``preliminary`` for all 12.

    A build writes the periods raw holds and stamps each with ``preliminary`` as of that run. So
    after them, in one transaction: delete the periods of ``table`` raw no longer holds (a yearly
    file re-landed without a quarter), and set ``preliminary = year >= <the latest year of the
    quarterly single file>`` on every row of every QCEW table where it is not, whichever periods
    and tables the run rebuilt (``--year 2027`` turns 2026 final, in the annual tables too).
    Return what changed, as ``(what, rows)``: ``("lake.data.bls.qcew.county_quarterly 2025 Q2
    deleted", 2907824)``, ``("lake.data.bls.qcew.county_annual preliminary reset", 2947425)``;
    nothing when nothing was stale. ``ValueError`` when the quarterly single file is empty.
    """
    target: QcewDataTable = QCEW_TABLES[table]
    latest: int = _latest(con, target)
    raw: list[QcewPeriod] = qcew_periods(con, target.grain)
    qtr: str = "quarter::varchar" if target.grain == "quarterly" else "'A'"
    held: list[QcewPeriod] = []
    for year, quarter in con.execute(  # the name is a constant, never input
        f"select distinct year, {qtr} from {target.name} order by all"  # noqa: S608
    ).fetchall():
        match year, quarter:
            case int(), "1" | "2" | "3" | "4" | "A":
                held.append(QcewPeriod(year, quarter))
            case _:
                raise ValueError(f"{target.name} holds a period {year} {quarter!r}")
    changed: list[tuple[str, int]] = []
    with transaction(con):
        for period in [p for p in held if p not in raw]:
            ((rows,),) = con.execute(
                f"delete from {target.name} where "  # noqa: S608
                + ("year = ? and quarter = ?" if target.grain == "quarterly" else "year = ?"),
                [period.year, int(period.qtr)] if target.grain == "quarterly" else [period.year],
            ).fetchall()
            changed.append((f"{target.name} {period.label} deleted", rows))
        for other in QCEW_TABLES.values():
            ((rows,),) = con.execute(
                f"update {other.name} set preliminary = year >= ? "  # noqa: S608
                "where preliminary <> (year >= ?)",
                [latest, latest],
            ).fetchall()
            if rows:
                changed.append((f"{other.name} preliminary reset", rows))
    return changed
