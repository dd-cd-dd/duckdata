"""``current``: the one landing of each file a raw table's readers take, on one real lake."""

from datetime import UTC, datetime
from typing import Final

import pytest

from duckdata import current, file_key, open_lake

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
