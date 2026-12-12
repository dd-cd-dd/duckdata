"""``build`` and ``verify`` on a real DuckLake, a clone of the egg, with a local data path."""

from collections.abc import Callable
from pathlib import Path

import duckdb
import pytest

import dd_flock
from duckdata import open_lake


@pytest.fixture(scope="module")
def flock_lake(
    clone: Callable[[tuple[Path, str], Path], str],
    egg: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """A clone of the repo's egg, filled once a module: ``main.small`` is inlined in the catalog,
    ``main.big`` is a data file with inlined deletes and a delete file, ``other.t`` sits in a second
    schema and ``main.parts`` has a ``filename`` column, null on one row. Never written to
    afterwards."""
    root: Path = tmp_path_factory.mktemp("flock")
    name: str = clone(egg, root)
    with pytest.MonkeyPatch.context() as m:
        m.chdir(root)
        m.setenv("PGDATABASE", name)
        with open_lake("write") as con:
            con.execute("create schema lake.other")
            con.execute("create table lake.main.small as select 1::integer as x, 'é' as y")
            con.execute("create table lake.main.big as select range as x from range(5000)")
            con.execute("create table lake.other.t as select 0.5::double as z")
            con.execute(
                "create table lake.main.parts as "
                "select 'a' as filename, 1 as x union all select 'b', 2 union all select null, 4"
            )
            con.execute("update lake.main.big set x = x + 1 where x < 10")  # deletes, inlined
            con.execute("delete from lake.main.big where x >= 4000")  # a delete file
    return root, name


@pytest.fixture
def published(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, flock_lake: tuple[Path, str]
) -> Path:
    """``flock_lake`` itself, chdir'd into: ``build`` and ``verify`` attach it read-only, so every
    test shares it. Returns the test's own directory to publish to."""
    monkeypatch.chdir(flock_lake[0])
    monkeypatch.setenv("PGDATABASE", flock_lake[1])
    return tmp_path / "published"


def test_build_then_verify_matches(published: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dd_flock.build(str(published / "duckdata"), published)
    assert (published / "catalog.duckdb").is_file()
    assert list((published / "duckdata").rglob("*-delete.parquet"))
    assert dd_flock.verify(f"ducklake:{published / 'catalog.duckdb'}") is True
    out = capsys.readouterr().out
    assert "ok   other.t local 1 remote 1" in out
    assert "ok   main.parts local 3 remote 3" in out
    assert "DIFF" not in out


@pytest.mark.parametrize(
    "change",
    [
        pytest.param("insert into remote.main.small values (2, 'b')", id="extra-row"),
        pytest.param("alter table remote.other.t add column w integer", id="extra-column"),
        pytest.param("update remote.main.parts set x = 3 where filename = 'b'", id="changed-value"),
        pytest.param(  # outside every local slice: only the total count sees it
            "insert into remote.main.parts values ('c', 3)", id="extra-filename-slice"
        ),
        pytest.param(  # same count and the same 'a' and 'b': only the null slice's hash sees it
            "update remote.main.parts set x = 5 where filename is null", id="null-filename"
        ),
    ],
)
def test_verify_flags_a_remote_change(published: Path, change: str) -> None:
    """The published copy is changed, not the local lake: ``verify`` compares the two sides the
    same way, and DuckLake writes new files rather than touch the hardlinked ones."""
    dd_flock.build(str(published / "duckdata"), published)
    with duckdb.connect() as con:
        con.execute("attach ? as remote", [f"ducklake:{published / 'catalog.duckdb'}"])
        con.execute(change)
    assert dd_flock.verify(f"ducklake:{published / 'catalog.duckdb'}") is False


def test_build_refuses_an_oversized_file(published: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dd_flock, "PAGES_ASSET_LIMIT", 1)
    with pytest.raises(ValueError, match="exceed the Pages limit"):
        dd_flock.build(str(published / "duckdata"), published)


def test_build_leaves_unpublished_schemas_local(
    published: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A schema in ``UNPUBLISHED`` (a licence keeps it local) is dropped from the published
    catalog before its snapshots expire, so none of its files is staged; ``verify`` skips it on
    both sides and the local lake keeps its rows."""
    monkeypatch.setattr(dd_flock, "UNPUBLISHED", ("other",))
    dd_flock.build(str(published / "duckdata"), published)
    with duckdb.connect() as con:
        con.execute("attach ? as remote (read_only)", [f"ducklake:{published / 'catalog.duckdb'}"])
        assert not con.execute(
            "select schema_name from duckdb_schemas() where database_name = 'remote' "
            "and schema_name = 'other'"
        ).fetchall()
        assert con.execute(
            "select count(*) from __ducklake_metadata_remote.ducklake_data_file f "
            "join __ducklake_metadata_remote.ducklake_table t using (table_id) "
            "where t.table_name = 't'"
        ).fetchall() == [(0,)]
    assert not [f for f in (published / "duckdata").rglob("*") if "other" in f.parts]
    assert dd_flock.verify(f"ducklake:{published / 'catalog.duckdb'}") is True
    out = capsys.readouterr().out
    assert "other.t" not in out
    assert "ok   main.parts local 3 remote 3" in out
    with open_lake() as con:
        assert con.execute("select z from lake.other.t").fetchall() == [(0.5,)]
