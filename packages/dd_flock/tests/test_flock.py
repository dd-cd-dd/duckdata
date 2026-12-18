"""``build``, ``plan`` and ``verify`` on a real DuckLake: a clone of the egg, local data path."""

import json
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


def test_build_publishes_a_lake_verify_matches_and_flags_a_remote_change(
    published: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dd_flock.build(
        str(published / "duckdata"), out=published, previous=str(published / "manifest.json")
    )
    assert list((published / "duckdata").rglob("*-delete.parquet"))
    manifest: dict[str, str] = json.loads((published / "manifest.json").read_text())
    staged = sorted(
        f"/duckdata/{f.relative_to(published / 'duckdata').as_posix()}"
        for f in (published / "duckdata").rglob("*")
        if f.is_file()
    )
    assert sorted(manifest) == staged  # the manifest it deploys names every file, hashed
    assert all(manifest[k] == dd_flock.asset_hash(published / k[1:]) for k in staged)
    remote: str = f"ducklake:{published / 'catalog.duckdb'}"
    assert dd_flock.verify(remote) is True
    out = capsys.readouterr().out
    assert "ok   other.t local 1 remote 1" in out
    assert "ok   main.parts local 3 remote 3" in out
    assert "DIFF" not in out
    # same count and the same 'a' and 'b': only the null slice's hash sees it
    with duckdb.connect() as con:
        con.execute("attach ? as remote", [remote])
        con.execute("update remote.main.parts set x = 5 where filename is null")
    assert dd_flock.verify(remote) is False
