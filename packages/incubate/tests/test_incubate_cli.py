"""The console script: stdout carries only the result (the files applied, step's current
migration), progress goes to the log, errors propagate."""

from pathlib import Path

import pytest

import incubate


def cli(sandbox: Path, *argv: str) -> None:
    incubate.app([*argv, "--module", sandbox.name], result_action="return_value")


def test_init_repeatable_migrate(
    sandbox: Path, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    for name, sql in {
        "V1__a.sql": "CREATE TABLE lake.a(x INT);",
        "V2__b.sql": "CREATE TABLE lake.b(x INT);",
        "R__010_v.sql": "CREATE OR REPLACE VIEW lake.v AS SELECT 1 AS n;",
        "R__020_w.sql": "SELECT 1;",
    }.items():
        (sandbox / name).write_text(sql, encoding="utf-8")
    (sandbox / "egg.sql").rename(sandbox / "egg.bak")
    with pytest.raises(FileNotFoundError, match=r"incubate init needs egg\.sql$"):
        cli(sandbox, "init")
    assert not Path("duckdata").exists()  # refused before the storage file is created
    (sandbox / "egg.bak").rename(sandbox / "egg.sql")
    cli(sandbox, "init")
    assert logs == ["applying egg.sql", "applied egg.sql"]
    cli(sandbox, "repeatable")
    assert capsys.readouterr().out.splitlines() == ["R__010_v.sql", "R__020_w.sql"]
    assert logs[-1] == "applied 2 repeatable(s)"
    logs.clear()
    cli(sandbox, "migrate")
    assert capsys.readouterr().out.splitlines() == [
        "V1__a.sql",
        "V2__b.sql",
        "R__010_v.sql",
        "R__020_w.sql",
    ]
    assert logs == [
        *(
            f"{verb} {name}"
            for name in ("V1__a.sql", "V2__b.sql", "R__010_v.sql", "R__020_w.sql")
            for verb in ("applying", "applied")
        ),
        "applied 4 migration(s)",
    ]


def test_step_prints_the_current_migration(
    sandbox: Path, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli(sandbox, "init")
    cli(sandbox, "step", "1")
    assert capsys.readouterr().out == ""
    assert logs[-1] == "no versioned migration applied"
    (sandbox / "V1__a.sql").write_text("CREATE TABLE lake.a(x INT);", encoding="utf-8")
    (sandbox / "V2__b.sql").write_text("CREATE TABLE lake.b(x INT);", encoding="utf-8")
    with pytest.raises(SystemExit, match=r"^step N must be at least 1, got 0$"):
        cli(sandbox, "step", "0")
    for n, current in [("1", "V1__a.sql"), ("1", "V2__b.sql"), ("3", "V2__b.sql")]:
        cli(sandbox, "step", n)
        assert capsys.readouterr().out == f"{current}\n"
    assert logs[-1] == "no pending versioned migration"
