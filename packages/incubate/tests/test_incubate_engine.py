"""The engine against a plain DuckDB lake: loading, discovery and its checks, run semantics.

A later ``open_storage`` on the same file fails with a handle conflict if an earlier failure left
its connection open, so every error test that goes on to run again also checks the cleanup. It
keeps the ``pytest.raises`` info bound: the traceback holds the failed call's frames, so a leaked
connection stays alive (as in a REPL) instead of being closed by the garbage collector.
"""

import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pytest

from incubate import (
    IncubationDiscoveryError,
    Incubator,
    MigrationState,
    Repeatable,
    Storage,
    Versioned,
    discover,
    git_commit,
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


def recorded(inc: Incubator) -> list[str]:
    storage: Storage = open_storage(inc, attach_lake=False)
    with storage.connection:
        return [a.filename for a in read_state(storage)]


@pytest.mark.parametrize(
    ("body", "cause"),
    [
        pytest.param(None, ImportError, id="module-not-importable"),  # the wrong directory
        pytest.param(
            "def lake_database():\n    return 'x'\n", AttributeError, id="no-migration-storage"
        ),
    ],
)
def test_load_incubator_wraps_failures(
    sandbox: Path, body: str | None, cause: type[Exception]
) -> None:
    module: str = sandbox.name if body is not None else "inc_does_not_exist"
    if body is not None:
        (sandbox / "__init__.py").write_text(body, encoding="utf-8")
    with pytest.raises(IncubationDiscoveryError, match=module) as e:
        load_incubator(module)
    assert isinstance(e.value.__cause__, cause)


def test_git_commit_needs_a_head(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)  # unborn HEAD: stdout "HEAD"
    with pytest.raises(RuntimeError, match="git rev-parse HEAD failed"):
        git_commit(tmp_path)


def test_init_never_calls_lake_database_and_reruns(sandbox: Path) -> None:
    (sandbox / "__init__.py").write_text(
        "def lake_database():\n    return 1 / 0\n\n\n"
        "def migration_storage():\n    return ('duckdata/incubator.duckdb', 'incubator')\n",
        encoding="utf-8",
    )
    init(ready(sandbox))
    assert (Path("duckdata") / "lake.duckdb").is_file()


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


@pytest.mark.parametrize(
    ("files", "error"),
    [
        pytest.param(
            ["V1__ok.sql", "V2024.01.01__dated.sql"],
            r"V2024\.01\.01__dated\.sql: not V<int>",
            id="dated-version",
        ),
        pytest.param(["V1__a.sql", "V01__b.sql"], r"duplicate version \(1,\)", id="duplicate"),
    ],
)
def test_discover_rejects_bad_versions(sandbox: Path, files: list[str], error: str) -> None:
    with pytest.raises(ValueError, match=error):
        discover(ready(sandbox, **dict.fromkeys(files, "")))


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


def test_run_failing_file_is_not_recorded_but_its_earlier_statements_stay(sandbox: Path) -> None:
    inc: Incubator = ready(
        sandbox,
        **{
            "V1__ok.sql": "CREATE TABLE lake.ok(x INT);",
            "V2__bad.sql": "CREATE TABLE lake.a(x INT); SELECT * FROM nope;",
        },
    )
    with pytest.raises(duckdb.Error):
        run(inc, limit=None, repeatables=False)
    assert recorded(inc) == ["V1__ok.sql"]
    # the fix only runs if the failed attempt's CREATE TABLE stayed applied
    (sandbox / "V2__bad.sql").write_text("INSERT INTO lake.a VALUES (1);", encoding="utf-8")
    assert [a.filename for a in run(inc, limit=None, repeatables=False).results] == ["V2__bad.sql"]


def test_run_refuses_a_broken_version_path_before_applying_anything(sandbox: Path) -> None:
    inc: Incubator = ready(
        sandbox, **{"V1__a.sql": "", "V2_1__b.sql": "", "V9__z.sql": "", "R__v.sql": ""}
    )
    run(inc, limit=None, repeatables=False)
    (sandbox / "V1__a.sql").unlink()
    (sandbox / "V9__z.sql").unlink()
    (sandbox / "V10__new.sql").write_text("CREATE TABLE lake.new(x INT);", encoding="utf-8")
    with pytest.raises(ValueError, match="applied but no longer in") as missing:
        run(inc, limit=None, repeatables=True)
    for name in ("V1__a.sql", "V9__z.sql"):
        (sandbox / name).write_text("", encoding="utf-8")
    (sandbox / "V2__late.sql").write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="out of order") as late:
        run(inc, limit=0, repeatables=True)  # repeatables only still checks the version path
    assert recorded(inc) == ["V1__a.sql", "V2_1__b.sql", "V9__z.sql"]
    missing.match(r": V1__a\.sql, V9__z\.sql$")
    late.match(r"^V2__late\.sql is out of order: version \(2,\) .* \(9,\)$")
