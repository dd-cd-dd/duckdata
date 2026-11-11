"""The QCEW tables of ``lake.data.bls.qcew``: schemas, the lazy build, the checks and the write.

``quarterly`` is one row per year x quarter x area x ownership x industry, ``annual`` one
per year x area x ownership x industry: BLS's own annual averages, which the quarterly rows do not
reproduce where disclosure differs. Every area, ownership and industry level is in both, so rows
overlap: fix ``area_type``, ``industry_level`` and the ownership before summing. What each column
means: ``docs/knowledge-base/bls/qcew/qcew_clean_data_dictionary.md``; why the tables look this
way and the rules the build follows: ``docs/knowledge-base/bls/qcew/clean_tables.md``. Both are
built one year at a time, so a build holds one yearly file whatever the history in
``lake.raw.bls.qcew``.
"""

from collections.abc import Mapping
from typing import Final, Literal

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, collect, scan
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
"""A ``lake.raw.bls.qcew`` table ``dd_clean`` reads, named as its BLS file without the year: every
``qcew.<year>_qtrly_singlefile`` lands in the one table ``qcew.qtrly_singlefile`` names, a yearly
file's rows being those of its ``year``. ``qcew.size_titles`` and
``qcew.agglevel_titles`` are not read: size is constant and ``QCEW_LEVELS`` spells the levels."""
type QcewTable = Literal["qcew.quarterly", "qcew.annual"]
"""A QCEW table of ``lake.data.bls``, as ``<dataset>.<table>``."""
type AreaType = Literal["national", "national_subtotal", "state", "county", "msa", "microsa", "csa"]
"""What kind of area a row is for. ``national`` is ``US000`` alone; ``national_subtotal`` the three
U.S. rollups by metropolitan status (``USMSA``, ``USCMS``, ``USNMS``); ``county`` includes each
state's ``SS999`` "unknown or undefined" row, which a state's counties need to add up to it."""
type IndustryLevel = Literal[
    "total", "domain", "supersector", "sector", "naics3", "naics4", "naics5", "naics6"
]
"""How deep in BLS's industry hierarchy a row is: all industries, the 2 domains, the supersectors,
the NAICS sectors, then 3- to 6-digit NAICS. Each level partitions the one above."""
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
QCEW_SOURCES: Final[Mapping[QcewTable, QcewFile]] = {
    "qcew.quarterly": "qcew.qtrly_singlefile",
    "qcew.annual": "qcew.annual_singlefile",
}
"""Each table -> the raw table its rows come from, one yearly file (one ``year``) at a time."""
QCEW_MEASURES: Final[Mapping[QcewTable, Mapping[str, str]]] = {
    "qcew.quarterly": {
        "establishments": "qtrly_estabs",
        "employment_month1": "month1_emplvl",
        "employment_month2": "month2_emplvl",
        "employment_month3": "month3_emplvl",
        "total_wages": "total_qtrly_wages",
        "ui_taxable_wages": "taxable_qtrly_wages",
        "ui_contributions": "qtrly_contributions",
        "avg_weekly_wage": "avg_wkly_wage",
    },
    "qcew.annual": {
        "avg_establishments": "annual_avg_estabs",
        "avg_employment": "annual_avg_emplvl",
        "total_wages": "total_annual_wages",
        "ui_taxable_wages": "taxable_annual_wages",
        "ui_contributions": "annual_contributions",
        "avg_weekly_wage": "annual_avg_wkly_wage",
        "avg_annual_pay": "avg_annual_pay",
    },
}
"""Each table's measure columns, in schema order -> the raw column each is read from. The only
nullable columns: a null is "BLS published no number", never a 0. All are whole numbers (Int64):
counts of establishments and jobs, whole U.S. dollars. BLS's ``lq_*`` and ``oty_*`` columns are
left in ``lake.raw.bls.qcew``: each is recomputable from these."""
QCEW_RATIOS: Final[Mapping[QcewTable, tuple[str, ...]]] = {
    "qcew.quarterly": ("avg_weekly_wage",),
    "qcew.annual": ("avg_weekly_wage", "avg_annual_pay"),
}
"""The measures that are wages divided by employment. BLS writes 0 for a division by zero; these
are also null on a published row with no employment."""
ESTABLISHMENTS_DISCLOSED_FROM: Final = 2004
"""The first year BLS discloses the establishment count of a suppressed cell. Before it the count
is zero-filled with every other measure of the row (every suppressed row of the 2001-2003 annual
and 2003 quarterly files), so it is null there; from it on, a suppressed row keeps its real count
(2,140,574 of the 2,179,369 suppressed rows of the 2004 annual file are above 0)."""
_AREAS: Final[Mapping[str, AreaType]] = {
    "1": "national",
    "4": "msa",
    "5": "state",
    "7": "county",
}
"""First digit of an ``agglvl_code`` -> the area type of the levels that carry industry detail."""
_INDUSTRIES: Final[Mapping[str, IndustryLevel]] = {
    "0": "total",  # all ownerships together
    "1": "total",  # by ownership
    "2": "domain",
    "3": "supersector",
    "4": "sector",
    "5": "naics3",
    "6": "naics4",
    "7": "naics5",
    "8": "naics6",
}
"""Second digit of those ``agglvl_code``s -> the industry level."""
QCEW_LEVELS: Final[Mapping[str, tuple[AreaType, IndustryLevel]]] = {
    **{
        area + industry: (area_type, industry_level)
        for area, area_type in _AREAS.items()
        for industry, industry_level in _INDUSTRIES.items()
    },
    "30": ("csa", "total"),
    "80": ("microsa", "total"),
    "91": ("national_subtotal", "total"),  # USMSA: every MSA
    "92": ("national_subtotal", "total"),  # USCMS: every CSA
    "93": ("national_subtotal", "total"),  # USNMS: every county outside an MSA
    "94": ("national", "total"),  # ownership 9: all but federal
    "95": ("national", "total"),  # ownership 8: all government
    "96": ("state", "total"),  # ownership 8, by state
}
"""``agglvl_code`` -> ``(area_type, industry_level)``, all 44 codes of the single files, 1990 on.
``agglvl_code`` is the only column that states either level: an ``industry_code``'s length does
not (``10`` is the total and ``11`` a sector), and area codes of one shape hold two types (``C``
is an MSA or a MicroSA). A code not listed here (the by-size levels 21-28 and 61-64 are in other
BLS files) has no level: its rows build with both levels null, which ``qcew_checks`` refuses."""
_CELL: Final[Mapping[str, nw.String]] = {
    "area_type": nw.String(),
    "area_code": nw.String(),
    "area_name": nw.String(),
    "ownership_code": nw.String(),
    "ownership_name": nw.String(),
    "industry_code": nw.String(),
    "industry_name": nw.String(),
    "industry_level": nw.String(),
    "agglvl_code": nw.String(),
}
"""The columns that say which cell a row is, after its period and before its measures."""
QCEW_TABLES: Final[Mapping[QcewTable, Table]] = {
    "qcew.quarterly": Table(
        table("data", "bls.qcew", "quarterly"),
        nw.Schema(
            {
                "year": nw.Int16(),
                "quarter": nw.Int8(),
                **_CELL,
                **dict.fromkeys(QCEW_MEASURES["qcew.quarterly"], nw.Int64()),
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    ),
    "qcew.annual": Table(
        table("data", "bls.qcew", "annual"),
        nw.Schema(
            {
                "year": nw.Int16(),
                **_CELL,
                **dict.fromkeys(QCEW_MEASURES["qcew.annual"], nw.Int64()),
                **nw.Schema.from_polars(LINEAGE_SCHEMA),
            }
        ),
    ),
}
"""Every ``QcewTable``, in build order -> its ``lake.data.bls.qcew`` table, which
``incubator/V9__data_bls_qcew.sql`` must also declare (NOT NULL on all but the measures)."""
QCEW_KEYS: Final[Mapping[QcewTable, tuple[str, ...]]] = {
    "qcew.quarterly": ("year", "area_code", "ownership_code", "industry_code", "quarter"),
    "qcew.annual": ("year", "area_code", "ownership_code", "industry_code"),
}
"""The unique key of each table, in the order a build sorts its rows: a cell's quarters sit
together, which is both the smaller parquet and the order queries filter in. The lake writes a year
through several threads, so a scan returns sorted runs, not one sorted table: ``ORDER BY`` when
order matters. DuckLake has no UNIQUE, so ``qcew_checks`` asserts the key."""


def qcew_years(con: duckdb.DuckDBPyConnection, table: QcewTable) -> list[int]:
    """The years ``raw.bls.qcew`` holds a yearly file of ``table`` for, ascending: what to build.

    ``ValueError`` if there is none: QCEW is opt-in (``dd-scrape bls fetch --db qcew``). The
    current year has quarterly rows before it has an annual file, so the two tables differ.
    """
    source: Table = QCEW_FILES[QCEW_SOURCES[table]]
    years: list[int] = collect(scan(con, *source).select("year").unique().sort("year"))[
        "year"
    ].to_list()
    if not years:
        raise ValueError(f"{QCEW_TABLES[table].name}: nothing to build, {source.name} is empty")
    return years


def _cells(con: duckdb.DuckDBPyConnection, table: QcewTable, year: int) -> LakeFrame:
    """The raw rows of ``year`` that are cells of ``table``: every raw column, fillers dropped.

    A ``disclosure_code`` of ``-`` is a filler: the cell did not exist in the period. So is a
    published quarterly row whose 8 measures are all 0 (the 2,060 MSA rows of 2025 Q1), but not an
    annual one: there a real cell's means round to 0. Filtering on ``year`` reads one yearly file,
    as each file of the raw table holds one year.
    """
    disclosure: nw.Expr = nw.col("disclosure_code")
    rows: LakeFrame = scan(con, *QCEW_FILES[QCEW_SOURCES[table]]).filter(
        nw.col("year") == year, disclosure.is_null() | (disclosure != "-")
    )
    return (
        rows.filter(
            ~(disclosure.is_null() & (nw.sum_horizontal(*QCEW_MEASURES[table].values()) == 0))
        )
        if table == "qcew.quarterly"
        else rows
    )


def build_qcew(con: duckdb.DuckDBPyConnection, table: QcewTable, year: int) -> LakeFrame:
    """The rows of ``table`` for ``year``, lazily.

    A suppressed row (``disclosure_code`` ``N``) keeps its key with null measures, a wage per job
    is also null where there are no jobs to divide by, and nothing else is changed: the three
    lineage columns are the raw data row's, never a title table's or the build's clock. Levels and
    names are looked up, not required: an ``agglvl_code`` outside ``QCEW_LEVELS`` or a code
    without a title keeps its row with a null, which the ``labels_found`` check reports.
    """
    published: nw.Expr = nw.col("disclosure_code").is_null()
    has_jobs: nw.Expr = (
        nw.sum_horizontal("month1_emplvl", "month2_emplvl", "month3_emplvl") != 0
        if table == "qcew.quarterly"
        # no 12-month sum in the file, and pay is real where the rounded average is 0
        else (nw.col("annual_avg_emplvl") != 0) | (nw.col("avg_annual_pay") != 0)
    )
    agglvl: nw.Expr = nw.col("agglvl_code")
    return (
        _cells(con, table, year)
        .select(
            "year",
            "industry_code",
            "agglvl_code",
            *LINEAGE,  # the data row's own: the joined title tables contribute none
            # qtr is "A" in the annual file
            *(
                [nw.col("qtr").cast(nw.Int8()).alias("quarter")]
                if table == "qcew.quarterly"
                else []
            ),
            area_code=nw.col("area_fips"),
            ownership_code=nw.col("own_code"),
            area_type=agglvl.replace_strict(
                {code: area for code, (area, _) in QCEW_LEVELS.items()},
                default=None,
                return_dtype=nw.String(),
            ),
            industry_level=agglvl.replace_strict(
                {code: industry for code, (_, industry) in QCEW_LEVELS.items()},
                default=None,
                return_dtype=nw.String(),
            ),
            **{
                measure: nw.when(published, has_jobs).then(nw.col(raw))
                if measure in QCEW_RATIOS[table]
                # BLS zero-fills a suppressed row, its establishment count too before 2004
                else nw.col(raw)
                if raw.endswith("_estabs") and year >= ESTABLISHMENTS_DISCLOSED_FROM
                else nw.when(published).then(nw.col(raw))
                for measure, raw in QCEW_MEASURES[table].items()
            },
        )
        .join(
            scan(con, *QCEW_FILES["qcew.area_titles"]).select(
                area_code=nw.col("area_fips"),  # the suffix says what area_type already does
                area_name=nw.col("area_title").str.replace_all(
                    " -- Statewide$|, not unknown$| MSA$| MicroSA$| CSA$| Combined Statistical$", ""
                ),
            ),
            on="area_code",
            how="left",
        )
        .join(
            scan(con, *QCEW_FILES["qcew.ownership_titles"]).select(
                ownership_code=nw.col("own_code"), ownership_name=nw.col("own_title")
            ),
            on="ownership_code",
            how="left",
        )
        .join(
            scan(con, *QCEW_FILES["qcew.industry_titles"]).select(
                "industry_code",  # "10 Total, ...", "NAICS 31-33 Manu...", "NAICS12 21111 Oil ..."
                industry_name=nw.col("industry_title").str.replace_all(
                    r"^(NAICS\d* )?[0-9-]+ ", ""
                ),
            ),
            on="industry_code",
            how="left",
        )
        .select(QCEW_TABLES[table].schema.names())
        .sort(*QCEW_KEYS[table])
    )


def qcew_checks(
    con: duckdb.DuckDBPyConnection, table: QcewTable, year: int, built: LakeFrame
) -> None:
    """Assert the invariants ``built`` must hold to be written as ``year`` of ``table``.

    ``AssertionError`` names the first invariant broken (``unique_key``, ``labels_found``,
    ``effective_matches_period``, ``rows_reconcile``) with up to five offending rows. Hand in a
    staged build, as ``write_qcew`` does: over the lazy pipeline every query re-runs it.
    ``effective_matches_period`` holds ``dd_effective_date`` to the first day of the period's
    scheduled release month: August, December, March of the next year and June of the next year
    for quarters 1 to 4, June of the next year for an annual row. ``rows_reconcile`` guards two
    things: its employment half the null rules (a disclosed value nulled, a suppressed one kept),
    its row half the caller (a frame that is not ``build_qcew(con, table, year)``: filtered, or
    another year's).
    Being ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, schema = QCEW_TABLES[table]
    key: tuple[str, ...] = QCEW_KEYS[table]
    required: list[str] = [c for c in schema if c not in QCEW_MEASURES[table]]
    employment: list[str] = [c for c in QCEW_MEASURES[table] if "employment" in c]

    duplicated: pl.DataFrame = collect(
        built.group_by(*key).agg(rows=nw.len()).filter(nw.col("rows") > 1).head(5)
    )
    assert duplicated.is_empty(), (  # noqa: S101
        f"{target} failed check unique_key: one row per {key} (a code twice in a title table, or "
        f"a cell twice in raw.bls.qcew, repeats rows). Offending rows (up to 5):\n"
        f"{duplicated.write_ndjson()}"
    )

    unlabelled: pl.DataFrame = collect(
        built.filter(nw.any_horizontal(nw.col(*required).is_null(), ignore_nulls=False))
        .select(required)
        .head(5)
    )
    assert unlabelled.is_empty(), (  # noqa: S101
        f"{target} failed check labels_found: only measures are null (an agglvl_code outside "
        "QCEW_LEVELS leaves both levels null, a code missing from its title table its name). "
        f"Offending rows (up to 5):\n{unlabelled.write_ndjson()}"
    )

    effective: nw.Expr = nw.col(EFFECTIVE_DATE)
    year_of: nw.Expr = nw.col("year").cast(nw.Int32())
    quarter: nw.Expr = nw.col("quarter").cast(nw.Int32())  # read by the quarterly table only
    mismatched: pl.DataFrame = collect(
        built.filter(
            (effective.dt.day() != 1)
            | (
                # 8, 12, 15, 18 months after the year starts: Aug, Dec, Mar + 1, Jun + 1
                effective.dt.year() * 12 + effective.dt.month()
                != year_of * 12 + 3 * quarter + 5 + (quarter > 1).cast(nw.Int32())
                if table == "qcew.quarterly"
                else (effective.dt.year() != year_of + 1) | (effective.dt.month() != 6)
            )
        )
        .select(*key, EFFECTIVE_DATE)
        .head(5)
    )
    assert mismatched.is_empty(), (  # noqa: S101
        f"{target} failed check effective_matches_period: {EFFECTIVE_DATE} is the first day of "
        "the month BLS schedules the period's first release in (quarters 1-4: August, December, "
        "March and June of the next year; an annual row: June of the next year). Offending rows "
        f"(up to 5):\n{mismatched.write_ndjson()}"
    )

    unreconciled: pl.DataFrame = collect(
        built.group_by("year")
        .agg(rows=nw.len(), employment=nw.sum_horizontal(nw.col(*employment).count()))
        .join(
            _cells(con, table, year)
            .group_by("year")
            .agg(cells=nw.len(), suppressed=nw.col("disclosure_code").count()),
            on="year",
            how="full",
            suffix="_raw",
        )
        .select(  # full join: a year on one side only still shows, counted 0 on the other
            year=nw.coalesce("year", "year_raw"),
            rows=nw.col("rows").fill_null(0),
            cells=nw.col("cells").fill_null(0),
            employment=nw.col("employment").fill_null(0),
            published=((nw.col("cells") - nw.col("suppressed")) * len(employment)).fill_null(0),
        )
        .filter((nw.col("rows") != nw.col("cells")) | (nw.col("employment") != nw.col("published")))
        .sort("year")
        .head(5)
    )
    assert unreconciled.is_empty(), (  # noqa: S101
        f"{target} failed check rows_reconcile: {year} holds one row per cell of its yearly file "
        "in raw.bls.qcew and as many employment values as that file publishes (a row lost, a "
        "disclosed value nulled, or a frame that is not this year's build). Offending rows "
        f"(up to 5):\n{unreconciled.write_ndjson()}"
    )


def write_qcew(
    con: duckdb.DuckDBPyConnection, table: QcewTable, year: int, built: LakeFrame
) -> None:
    """Stage ``built`` once, check the stage, then replace ``year`` in ``lake.data.bls.<table>``.

    All in one transaction: other years stay, re-runs are idempotent, and a failure keeps the
    previous rows and leaves no stage behind. One year at a time is what bounds the stage, and a
    year is inserted as its own parquet files, which the next replace of it drops whole.
    ``AssertionError`` is a failed ``qcew_checks`` invariant, ``ValueError`` a drifted schema or an
    empty build.
    """
    target, schema = QCEW_TABLES[table]
    staged: str = f"{table.replace('.', '_')}_stage"
    scan(con, target, schema)  # the migration is applied and agrees with schema: before any work
    # A temp table is the one thing DuckDB lets a transaction write beside the lake, and a
    # rollback drops it and the registered build with the rows.
    with transaction(con):  # both names come from a QcewTable literal, never input
        con.register("qcew_built", built.to_native())
        con.execute(f"create temp table {staged} as from qcew_built")
        stage: LakeFrame = scan(con, staged, schema)
        if collect(stage.head(1)).is_empty():
            raise ValueError(
                f"{target}: nothing to write, raw.bls.qcew holds no cell of {year} for it"
            )
        qcew_checks(con, table, year, stage)
        con.execute(f"delete from {target} where year = ?", [year])  # noqa: S608
        con.execute(f"insert into {target} by name from {staged}")
        con.execute(f"drop table {staged}")
        con.unregister("qcew_built")
