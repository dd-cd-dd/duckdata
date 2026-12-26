"""duckify is cyclopts whose decorators return each command as a DBOS step, when dbos is installed.

A step is named ``<module>.<qualname>`` of its function: stable, unique across modules, and known
when the decorator runs, before any app is mounted under another.
"""

import subprocess
import sys
from collections.abc import Callable
from typing import Annotated, Final, Literal, assert_type, override

import pytest
from dbos import DBOS
from duckify_elsewhere import scrape as elsewhere_scrape

from duckify import App, Parameter, StepOptions, step

root: Final = App(name="demo")
bls: Final = App(name="bls")
ffiec: Final = App(name="ffiec")
hmda: Final = App(name="hmda")


@bls.command
def scrape(
    *names: str,
    survey: tuple[Literal["oe", "ce"], ...] = ("oe",),
    year: Annotated[tuple[int, ...], Parameter(name="--yr", help="Only these years.")] = (),
    resume: bool = False,
) -> list[str]:
    """Scrape the named series."""
    return [*names, *survey, *map(str, year), f"resume={resume}"]


@hmda.command(name="scrape")
def hmda_scrape(*, kind: tuple[Literal["lar", "ts"], ...] = ("lar",)) -> int:
    return len(kind)


@root.command
def verify(remote: str, local: str = "lake") -> bool:
    return remote == local


attempts: Final[list[str]] = []


@root.command(
    name="get",
    step={
        "retries_allowed": True,
        "interval_seconds": 0,
        "should_retry": lambda error: isinstance(error, ConnectionError),
    },
)
def fetch(url: str) -> int:
    """Fail once, then succeed."""
    attempts.append(url)
    if len(attempts) == 1:
        raise ConnectionError(url)
    return len(attempts)


@root.default(step={"name": "demo.work"})
def work() -> str:
    return "worked"


class Shelf:
    """An object whose commands are its methods."""

    def __init__(self, name: str) -> None:
        self.name: str = name

    @override
    def __str__(self) -> str:
        return f"shelf.{self.name}"

    @step
    def add(self, *books: str, twice: bool = False) -> list[str]:
        """Add books."""
        return [self.name, *books * (1 + twice)]

    @step
    def fill(self) -> list[str]:
        """A step that calls another: one record."""
        return self.add("a", "b")


low: Final = Shelf("low")
root.command(low.add)
root.command(bls)
root.command(ffiec)
ffiec.command(hmda)


@DBOS.workflow()
def pipeline() -> bool:
    """Commands called as imported, and one through the CLI, each a step."""
    assert_type(scrape("oe.series", survey=("ce",), year=(2024,), resume=True), list[str])
    assert_type(elsewhere_scrape("a", "b"), int)
    assert_type(fetch("lake"), int)
    work()
    root(
        ["ffiec", "hmda", "scrape", "--kind", "lar", "--kind", "ts"],
        result_action="return_value",
    )
    assert_type(low.add("a", twice=True), list[str])
    Shelf("high").fill()
    root(["add", "b"], result_action="return_value")
    return verify("lake")


def test_the_cli_sees_each_command_as_cyclopts_does(capsys: pytest.CaptureFixture[str]) -> None:
    """Outside a workflow a command, run by the CLI or called, is a plain call."""
    assert verify("lake", "elsewhere") is False
    argv: list[str] = ["bls", "scrape", "oe.series", "--survey", "ce", "--yr", "2024", "--resume"]
    assert root(argv, result_action="return_value") == ["oe.series", "ce", "2024", "resume=True"]
    assert root(["ffiec", "hmda", "scrape"], result_action="return_value") == 1
    assert root([], result_action="return_value") == "worked"
    assert root(["add", "a", "--twice"], result_action="return_value") == ["low", "a", "a"]
    capsys.readouterr()
    root(["bls", "scrape", "--help"], result_action="return_value")
    shown: str = capsys.readouterr().out
    assert "Scrape the named series." in shown
    assert "--yr" in shown
    assert "Only these years." in shown


def test_each_command_is_recorded_as_a_step_named_by_its_module_and_qualname(
    database: Callable[[str], str],
) -> None:
    """On a system database of the test's own, which DBOS migrates itself."""
    name: str = database("template1")
    DBOS(config={"name": "duckify", "system_database_url": f"postgresql:///{name}"})
    DBOS.launch()
    try:
        handle = DBOS.start_workflow(pipeline)
        assert handle.get_result() is True
        assert [
            (step["function_name"], step["output"])
            for step in DBOS.list_workflow_steps(handle.workflow_id)
        ] == [
            ("test_duckify.scrape", ["oe.series", "ce", "2024", "resume=True"]),
            ("duckify_elsewhere.scrape", 2),
            ("test_duckify.fetch", 2),
            ("demo.work", "worked"),
            ("test_duckify.hmda_scrape", 2),
            ("shelf.low.add", ["low", "a", "a"]),
            ("shelf.high.fill", ["high", "a", "b"]),
            ("shelf.low.add", ["low", "b"]),
            ("test_duckify.verify", True),
        ]
    finally:
        DBOS.destroy()


def test_step_options_for_what_is_not_wrapped_are_refused() -> None:
    """A sub-app, or a function that is a step already, would drop them."""
    options: StepOptions = {"max_attempts": 2}
    for wrapped in (App(name="sub"), verify):
        with pytest.raises(TypeError, match="does not wrap"):
            App(name="other").command(wrapped, step=options)


def test_without_dbos_each_decorator_returns_the_function_it_was_given() -> None:
    """In a fresh process, as this one has imported dbos."""
    script: str = """
import sys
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
assert duckify.step(add) is add
minus = sub.command(name="minus", step={"max_attempts": 2})
returned = [sub.command(add), minus(neg), app.default(hello)]
assert app(["sub", "add", "2"], result_action="return_value") == 3
assert app(["sub", "minus", "2"], result_action="return_value") == -2
assert app([], result_action="return_value") == "hello"
assert returned == [add, neg, hello]
"""
    subprocess.run([sys.executable, "-c", script], check=True)
