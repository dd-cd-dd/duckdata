"""The engine against a plain DuckDB lake: discovery's order and run semantics."""

import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pytest

from incubate import (
    Incubator,
    MigrationState,
    Repeatable,
    Storage,
    Versioned,
    discover,
    init,
    load_incubator,
    open_storage,
    read_state,
    run,
)


def ready(sandbox: Path, **files: str) -> Incubator:
    """Write ``files`` (name -> SQL) into the sandbox, load it and ``init`` the lake."""
    for name, sql in files.items():
        (sandbox / name).write_text(sql, encoding="utf-8")
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    return inc


def test_discover_orders_versioned_numerically_and_repeatables_by_filename(sandbox: Path) -> None:
    names: list[str] = [
        "V10__ten",
        "V2_1__two_one",
        "V2__two",
        "V1__one",
        "R__020_b",
        "R__010_a",
        "stray",
    ]
    inc: Incubator = ready(
        sandbox, **{f"{n}.sql": "" for n in names}, **{"notes.txt": "", "v1__lower.sql": ""}
    )
    state: MigrationState = discover(inc)
    with state.storage.connection:
        assert list(state.migrations) == [
            Versioned("V1__one.sql", (1,), "one"),
            Versioned("V2__two.sql", (2,), "two"),
            Versioned("V2_1__two_one.sql", (2, 1), "two_one"),
            Versioned("V10__ten.sql", (10,), "ten"),
            Repeatable("R__010_a.sql", "010_a"),
            Repeatable("R__020_b.sql", "020_b"),
        ]


def test_run_records_versioned_once_and_repeatables_every_time(sandbox: Path) -> None:
    inc: Incubator = ready(
        sandbox,
        **{
            "V1__t.sql": "CREATE TABLE lake.t(x INT);",
            "V2__u.sql": "INSERT INTO lake.t VALUES (1), (2);",
            "R__020_b.sql": "CREATE OR REPLACE VIEW lake.b AS SELECT 2 AS n;",
            "R__010_a.sql": "CREATE OR REPLACE VIEW lake.a AS SELECT count(*) AS n FROM lake.t;",
        },
    )
    first: MigrationState = run(inc, limit=None, repeatables=True)
    assert [a.filename for a in first.results] == [
        "V1__t.sql",
        "V2__u.sql",
        "R__010_a.sql",
        "R__020_b.sql",
    ]
    head: str = subprocess.run(
        ["git", "log", "-1", "--format=%H"], cwd=sandbox, capture_output=True, text=True, check=True
    ).stdout.strip()
    now: datetime = datetime.now(UTC).replace(tzinfo=None)
    for a in first.results:  # stamped with HEAD and naive UTC (local time fails off-UTC hosts)
        assert a.git_commit == head
        assert abs(a.applied_at - now) < timedelta(minutes=1)
    storage: Storage = open_storage(inc, attach_lake=True)
    with storage.connection:
        assert read_state(storage) == tuple(first.results)  # round-trips exactly
        assert storage.connection.execute("SELECT n FROM lake.a").fetchall() == [(2,)]
    again: MigrationState = run(inc, limit=None, repeatables=True)
    assert [a.filename for a in again.results] == ["R__010_a.sql", "R__020_b.sql"]
    with duckdb.connect("duckdata/incubator.duckdb") as con:  # the file and schema configured
        assert con.execute(
            "SELECT migration_filename, count(*) FROM incubator.incubator.migrations GROUP BY ALL "
            "UNION ALL SELECT repeatable_filename, count(*) FROM incubator.incubator.repeatables "
            "GROUP BY ALL ORDER BY ALL"
        ).fetchall() == [
            ("R__010_a.sql", 2),
            ("R__020_b.sql", 2),
            ("V1__t.sql", 1),
            ("V2__u.sql", 1),
        ]


def test_a_lake_migrated_from_another_storage_file_is_left_alone(sandbox: Path) -> None:
    inc: Incubator = ready(
        sandbox,
        **{"V1__s.sql": "CREATE OR REPLACE TABLE lake.option AS SELECT 20 AS mb;"},
    )
    run(inc, limit=None, repeatables=True)
    with duckdb.connect("duckdata/lake.duckdb") as lake:
        lake.execute("UPDATE option SET mb = 15")
    inc.storage_file.unlink()
    with pytest.raises(ValueError, match=r"incubator\.duckdb records no migration of it"):
        run(inc, limit=None, repeatables=True)
    with duckdb.connect("duckdata/lake.duckdb") as lake:
        assert lake.execute("SELECT mb FROM option").fetchall() == [(15,)]
