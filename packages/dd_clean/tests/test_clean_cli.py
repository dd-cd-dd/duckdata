"""The tables a ``dd-clean`` command takes, and the files it asks for before it builds any."""

from collections.abc import Callable
from pathlib import Path

import pytest

from dd_clean import cli
from dd_clean.bls import QCEW_FILES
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

    _away("raw.orcl.rcl")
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
        (("bls", "build", "ces.annual"), "raw.bls.ces", "just pull raw bls ces"),
        (("bls", "build", "ces.annual"), "data.bls.ces", "just pull clean bls ces"),
        (
            ("fred", "build", "series.observations"),
            "raw.fred.catalog",
            "just pull raw fred catalog",
        ),
        (("orcl", "build", "rcl.returns"), "raw.orcl.rcl", "just pull raw orcl rcl"),
    ):
        moved: Path | None = None if scope == "raw.orcl.rcl" else _away(scope)
        with pytest.raises(SystemExit) as stopped:
            built(*command)
        assert str(stopped.value.code).startswith("1 files (")
        assert str(stopped.value.code).endswith(f"are not on this machine: {pull}")
        assert capsys.readouterr().out == ""
        if moved is not None:
            moved.rename(moved.with_suffix(".parquet"))


@pytest.mark.usefixtures("lake")
def test_no_name_is_every_table_and_a_raw_table_empty_or_absent_names_its_scrape(
    logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit, match=r"^\d+ of \d+ tables failed: oe\."):
        cli.app(["bls", "describe"])  # the seed has no OEWS and no SAE
    described: set[str] = {line.split()[0] for line in capsys.readouterr().out.splitlines()}
    assert {t.name for t in QCEW_FILES.values()} < described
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
