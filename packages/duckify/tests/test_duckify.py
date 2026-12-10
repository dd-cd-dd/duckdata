"""duckify is cyclopts with ``App.step``: the CLI is cyclopts' own, and each command a DBOS step."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Annotated, Final, Literal, assert_type

import cyclopts
import pytest
from dbos import DBOS

import duckify
from duckify import App, Parameter

root: Final = App(
    name="demo",
    help="A CLI shaped like dd-scrape's.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
)
bls: Final = App(name="bls", help="A source's sub-app.")
ffiec: Final = App(name="ffiec", help="A source whose datasets are sub-apps.")
hmda: Final = App(name="hmda", help="A dataset's sub-app.")


@bls.command(name="fetch")
def fetch(
    *names: str,
    db: tuple[Literal["oe", "ce"], ...] = ("oe",),
    year: Annotated[tuple[int, ...], Parameter(metavar="YYYY")] = (),
    force: bool = False,
) -> list[str]:
    """Fetch files."""
    return [*names, *db, *map(str, year), f"force={force}"]


@hmda.command(name="fetch")
def hmda_fetch(*, product: tuple[Literal["lar", "ts"], ...] = ("lar",)) -> int:
    """Fetch products."""
    return len(product)


@root.command
def verify(remote: str, local: str = "lake") -> bool:
    """Whether two lakes match."""
    return remote == local


@root.default
def work() -> str:
    """Run with no command."""
    return "worked"


root.command(bls)  # after its commands, as dd_scrape.cli registers each source's sub-app
root.command(ffiec)
ffiec.command(hmda)
fetch_step: Final = root.step(fetch)  # at import, before DBOS exists: as a worker module would


@DBOS.workflow()
def pipeline() -> bool:
    """Each command once, as a step."""
    assert_type(fetch_step("oe.series", db=("ce",), year=(2024,), force=True), list[str])
    assert_type(root.step(hmda_fetch)(product=("lar", "ts")), int)
    assert_type(root.step(work)(), str)
    return root.step(verify)("lake")


def test_app_is_cyclopts_own_and_the_rest_unchanged() -> None:
    assert issubclass(App, cyclopts.App)
    assert (duckify.Parameter, duckify.Token) == (cyclopts.Parameter, cyclopts.Token)


def test_the_cli_runs_as_cyclopts_runs_it() -> None:
    argv: list[str] = ["bls", "fetch", "oe.series", "--db", "ce", "--year", "2024", "--force"]
    assert root(argv, result_action="return_value") == ["oe.series", "ce", "2024", "force=True"]
    assert root(["ffiec", "hmda", "fetch"], result_action="return_value") == 1
    assert root([], result_action="return_value") == "worked"
    with pytest.raises(SystemExit) as exit_:
        root(["verify", "a"])  # a False return is exit status 1, as cyclopts has it
    assert exit_.value.code == 1


def test_commands_names_each_by_its_cli_path() -> None:
    assert duckify.commands(root, "demo") == {
        work: "demo",
        fetch: "demo bls fetch",
        hmda_fetch: "demo ffiec hmda fetch",
        verify: "demo verify",
    }
    assert duckify.commands(bls, "bls") == {fetch: "bls fetch"}  # relative to the app asked


def test_step_refuses_what_is_not_a_command_under_the_app() -> None:
    with pytest.raises(KeyError):
        root.step(print)
    with pytest.raises(KeyError):
        bls.step(verify)


def test_each_step_is_recorded_under_its_cli_path(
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
                ("demo bls fetch", ["oe.series", "ce", "2024", "force=True"]),
                ("demo ffiec hmda fetch", 2),
                ("demo", "worked"),
                ("demo verify", True),
            ]
            assert root.step(verify)("lake", "elsewhere") is False  # no workflow: a plain call
        finally:
            DBOS.destroy()
