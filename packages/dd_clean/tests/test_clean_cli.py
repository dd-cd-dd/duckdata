"""The tables a ``dd-clean`` command takes, and the files it asks for before it builds any."""

from collections.abc import Callable
from pathlib import Path

import duckdb
import pytest

from dd_clean import bls, cli
from dd_clean.ffiec import hmda
from dd_flock import lakes
from duckdata import open_lake

type Execute = Callable[[str], object]


def _away(scope: str) -> Path:
    """Move a live file of ``scope`` off its path; where it is instead."""
    with open_lake() as con:
        file: Path = lakes.live(con, scope)[0].local
    return file.rename(file.with_suffix(".away"))


@pytest.mark.usefixtures("lake")
def test_a_build_takes_datasets_and_tables_and_needs_the_files_of_those_alone(
    capsys: pytest.CaptureFixture[str],
) -> None:
    def built(*command: str) -> list[str]:
        """The tables ``command`` prints that it wrote, in order."""
        cli.app(command, result_action="return_value")
        return [line.split()[0] for line in capsys.readouterr().out.splitlines()]

    _away("lake.raw.orcl.rcl")
    ces: list[str] = [
        f"lake.data.bls.ces.{t}" for t in ("monthly", "annual", "diffusion", "collection_rates")
    ]
    assert built("bls", "build", "ces.annual", "ces") == ces
    assert built("bls", "build", "ces.annual", "ces.monthly", "ces.annual") == ces[:2]
    assert built("fred", "build", "series._releases", "series.observations") == [
        "lake.data.fred.series.observations",
        "lake.data.fred.series._releases",
    ]
    for command, scope, pull in (
        (("bls", "build", "ces.annual"), "lake.raw.bls.ces", "just pull raw bls ces"),
        (("bls", "build", "ces.annual"), "lake.data.bls.ces", "just pull clean bls ces"),
        (
            ("fred", "build", "series.observations"),
            "lake.raw.fred.catalog",
            "just pull raw fred catalog",
        ),
        (("orcl", "build", "rcl.returns"), "lake.raw.orcl.rcl", "just pull raw orcl rcl"),
    ):
        moved: Path | None = None if scope == "lake.raw.orcl.rcl" else _away(scope)
        with pytest.raises(SystemExit) as stopped:
            built(*command)
        assert str(stopped.value.code).startswith("1 files (")
        assert str(stopped.value.code).endswith(f"are not on this machine: {pull}")
        assert capsys.readouterr().out == ""
        if moved is not None:
            moved.rename(moved.with_suffix(".parquet"))


@pytest.mark.usefixtures("lake")
def test_a_dataset_built_whole_is_one_line_of_builds(
    capsys: pytest.CaptureFixture[str], logs: list[str]
) -> None:
    def fails(_: duckdb.DuckDBPyConnection) -> dict[str, int]:
        raise ValueError("a bad row")

    app = cli.whole(
        "gleif",
        {
            "gleif.golden_copy": fails,
            "gleif.code_lists": lambda _: {"lake.data.gleif.code_lists.roles": 3},
            "orcl.rcl": fails,
        },
    )
    with pytest.raises(SystemExit, match=r"^1 of 2 datasets failed: golden_copy$"):
        app("build")
    assert "a bad row" in logs[-1]
    assert capsys.readouterr().out.split() == ["lake.data.gleif.code_lists.roles", "3", "rows"]
    app("build code_lists", result_action="return_value")
    with pytest.raises(SystemExit, match=r"^gleif has no dataset rcl: golden_copy, code_lists$"):
        app("build rcl")


@pytest.mark.usefixtures("lake")
def test_what_a_build_leaves_on_its_connection_does_not_reach_the_next(
    capsys: pytest.CaptureFixture[str],
) -> None:
    def leaves(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
        con.execute("create temp macro day(sent) as 99")
        return {"lake.data.gleif.golden_copy.entities": 1}

    def asks(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
        [(day,)] = con.sql("select day(date '2026-05-17')").fetchall()
        return {"lake.data.gleif.code_lists.roles": day}

    app = cli.whole("gleif", {"gleif.golden_copy": leaves, "gleif.code_lists": asks})
    app("build", result_action="return_value")
    assert capsys.readouterr().out.split()[-3:] == [
        "lake.data.gleif.code_lists.roles",
        "17",
        "rows",
    ]


@pytest.mark.usefixtures("lake")
def test_no_name_is_every_table_and_a_raw_table_empty_or_absent_names_its_scrape(
    logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit, match=r"^\d+ of \d+ tables failed: oe\."):
        cli.app(["bls", "describe"])  # the seed has no OEWS and no SAE
    described: set[str] = {line.split()[0] for line in capsys.readouterr().out.splitlines()}
    assert {t.name for t in bls.QCEW_FILES.values()} < described
    for command, count, scrape in (
        (["bls", "build", "sae"], 9, "just scrape --from-scratch bls sae"),
        (["bls", "build", "qcew"], 12, "just scrape --from-scratch bls qcew"),
        (["ffiec", "build"], 8, "just scrape --from-scratch ffiec hmda"),
    ):
        logs.clear()
        with pytest.raises(SystemExit, match=f"^{count} of {count} tables failed: "):
            cli.app(command)
        assert len(logs) == count
        assert all(line.endswith(scrape) for line in logs)


@pytest.mark.usefixtures("lake")
@pytest.mark.parametrize(
    ("argv", "wrote", "failed", "says"),
    [
        ("bls build oews.state", ["bls.oews.state 2016", "bls.oews.state 2024"], [2017], "1 of 3"),
        ("bls build oews.state --year 2024", ["bls.oews.state 2024"], [], ""),
        # no division was published after 2017: a year past it is left out, not missing
        ("bls build oews.metro_division --year 2024", [], [], ""),
        ("bls build oews.state --year 2024 --year 2030", [], [], "2030"),
        # settled whatever failed
        ("bls build qcew.csa_annual", ["bls.qcew.csa_annual 2016", "settled"], [2017], "1 of 2"),
        ("bls build qcew.csa_annual --year 2030", ["settled"], [], "2030"),
        ("ffiec build hmda.loans", ["ffiec.hmda.loans 2024"], [2017], "1 of 2"),
        ("ffiec build hmda.loans --year 2024", ["ffiec.hmda.loans 2024"], [], ""),
    ],
)
def test_a_yearly_table_builds_each_year_it_can(  # noqa: PLR0917
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    logs: list[str],
    argv: str,
    wrote: list[str],
    failed: list[int],
    says: str,
) -> None:
    def gives[T](value: T) -> Callable[..., T]:
        def give(*_: object) -> T:
            return value

        return give

    def write(*args: object) -> int:
        years = [a.year if isinstance(a, bls.QcewPeriod) else a for a in args]
        if 2017 in years:
            raise ValueError("a bad year")
        return 1234

    for module, name, fake in (
        (bls, "oews_years", gives([2016] if "division" in argv else [2016, 2017, 2024])),
        (bls, "write_oews", write),
        (bls, "qcew_periods", gives([bls.QcewPeriod(year, "A") for year in (2016, 2017)])),
        (bls, "write_qcew", write),
        (bls, "settle_qcew", gives([("settled", 1)])),
        (hmda, "years", gives([2017, 2024])),
        (hmda, "write", write),
    ):
        monkeypatch.setattr(module, name, fake)
    table = argv.split()[2]
    if says:
        with pytest.raises(SystemExit, match=rf"^1 of 1 tables failed: {table}$"):
            cli.app(argv.split())
        assert says in logs[-1]
    else:
        cli.app(argv.split(), result_action="return_value")
    lines = [line.rsplit(maxsplit=2)[0] for line in capsys.readouterr().out.splitlines()]
    assert [line.removeprefix("lake.data.") for line in lines] == wrote
    assert [line for line in logs if "a bad year" in line] == [
        f"{table} {year}: ValueError: a bad year" for year in failed
    ]
