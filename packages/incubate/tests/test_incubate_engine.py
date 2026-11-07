"""The engine against a plain DuckDB lake: loading, git, storage, init, run semantics."""

import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest

from incubate import (
    Applied,
    IncubationDiscoveryError,
    Incubator,
    MigrationState,
    Storage,
    discover,
    git_commit,
    init,
    load_incubator,
    open_storage,
    read_state,
    record,
    run,
)

COLUMNS: str = (
    "SELECT table_name, column_name, data_type FROM duckdb_columns() "
    "WHERE schema_name = 'incubator' ORDER BY table_name, column_index"
)


def head(directory: Path) -> str:
    done: subprocess.CompletedProcess[str] = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=directory, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def write(package: Path, **files: str) -> None:
    for name, sql in files.items():
        (package / name).write_text(sql, encoding="utf-8")


def rewrite_init(
    package: Path, lake: str, storage: str = '("duckdata/incubator.duckdb", "incubator")'
) -> None:
    (package / "__init__.py").write_text(
        f"def lake_database():\n    return {lake}\n\n\n"
        f"def migration_storage():\n    return {storage}\n",
        encoding="utf-8",
    )


def applied(state: MigrationState) -> list[str]:
    return [a.filename for a in state.results]


def path(state: MigrationState) -> list[str]:
    return [v.filename for v in state.version_path]


def test_load_incubator(sandbox: Path) -> None:
    inc: Incubator = load_incubator(sandbox.name)
    assert inc.module == sandbox.name
    assert inc.directory == sandbox
    assert inc.storage_file == Path("duckdata/incubator.duckdb")
    assert inc.schema == "incubator"
    assert inc.lake() == "duckdata/lake.duckdb"


def test_load_incubator_missing_module() -> None:
    with pytest.raises(IncubationDiscoveryError, match="inc_does_not_exist") as e:
        load_incubator("inc_does_not_exist")
    assert isinstance(e.value.__cause__, ImportError)


@pytest.mark.parametrize(
    ("body", "cause"),
    [
        ("def lake_database():\n    return 'x'\n", AttributeError),
        ("def lake_database():\n    return 'x'\nmigration_storage = 3\n", TypeError),
        (
            (
                "def lake_database():\n    return 'x'\n"
                "def migration_storage():\n    return 'a.duckdb'\n"
            ),
            ValueError,
        ),
        (
            "def lake_database():\n    return 'x'\ndef migration_storage():\n    return 1 / 0\n",
            ZeroDivisionError,
        ),
    ],
)
def test_load_incubator_bad_entrypoints(sandbox: Path, body: str, cause: type[Exception]) -> None:
    (sandbox / "__init__.py").write_text(body, encoding="utf-8")
    with pytest.raises(IncubationDiscoveryError, match=sandbox.name) as e:
        load_incubator(sandbox.name)
    assert isinstance(e.value.__cause__, cause)


def test_load_incubator_lake_is_lazy(sandbox: Path) -> None:
    rewrite_init(sandbox, "1 / 0")
    inc: Incubator = load_incubator(sandbox.name)  # loads fine: lake_database() not called yet
    with pytest.raises(ZeroDivisionError):
        inc.lake()


def test_git_commit(sandbox: Path, tmp_path: Path) -> None:
    sha: str = git_commit(sandbox)
    assert re.fullmatch(r"[0-9a-f]{40}", sha)
    assert sha == head(sandbox)
    (sandbox / "sub").mkdir()
    assert git_commit(sandbox / "sub") == sha
    outside: Path = tmp_path / "outside"
    outside.mkdir()
    with pytest.raises(RuntimeError, match="git rev-parse HEAD failed"):
        git_commit(outside)
    subprocess.run(["git", "init", "-q"], cwd=outside, check=True)
    with pytest.raises(RuntimeError, match="git rev-parse HEAD failed"):
        git_commit(outside)


def test_open_storage_creates_schema_and_tables(sandbox: Path) -> None:
    inc: Incubator = load_incubator(sandbox.name)
    for _ in range(2):  # idempotent
        storage: Storage = open_storage(inc, attach_lake=False)
        with storage.connection:
            assert storage.connection.execute(COLUMNS).fetchall() == [
                ("migrations", "migration_filename", "VARCHAR"),
                ("migrations", "applied_at", "TIMESTAMP"),
                ("migrations", "applied_at_git_commit", "VARCHAR"),
                ("repeatables", "repeatable_filename", "VARCHAR"),
                ("repeatables", "applied_at", "TIMESTAMP"),
                ("repeatables", "applied_at_git_commit", "VARCHAR"),
            ]
            assert read_state(storage) == ()
    assert (Path("duckdata") / "incubator.duckdb").is_file()
    assert storage.migrations == '"storage"."incubator".migrations'
    con: duckdb.DuckDBPyConnection = duckdb.connect("duckdata/incubator.duckdb")
    with con:  # the file carries the schema; opened by name the catalog is "incubator" too
        assert con.execute("SELECT count(*) FROM incubator.incubator.migrations").fetchall() == [
            (0,)
        ]


def test_init_never_calls_lake_database(sandbox: Path) -> None:
    rewrite_init(sandbox, "1 / 0")
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    init(inc)  # re-run is a no-op
    assert (Path("duckdata") / "incubator.duckdb").is_file()
    assert (Path("duckdata") / "lake.duckdb").is_file()


def test_init_needs_egg(sandbox: Path) -> None:
    (sandbox / "egg.sql").unlink()
    with pytest.raises(FileNotFoundError, match=r"egg\.sql"):
        init(load_incubator(sandbox.name))
    assert not Path("duckdata").exists()


def test_run_applies_versioned_then_repeatables(sandbox: Path) -> None:
    write(
        sandbox,
        **{
            "V1__t.sql": "CREATE TABLE lake.t(x INT);",
            "V2__u.sql": "INSERT INTO lake.t VALUES (1), (2);",
            "R__020_b.sql": "CREATE OR REPLACE VIEW lake.b AS SELECT 2 AS n;",
            "R__010_a.sql": "CREATE OR REPLACE VIEW lake.a AS SELECT count(*) AS n FROM lake.t;",
        },
    )
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    sha: str = git_commit(sandbox)
    before: datetime = datetime.now(UTC).replace(tzinfo=None)
    out: MigrationState = run(inc, limit=None, repeatables=True)
    assert applied(out) == ["V1__t.sql", "V2__u.sql", "R__010_a.sql", "R__020_b.sql"]
    assert [a.kind for a in out.results] == ["versioned"] * 2 + ["repeatable"] * 2
    assert path(out) == ["V1__t.sql", "V2__u.sql"]
    assert set(out.migrations.values()) == {"applied"}
    storage: Storage = open_storage(inc, attach_lake=True)
    with storage.connection:
        rows: tuple[Applied, ...] = read_state(storage)
        assert [(a.kind, a.filename) for a in rows] == [
            ("versioned", "V1__t.sql"),
            ("versioned", "V2__u.sql"),
            ("repeatable", "R__010_a.sql"),
            ("repeatable", "R__020_b.sql"),
        ]
        assert rows == tuple(out.results)
        for a in rows:
            assert a.git_commit == sha
            assert a.applied_at.tzinfo is None
            assert 0 <= (a.applied_at - before).total_seconds() < 30
        assert storage.connection.execute("SELECT n FROM lake.a").fetchall() == [(2,)]
    # second run: nothing versioned, every repeatable again (append-only)
    again: MigrationState = run(inc, limit=None, repeatables=True)
    assert applied(again) == ["R__010_a.sql", "R__020_b.sql"]
    assert again.version_path == out.version_path
    storage = open_storage(inc, attach_lake=True)
    with storage.connection:
        rows = read_state(storage)
        assert [a.filename for a in rows if a.kind == "versioned"] == ["V1__t.sql", "V2__u.sql"]
        assert [a.filename for a in rows if a.kind == "repeatable"] == [
            "R__010_a.sql",
            "R__020_b.sql",
        ] * 2


def test_run_repeatables_only_still_checks_the_version_path(sandbox: Path) -> None:
    write(sandbox, **{"V1__t.sql": "CREATE TABLE lake.t(x INT);", "R__v.sql": "SELECT 1;"})
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    out: MigrationState = run(inc, limit=0, repeatables=True)
    assert applied(out) == ["R__v.sql"]
    assert out.version_path == ()
    run(inc, limit=None, repeatables=False)
    write(sandbox, **{"V0__early.sql": "SELECT 1;"})
    with pytest.raises(ValueError, match="out of order"):
        run(inc, limit=0, repeatables=True)


def test_step_semantics(sandbox: Path) -> None:
    write(sandbox, **{f"V{i}__m.sql": f"CREATE TABLE lake.t{i}(x INT);" for i in (1, 2, 3)})
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    assert run(inc, limit=0, repeatables=False).version_path == ()
    one: MigrationState = run(inc, limit=1, repeatables=False)
    assert applied(one) == ["V1__m.sql"]
    assert path(one) == ["V1__m.sql"]
    rest: MigrationState = run(inc, limit=5, repeatables=False)
    assert applied(rest) == ["V2__m.sql", "V3__m.sql"]
    assert rest.version_path[-1].filename == "V3__m.sql"
    none: MigrationState = run(inc, limit=1, repeatables=False)
    assert none.results == []
    assert path(none) == ["V1__m.sql", "V2__m.sql", "V3__m.sql"]


def test_apply_next_and_record_by_hand(sandbox: Path) -> None:
    write(sandbox, **{"V1__t.sql": "CREATE TABLE lake.t(x INT);", "R__v.sql": "SELECT 1;"})
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    state: MigrationState = discover(inc)
    with state.storage.connection:
        first: Applied = state.apply_next("versioned")
        assert first.kind == "versioned"
        assert first.filename == "V1__t.sql"
        assert state.results == [first]
        assert path(state) == ["V1__t.sql"]
        with pytest.raises(LookupError, match="no pending versioned migration"):
            state.apply_next("versioned")
        assert read_state(state.storage) == ()  # applied, not yet recorded
        record(state.storage, first)
        assert read_state(state.storage) == (first,)
        second: Applied = state.apply_next("repeatable")
        assert second.kind == "repeatable"
        with pytest.raises(LookupError, match="no pending repeatable migration"):
            state.apply_next("repeatable")
        record(state.storage, second)
        assert read_state(state.storage) == (first, second)


def test_run_applied_file_deleted(sandbox: Path) -> None:
    write(sandbox, **{"V1__t.sql": "SELECT 1;", "V2__u.sql": "SELECT 1;"})
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    run(inc, limit=None, repeatables=False)
    (sandbox / "V1__t.sql").unlink()
    write(sandbox, **{"V3__v.sql": "SELECT 1;"})
    with pytest.raises(ValueError, match=r"applied but no longer in .*V1__t\.sql"):
        run(inc, limit=None, repeatables=False)
    storage: Storage = open_storage(inc, attach_lake=False)
    with storage.connection:
        assert [a.filename for a in read_state(storage)] == ["V1__t.sql", "V2__u.sql"]


def test_run_failing_file_is_not_recorded(sandbox: Path) -> None:
    write(
        sandbox,
        **{
            "V1__ok.sql": "CREATE TABLE lake.ok(x INT);",
            "V2__bad.sql": "CREATE TABLE lake.a(x INT); SELECT * FROM nope;",
        },
    )
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    with pytest.raises(duckdb.Error):
        run(inc, limit=None, repeatables=False)
    storage: Storage = open_storage(inc, attach_lake=True)
    with storage.connection:
        assert [a.filename for a in read_state(storage)] == ["V1__ok.sql"]
        assert storage.connection.execute("SELECT count(*) FROM lake.a").fetchall() == [(0,)]
    write(sandbox, **{"V2__bad.sql": "CREATE TABLE IF NOT EXISTS lake.a(x INT); SELECT 1;"})
    assert applied(run(inc, limit=None, repeatables=False)) == ["V2__bad.sql"]


def test_run_without_init_mentions_init(sandbox: Path) -> None:
    rewrite_init(sandbox, "'ducklake:sqlite:duckdata/missing.sqlite'")
    inc: Incubator = load_incubator(sandbox.name)
    with pytest.raises(RuntimeError, match="incubate init"):
        run(inc, limit=None, repeatables=True)
    storage: Storage = open_storage(inc, attach_lake=False)  # the failed attach did not leak it
    storage.connection.close()
