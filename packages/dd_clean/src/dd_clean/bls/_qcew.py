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
``preliminary`` of every table, and a period that raw's current landings lack.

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

from dd_clean._lake import LINEAGE_COLUMNS, Table, landed, verified
from dd_clean._polars import read, refuse, replace, unique_key
from dd_flock.staging import transaction
from dd_scrape.bls import QCEW, bls_table, qcew
from duckdata import EFFECTIVE_DATE, LINEAGE
from duckdata.registry import table

type QcewFile = Literal[
    "qcew.qtrly_singlefile",
    "qcew.annual_singlefile",
    "qcew.area_titles",
    "qcew.industry_titles",
    "qcew.ownership_titles",  # describe only: _OWNERSHIPS spells the labels
]
"""Named without the year: every ``qcew.<year>_qtrly_singlefile`` lands in one raw table."""
type QcewGeography = Literal["national", "state", "county", "msa", "microsa", "csa"]
"""``county`` holds each state's ``SS999`` (unknown) row: its counties add up only with it."""
type QcewGrain = Literal["quarterly", "annual"]
"""Two sets of tables: annual cells have their own disclosure and are not four quarters."""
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
type QcewOwnership = Literal["all", "federal", "state", "local", "private"]


class QcewPeriod(NamedTuple):
    """One period of one yearly file: what a build reads and a write replaces."""

    year: int
    qtr: Literal["1", "2", "3", "4", "A"]
    """``1``-``4`` for a quarterly table, ``A`` for an annual one."""

    @property
    def label(self) -> str:
        """As the CLI prints it: ``2025 Q1``, or ``2025`` for an annual period."""
        return f"{self.year}" if self.qtr == "A" else f"{self.year} Q{self.qtr}"

    @property
    def file(self) -> str:
        """The yearly file that holds it: ``qcew.2024_qtrly_singlefile``."""
        return f"qcew.{self.year}_{'annual' if self.qtr == 'A' else 'qtrly'}_singlefile"

    @property
    def where(self) -> str:
        """The rows of a data table that are its, as a SQL predicate."""
        return f"year = {self.year:d}" + ("" if self.qtr == "A" else f" and quarter = {self.qtr}")


class QcewDataTable(NamedTuple):
    """A table of ``lake.data.bls.qcew`` as the polars build writes it."""

    name: str
    """Qualified: ``lake.data.bls.qcew.county_quarterly``."""
    schema: nw.Schema
    """Exact, order included: what V14 declares and a build returns."""
    key: tuple[str, ...]
    """Its unique key, in the order a build sorts by; DuckLake having no UNIQUE, the checks assert
    it."""
    geography: QcewGeography
    grain: QcewGrain


QCEW_FILES: Final[Mapping[QcewFile, Table]] = {
    name: landed(bls_table(QCEW.facts.key, name), schema)
    for name, schema in (
        ("qcew.qtrly_singlefile", qcew.DATA_SCHEMAS["qtrly"]),
        ("qcew.annual_singlefile", qcew.DATA_SCHEMAS["annual"]),
        ("qcew.area_titles", QCEW.schema("qcew.area_titles")),
        ("qcew.industry_titles", QCEW.schema("qcew.industry_titles")),
        ("qcew.ownership_titles", QCEW.schema("qcew.ownership_titles")),
    )
}
QCEW_SOURCES: Final[Mapping[QcewGrain, QcewFile]] = {
    "quarterly": "qcew.qtrly_singlefile",
    "annual": "qcew.annual_singlefile",
}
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
"""``lq_*`` and ``oty_*`` are left in raw: each is recomputable from these."""
ESTABLISHMENTS_DISCLOSED_FROM: Final = 2004
"""Before it BLS zero-fills a suppressed row's establishments too, so a 0 there is no count."""
QCEW_LEVELS: Final[Mapping[str, tuple[QcewGeography, str]]] = {
    **{
        f"{digit}{depth}": (geography, level)
        for digit, geography in (("1", "national"), ("5", "state"), ("7", "county"), ("4", "msa"))
        for depth, level in enumerate(
            (
                *("total", "ownership_total", "domain", "supersector", "sector"),
                *("naics3", "naics4", "naics5", "naics6"),
            )
        )
    },
    "80": ("microsa", "total"),
    "30": ("csa", "total"),
}
"""By ``agglvl_code``: an ``industry_code`` does not tell its level (``10`` is at two)."""
QCEW_LEFT_OUT: Final = ("91", "92", "93", "94", "95", "96")
"""Sums of rows the tables hold: kept, they would be a second chain beside ``aggregation_level``."""
_OWNERSHIPS: Final[Mapping[str, QcewOwnership]] = {
    "0": "all",
    "1": "federal",
    "2": "state",
    "3": "local",
    "5": "private",
}
"""Without the rollups ``8`` and ``9``, which are only at the left-out levels."""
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
QCEW_TABLES: Final[Mapping[QcewTable, QcewDataTable]] = {
    name: QcewDataTable(
        table("data", "bls.qcew", name.removeprefix("qcew.")),
        nw.Schema(
            {
                "year": nw.Int16(),
                **({"quarter": nw.Int8(), "date": nw.Date()} if grain == "quarterly" else {}),
                "preliminary": nw.Boolean(),
                **(
                    {}
                    if geography == "national"
                    else {
                        "area_code": nw.String(),
                        **({"metro_code": nw.String()} if geography == "msa" else {}),
                        "area_name": nw.String(),
                        **({"state_fips": nw.String()} if geography in ("state", "county") else {}),
                        "in_us_total": nw.Boolean(),
                    }
                ),
                **(
                    {}
                    if geography in ("microsa", "csa")
                    else {
                        "ownership_code": nw.String(),
                        "ownership": nw.String(),
                        "industry_code": nw.String(),
                        "industry_name": nw.String(),
                        "aggregation_level": nw.String(),
                        "agglvl_code": nw.String(),
                    }
                ),
                **dict.fromkeys(QCEW_MEASURES[grain], nw.Int64()),
                **LINEAGE_COLUMNS,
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
"""``incubator/V14__data_bls_qcew_by_geography.sql`` must declare the same columns."""


def qcew_periods(con: duckdb.DuckDBPyConnection, grain: QcewGrain) -> list[QcewPeriod]:
    """The periods ``raw.bls.qcew`` holds of ``grain``'s single file, in order: what to build.

    ``ValueError`` if there is none. The current year has quarterly rows before it has an annual
    file, so the grains differ. Only the distinct ``(year, qtr)`` cross from DuckDB.
    """
    source: Table = QCEW_FILES[QCEW_SOURCES[grain]]
    periods: list[QcewPeriod] = []
    for year, qtr in (
        pl.DataFrame(
            verified(con, source)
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
        raise ValueError(
            f"qcew {grain}: nothing to build, {source.name} is empty: "
            "just scrape --from-scratch bls qcew"
        )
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

    They are those of the current landing (``duckdata.current``) of the yearly file that holds the
    period. The file, the quarter, the levels and ``where`` (a DuckDB predicate written from
    literals only) are pushed into the lake's scan, so only those rows cross: a county quarter is
    2.9M of the 2025 quarterly file's 14.6M rows, an MSA quarter with industry detail 0.6M, the
    others 0.14M or fewer.
    """
    source: Table = QCEW_FILES[QCEW_SOURCES[table.grain]]
    levels: str = ", ".join(f"'{c}'" for c, (g, _) in QCEW_LEVELS.items() if g == table.geography)
    return read(
        con,
        source,
        columns=columns,
        where=f"qtr = '{period.qtr}' and agglvl_code in ({levels}) and {where}",
        files={"filename": period.file},
    )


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
    if (period.qtr == "A") != (target.grain == "annual"):
        raise ValueError(
            f"{target.name}: {period} is not a period of its {target.grain} single file"
        )
    measures: Mapping[str, str] = QCEW_MEASURES[target.grain]
    latest: int = _latest(con, target)
    published: pl.Expr = pl.col("disclosure_code").is_null()
    area: pl.Expr = pl.col("area_fips")
    quarter: pl.Expr = pl.col("qtr").cast(pl.Int8)
    has_jobs: pl.Expr = (
        pl.sum_horizontal("month1_emplvl", "month2_emplvl", "month3_emplvl") != 0
        if target.grain == "quarterly"
        # no 12-month sum in the annual file, and pay is real where the rounded average is 0
        else (pl.col("annual_avg_emplvl") != 0) | (pl.col("avg_annual_pay") != 0)
    )
    # a state's or county's place in the U.S. total is in its code, a CBSA's or CSA's in its title
    by_code: bool = target.geography in ("state", "county")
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
            {c: level for c, (g, level) in QCEW_LEVELS.items() if g == target.geography},
            default=None,
            return_dtype=pl.String,
        ),
        "agglvl_code": pl.col("agglvl_code"),
        **{
            measure: pl.when(published, has_jobs).then(pl.col(raw))
            # BLS writes 0 for a division by zero
            if measure in ("avg_weekly_wage", "avg_annual_pay")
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
            if target.grain == "quarterly"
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
            read(con, QCEW_FILES["qcew.area_titles"], columns=["area_fips", "area_title"]).select(
                area_code=area, **{c: e for c, e in titled.items() if c in target.schema}
            ),
            on="area_code",
            how="left",
            maintain_order="left",
        )
        .join(
            read(
                con, QCEW_FILES["qcew.industry_titles"], columns=["industry_code", "industry_title"]
            ).select(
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
    those too before ``ESTABLISHMENTS_DISCLOSED_FROM``, where the build nulls them).

    Memory: on a county quarter the checks add 0.4 GB RSS to the built frame; the raw keys of
    ``rows_reconcile`` are 4 columns, the fillers being dropped in the lake's scan.
    """
    target, schema, key, geography, grain = QCEW_TABLES[table]
    measures: Mapping[str, str] = QCEW_MEASURES[grain]
    required: list[str] = [c for c in schema if geography == "csa" or c not in measures]
    employment: list[str] = [c for c in measures if "employment" in c]
    unique_key(target, key, built.lazy())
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
            source,
            columns=["agglvl_code"],
            where=f"qtr = '{period.qtr}' and agglvl_code not in ({every})",
            files={"filename": period.file},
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


def write_qcew(con: duckdb.DuckDBPyConnection, table: QcewTable, period: QcewPeriod) -> int:
    """Build ``period`` of ``table``, check it, then replace it; return its rows.

    The delete and the insert are one transaction: other periods stay, re-runs are idempotent and
    a failure keeps the previous rows. One period at a time is what bounds the memory (the module
    docstring). ``AssertionError`` is a failed ``qcew_checks`` invariant, ``ValueError`` a
    drifted schema or an empty build.
    """
    target: QcewDataTable = QCEW_TABLES[table]
    verified(con, target)  # the migration is applied and agrees with schema: before work
    staged: pl.DataFrame = build_qcew(con, table, period).collect()
    qcew_checks(con, table, period, staged)
    return replace(con, target, staged, where=period.where)


def settle_qcew(con: duckdb.DuckDBPyConnection, table: QcewTable) -> list[tuple[str, int]]:
    """Make what a period's build cannot see hold for ``table``, and ``preliminary`` for all 12.

    A build writes the periods raw holds and stamps each with ``preliminary`` as of that run. So
    after them, in one transaction: delete the periods of ``table`` that raw's current landings
    lack (a yearly file landed without a quarter), and set ``preliminary = year >= <the latest year
    of the quarterly single file>`` on every row of every QCEW table where it is not, whichever
    periods and tables the run rebuilt (``--year 2027`` turns 2026 final, in the annual tables too).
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
                f"delete from {target.name} where {period.where}"  # noqa: S608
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
