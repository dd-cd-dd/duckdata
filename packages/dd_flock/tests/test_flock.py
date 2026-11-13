"""``build`` and ``verify`` on a real DuckLake hatched in ``tmp_path`` with a local data path."""

from pathlib import Path
from typing import Final

import duckdb
import pytest

import dd_flock

INCUBATOR: Final = Path(__file__).resolve().parents[3] / "incubator"


@pytest.fixture
def lake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Hatch a lake in ``tmp_path``: ``main.small`` is inlined in the catalog, ``main.big`` is a
    data file with inlined deletes and a delete file, ``other.t`` sits in a second schema and
    ``main.parts`` has a ``filename`` column. Returns the directory to publish to."""
    (tmp_path / "duckdata").mkdir()
    monkeypatch.chdir(tmp_path)
    with duckdb.connect() as con:
        con.execute((INCUBATOR / "egg.sql").read_text(encoding="utf-8"))
        con.execute("create schema lake.other")
        con.execute("create table lake.main.small as select 1::integer as x, 'a' as y")
        con.execute("create table lake.main.big as select range as x from range(5000)")
        con.execute("create table lake.other.t as select 0.5::double as z")
        con.execute(
            "create table lake.main.parts as select 'a' as filename, 1 as x union all select 'b', 2"
        )
        con.execute("update lake.main.big set x = x + 1 where x < 10")  # deletes, inlined
        con.execute("delete from lake.main.big where x >= 4000")  # a delete file
    return tmp_path / "published"


def test_build_then_verify_matches(lake: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dd_flock.build(str(lake / "duckdata"), lake)
    assert (lake / "catalog.duckdb").is_file()
    assert list((lake / "duckdata").rglob("*-delete.parquet"))
    assert dd_flock.verify(f"ducklake:{lake / 'catalog.duckdb'}") is True
    out = capsys.readouterr().out
    assert "ok   other.t local 1 remote 1" in out
    assert "ok   main.parts local 2 remote 2" in out
    assert "DIFF" not in out


def test_verify_flags_a_changed_table(lake: Path) -> None:
    dd_flock.build(str(lake / "duckdata"), lake)
    with duckdb.connect() as con:
        con.execute("attach 'ducklake:sqlite:duckdata/catalog.sqlite' as lake")
        con.execute("insert into lake.main.small values (2, 'b')")
    assert dd_flock.verify(f"ducklake:{lake / 'catalog.duckdb'}") is False


@pytest.mark.parametrize(
    "change",
    [
        "update lake.main.parts set x = 3 where filename = 'b'",
        "delete from lake.main.parts where filename = 'b'",  # only the remote has 'b' now
        "insert into lake.main.parts values (null, 3)",  # a row under no filename
    ],
)
def test_verify_flags_a_changed_partition(lake: Path, change: str) -> None:
    dd_flock.build(str(lake / "duckdata"), lake)
    with duckdb.connect() as con:
        con.execute("attach 'ducklake:sqlite:duckdata/catalog.sqlite' as lake")
        con.execute(change)
    assert dd_flock.verify(f"ducklake:{lake / 'catalog.duckdb'}") is False


def test_build_refuses_an_oversized_file(lake: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dd_flock, "PAGES_ASSET_LIMIT", 1)
    with pytest.raises(ValueError, match="exceed the Pages limit"):
        dd_flock.build(str(lake / "duckdata"), lake)
