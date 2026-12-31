"""Landings on one real lake: ``unit_key`` and ``current``, which pick the one a raw table's readers
take, and ``claim``, which keeps two from reading as one."""

import re
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import pytest

from duckdata import claim, current, open_lake, tables, transaction, unit_key
from duckdata.registry import DATASETS, table

AT: Final = [datetime(2026, 12, d, 14, 0, tzinfo=UTC) for d in range(1, 4)]
"""Three ``dd_as_at_date`` stamps, oldest first."""
RUN: Final = [datetime(2026, 12, d, 20, 0, tzinfo=UTC) for d in range(1, 5)]
"""Four runs, oldest first."""
FILES: Final = "lake.raw.ffiec.hmda.ts"
"""A table of files, one unit per ``filename``."""
FILE: Final = "lake.raw.bls.ces.footnote"
"""A table that is one file."""
CRAWL: Final = "lake.raw.orcl.rcl.accounts_content"
"""A table that is one crawl."""
SERIES: Final = "lake.raw.fred.series.tags"
"""A table crawled a series at a time, one unit per ``series_id``."""


@pytest.fixture
def raw(lake: None) -> None:
    """The four tables above in the test's own lake, where every insert writes a file."""
    with open_lake("write") as con:
        con.execute("call lake.set_option('data_inlining_row_limit', 0)")  # as incubator/V31 does
        for name in (FILES, FILE, CRAWL, SERIES):
            parts = name.split(".")
            for depth in (2, 3, 4):
                con.execute(f"create schema if not exists {'.'.join(parts[:depth])}")
            con.execute(
                f"create table {name} ({'series_id' if name == SERIES else 'filename'} varchar "
                "not null, x varchar not null, dd_as_at_date timestamptz not null, "
                "dd_sourced_at timestamptz not null)"
            )


def test_every_raw_table_of_the_migrated_lake_has_a_unit(
    hatched: tuple[Path, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(hatched[0])
    monkeypatch.setenv("PGDATABASE", hatched[1])
    rowwise: list[str] = []
    with open_lake() as con:
        for name in [table("raw", d, t) for d in DATASETS for t in tables(con, "raw", d)]:
            if unit_key(name) is None:
                rowwise.append(name)
            # binds: the key's columns are the table's
            assert con.sql(f"from {current(name)}").fetchall() == []
    assert rowwise == ["lake.raw.fred.series.observations"]
    # the first scrape of a BLS file creates its table
    assert unit_key("lake.raw.bls.oews.oesm24all") == ()
    # the documents of any dataset
    assert unit_key("lake.raw.bls.oews.documents") == ("document_id",)
    assert unit_key("lake.data.bls.ces.monthly") is None
    for unknown in (
        "lake.raw.bls.newdataset.series",
        "lake.raw.fred.series.new",
        "lake.raw.bls.ces",
    ):
        with pytest.raises(ValueError, match="whose unit is known"):
            unit_key(unknown)


@pytest.mark.usefixtures("raw")
def test_current_reads_one_landing_of_each_unit_whole() -> None:
    landed: list[tuple[str, str, datetime, datetime]] = [
        # a: a new upload landed beside the old one
        ("a", "old", AT[0], RUN[0]),
        ("a", "new", AT[1], RUN[1]),
        # b: the same upload landed again from scratch: the later run wins the tie
        ("b", "first", AT[1], RUN[0]),
        ("b", "again", AT[1], RUN[2]),
        # c: the later run has the earlier as-at: an older upload, or a crawl that found fewer pages
        ("c", "latest as-at", AT[2], RUN[0]),
        ("c", "latest run", AT[0], RUN[1]),
        # d: one landing of two responses, stamped apart, and an older run between them
        ("d", "page 1", AT[0], RUN[3]),
        ("d", "page 2", AT[2], RUN[3]),
        ("d", "between", AT[1], RUN[2]),
    ]
    with open_lake("write") as con:
        for name in (FILES, SERIES):
            con.executemany(f"insert into {name} values (?, ?, ?, ?)", landed)  # noqa: S608
        for name in (FILE, CRAWL):  # the whole table is c's unit
            con.executemany(f"insert into {name} values (?, ?, ?, ?)", landed[4:6])  # noqa: S608
        ((pinned,),) = con.sql("select id from lake.current_snapshot()").fetchall()
        con.execute(f"insert into {FILES} values ('a', 'newest', ?, ?)", [AT[2], RUN[3]])  # noqa: S608
    assert isinstance(pinned, int)
    with open_lake() as con:

        def read(landings: str) -> list[object]:
            rows = con.sql(f"select x from {landings} order by all").fetchall()  # noqa: S608
            return [x for (x,) in rows]

        assert read(current(FILES, version=pinned)) == [
            "again",
            "latest as-at",
            "new",
            "page 1",
            "page 2",
        ]
        assert read(current(FILES, filename="a")) == ["newest"]
        assert read(current(FILES, filename="it's none")) == []
        assert read(f"{current(FILE)} and x <> ''") == ["latest as-at"]
        assert read(current(SERIES)) == ["again", "latest run", "new", "page 1", "page 2"]
        assert read(current(FILE)) == ["latest as-at"]
        assert read(current(CRAWL)) == ["latest run"]
    assert current("lake.data.bls.ces.monthly") == "lake.data.bls.ces.monthly where true"
    observations: str = "lake.raw.fred.series.observations"
    assert current(observations) == f"{observations} where true"
    with pytest.raises(ValueError, match=r"\['x'\] are not of its unit's key \('filename',\)"):
        current(FILES, x="new")
    with pytest.raises(ValueError, match=r"\['filename'\] are not of its unit's key \(\)"):
        current("lake.data.bls.ces.monthly", filename="a")


@pytest.mark.usefixtures("raw")
def test_of_two_landings_in_one_table_at_once_one_commits() -> None:
    """Of different units too. DuckLake alone would commit both."""

    def race(*, claimed: bool) -> list[str]:
        with open_lake("write") as one, open_lake("write") as two:
            for con, unit in ((one, "a"), (two, "b")):
                con.begin()
                if claimed:
                    claim(con, FILES, RUN[1], filename=unit)
                con.execute(f"insert into {FILES} values (?, 'x', ?, ?)", [unit, AT[0], RUN[1]])  # noqa: S608
            outcomes: list[str] = []
            for con in (one, two):
                try:
                    con.commit()
                    outcomes.append("committed")
                except duckdb.TransactionException as e:
                    outcomes.append(re.sub(r'index "[0-9]+"', "index n", str(e).split(" - ")[1]))
            return outcomes

    def count(con: duckdb.DuckDBPyConnection, relation: str) -> int:
        return len(con.sql(f"from {relation}").fetchall())

    assert race(claimed=True) == ["committed", "attempting to delete from table with index n"]
    with open_lake("write") as con:
        assert count(con, FILES) == 1
        con.execute(f"delete from {FILES}")  # noqa: S608
    assert race(claimed=False) == ["committed", "committed"]
    with open_lake("write") as con:
        snapshots: int = count(con, "lake.snapshots()")
        with transaction(con):
            claim(con, FILES, RUN[3], filename="a")
        assert count(con, "lake.snapshots()") == snapshots
        deletes: str = "__ducklake_metadata_lake.ducklake_delete_file"
        held: int = count(con, deletes)
        with transaction(con):  # after the other, not beside it
            claim(con, FILES, RUN[2], filename="a")
            con.execute(f"insert into {FILES} values ('a', 'x', ?, ?)", [AT[0], RUN[2]])  # noqa: S608
        assert (count(con, FILES), count(con, deletes)) == (3, held)


@pytest.mark.usefixtures("raw")
def test_a_run_lands_a_unit_once_and_needs_no_file_of_another_landing() -> None:
    with open_lake("write") as con:

        def land(name: str, run: datetime, **unit: str) -> None:
            with transaction(con):
                claim(con, name, run, **unit)
                values: list[object] = [unit.get("filename", "-"), AT[0], run]
                con.execute(f"insert into {name} values (?, 'x', ?, ?)", values)  # noqa: S608

        land(CRAWL, RUN[2])
        land(FILES, RUN[2], filename="a")
        land(FILES, RUN[2], filename="b")
        with pytest.raises(ValueError, match=r"content: the run of 2026-12-03T20:00:00Z has land"):
            land(CRAWL, RUN[2])
        with pytest.raises(ValueError, match=r"ts, a: the run of"):
            land(FILES, RUN[2], filename="a")
        with pytest.raises(ValueError, match=r"ts, one of 2: the run of"):
            claim(con, FILES, RUN[2], filename=("it's new", "b"))
        away: Path = Path("duckdata").rename("away")  # a machine that has never held a file
        for run in (RUN[3], RUN[1]):  # an older run lands too, and is not the current one
            land(CRAWL, run)
            land(FILES, run, filename="a")
        shutil.copytree(away, "duckdata", dirs_exist_ok=True)
        assert con.sql(f"select dd_sourced_at from {current(CRAWL)}").fetchall() == [  # noqa: S608
            (RUN[3],)
        ]
