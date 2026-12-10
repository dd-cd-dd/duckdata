"""duckify is cyclopts whose decorators return each command as a DBOS step, when dbos is installed.

A step is named ``<module>.<qualname>`` of its function: stable, unique across modules, and known
when the decorator runs, before any app is mounted under another.
"""

import subprocess
import sys
from collections.abc import Callable
from contextlib import AbstractContextManager
from importlib import metadata
from typing import Annotated, Final, Literal, assert_type

import pytest
from dbos import DBOS
from duckify_elsewhere import fetch as elsewhere_fetch

from duckify import App, Parameter

root: Final = App(name="demo")
bls: Final = App(name="bls")
ffiec: Final = App(name="ffiec")
hmda: Final = App(name="hmda")


@bls.command
def fetch(
    *names: str,
    db: tuple[Literal["oe", "ce"], ...] = ("oe",),
    year: Annotated[tuple[int, ...], Parameter(name="--yr", help="Only these years.")] = (),
    force: bool = False,
) -> list[str]:
    """Fetch the named series."""
    return [*names, *db, *map(str, year), f"force={force}"]


@hmda.command(name="fetch")
def hmda_fetch(*, product: tuple[Literal["lar", "ts"], ...] = ("lar",)) -> int:
    return len(product)


@root.command
def verify(remote: str, local: str = "lake") -> bool:
    return remote == local


@root.default
def work() -> str:
    return "worked"


assert root.command(bls) is bls  # a sub-app mounts untouched
root.command(ffiec)
ffiec.command(hmda)


@DBOS.workflow()
def pipeline() -> bool:
    """Commands called as imported, and one through the CLI, each a step."""
    assert_type(fetch("oe.series", db=("ce",), year=(2024,), force=True), list[str])
    assert_type(elsewhere_fetch("a", "b"), int)
    work()
    root(
        ["ffiec", "hmda", "fetch", "--product", "lar", "--product", "ts"],
        result_action="return_value",
    )
    return verify("lake")


def test_the_cli_sees_each_command_as_cyclopts_does(capsys: pytest.CaptureFixture[str]) -> None:
    """Outside a workflow a command, run by the CLI or called, is a plain call."""
    assert verify("lake", "elsewhere") is False
    argv: list[str] = ["bls", "fetch", "oe.series", "--db", "ce", "--yr", "2024", "--force"]
    assert root(argv, result_action="return_value") == ["oe.series", "ce", "2024", "force=True"]
    assert root(["ffiec", "hmda", "fetch"], result_action="return_value") == 1
    assert root([], result_action="return_value") == "worked"
    capsys.readouterr()
    root(["bls", "fetch", "--help"], result_action="return_value")
    shown: str = capsys.readouterr().out
    assert "Fetch the named series." in shown
    assert "--yr" in shown
    assert "Only these years." in shown


def test_each_command_is_recorded_as_a_step_named_by_its_module_and_qualname(
    database: Callable[[str], AbstractContextManager[str]],
) -> None:
    """On a system database of the test's own, which DBOS migrates itself."""
    with database("template1") as name:
        DBOS(config={"name": "duckify", "system_database_url": f"postgresql:///{name}"})
        DBOS.launch()
        try:
            handle = DBOS.start_workflow(pipeline)
            assert handle.get_result() is True
            assert [
                (step["function_name"], step["output"])
                for step in DBOS.list_workflow_steps(handle.workflow_id)
            ] == [
                ("test_duckify.fetch", ["oe.series", "ce", "2024", "force=True"]),
                ("duckify_elsewhere.fetch", 2),
                ("test_duckify.work", "worked"),
                ("test_duckify.hmda_fetch", 2),
                ("test_duckify.verify", True),
            ]
        finally:
            DBOS.destroy()


@pytest.mark.parametrize("dbos", ["installed", "missing"])
def test_duckify_needs_no_dbos_and_no_database(dbos: Literal["installed", "missing"]) -> None:
    """In a fresh process: no DBOS constructed, and dbos unimportable when ``missing``.

    Without dbos each decorator returns the function it was given; with it, a step of that function.
    """
    script: str = """
import sys
if sys.argv[1] == "missing":
    sys.modules["dbos"] = None
import duckify
app, sub = duckify.App(name="t"), duckify.App(name="sub")
def add(a: int, b: int = 1) -> int:
    return a + b
def neg(a: int) -> int:
    return -a
def hello() -> str:
    return "hello"
assert app.command(sub) is sub
returned = [sub.command(add), sub.command(name="minus")(neg), app.default(hello)]
assert app(["sub", "add", "2"], result_action="return_value") == 3
assert app(["sub", "minus", "2"], result_action="return_value") == -2
assert app([], result_action="return_value") == "hello"
assert [returned[0](4, b=2), returned[1](4), returned[2]()] == [6, -4, "hello"]
print([r is f for r, f in zip(returned, [add, neg, hello])])
"""
    ran = subprocess.run(
        [sys.executable, "-c", script, dbos], capture_output=True, text=True, check=False
    )
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == str([dbos == "missing"] * 3)


def test_dbos_is_an_optional_extra() -> None:
    dbos: list[str] = [r for r in metadata.requires("duckify") or () if r.startswith("dbos")]
    assert dbos
    assert all("extra ==" in r for r in dbos)
