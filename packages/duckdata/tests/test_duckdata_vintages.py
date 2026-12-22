"""``current``: the one landing of each file a raw table's readers take, and ``exclusive``, which
keeps two landings from committing at once; on one real lake."""

import re
from datetime import UTC, datetime
from typing import Final

import duckdb
import pytest

from duckdata import current, exclusive, file_key, open_lake, transaction

AT: Final = [datetime(2026, 12, d, 14, 0, tzinfo=UTC) for d in range(1, 4)]
"""Three ``Last-Modified`` stamps, oldest first."""
RUN: Final = [datetime(2026, 12, d, 20, 0, tzinfo=UTC) for d in range(1, 5)]
"""Four runs, oldest first."""
LANDED: Final = [
    # f1: a new upload landed beside the old one
    ("f1", "old", AT[0], RUN[0]),
    ("f1", "new", AT[1], RUN[1]),
    # f2: the same upload landed again with --force: the later run wins the tie
    ("f2", "first", AT[1], RUN[0]),
    ("f2", "forced", AT[1], RUN[2]),
    # f3: a later run landed an older upload: the latest as-at wins, not the latest run
    ("f3", "latest", AT[2], RUN[0]),
    ("f3", "rolled back", AT[0], RUN[1]),
    # f4: one landing of two responses, stamped apart: it is one landing, read whole
    ("f4", "page 1", AT[0], RUN[3]),
    ("f4", "page 2", AT[2], RUN[3]),
    ("f4", "between", AT[1], RUN[2]),
]


@pytest.mark.usefixtures("lake")
def test_current_reads_one_landing_per_file_latest_as_at_then_latest_run() -> None:
    with open_lake("write") as con:
        for schema in ("raw", "raw.ffiec", "raw.ffiec.hmda", "raw.bls", "raw.bls.ces"):
            con.execute(f"create schema lake.{schema}")
        for name in ("lake.raw.ffiec.hmda.ts", "lake.raw.bls.ces.footnote"):
            con.execute(
                f"create table {name} (filename varchar not null, x varchar not null, "
                "dd_as_at_date timestamptz not null, dd_sourced_at timestamptz not null)"
            )
        con.executemany("insert into lake.raw.ffiec.hmda.ts values (?, ?, ?, ?)", LANDED)
        ((pinned,),) = con.sql("select id from lake.current_snapshot()").fetchall()
        con.execute("insert into lake.raw.ffiec.hmda.ts values ('f1', 'newest', ?, ?)", AT[2:3] * 2)
        con.executemany(  # one table per file: the whole table is the file
            "insert into lake.raw.bls.ces.footnote values ('-', ?, ?, ?)",
            [("old", AT[0], RUN[0]), ("new", AT[1], RUN[1]), ("newer run", AT[1], RUN[2])],
        )
    with open_lake() as con:

        def read(name: str, where: str) -> list[tuple[object, ...]]:
            return con.sql(f"select filename, x from {name} where {where} order by all").fetchall()  # noqa: S608

        ts: str = "lake.raw.ffiec.hmda.ts"
        assert isinstance(pinned, int)
        assert read(ts, current(ts, version=pinned)) == [
            ("f1", "new"),
            ("f2", "forced"),
            ("f3", "latest"),
            ("f4", "page 1"),
            ("f4", "page 2"),
        ]
        pinned_rows = read(ts, current(ts, version=pinned))
        assert read(f"{ts} at (version => {pinned})", current(ts, version=pinned)) == pinned_rows
        # at the latest snapshot f1 has a newer landing; narrowed to f1 only its rows are read
        assert read(ts, current(ts))[0] == ("f1", "newest")
        assert read(ts, current(ts, filename="f1")) == [("f1", "newest")]
        assert read(ts, current(ts, filename="it's none")) == []
        footnote: str = "lake.raw.bls.ces.footnote"
        assert read(footnote, current(footnote)) == [("-", "newer run")]
        # an alias is fine: the predicate's columns are unqualified
        assert con.sql(
            f"select count(*) from {ts} as t where t.x <> 'page 1' and {current(ts)}"  # noqa: S608
        ).fetchall() == [(4,)]
    assert current("lake.data.bls.ces.monthly") == "true"
    assert current("lake.raw.fred.series.observations") == "true"
    assert file_key("lake.raw.bls.qcew.qtrly_singlefile") == ("filename", "year", "qtr")
    with pytest.raises(ValueError, match=r"\['x'\] are not of its file key \('filename',\)"):
        current(ts, x="new")
    with pytest.raises(ValueError, match="has no vintages"):
        current("lake.data.bls.ces.monthly", filename="f1")
    with pytest.raises(ValueError, match="whose vintages are known"):
        file_key("lake.raw.bls.newdataset.table")


@pytest.mark.usefixtures("lake")
def test_exclusive_lets_one_of_two_landings_at_once_commit() -> None:
    """DuckLake commits two transactions that only insert into one table, whatever each read
    first; with ``exclusive`` in both, the second commit fails and writes nothing. Of two that do
    not overlap, both commit; ``exclusive`` alone writes no delete file and no snapshot."""
    name: str = "lake.raw.ffiec.hmda.ts"
    with open_lake("write") as con:
        for schema in ("raw", "raw.ffiec", "raw.ffiec.hmda"):
            con.execute(f"create schema lake.{schema}")
        con.execute(f"create table {name} (filename varchar not null, x int not null)")

    def race(*, guarded: bool) -> list[str]:
        with open_lake("write") as one, open_lake("write") as two:
            for con in (one, two):
                con.begin()
                if guarded:
                    exclusive(con, name)
                con.execute(
                    "select count(*) from lake.raw.ffiec.hmda.ts where filename = 'f'"
                ).fetchall()
                con.execute("insert into lake.raw.ffiec.hmda.ts values ('f', 1)")
            outcomes: list[str] = []
            for con in (one, two):
                try:
                    con.commit()
                    outcomes.append("committed")
                except duckdb.TransactionException as e:
                    outcomes.append(re.sub(r'index "[0-9]+"', "index n", str(e).split(" - ")[1]))
            return outcomes

    assert race(guarded=False) == ["committed", "committed"]
    assert race(guarded=True) == ["committed", "attempting to delete from table with index n"]
    with open_lake("write") as con:
        ((snapshots,),) = con.sql("select count(*) from lake.snapshots()").fetchall()
        with transaction(con):
            exclusive(con, name)
        assert con.sql("select count(*) from lake.snapshots()").fetchall() == [(snapshots,)]
        for _ in range(2):  # one after the other: each sees the other's rows, both commit
            with transaction(con):
                exclusive(con, name)
                con.execute("insert into lake.raw.ffiec.hmda.ts values ('f', 2)")
        assert con.sql(
            "select x, count(*) from lake.raw.ffiec.hmda.ts group by all order by all"
        ).fetchall() == [
            (1, 3),
            (2, 2),
        ]
        assert con.sql(
            "select count(*) from __ducklake_metadata_lake.ducklake_delete_file"
        ).fetchall() == [(0,)]
