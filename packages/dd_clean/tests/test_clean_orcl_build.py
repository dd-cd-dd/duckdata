"""``dd-clean orcl build`` over the seeded register: what a refused table holds back, and what is
written whatever fails beside it."""

from collections.abc import Callable
from datetime import date
from typing import Final

import pytest

from dd_clean import cli
from dd_clean.orcl.rcl import REGISTER, TABLES, Penalty, _accounts
from duckdata import open_lake

type Execute = Callable[[str], object]

RAW: Final = "lake.raw.orcl.rcl"
FINE: Final = Penalty(
    4,
    "Swan Global Services Limited was issued a civil penalty of £150 on 14 May 2024.",
    ("Swan Global Services Limited",),
    date(2024, 5, 14),
    150,
    "late return",
    None,
)


def _values(column: str) -> set[object]:
    """Every value of a column of ``lake.data.orcl``: ``rcl.returns.outcome``."""
    table, _, name = column.rpartition(".")
    with open_lake() as con:
        return {
            value
            for (value,) in con.sql(f"select {name} from lake.data.orcl.{table}").fetchall()  # noqa: S608
        }


def test_a_refused_table_holds_back_what_shares_its_ids_and_nothing_else(
    lake: Execute,
    logs: list[str],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # statements whose figures nobody has read: accounts_years alone waits for them
    monkeypatch.setattr(_accounts, "FIGURES", {})
    monkeypatch.setattr(_accounts, "PENALTIES", {"asset2025web": (FINE,)})
    with pytest.raises(SystemExit, match=r"^1 of 13 tables failed: rcl\.accounts_years$"):
        cli.app(["orcl", "build"])
    assert [line.split()[0] for line in capsys.readouterr().out.splitlines()] == [
        f"lake.data.orcl.{name}" for name in TABLES if name != "rcl.accounts_years"
    ]
    (unread,) = logs
    assert "failed check figures read for every statement: " in unread
    assert "add its figures to FIGURES" in unread
    logs.clear()

    # a misread fine is no fault of the register, which is built whole for any table of it
    monkeypatch.setattr(
        _accounts, "PENALTIES", {"asset2025web": (FINE._replace(words="Swan was fined."),)}
    )
    lake(f"update {RAW}.public_profile set website = 'www.fir.example' where id = '001FIR'")  # noqa: S608
    with pytest.raises(SystemExit, match=r"^1 of 10 tables failed: rcl\.civil_penalties$"):
        cli.app(["orcl", "build", "rcl.returns"])
    assert "www.fir.example" in _values("rcl.registrants.website")
    logs.clear()

    # two profiles of one name: the register keeps its rows, the statement's documents do not
    lake(
        f"update {RAW}.public_profile set name = 'Jane Fir', website = 'www.kreab.example' "  # noqa: S608
        "where id = '001KREAB'"
    )
    lake(f"update {RAW}.accounts_content set description = 'Told anew'")  # noqa: S608
    with pytest.raises(SystemExit) as stopped:
        cli.app(["orcl", "build", "rcl.returns", "rcl.accounts_documents"])
    failed, held = str(stopped.value.code).split("; ")
    assert failed.startswith("3 of 11 tables failed: rcl.registrants, ")
    assert held.startswith("7 held back, as the register's tables change together: ")
    assert {name for name in REGISTER if name in failed + held} == set(REGISTER)
    assert "failed check one profile per name: " in logs[0]
    assert "www.fir.example" in _values("rcl.registrants.website")
    assert "www.kreab.example" not in _values("rcl.registrants.website")
    assert _values("rcl.accounts_documents.statement_description") == {"Told anew"}
