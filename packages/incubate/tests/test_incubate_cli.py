"""The cyclopts wiring: progress logged per file, results printed (the files applied, step's
current migration), errors."""

from pathlib import Path

import pytest

import incubate
from incubate import init, load_incubator


def seed(sandbox: Path) -> None:
    (sandbox / "V1__a.sql").write_text("CREATE TABLE lake.a(x INT);", encoding="utf-8")
    (sandbox / "V2__b.sql").write_text("CREATE TABLE lake.b(x INT);", encoding="utf-8")
    (sandbox / "R__010_v.sql").write_text(
        "CREATE OR REPLACE VIEW lake.v AS SELECT 1;", encoding="utf-8"
    )
    init(load_incubator(sandbox.name))


def test_migrate_logs_each_file_and_prints_what_it_applied(
    sandbox: Path, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    seed(sandbox)
    logs.clear()
    incubate.app(["migrate", "--module", sandbox.name], result_action="return_value")
    out: str = capsys.readouterr().out
    assert out.splitlines() == ["V1__a.sql", "V2__b.sql", "R__010_v.sql"]  # the result, bare
    assert not {"V1__a.sql", "V2__b.sql", "R__010_v.sql"} & set(logs)
    assert "appl" not in out  # progress and the summary: the log, not stdout
    assert logs[-7:] == [
        "applying V1__a.sql",
        "applied V1__a.sql",
        "applying V2__b.sql",
        "applied V2__b.sql",
        "applying R__010_v.sql",
        "applied R__010_v.sql",
        "applied 3 migration(s)",
    ]


def test_repeatable_only(
    sandbox: Path, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    seed(sandbox)
    incubate.app(["repeatable", "--module", sandbox.name], result_action="return_value")
    assert capsys.readouterr().out.splitlines() == ["R__010_v.sql"]
    assert logs[-3:] == ["applying R__010_v.sql", "applied R__010_v.sql", "applied 1 repeatable(s)"]


def test_step_prints_current_migration(
    sandbox: Path, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    seed(sandbox)
    incubate.app(["step", "1", "--module", sandbox.name], result_action="return_value")
    assert capsys.readouterr().out == "V1__a.sql\n"
    assert logs[-1] == "applied V1__a.sql"
    incubate.app(["step", "1", "--module", sandbox.name], result_action="return_value")
    assert capsys.readouterr().out == "V2__b.sql\n"
    incubate.app(["step", "3", "--module", sandbox.name], result_action="return_value")
    assert capsys.readouterr().out == "V2__b.sql\n"
    assert logs[-1] == "no pending versioned migration"


def test_step_on_fresh_storage(
    sandbox: Path, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    init(load_incubator(sandbox.name))
    incubate.app(["step", "1", "--module", sandbox.name], result_action="return_value")
    assert logs[-1] == "no versioned migration applied"
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("n", ["0", "-1"])
def test_step_below_one_exits(sandbox: Path, logs: list[str], n: str) -> None:
    seed(sandbox)
    with pytest.raises(SystemExit, match=rf"^step N must be at least 1, got {n}$"):
        incubate.app(["step", n, "--module", sandbox.name], result_action="return_value")
    assert not any(line.startswith("applying V") for line in logs)


def test_step_not_an_int_is_a_usage_error(sandbox: Path, logs: list[str]) -> None:
    seed(sandbox)
    with pytest.raises(SystemExit) as e:
        incubate.app(["step", "x", "--module", sandbox.name], result_action="return_value")
    assert e.value.code == 2
    assert not any(line.startswith("applying V") for line in logs)


def test_errors_propagate(sandbox: Path) -> None:
    seed(sandbox)
    (sandbox / "V0__early.sql").write_text("SELECT 1;", encoding="utf-8")
    # V0 is first: nothing applied yet, so no out-of-order
    incubate.app(["migrate", "--module", sandbox.name], result_action="return_value")
    (sandbox / "V1_5__late.sql").write_text("SELECT 1;", encoding="utf-8")  # below V2, applied
    with pytest.raises(ValueError, match=r"^V1_5__late\.sql is out of order"):
        incubate.app(["migrate", "--module", sandbox.name], result_action="return_value")


def test_init_cli_and_missing_egg(
    sandbox: Path, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    incubate.app(["init", "--module", sandbox.name], result_action="return_value")
    assert logs[-2:] == ["applying egg.sql", "applied egg.sql"]
    assert capsys.readouterr().out == ""  # init returns nothing: progress only
    (sandbox / "egg.sql").unlink()
    with pytest.raises(FileNotFoundError, match=r"incubate init needs egg\.sql$"):
        incubate.app(["init", "--module", sandbox.name], result_action="return_value")


@pytest.mark.parametrize("tokens", [[], ["init"], ["migrate"], ["repeatable"], ["step"]])
def test_help_renders(tokens: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        incubate.app([*tokens, "--help"])
    assert "Usage" in capsys.readouterr().out
