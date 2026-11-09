"""QCEW (``qcew``): the ``filename`` column appended as a file streams, sinking synthetic CSVs into
a real lake (one table per schema partitioned by ``filename``, a file's rows replaced in one
transaction; exact schemas, quoted codes, the three disclosure-code nulls), the zip download, fetch
against the lake (unchanged, changed, never sunk, forced, not migrated), the download page as the
defaults, and the listing that HEADs them.
"""

import gzip
import io
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest

from dd_scrape.bls import (
    EXTRACTED_AT,
    SRC_MODIFIED_AT,
    FetchResult,
    ListingEntry,
    QcewArgs,
    RawFile,
    Run,
    bls_table,
    qcew,
)
from dd_scrape.bls._qcew import (
    FILENAME,
    INDEX_URL,
    QCEW_ANNUAL_SCHEMA,
    QCEW_QTRLY_SCHEMA,
    QCEW_SCHEMAS,
)

type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` queries the ``tmp_path`` lake, attached as ``lake``."""
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(method, url,
request headers)``."""

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Fri, 21 Aug 2026 13:05:09 GMT"
MODIFIED: Final = datetime(2026, 8, 21, 13, 5, 9, tzinfo=UTC)
STAMP: Final = {EXTRACTED_AT: pl.Datetime("us", "UTC"), SRC_MODIFIED_AT: pl.Datetime("us", "UTC")}
DISCLOSURE: Final = ("disclosure_code", "lq_disclosure_code", "oty_disclosure_code")
"""The only columns of a qcew data file that may be null (``""`` = disclosed, no flag)."""
MIGRATED: Final = [
    "qcew_agglevel_titles",
    "qcew_annual_singlefile",
    "qcew_area_titles",
    "qcew_industry_titles",
    "qcew_ownership_titles",
    "qcew_qtrly_singlefile",
    "qcew_size_titles",
]
"""Every table of a migrated lake's ``bls.raw``, sorted: the seven ``V4__bls_raw_qcew.sql``
declares (V1 declares none). A sink adds none: a kind's yearly files share its one table."""
QTRLY: Final = (
    '"area_fips","own_code","industry_code","agglvl_code","size_code","year","qtr",'
    '"disclosure_code","qtrly_estabs","month1_emplvl","month2_emplvl","month3_emplvl",'
    '"total_qtrly_wages","taxable_qtrly_wages","qtrly_contributions","avg_wkly_wage",'
    '"lq_disclosure_code","lq_qtrly_estabs","lq_month1_emplvl","lq_month2_emplvl",'
    '"lq_month3_emplvl","lq_total_qtrly_wages","lq_taxable_qtrly_wages","lq_qtrly_contributions",'
    '"lq_avg_wkly_wage","oty_disclosure_code","oty_qtrly_estabs_chg","oty_qtrly_estabs_pct_chg",'
    '"oty_month1_emplvl_chg","oty_month1_emplvl_pct_chg","oty_month2_emplvl_chg",'
    '"oty_month2_emplvl_pct_chg","oty_month3_emplvl_chg","oty_month3_emplvl_pct_chg",'
    '"oty_total_qtrly_wages_chg","oty_total_qtrly_wages_pct_chg","oty_taxable_qtrly_wages_chg",'
    '"oty_taxable_qtrly_wages_pct_chg","oty_qtrly_contributions_chg",'
    '"oty_qtrly_contributions_pct_chg","oty_avg_wkly_wage_chg","oty_avg_wkly_wage_pct_chg"\r\n'
    '"01000","5","31-33","55","0","2026","1","",1234,100,101,102,5000000,2000000,30000,950,'
    '"",1.05,1.00,1.00,1.00,1.10,0.90,0.80,1.12,'
    '"",-12,-2.4,3,0.1,4,0.2,5,0.3,-100000,-2.0,20000,1.0,300,1.0,10,1.1\r\n'
    '"C1018","5","10","45","0","2026","1","N",10,0,0,0,0,0,0,0,'
    '"N",0.00,0.00,0.00,0.00,0.00,0.00,0.00,0.00,'
    '"N",0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0\r\n'
    '"01001","1","10","71","0","1990","1","-",0,0,0,0,0,0,0,0,'
    '"",0.00,0.00,0.00,0.00,0.00,0.00,0.00,0.00,'
    '"",0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0\r\n'
)
"""A 2026 quarterly singlefile: every code quoted, measures bare, CRLF. A disclosed row (empty
flags, a negative change and ``-2.4`` %), a suppressed one (``N`` and zeros) and a 1990-style
``-`` cell."""
ANNUAL: Final = (
    '"area_fips","own_code","industry_code","agglvl_code","size_code","year","qtr",'
    '"disclosure_code","annual_avg_estabs","annual_avg_emplvl","total_annual_wages",'
    '"taxable_annual_wages","annual_contributions","annual_avg_wkly_wage","avg_annual_pay",'
    '"lq_disclosure_code","lq_annual_avg_estabs","lq_annual_avg_emplvl","lq_total_annual_wages",'
    '"lq_taxable_annual_wages","lq_annual_contributions","lq_annual_avg_wkly_wage",'
    '"lq_avg_annual_pay","oty_disclosure_code","oty_annual_avg_estabs_chg",'
    '"oty_annual_avg_estabs_pct_chg","oty_annual_avg_emplvl_chg","oty_annual_avg_emplvl_pct_chg",'
    '"oty_total_annual_wages_chg","oty_total_annual_wages_pct_chg",'
    '"oty_taxable_annual_wages_chg","oty_taxable_annual_wages_pct_chg",'
    '"oty_annual_contributions_chg","oty_annual_contributions_pct_chg",'
    '"oty_annual_avg_wkly_wage_chg","oty_annual_avg_wkly_wage_pct_chg","oty_avg_annual_pay_chg",'
    '"oty_avg_annual_pay_pct_chg"\r\n'
    '"US000","0","10","10","0","2025","A","",11950000,157600000,12553000000000,4800000000000,'
    "61000000000,1532,79650,"
    '"",1.00,1.00,1.00,1.00,1.00,1.00,1.00,'
    '"",101000,0.9,1800000,1.2,520000000000,4.3,-9982526190,-100.0,-143901271,-100.0,57,3.9,'
    "2964,3.9\r\n"
)
"""A 2025 annual singlefile row: ``qtr = "A"``, wages far past 2^31."""
HTML: Final = """<html><body><table>
<tr><td><a href="https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip">2026</a></td>
<td><a href="https://data.bls.gov/cew/data/files/2025/csv/2025_annual_singlefile.zip">2025</a></td>
<td><a href="https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip">again</a></td>
<td><a href="https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_by_area.zip">by area</a></td>
<td><a href="https://data.bls.gov/cew/data/files/2000/sic/csv/sic_2000_qtrly_singlefile.zip">SIC</a></td>
<td><a href="/cew/data/files/2024/csv/2024_qtrly_singlefile.zip">relative</a></td>
<td><a href="https://www.bls.gov/cew/classifications/areas/area-titles-csv.csv">areas</a></td>
</tr></table></body></html>"""
"""The download page: two NAICS singlefiles (one linked twice), and links that are not data files
of ``qcew`` (a by-area zip, the SIC tree, a relative href ``file_url`` would not produce, a
title)."""


def started_run(tmp_path: Path) -> Run:
    run = Run(AT, tmp_path)
    run.dir.mkdir()
    return run


def tagged(name: str, body: str) -> bytes:
    """``body`` as ``download`` would write it for ``name``: through ``with_filename``."""
    return b"".join(qcew.with_filename(name, [body.encode()]))


def zipped(*members: tuple[str, bytes]) -> bytes:
    """A zip archive (stored, so a member's bytes appear verbatim) of ``members``."""
    buf: io.BytesIO = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for name, data in members:
            zf.writestr(name, data)
    return buf.getvalue()


def sink(name: str, src: Path, extracted_at: datetime = AT) -> int:
    """``qcew.replace_file_partition`` of ``src`` as ``name``, stamped ``MODIFIED``."""
    return qcew.replace_file_partition(
        name, src, extracted_at=extracted_at, src_modified_at=MODIFIED
    )


def partitions(lake: Lake) -> list[tuple[str, str, str]]:
    """Every current ``(table, column, transform)`` partition key of the lake, sorted: what the
    catalog records on the table itself."""
    return sorted(
        lake(
            "select t.table_name, c.column_name, pc.transform "
            "from __ducklake_metadata_lake.ducklake_partition_column pc "
            "join __ducklake_metadata_lake.ducklake_partition_info pi using (partition_id) "
            "join __ducklake_metadata_lake.ducklake_table t on t.table_id = pc.table_id "
            "join __ducklake_metadata_lake.ducklake_column c "
            "on c.table_id = pc.table_id and c.column_id = pc.column_id "
            "where pi.end_snapshot is null and t.end_snapshot is null"
        ).rows()
    )


def raw_tables(lake: Lake) -> list[str]:
    """Every table of the lake's ``bls.raw`` schema, sorted."""
    return sorted(
        lake(
            "select t.table_name from duckdb_tables() t "
            "join duckdb_schemas() s on t.schema_oid = s.oid "
            "where s.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw'"
        )["table_name"].to_list()
    )


@pytest.mark.parametrize(
    ("name", "table"),
    [
        ("qcew.2026_qtrly_singlefile", "lake.bls.raw.qcew_qtrly_singlefile"),
        ("qcew.1990_qtrly_singlefile", "lake.bls.raw.qcew_qtrly_singlefile"),
        ("qcew.2025_annual_singlefile", "lake.bls.raw.qcew_annual_singlefile"),
        ("qcew.area_titles", "lake.bls.raw.qcew_area_titles"),
        ("qcew.agglevel_titles", "lake.bls.raw.qcew_agglevel_titles"),
    ],
)
def test_qcew_table_is_one_per_schema(name: str, table: str) -> None:
    assert qcew.qcew_table(name) == table
    if name in QCEW_SCHEMAS:
        assert table == bls_table(name)  # a title is its own table, named as every bls.raw table


def test_qcew_table_rejects_a_name_that_is_not_a_qcew_file() -> None:
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.qcew_table("qcew.2025_q1_by_size")
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.qcew_table("ce.footnote")


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("qcew.1990_annual_singlefile", True),
        ("qcew.2026_qtrly_singlefile", True),
        ("qcew.2025_q1_by_size", False),  # out of scope: no schema
        ("qcew.20251_qtrly_singlefile", False),
        ("qcew.2025_qtrly_singlefile/../x", False),
        ("ce.data.0.AllCESSeries", False),
        ("qcew.area_titles", False),  # a fixed table
        ("qcew.\uff12\uff10\uff12\uff15_qtrly_singlefile", False),  # fullwidth digits
        ("qcew.\u0662\u0660\u0662\u0665_annual_singlefile", False),  # Arabic-Indic digits
    ],
)
def test_is_data_file(name: str, expected: bool) -> None:
    assert qcew.is_data_file(name) is expected


@pytest.mark.parametrize(
    ("name", "url"),
    [
        (
            "qcew.2025_qtrly_singlefile",
            "https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip",
        ),
        (
            "qcew.1990_annual_singlefile",
            "https://data.bls.gov/cew/data/files/1990/csv/1990_annual_singlefile.zip",
        ),
        ("qcew.area_titles", "https://www.bls.gov/cew/classifications/areas/area-titles-csv.csv"),
        (
            "qcew.industry_titles",
            "https://www.bls.gov/cew/classifications/industry/industry-titles.csv",
        ),
        (
            "qcew.ownership_titles",
            "https://www.bls.gov/cew/classifications/ownerships/ownership-titles-csv.csv",
        ),
        ("qcew.size_titles", "https://www.bls.gov/cew/classifications/size/size-titles-csv.csv"),
        (
            "qcew.agglevel_titles",
            "https://www.bls.gov/cew/classifications/aggregation/agg-level-titles-csv.csv",
        ),
    ],
)
def test_file_url(name: str, url: str) -> None:
    assert qcew.file_url(name) == url


def test_file_url_rejects_a_name_that_is_not_a_qcew_file() -> None:
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.file_url("qcew.2025_q1_by_size")
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.file_url("ce.series")


def test_file_schema_picks_the_kind() -> None:
    assert qcew.file_schema("qcew.2024_qtrly_singlefile") is QCEW_QTRLY_SCHEMA
    assert qcew.file_schema("qcew.1990_annual_singlefile") is QCEW_ANNUAL_SCHEMA
    assert qcew.file_schema("qcew.area_titles") is QCEW_SCHEMAS["qcew.area_titles"]
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.file_schema("qcew.2025_q1_by_size")


@pytest.mark.parametrize(
    "name",
    ["qcew.1990_qtrly_singlefile", "qcew.2026_annual_singlefile", *QCEW_SCHEMAS],
)
def test_v4_declares_each_table_as_the_sink_writes_it(lake: Lake, name: str) -> None:
    """The migrated, still empty table is exactly the typed frame ``replace_file_partition``
    inserts (names, order, dtypes: no implicit cast by ``insert ... by name``), NOT NULL on every
    column but the disclosure codes, and partitioned by ``filename``.
    """
    table: str = qcew.qcew_table(name)
    short: str = table.removeprefix("lake.bls.raw.")
    empty: pl.DataFrame = lake(f"from {table}")
    assert empty.height == 0
    assert empty.schema == pl.Schema({**qcew.file_schema(name), **STAMP})
    columns: pl.DataFrame = lake(
        "select c.table_name, c.column_name, c.is_nullable from duckdb_columns() c "
        "join duckdb_schemas() s on c.schema_oid = s.oid "
        "where c.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw' "
        "order by c.table_name, c.column_index"
    )
    assert columns.filter(pl.col("table_name") == short).drop("table_name").rows() == [
        (c, c in DISCLOSURE) for c in empty.columns
    ]
    assert (short, FILENAME, "identity") in partitions(lake)


def test_v4_partitions_exactly_its_seven_tables(lake: Lake) -> None:
    assert raw_tables(lake) == MIGRATED
    assert partitions(lake) == [(t, FILENAME, "identity") for t in MIGRATED]


def test_sink_without_the_migration_fails_and_creates_nothing(lake: Lake, tmp_path: Path) -> None:
    """The sink never creates its table: on a lake not migrated through V4 it is a catalog error."""
    name: str = "qcew.2026_qtrly_singlefile"
    src: Path = tmp_path / name
    src.write_bytes(tagged(name, QTRLY))
    lake(f"drop table {qcew.qcew_table(name)}")
    with pytest.raises(duckdb.CatalogException, match="qcew_qtrly_singlefile"):
        sink(name, src)
    assert raw_tables(lake) == [t for t in MIGRATED if t != "qcew_qtrly_singlefile"]


def test_sink_qtrly(lake: Lake, tmp_path: Path) -> None:
    name: str = "qcew.2026_qtrly_singlefile"
    src: Path = tmp_path / name
    src.write_bytes(tagged(name, QTRLY))
    assert sink(name, src) == 3
    df: pl.DataFrame = lake(f"from {qcew.qcew_table(name)} order by area_fips")
    assert raw_tables(lake) == MIGRATED  # the kind's table, no year's table created
    assert df.schema == pl.Schema({**QCEW_QTRLY_SCHEMA, **STAMP})
    assert df[FILENAME].to_list() == [name] * 3  # the quotes are stripped like every code's
    assert df["area_fips"].to_list() == ["01000", "01001", "C1018"]  # leading zeros kept
    assert df["industry_code"].to_list() == ["31-33", "10", "10"]  # hyphens kept
    assert df["year"].to_list() == [2026, 1990, 2026]
    assert df["disclosure_code"].to_list() == [None, "-", "N"]  # "-" stays text
    assert df["lq_disclosure_code"].to_list() == [None, None, "N"]
    assert df["oty_disclosure_code"].to_list() == [None, None, "N"]
    assert df["qtrly_estabs"].to_list() == [1234, 0, 10]
    assert df["month1_emplvl"].to_list() == [100, 0, 0]  # suppressed stays 0
    assert df["lq_qtrly_estabs"].to_list() == [1.05, 0.0, 0.0]
    assert df["oty_qtrly_estabs_chg"].to_list() == [-12, 0, 0]
    assert df["oty_qtrly_estabs_pct_chg"].to_list() == [-2.4, 0.0, 0.0]
    assert {c: n for c, n in df.null_count().row(0, named=True).items() if n} == {
        "disclosure_code": 1,
        "lq_disclosure_code": 2,
        "oty_disclosure_code": 2,
    }


def test_sink_annual(lake: Lake, tmp_path: Path) -> None:
    name: str = "qcew.2025_annual_singlefile"
    src: Path = tmp_path / name
    src.write_bytes(tagged(name, ANNUAL))
    assert sink(name, src) == 1
    df: pl.DataFrame = lake("from lake.bls.raw.qcew_annual_singlefile")
    assert df.schema == pl.Schema({**QCEW_ANNUAL_SCHEMA, **STAMP})
    row: dict[str, object] = df.row(0, named=True)
    assert (row["area_fips"], row["year"], row["qtr"], row[FILENAME]) == ("US000", 2025, "A", name)
    assert row["total_annual_wages"] == 12_553_000_000_000  # > 2^31
    assert row["avg_annual_pay"] == 79650
    assert row["oty_taxable_annual_wages_chg"] == -9_982_526_190
    assert row["oty_taxable_annual_wages_pct_chg"] == -100.0
    assert [c for c in DISCLOSURE if row[c] is None] == list(DISCLOSURE)
    assert df.drop(*DISCLOSURE).null_count().row(0) == (0,) * (len(df.columns) - 3)
    # every title schema ends in filename too: file_schema describes the file on disk
    assert [QCEW_SCHEMAS[n].names()[-1] for n in QCEW_SCHEMAS] == [FILENAME] * 5


def test_sink_titles_mixed_and_full_quoting(lake: Lake, tmp_path: Path) -> None:
    areas: Path = tmp_path / "qcew.area_titles"
    areas.write_bytes(
        tagged(
            "qcew.area_titles",
            'area_fips,area_title\r\n01000,"Alabama -- Statewide"\r\n'
            '01001,"Autauga County, Alabama"\r\nUS000,U.S. TOTAL\r\n',
        )
    )
    industries: Path = tmp_path / "qcew.industry_titles"
    industries.write_bytes(
        tagged(
            "qcew.industry_titles",
            '"industry_code","industry_title"\r\n"10","10 Total, all industries"\r\n'
            '"31-33","NAICS 31-33 Manufacturing"',  # no final newline, like the real file
        )
    )
    for name, src in (("qcew.area_titles", areas), ("qcew.industry_titles", industries)):
        assert sink(name, src)
    assert raw_tables(lake) == MIGRATED
    a: pl.DataFrame = lake("from lake.bls.raw.qcew_area_titles order by area_fips")
    assert a.schema == pl.Schema({**QCEW_SCHEMAS["qcew.area_titles"], **STAMP})
    assert a.drop(EXTRACTED_AT, SRC_MODIFIED_AT).rows() == [
        ("01000", "Alabama -- Statewide", "qcew.area_titles"),
        ("01001", "Autauga County, Alabama", "qcew.area_titles"),  # the comma is inside the quotes
        ("US000", "U.S. TOTAL", "qcew.area_titles"),
    ]
    i: pl.DataFrame = lake("from lake.bls.raw.qcew_industry_titles order by industry_code")
    assert i.drop(EXTRACTED_AT, SRC_MODIFIED_AT).rows() == [
        ("10", "10 Total, all industries", "qcew.industry_titles"),
        ("31-33", "NAICS 31-33 Manufacturing", "qcew.industry_titles"),
    ]


@pytest.mark.parametrize("token", ["", "(D)"], ids=["blank", "D"])
def test_sink_rejects_a_non_numeric_measure_and_keeps_both_years(
    lake: Lake, tmp_path: Path, token: str
) -> None:
    """A cast failure mid-file rolls the transaction back: the file's own earlier rows (deleted in
    that transaction) and the other year's rows are both as they were.
    """
    name: str = "qcew.2026_qtrly_singlefile"
    other: str = "qcew.2024_qtrly_singlefile"
    src: Path = tmp_path / name
    src.write_bytes(tagged(name, QTRLY))
    (tmp_path / other).write_bytes(tagged(other, QTRLY.replace('"2026"', '"2024"')))
    assert (sink(other, tmp_path / other), sink(name, src)) == (3, 3)
    snapshots: int = lake("select count(*) as n from lake.snapshots()")["n"].item()
    src.write_bytes(tagged(name, QTRLY.replace('"",1234,100,', f'"",{token},100,')))
    with pytest.raises(duckdb.InvalidInputException, match="qtrly_estabs"):
        sink(name, src, LATER)
    df: pl.DataFrame = lake(f"from {qcew.qcew_table(name)}")
    assert df.height == 6  # the earlier sinks stand, this file's rows included
    assert df.group_by(FILENAME).len().sort(FILENAME).rows() == [(other, 3), (name, 3)]
    assert df[EXTRACTED_AT].unique().to_list() == [AT]
    assert lake("select count(*) as n from lake.snapshots()")["n"].item() == snapshots


@pytest.mark.parametrize(
    "drift",
    [
        tagged("qcew.2026_qtrly_singlefile", QTRLY.replace(",", "\t")),  # a TSV: not its dialect
        tagged("qcew.2026_qtrly_singlefile", QTRLY.replace('"avg_wkly_wage"', '"avg_weekly_wage"')),
        QTRLY.encode(),  # the BLS file as served, without the filename column download appends
    ],
    ids=["separator", "header", "untagged"],
)
def test_sink_rejects_separator_or_header_drift(lake: Lake, tmp_path: Path, drift: bytes) -> None:
    src: Path = tmp_path / "qcew.2026_qtrly_singlefile"
    src.write_bytes(drift)
    with pytest.raises(ValueError, match=r"columns .* != expected"):
        sink("qcew.2026_qtrly_singlefile", src)
    assert raw_tables(lake) == MIGRATED  # nothing was created ...
    assert lake("select count(*) as n from lake.bls.raw.qcew_qtrly_singlefile")["n"].item() == 0


def test_sink_two_years_share_a_table_and_a_resink_replaces_only_its_rows(
    lake: Lake, tmp_path: Path
) -> None:
    y2024: str = "qcew.2024_qtrly_singlefile"
    y2025: str = "qcew.2025_qtrly_singlefile"
    (tmp_path / y2024).write_bytes(tagged(y2024, QTRLY.replace('"2026"', '"2024"')))
    (tmp_path / y2025).write_bytes(tagged(y2025, QTRLY.replace('"2026"', '"2025"')))
    assert (sink(y2024, tmp_path / y2024), sink(y2025, tmp_path / y2025)) == (3, 3)
    assert raw_tables(lake) == MIGRATED
    table: str = qcew.qcew_table(y2024)
    assert table == qcew.qcew_table(y2025) == "lake.bls.raw.qcew_qtrly_singlefile"
    before: pl.DataFrame = lake(f"from {table} order by {FILENAME}, area_fips")
    assert before.schema == pl.Schema({**QCEW_QTRLY_SCHEMA, **STAMP})
    assert before.group_by(FILENAME).len().sort(FILENAME).rows() == [(y2024, 3), (y2025, 3)]
    # BLS revises 2025: the one disclosed row is suppressed and the 1990-style row is gone
    revised: str = "\r\n".join(QTRLY.replace('"2026"', '"2025"').split("\r\n")[:3]).replace(
        '"",1234,100,101,102,', '"N",0,0,0,0,'
    )
    (tmp_path / y2025).write_bytes(tagged(y2025, revised + "\r\n"))
    assert sink(y2025, tmp_path / y2025, LATER) == 2
    after: pl.DataFrame = lake(f"from {table} order by {FILENAME}, area_fips")
    assert after.filter(pl.col(FILENAME) == y2024).equals(before.filter(pl.col(FILENAME) == y2024))
    rows_2025: pl.DataFrame = after.filter(pl.col(FILENAME) == y2025)
    assert rows_2025["area_fips"].to_list() == ["01000", "C1018"]
    assert rows_2025["disclosure_code"].to_list() == ["N", "N"]
    assert rows_2025["qtrly_estabs"].to_list() == [0, 10]
    assert rows_2025[EXTRACTED_AT].unique().to_list() == [LATER]
    assert raw_tables(lake) == MIGRATED  # still the one table


def test_sink_twice_is_idempotent(lake: Lake, tmp_path: Path) -> None:
    """A forced ``fetch`` re-sinks a file the lake already holds: same rows."""
    name: str = "qcew.2026_qtrly_singlefile"
    src: Path = tmp_path / name
    src.write_bytes(tagged(name, QTRLY))
    assert sink(name, src) == 3
    once: pl.DataFrame = lake(f"from {qcew.qcew_table(name)} order by area_fips")
    snapshots: int = lake("select count(*) as n from lake.snapshots()")["n"].item()
    assert sink(name, src) == 3
    twice: pl.DataFrame = lake(f"from {qcew.qcew_table(name)} order by area_fips")
    assert twice.equals(once)
    assert twice.height == 3  # replaced, not appended
    assert lake("select count(*) as n from lake.snapshots()")["n"].item() == snapshots + 1


def test_sink_count_mismatch_rolls_back(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    name: str = "qcew.2026_qtrly_singlefile"
    src: Path = tmp_path / name
    src.write_bytes(tagged(name, QTRLY))
    assert sink(name, src) == 3
    monkeypatch.setattr(pl, "len", lambda: pl.lit(4))  # the independent count disagrees
    with pytest.raises(ValueError, match=r"wrote \[\(3,\)\], counted 4"):
        qcew.replace_file_partition(name, src, extracted_at=LATER, src_modified_at=LATER)
    df: pl.DataFrame = lake(f"from {qcew.qcew_table(name)}")
    assert (
        df.height,
        df[EXTRACTED_AT].unique().to_list(),
        df[SRC_MODIFIED_AT].unique().to_list(),
    ) == (
        3,
        [AT],
        [MODIFIED],
    )


def test_sink_rejects_naive_stamp(lake: Lake, tmp_path: Path) -> None:
    name: str = "qcew.2026_qtrly_singlefile"
    src: Path = tmp_path / name
    src.write_bytes(tagged(name, QTRLY))
    with pytest.raises(ValueError, match="naive"):
        qcew.replace_file_partition(
            name, src, extracted_at=AT, src_modified_at=MODIFIED.replace(tzinfo=None)
        )
    assert lake(f"from {qcew.qcew_table(name)}").height == 0


def test_sink_partitions_the_table_by_filename(lake: Lake, tmp_path: Path) -> None:
    """With inlining off even 3 rows go to parquet: each file's rows in its own
    ``filename=<name>/`` directory, and replacing a file drops its files, leaving the other's.
    """
    lake("call lake.set_option('data_inlining_row_limit', 0)")
    y2024: str = "qcew.2024_qtrly_singlefile"
    y2025: str = "qcew.2025_qtrly_singlefile"
    (tmp_path / y2024).write_bytes(tagged(y2024, QTRLY.replace('"2026"', '"2024"')))
    (tmp_path / y2025).write_bytes(tagged(y2025, QTRLY.replace('"2026"', '"2025"')))
    assert (sink(y2024, tmp_path / y2024), sink(y2025, tmp_path / y2025)) == (3, 3)
    assert partitions(lake) == [(t, FILENAME, "identity") for t in MIGRATED]  # still V4's alone
    files: str = (
        "select data_file from ducklake_list_files('lake', 'qcew_qtrly_singlefile', "
        "schema => 'bls.raw') order by 1"
    )
    before: list[str] = lake(files)["data_file"].to_list()
    assert [f.rsplit("/", 2)[1] for f in before] == [f"{FILENAME}={y2024}", f"{FILENAME}={y2025}"]
    assert all(f.endswith(".parquet") for f in before)
    assert sink(y2024, tmp_path / y2024, LATER) == 3
    after: list[str] = lake(files)["data_file"].to_list()
    assert [f.rsplit("/", 2)[1] for f in after] == [f"{FILENAME}={y2024}", f"{FILENAME}={y2025}"]
    assert after[1] == before[1]  # 2025's parquet file is untouched
    assert after[0] != before[0]  # 2024's was dropped whole and a new one written
    assert lake(
        "select delete_file_count from ducklake_table_info('lake') "
        "where table_name = 'qcew_qtrly_singlefile'"
    )["delete_file_count"].to_list() == [0]  # a partition drop, not a row-level delete file


def test_with_filename_tags_the_header_and_every_row_before_its_terminator() -> None:
    name: str = "qcew.2026_qtrly_singlefile"
    got: bytes = tagged(name, QTRLY)
    lines: list[bytes] = got.split(b"\r\n")
    assert lines[0] == QTRLY.split("\r\n")[0].encode() + b',"filename"'
    assert lines[1:4] == [
        line.encode() + f',"{name}"'.encode() for line in QTRLY.split("\r\n")[1:4]
    ]
    assert lines[4:] == [b""]  # the file's own final CRLF, and nothing after it
    assert got.count(b"\n") == QTRLY.count("\n")  # no line added or lost
    # which is exactly: insert the column before every terminator
    assert got == QTRLY.replace("\r\n", f',"{name}"\r\n').encode().replace(
        f',"{name}"'.encode(), b',"filename"', 1
    )


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        # LF endings are kept as LF
        (b"a,b\n1,x\n2,y\n", b'a,b,"filename"\n1,x,"qcew.size_titles"\n2,y,"qcew.size_titles"\n'),
        # no final newline: the last row gets the column and still no newline
        (b"a,b\r\n1,x", b'a,b,"filename"\r\n1,x,"qcew.size_titles"'),
        # empty trailing lines (CRLF, LF, a lone CR) are dropped: polars reads one as a null row
        (
            b"a,b\r\n1,x\r\n\r\n\n\r",
            b'a,b,"filename"\r\n1,x,"qcew.size_titles"\r\n',
        ),
        # a blank line in the middle is dropped too
        (b"a,b\n\n1,x\n", b'a,b,"filename"\n1,x,"qcew.size_titles"\n'),
        (b"", b""),
    ],
    ids=["lf", "no-final-newline", "trailing-blank-lines", "inner-blank-line", "empty"],
)
def test_with_filename_line_endings_and_blank_lines(body: bytes, expected: bytes) -> None:
    assert b"".join(qcew.with_filename("qcew.size_titles", [body])) == expected


def test_with_filename_is_the_same_whatever_the_chunking() -> None:
    name: str = "qcew.2026_qtrly_singlefile"
    body: bytes = QTRLY.encode()
    whole: bytes = tagged(name, QTRLY)
    # every chunk size from 1 byte up: boundaries fall inside fields, before "\n" and between
    # "\r" and "\n"
    for size in (1, 2, 3, 7, 64, 1000, len(body)):
        chunks: list[bytes] = [body[i : i + size] for i in range(0, len(body), size)]
        assert b"".join(qcew.with_filename(name, chunks)) == whole, size
    # a chunk boundary exactly between \r and \n keeps the CRLF intact
    cr: int = body.index(b"\r\n") + 1
    assert b"".join(qcew.with_filename(name, [body[:cr], body[cr:]])) == whole
    # an empty chunk in the stream changes nothing
    assert b"".join(qcew.with_filename(name, [b"", body[:cr], b"", body[cr:], b""])) == whole


def test_download_zip_gzips_its_one_member(serve: Serve, tmp_path: Path) -> None:
    body: bytes = zipped(("2025.q1-q4.singlefile.csv", QTRLY.encode()))
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = started_run(tmp_path)
    got: RawFile = qcew.download("qcew.2025_qtrly_singlefile", run)
    stamped: str = "qcew.2025_qtrly_singlefile_20260821T130509Z.gz"
    assert got == RawFile(run.dir / stamped, MODIFIED)
    assert [(m, url) for m, url, _ in sent] == [
        ("GET", "https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip")
    ]
    # the member's bytes with the filename column appended as they streamed out of the zip
    assert gzip.decompress(got.path.read_bytes()) == tagged("qcew.2025_qtrly_singlefile", QTRLY)
    assert [p.name for p in run.dir.iterdir()] == [stamped]  # nothing beside it


@pytest.mark.parametrize(
    ("body", "error", "match"),
    [
        (zipped(("a.csv", b"x\r\n"), ("b.csv", b"y\r\n")), ValueError, "2 zip members"),
        (zipped(), ValueError, "0 zip members"),
        (
            zipped(("a.csv", b"intact member bytes\r\n")).replace(b"intact", b"broken"),
            zipfile.BadZipFile,
            "CRC",
        ),
    ],
    ids=["two-members", "empty", "bad-crc"],
)
def test_download_bad_zip_leaves_no_stamped_file(
    serve: Serve, tmp_path: Path, body: bytes, error: type[Exception], match: str
) -> None:
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = started_run(tmp_path)
    with pytest.raises(error, match=match):
        qcew.download("qcew.2025_annual_singlefile", run)
    assert len(sent) == 1  # not retried: the same bytes would come back
    assert list(run.dir.iterdir()) == []  # the partly written .gz is deleted


def test_download_title_is_fetched_as_is(serve: Serve, tmp_path: Path) -> None:
    body: bytes = b"own_code,own_title\r\n0,Total Covered\r\n5,Private\r\n"
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    got: RawFile = qcew.download("qcew.ownership_titles", started_run(tmp_path))
    assert got.src_modified_at == MODIFIED
    assert [url for _, url, _ in sent] == [
        "https://www.bls.gov/cew/classifications/ownerships/ownership-titles-csv.csv"
    ]
    assert gzip.decompress(got.path.read_bytes()) == (
        b'own_code,own_title,"filename"\r\n0,Total Covered,"qcew.ownership_titles"\r\n'
        b'5,Private,"qcew.ownership_titles"\r\n'
    )


def test_download_without_last_modified_is_an_error(serve: Serve, tmp_path: Path) -> None:
    serve(200, {"Content-Length": "3"}, b"a,b")
    run = started_run(tmp_path)
    with pytest.raises(ValueError, match="HTTP 200 without a Last-Modified"):
        qcew.download("qcew.size_titles", run)
    assert list(run.dir.iterdir()) == []


def test_discover_reads_the_page_links_then_heads_every_file(serve: Serve) -> None:
    sent = serve(
        200, {"Content-Length": str(len(HTML)), "Last-Modified": LAST_MODIFIED}, HTML.encode()
    )
    entries: list[ListingEntry] = qcew.discover()
    titles: str = "https://www.bls.gov/cew/classifications"
    index: str = "https://www.bls.gov/cew/downloadable-data-files.htm"
    heads: list[str] = [
        *(
            f"{titles}/{path}"
            for path in (
                "areas/area-titles-csv.csv",
                "industry/industry-titles.csv",
                "ownerships/ownership-titles-csv.csv",
                "size/size-titles-csv.csv",
                "aggregation/agg-level-titles-csv.csv",
            )
        ),
        "https://data.bls.gov/cew/data/files/2025/csv/2025_annual_singlefile.zip",
        "https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip",
    ]
    # one GET of the page, then a HEAD per file: never a GET of a 324 MB zip
    assert [(method, url) for method, url, _ in sent] == [
        ("GET", index),
        *(("HEAD", url) for url in heads),
    ]
    # the page GET leaves compression to the session (the server honours gzip); only HEADs pin it
    assert sent[0][2].get("Accept-Encoding", "") != "identity"
    assert [h.get("Accept-Encoding") for *_, h in sent[1:]] == ["identity"] * len(heads)
    assert [(e.name, e.kind) for e in entries] == [
        *((name, "table") for name in QCEW_SCHEMAS),
        ("qcew.2025_annual_singlefile", "data"),
        ("qcew.2026_qtrly_singlefile", "data"),
    ]
    assert {e.size for e in entries} == {len(HTML)}  # each HEAD's Content-Length
    assert {e.modified for e in entries} == {MODIFIED}
    assert entries[0].modified.tzinfo is UTC


def test_discover_sizes_a_file_whose_head_has_no_content_length_by_a_get(serve: Serve) -> None:
    # www.bls.gov does this for agg-level-titles-csv.csv: the body is counted and dropped
    sent = serve(200, {"Last-Modified": LAST_MODIFIED}, HTML.encode())
    entries: list[ListingEntry] = qcew.discover()
    assert [m for m, *_ in sent] == ["GET", *["HEAD", "GET"] * (len(QCEW_SCHEMAS) + 2)]
    assert [h.get("Accept-Encoding") for *_, h in sent[1:]] == ["identity"] * (len(sent) - 1)
    assert {e.size for e in entries} == {len(HTML)}
    assert [(e.name, e.kind) for e in entries][-1] == ("qcew.2026_qtrly_singlefile", "data")


def test_discover_head_without_last_modified_is_an_error(serve: Serve) -> None:
    serve(200, {"Content-Length": str(len(HTML))}, HTML.encode())
    with pytest.raises(ValueError, match=r"qcew\.area_titles: HEAD without"):
        qcew.discover()


def test_defaults_are_the_titles_plus_every_linked_data_file_from_one_get(serve: Serve) -> None:
    sent = serve(
        200, {"Content-Length": str(len(HTML)), "Last-Modified": LAST_MODIFIED}, HTML.encode()
    )
    assert qcew.defaults() == (
        *QCEW_SCHEMAS,
        "qcew.2025_annual_singlefile",
        "qcew.2026_qtrly_singlefile",
    )
    # the page alone, no HEAD: fetch HEADs only the files the lake already holds
    assert [(m, url) for m, url, _ in sent] == [("GET", INDEX_URL)]


def test_fetch_unzips_and_reads_csv_into_the_lake(serve: Serve, lake: Lake, tmp_path: Path) -> None:
    body: bytes = zipped(("2026.q1-q1.singlefile.csv", QTRLY.encode()))
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = started_run(tmp_path)
    assert qcew.partition_modified("qcew.2026_qtrly_singlefile") is None  # an empty lake
    r = qcew.fetch(run, "qcew.2026_qtrly_singlefile", QcewArgs())
    assert (r.status, r.src_modified_at, r.rows, r.table) == (
        "downloaded",
        MODIFIED,
        3,
        "lake.bls.raw.qcew_qtrly_singlefile",
    )
    assert r.bytes == (run.dir / "qcew.2026_qtrly_singlefile_20260821T130509Z.gz").stat().st_size
    assert [(m, url) for m, url, _ in sent] == [("GET", ZIP_2026)]  # nothing held: no HEAD
    df: pl.DataFrame = lake(f"from {r.table} order by area_fips")
    assert df.schema == pl.Schema({**QCEW_QTRLY_SCHEMA, **STAMP})
    assert df["area_fips"].to_list() == ["01000", "01001", "C1018"]  # quotes stripped, zeros kept
    assert df["disclosure_code"].to_list() == [None, "-", "N"]
    assert df[FILENAME].unique().to_list() == ["qcew.2026_qtrly_singlefile"]
    assert df[EXTRACTED_AT].unique().to_list() == [AT]
    assert df[SRC_MODIFIED_AT].unique().to_list() == [MODIFIED]
    assert qcew.partition_modified("qcew.2026_qtrly_singlefile") == MODIFIED


def test_fetch_rejects_a_name_that_is_not_a_qcew_file_before_any_request(
    serve: Serve, tmp_path: Path
) -> None:
    sent = serve(200, {"Content-Length": "0", "Last-Modified": LAST_MODIFIED}, b"")
    run = started_run(tmp_path)
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.fetch(run, "qcew.2025_q1_by_size", QcewArgs())
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.fetch(run, "ce.footnote", QcewArgs(force=True))
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.partition_modified("ce.footnote")
    assert sent == []
    assert list(run.dir.iterdir()) == []


ZIP_2026: Final = "https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip"


def later_run(tmp_path: Path) -> Run:
    """A run after the ``AT`` one whose sink the lake holds, so its rows are told apart by
    ``dd_extracted_at``."""
    run = Run(LATER, tmp_path)
    run.dir.mkdir()
    return run


def test_fetch_unchanged_file_is_neither_downloaded_nor_sunk(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """The lake holds 2026 qtrly from the very upload BLS still serves: one HEAD, no GET."""
    name: str = "qcew.2026_qtrly_singlefile"
    (tmp_path / name).write_bytes(tagged(name, QTRLY))
    assert sink(name, tmp_path / name) == 3  # dd_src_modified_at MODIFIED, dd_extracted_at AT
    table: str = qcew.qcew_table(name)
    before: pl.DataFrame = lake(f"from {table} order by area_fips")
    snapshots: int = lake("select count(*) as n from lake.snapshots()")["n"].item()
    body: bytes = zipped(("2026.q1-q1.singlefile.csv", QTRLY.encode()))
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = later_run(tmp_path)
    r = qcew.fetch(run, name, QcewArgs())
    assert r == FetchResult(name, "unchanged", MODIFIED, 0, 0, table)
    assert [(m, url, h.get("Accept-Encoding")) for m, url, h in sent] == [
        ("HEAD", ZIP_2026, "identity")
    ]
    assert list(run.dir.iterdir()) == []
    assert lake(f"from {table} order by area_fips").equals(before)  # still the AT run's rows
    # the lookup attached read only: not even an empty snapshot was committed
    assert lake("select count(*) as n from lake.snapshots()")["n"].item() == snapshots


@pytest.mark.parametrize(
    ("last_modified", "served"),
    [
        ("Wed, 02 Dec 2026 15:00:00 GMT", datetime(2026, 12, 2, 15, 0, 0, tzinfo=UTC)),
        ("Thu, 21 May 2026 13:05:09 GMT", datetime(2026, 5, 21, 13, 5, 9, tzinfo=UTC)),
    ],
    ids=["re-uploaded", "rolled-back"],
)
def test_fetch_changed_file_is_downloaded_and_replaces_only_its_partition(
    serve: Serve, lake: Lake, tmp_path: Path, last_modified: str, served: datetime
) -> None:
    """BLS serves 2026 qtrly with another ``Last-Modified`` than the lake's (later: Q2 landed;
    earlier: a rollback, which the lake follows too): HEAD, then GET, and only 2026's rows go."""
    y2025: str = "qcew.2025_qtrly_singlefile"
    y2026: str = "qcew.2026_qtrly_singlefile"
    (tmp_path / y2025).write_bytes(tagged(y2025, QTRLY.replace('"2026"', '"2025"')))
    (tmp_path / y2026).write_bytes(tagged(y2026, "\r\n".join(QTRLY.split("\r\n")[:2]) + "\r\n"))
    assert (sink(y2025, tmp_path / y2025), sink(y2026, tmp_path / y2026)) == (3, 1)
    table: str = qcew.qcew_table(y2026)
    kept: pl.DataFrame = lake(f"from {table} where {FILENAME} = '{y2025}' order by area_fips")
    body: bytes = zipped(("2026.q1-q2.singlefile.csv", QTRLY.encode()))
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": last_modified}, body)
    run = later_run(tmp_path)
    r = qcew.fetch(run, y2026, QcewArgs())
    assert (r.status, r.src_modified_at, r.rows, r.table) == ("downloaded", served, 3, table)
    assert [(m, url) for m, url, _ in sent] == [("HEAD", ZIP_2026), ("GET", ZIP_2026)]
    assert [p.name for p in run.dir.iterdir()] == [f"{y2026}_{served:%Y%m%dT%H%M%SZ}.gz"]
    rows: pl.DataFrame = lake(f"from {table} where {FILENAME} = '{y2026}'")
    assert rows.height == 3
    assert rows.select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows() == [(LATER, served)]
    assert lake(f"from {table} where {FILENAME} = '{y2025}' order by area_fips").equals(kept)
    assert qcew.partition_modified(y2026) == served
    assert qcew.partition_modified(y2025) == MODIFIED


def test_fetch_another_years_partition_is_not_this_files(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """2025 is in the shared table but 2026 is not (a year BLS just added): no HEAD, one GET."""
    y2025: str = "qcew.2025_qtrly_singlefile"
    (tmp_path / y2025).write_bytes(tagged(y2025, QTRLY.replace('"2026"', '"2025"')))
    assert sink(y2025, tmp_path / y2025) == 3
    body: bytes = zipped(("2026.q1-q1.singlefile.csv", QTRLY.encode()))
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    r = qcew.fetch(later_run(tmp_path), "qcew.2026_qtrly_singlefile", QcewArgs())
    assert (r.status, r.rows) == ("downloaded", 3)
    assert [(m, url) for m, url, _ in sent] == [("GET", ZIP_2026)]
    assert lake(f"from {r.table}").group_by(FILENAME).len().sort(FILENAME).rows() == [
        (y2025, 3),
        ("qcew.2026_qtrly_singlefile", 3),
    ]


def test_fetch_force_downloads_and_resinks_an_unchanged_file(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """``force`` asks neither the lake nor the server: straight to the GET, then the sink."""
    name: str = "qcew.2026_qtrly_singlefile"
    (tmp_path / name).write_bytes(tagged(name, QTRLY))
    assert sink(name, tmp_path / name) == 3
    body: bytes = zipped(("2026.q1-q1.singlefile.csv", QTRLY.encode()))
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = later_run(tmp_path)
    r = qcew.fetch(run, name, QcewArgs(force=True))
    assert (r.status, r.src_modified_at, r.rows) == ("downloaded", MODIFIED, 3)
    assert [(m, url) for m, url, _ in sent] == [("GET", ZIP_2026)]
    assert [p.name for p in run.dir.iterdir()] == [f"{name}_20260821T130509Z.gz"]
    rows: pl.DataFrame = lake(f"from {r.table}")
    assert rows.height == 3  # replaced, not appended
    assert rows.select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows() == [(LATER, MODIFIED)]


def test_fetch_on_a_lake_without_the_table_fails_before_any_request(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """Not migrated through V4: the lookup is a catalog error before the HEAD or the GET, so no
    zip is downloaded only to be refused; with ``force`` it is the sink that refuses, as ever."""
    name: str = "qcew.2026_qtrly_singlefile"
    lake(f"drop table {qcew.qcew_table(name)}")
    body: bytes = zipped(("2026.q1-q1.singlefile.csv", QTRLY.encode()))
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = later_run(tmp_path)
    with pytest.raises(duckdb.CatalogException, match="qcew_qtrly_singlefile"):
        qcew.fetch(run, name, QcewArgs())
    assert sent == []
    assert list(run.dir.iterdir()) == []
    with pytest.raises(duckdb.CatalogException, match="qcew_qtrly_singlefile"):
        qcew.fetch(run, name, QcewArgs(force=True))
    assert [m for m, *_ in sent] == ["GET"]
    assert raw_tables(lake) == [t for t in MIGRATED if t != "qcew_qtrly_singlefile"]


@pytest.mark.parametrize(
    ("text", "quarter"),
    [("2026-Q1", qcew.Quarter(2026, "1")), ("1990-Q4", qcew.Quarter(1990, "4"))],
)
def test_quarter_parse(text: str, quarter: qcew.Quarter) -> None:
    assert qcew.Quarter.parse(text) == quarter
    assert quarter.name == f"qcew.{quarter.year}_qtrly_singlefile"
    assert qcew.is_data_file(quarter.name)


@pytest.mark.parametrize("text", ["2026-Q5", "2026Q1", "2026-q1", "26-Q1", ""])
def test_quarter_parse_rejects(text: str) -> None:
    with pytest.raises(ValueError, match="not a quarter"):
        qcew.Quarter.parse(text)


def test_year_files_are_the_pages_files_of_that_year(serve: Serve) -> None:
    serve(200, {"Content-Length": str(len(HTML))}, HTML.encode())
    assert qcew.year_files(2025) == ("qcew.2025_annual_singlefile",)
    with pytest.raises(ValueError, match=f"no qcew data file for 2024 on {INDEX_URL}"):
        qcew.year_files(2024)  # linked relatively, which is not a data file of qcew


def test_file_rows_refuses_a_quarter_of_a_file_that_has_none() -> None:
    assert qcew.file_rows("qcew.2026_qtrly_singlefile", "3") == (
        "filename = ? and qtr = ?",
        ["qcew.2026_qtrly_singlefile", "3"],
    )
    for name in ("qcew.2025_annual_singlefile", "qcew.area_titles"):
        with pytest.raises(ValueError, match=r"a quarter \(2\) is only of a qcew\.<year>_qtrly"):
            qcew.file_rows(name, "2")


def with_q2(body: str, estabs: int) -> str:
    """``body`` plus a Q2 copy of its first data row with ``qtrly_estabs = estabs``."""
    _header, first, *_ = body.split("\r\n")
    return body + first.replace('"1","",1234', f'"2","",{estabs}') + "\r\n"


def test_sink_a_quarter_replaces_only_that_quarters_rows(lake: Lake, tmp_path: Path) -> None:
    """Q1 is in the lake from upload A; sinking Q2 of upload B leaves A's Q1 rows, and the
    partition's stamp is no longer one upload's. A quarter the file lacks writes nothing."""
    name: str = "qcew.2026_qtrly_singlefile"
    table: str = qcew.qcew_table(name)
    src: Path = tmp_path / name
    src.write_bytes(tagged(name, QTRLY))
    assert sink(name, src) == 3  # all Q1, stamped MODIFIED
    assert qcew.partition_modified(name) == qcew.partition_modified(name, "1") == MODIFIED
    assert qcew.partition_modified(name, "2") is None
    with pytest.raises(ValueError, match=f"{name}: no rows of quarter 3"):
        qcew.replace_file_partition(name, src, extracted_at=LATER, src_modified_at=LATER, qtr="3")
    before: pl.DataFrame = lake(f"from {table} where qtr = '1' order by area_fips")
    src.write_bytes(tagged(name, with_q2(QTRLY.replace('"",1234,', '"N",0,'), 77)))
    assert (
        qcew.replace_file_partition(name, src, extracted_at=LATER, src_modified_at=LATER, qtr="2")
        == 1
    )
    after: pl.DataFrame = lake(f"from {table} order by qtr, area_fips")
    assert after.filter(pl.col("qtr") == "1").equals(before)  # A's Q1, not B's revised one
    assert after.filter(pl.col("qtr") == "2").select(
        "area_fips", "qtrly_estabs", EXTRACTED_AT, SRC_MODIFIED_AT
    ).rows() == [("01000", 77, LATER, LATER)]
    assert qcew.partition_modified(name, "2") == LATER
    assert qcew.partition_modified(name) is None  # two uploads: no one stamp
    # a whole-file sink takes every quarter back to one upload
    src.write_bytes(tagged(name, with_q2(QTRLY, 78)))
    assert sink(name, src, LATER) == 4
    assert qcew.partition_modified(name) == MODIFIED
