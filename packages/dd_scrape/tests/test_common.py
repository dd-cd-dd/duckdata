"""The primitives: file names, URLs and lake tables, the gzipped raw file, the HEAD, the lake's
record, and the lineage every sink stamps: ``effective_date`` for each BLS file shape, ``not null``
on the table.
"""

import gzip
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest

from dd_scrape.bls import (
    CE,
    DATA_SCHEMA,
    LINEAGE_SCHEMA,
    OE,
    SM,
    BlsDatabase,
    Run,
    bls_dataset,
    bls_table,
    effective_date,
    file_schema,
    file_url,
    is_data_file,
    replace_raw_table,
    served_modified,
    store_raw,
    table_as_at,
)
from dd_scrape.bls._common import sink_table
from duckdata import (
    AS_AT_DATE,
    EFFECTIVE_DATE,
    LAKE,
    LINEAGE,
    SOURCED_AT,
    DataSet,
    open_lake,
    tables,
)
from incubate import load_incubator

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""Its ``RUN_STAMP`` is ``20261014T123000Z``; ``Wed, 14 Oct 2026 12:30:00 GMT`` as an HTTP date."""
BODY: Final = b"footnote_code\tfootnote_text\r\nA\tData unavailable.\r\n" * 40
type Lake = Callable[[str], pl.DataFrame]
type Check = Callable[[BlsDatabase, str], object]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]


def test_file_url_schema_and_lake(monkeypatch: pytest.MonkeyPatch) -> None:
    assert file_url(OE, "oe.series") == "https://download.bls.gov/pub/time.series/oe/oe.series"
    assert is_data_file("ce.data.00a.TotalNonfarm.Employment", CE)
    assert file_schema(CE, "ce.data.0.AllCESSeries").names()[0] == "series_id"  # DATA_SCHEMA
    assert file_schema(SM, "sm.area") is SM.schemas["sm.area"]
    monkeypatch.syspath_prepend(repo := Path(__file__).resolve().parents[3])
    monkeypatch.chdir(repo)
    assert load_incubator().lake() == LAKE  # a copy of incubator.lake_database(): keep in step


@pytest.mark.parametrize(
    ("name", "dataset", "table"),
    [
        ("oe.series", "bls.oews", "lake.raw.bls.oews.series"),
        ("oe.data.1.AllData", "bls.oews", "lake.raw.bls.oews.data_1_alldata"),
        ("oe.oesm25all", "bls.oews", "lake.raw.bls.oews.oesm25all"),
        ("ce.datatype", "bls.ces", "lake.raw.bls.ces.datatype"),
        ("ce.data.0.AllCESSeries", "bls.ces", "lake.raw.bls.ces.data_0_allcesseries"),
        ("sm.data_type", "bls.sae", "lake.raw.bls.sae.data_type"),  # raw mirrors the source
        ("sm.series", "bls.sae", "lake.raw.bls.sae.series"),  # a leaf name three schemas share
        ("qcew.area_titles", "bls.qcew", "lake.raw.bls.qcew.area_titles"),
        ("qcew.2024_qtrly_singlefile", "bls.qcew", "lake.raw.bls.qcew.2024_qtrly_singlefile"),
    ],
)
def test_a_file_name_routes_to_its_dataset_and_table(
    name: str, dataset: DataSet, table: str
) -> None:
    """The database code picks the schema, the rest of the name is the table (``_qcew.qcew_table``
    drops a yearly file's year before it gets here)."""
    assert (bls_dataset(name), bls_table(name)) == (dataset, table)


@pytest.mark.parametrize("name", ["xx.series", "hmda.snapshot_2025_lar", "OE.series", "series", ""])
def test_a_name_of_no_bls_database_has_no_dataset_or_table(name: str, tmp_path: Path) -> None:
    for route in (bls_dataset, bls_table):
        with pytest.raises(ValueError, match="is not a database prefix") as exc:
            route(name)
        assert repr(name) in str(exc.value)
    with pytest.raises(ValueError, match="is not a database prefix"):
        store_raw(Run(MODIFIED, tmp_path), name, MODIFIED, [BODY])
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("check", "name"),
    [
        (file_url, "sm.data.1.AllData"),  # another database's
        (file_schema, "ce.data.\uff10"),  # a fullwidth digit
        (served_modified, "ce.data.../etc"),  # nothing that could leave the directory
        (table_as_at, "ce.series; drop table x"),
    ],
)
def test_a_name_not_of_the_database_is_refused_before_io(
    check: Check, name: str, serve: Serve, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent = serve(200, {"Last-Modified": "Wed, 14 Oct 2026 12:30:00 GMT"}, b"")
    monkeypatch.chdir(tmp_path)  # no lake here: attaching one would be a duckdb.Error
    with pytest.raises(ValueError, match="not a ce file"):
        check(CE, name)
    assert sent == []
    assert list(tmp_path.iterdir()) == []


def test_store_raw_is_stamped_and_atomic(tmp_path: Path) -> None:
    run = Run(datetime(2026, 11, 7, 8, tzinfo=UTC), tmp_path)
    run.dir("bls.ces").mkdir(parents=True)
    dest: Path = store_raw(run, "ce.footnote", MODIFIED, [BODY[:100], BODY[100:]])
    assert dest == tmp_path / "raw/bls/ces/20261107T080000Z/ce.footnote_20261014T123000Z.gz"
    assert gzip.decompress(dest.read_bytes()) == BODY
    assert dest.read_bytes()[4:8] == int(MODIFIED.timestamp()).to_bytes(4, "little")  # mtime
    dest.unlink()

    def broken() -> Iterator[bytes]:
        yield BODY[:100]
        raise OSError("connection reset")

    with pytest.raises(OSError, match="connection reset"):
        store_raw(run, "ce.footnote", MODIFIED, broken())
    assert list(run.dir("bls.ces").iterdir()) == []  # the partly written .gz is deleted
    # each file lands in its own dataset's directory of the one run, which fetch creates up front
    with pytest.raises(FileNotFoundError):
        store_raw(run, "sm.footnote", MODIFIED, [BODY])
    run.dir("bls.sae").mkdir(parents=True)
    assert store_raw(run, "sm.footnote", MODIFIED, [BODY]) == (
        tmp_path / "raw/bls/sae/20261107T080000Z/sm.footnote_20261014T123000Z.gz"
    )
    assert list(run.dir("bls.ces").iterdir()) == []


def test_served_modified_is_one_head(serve: Serve, naps: list[float], logs: list[str]) -> None:
    url = "https://download.bls.gov/pub/time.series/sm/sm.footnote"
    sent = serve(200, {"Last-Modified": "Wed, 14 Oct 2026 12:30:00 GMT"}, b"")
    served: datetime = served_modified(SM, "sm.footnote")
    assert (served, served.tzinfo) == (MODIFIED, UTC)
    assert [(m, u) for m, u, _ in sent] == [("HEAD", url)]
    assert naps == [1.0]  # SESSION's pre_request hook
    assert f"HEAD {url}" in logs
    sent = serve(200, {"Content-Length": "0"}, b"")
    with pytest.raises(ValueError, match=r"sm\.footnote: HEAD without a Last-Modified"):
        served_modified(SM, "sm.footnote")
    assert len(sent) == 1  # not retried: the server will not grow a header


def test_table_as_at_reads_what_the_sink_wrote(lake: Lake, tmp_path: Path) -> None:
    assert table_as_at(CE, "ce.footnote") is None  # the time.series sink creates its tables
    (src := tmp_path / "ce.footnote").write_bytes(BODY)
    assert replace_raw_table(
        CE, src.name, src, quoted=False, as_at=MODIFIED, sourced_at=datetime.now(UTC)
    )
    snapshots = lake("select count(*) as n from lake.snapshots()")
    assert table_as_at(CE, "ce.footnote") == MODIFIED  # the upload, not the run's start
    # attached read only: the lookup commits nothing, not even an empty snapshot
    assert lake("select count(*) as n from lake.snapshots()").equals(snapshots)
    # sm.footnote's table has the same leaf name in a sibling schema: it is not ce.footnote's
    assert table_as_at(SM, "sm.footnote") is None
    lake("delete from lake.raw.bls.ces.footnote")
    assert table_as_at(CE, "ce.footnote") is None  # empty
    lake("drop schema lake.raw.bls.ces cascade")  # as if V3 had never run
    with pytest.raises(
        duckdb.CatalogException, match=r"no schema lake\.raw\.bls\.ces.*run `incubate migrate`"
    ):
        table_as_at(CE, "ce.footnote")
    assert table_as_at(SM, "sm.footnote") is None  # its own schema still stands


@pytest.mark.parametrize(
    ("name", "column", "rows"),
    [
        ("oe.data.1.AllData", "period", [(2025, "A01", date(2026, 4, 1))]),  # May -> next April
        ("oe.data.0.Current", "period", [(2011, "A01", date(2012, 4, 1))]),
        (
            "ce.data.0.AllCESSeries",  # the month after; the annual average M13 goes with M12
            "period",
            [
                (2026, "M10", date(2026, 11, 1)),
                (2025, "M12", date(2026, 1, 1)),
                (2025, "M13", date(2026, 1, 1)),
                (1939, "M01", date(1939, 2, 1)),
            ],
        ),
        ("ce.data.00a.TotalNonfarm.Employment", "period", [(2026, "M01", date(2026, 2, 1))]),
        (
            "sm.data.1.AllData",
            "period",
            [
                (2026, "M09", date(2026, 10, 1)),
                (2025, "M12", date(2026, 1, 1)),
                (2025, "M13", date(2026, 1, 1)),
            ],
        ),
        ("sm.data.49.VirginIslands", "period", [(1990, "M06", date(1990, 7, 1))]),
        (
            "qcew.2026_qtrly_singlefile",  # August, December, March + 1, June + 1
            "qtr",
            [
                (2026, "1", date(2026, 8, 1)),
                (2025, "2", date(2025, 12, 1)),
                (2025, "3", date(2026, 3, 1)),
                (2025, "4", date(2026, 6, 1)),
            ],
        ),
        ("qcew.2025_annual_singlefile", "qtr", [(2025, "A", date(2026, 6, 1))]),  # with Q4
    ],
)
def test_effective_date_is_each_rows_scheduled_release_month(
    name: str, column: str, rows: list[tuple[int, str, date]]
) -> None:
    """Per row, from the typed ``year`` and the period column; the as-at date plays no part."""
    frame = pl.LazyFrame(
        {"year": [y for y, _, _ in rows], column: [p for _, p, _ in rows]},
        schema={"year": pl.Int16, column: pl.String},
    )
    got: pl.DataFrame = frame.select(effective_date(name, MODIFIED)).collect(engine="streaming")
    assert got.schema.dtypes() == [pl.Date]
    assert got.to_series().to_list() == [d for _, _, d in rows]
    # a null year or period is a null date (for the sink's not null to reject), not an error
    holes = pl.LazyFrame(
        {"year": [None, rows[0][0]], column: [rows[0][1], None]},
        schema={"year": pl.Int16, column: pl.String},
    )
    assert holes.select(effective_date(name, MODIFIED)).collect().to_series().to_list() == [
        None,
        None,
    ]


def test_effective_date_of_a_file_without_a_period_column() -> None:
    """A workbook's is its file name's year; every other file's is the UTC date of its as-at."""
    tokyo = datetime(2026, 5, 16, 8, 0, 0, tzinfo=timezone(timedelta(hours=9)))  # 15th 23:00 UTC
    for name, want in [("oe.oesm11all", date(2012, 4, 1)), ("oe.oesm24all", date(2025, 4, 1))]:
        for as_at in (MODIFIED, tokyo):
            assert pl.select(effective_date(name, as_at)).to_series().to_list() == [want]
    for name in [
        "oe.series",
        "oe.release",
        "ce.period",
        "ce.series",
        "sm.data_type",
        "qcew.area_titles",
        "qcew.agglevel_titles",
    ]:
        got: pl.DataFrame = pl.select(effective_date(name, tokyo))
        assert (got.schema.dtypes(), got.to_series().to_list()) == ([pl.Date], [date(2026, 5, 15)])
        assert pl.select(effective_date(name, MODIFIED)).item() == date(2026, 10, 14)


@pytest.mark.parametrize(
    ("name", "column", "period"),
    [
        ("oe.data.1.AllData", "period", "M01"),  # OEWS has the one period, May
        ("oe.data.1.AllData", "period", "A02"),
        ("ce.data.0.AllCESSeries", "period", "A01"),
        ("sm.data.1.AllData", "period", "M14"),
        ("sm.data.1.AllData", "period", ""),
        ("qcew.2025_qtrly_singlefile", "qtr", "A"),
        ("qcew.2025_qtrly_singlefile", "qtr", "5"),
        ("qcew.2025_annual_singlefile", "qtr", "4"),
    ],
)
def test_effective_date_of_an_unknown_period_raises(name: str, column: str, period: str) -> None:
    frame = pl.LazyFrame(
        {"year": [2025], column: [period]}, schema={"year": pl.Int16, column: pl.String}
    )
    with pytest.raises(pl.exceptions.InvalidOperationError, match="replace_strict"):
        frame.select(effective_date(name, MODIFIED)).collect()


@pytest.mark.parametrize(
    "name",
    [
        "qcew.qtrly_singlefile",  # the year-less table name is not a file
        "qcew.annual_singlefile",
        "qcew.25_qtrly_singlefile",
        "qcew.2025_qtrly_singlefile.csv",
        "qcew.2025_by_area",
        "xx.series",
        "hmda.snapshot_2025_lar",
        "oe.oesm25all.zip",
        "ce.series.old",
        "series",
        "",
    ],
)
def test_effective_date_of_an_unknown_name_shape_raises(name: str) -> None:
    """Nothing falls through to the as-at date."""
    with pytest.raises(ValueError, match="no effective date rule") as exc:
        effective_date(name, MODIFIED)
    assert repr(name) in str(exc.value)


def test_sink_sets_the_lineage_not_null_and_a_null_rolls_it_back(
    lake: Lake, tmp_path: Path
) -> None:
    """A table the sink creates (CTAS) declares nothing, so the sink sets the three ``not null`` on
    every replace; a row without a ``year`` or a period has no effective date and commits nothing.
    """
    # describe, not duckdb_columns(): a leaf schema name is not unique in the hierarchy
    nullable: str = "select column_name, \"null\" = 'YES' from (describe lake.raw.bls.ces.footnote)"
    sourced = datetime(2026, 11, 7, 8, tzinfo=UTC)
    (src := tmp_path / "ce.footnote").write_bytes(BODY)
    for as_at in (MODIFIED, MODIFIED + timedelta(days=1)):  # the replace re-applies it
        assert replace_raw_table(CE, src.name, src, quoted=False, as_at=as_at, sourced_at=sourced)
        assert lake(nullable).rows() == [
            ("footnote_code", True),
            ("footnote_text", True),
            (EFFECTIVE_DATE, False),
            (AS_AT_DATE, False),
            (SOURCED_AT, False),
        ]
        df: pl.DataFrame = lake(f"from {bls_table('ce.footnote')}")
        assert df.schema == pl.Schema({**file_schema(CE, "ce.footnote"), **LINEAGE_SCHEMA})
        assert df.select(LINEAGE).unique().rows() == [(as_at.date(), as_at, sourced)]
    for column in LINEAGE:
        with pytest.raises(duckdb.ConstraintException, match="NOT NULL"):
            lake(
                f"insert into {bls_table('ce.footnote')} by name "  # noqa: S608
                f"select * replace (null as {column}) from {bls_table('ce.footnote')} limit 1"
            )

    name = "ce.data.0.AllCESSeries"
    rows = pl.LazyFrame(
        {
            "series_id": ["CES0000000001", "CES0000000001"],
            "year": [2025, 2025],
            "period": ["M12", "M13"],
            "value": [159626.0, None],
            "footnote_codes": [None, "P"],
        },
        schema=DATA_SCHEMA,
    )
    assert sink_table(name, rows, 2, as_at=MODIFIED, sourced_at=sourced) == 2
    kept: pl.DataFrame = lake(f"from {bls_table(name)} order by period")
    assert kept.schema == pl.Schema({**DATA_SCHEMA, **LINEAGE_SCHEMA})
    assert kept.select("period", *LINEAGE).rows() == [
        ("M12", date(2026, 1, 1), MODIFIED, sourced),
        ("M13", date(2026, 1, 1), MODIFIED, sourced),
    ]
    snapshots: int = lake("from lake.snapshots()").height
    for column in ("year", "period"):
        holed: pl.LazyFrame = rows.with_columns(
            pl.when(pl.col("period") == "M12").then(pl.col(column)).alias(column)
        )
        assert holed.collect_schema() == DATA_SCHEMA
        with pytest.raises(duckdb.Error, match=rf"{EFFECTIVE_DATE}.*NULL|NULL.*{EFFECTIVE_DATE}"):
            sink_table(name, holed, 2, as_at=MODIFIED + timedelta(days=1), sourced_at=sourced)
    assert lake(f"from {bls_table(name)} order by period").equals(kept)  # the previous table stands
    assert lake("from lake.snapshots()").height == snapshots
    # and with no previous table, none is left behind
    with pytest.raises(duckdb.Error, match="NULL"):
        sink_table(
            "sm.data.1.AllData",
            rows.with_columns(pl.lit(None, pl.Int16).alias("year")),
            2,
            as_at=MODIFIED,
            sourced_at=sourced,
        )
    with open_lake("read") as con:
        assert tables(con, "raw", "bls.sae") == []
        assert tables(con, "raw", "bls.ces") == ["data_0_allcesseries", "footnote"]
