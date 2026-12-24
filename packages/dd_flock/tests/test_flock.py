"""The stages of a publish on a real DuckLake: a clone of the egg, local data path."""

from collections.abc import Callable
from pathlib import Path

import duckdb
import pytest

import dd_flock
from dd_flock import pages
from duckdata import LAKE, open_lake


@pytest.fixture(scope="module")
def flock_lake(
    clone: Callable[[tuple[Path, str], Path], str],
    egg: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """A clone of the repo's egg, filled once a module: ``main.small`` is inlined in the catalog,
    ``main.big`` is a data file with inlined deletes and a delete file, ``other.t`` sits in a second
    schema, ``main.parts`` has a ``filename`` column, null on one row, and ``main.spaced`` is
    partitioned by one whose value has a space. Never written to afterwards."""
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
            con.execute("create table lake.main.spaced (filename varchar, x bigint)")
            con.execute("alter table lake.main.spaced set partitioned by (filename)")
            con.execute("insert into lake.main.spaced select 'Q 1', range from range(5000)")
            con.execute("update lake.main.big set x = x + 1 where x < 10")  # deletes, inlined
            con.execute("delete from lake.main.big where x >= 4000")  # a delete file
    return root, name


@pytest.fixture
def published(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, flock_lake: tuple[Path, str]
) -> Path:
    """``flock_lake`` itself, chdir'd into: every stage attaches it read-only, so every test shares
    it. Returns the test's own directory to publish to."""
    monkeypatch.chdir(flock_lake[0])
    monkeypatch.setenv("PGDATABASE", flock_lake[1])
    return tmp_path / "published"


def test_a_mirror_verifies_and_a_remote_change_is_flagged(
    published: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dd_flock.mirror(str(published / "duckdata"), out=published)
    assert list((published / "duckdata").rglob("*-delete.parquet"))
    remote: str = f"ducklake:{published / 'catalog.duckdb'}"
    assert dd_flock.verify(remote) is True
    out = capsys.readouterr().out
    assert "ok   other.t local 1 remote 1" in out
    assert "ok   main.parts local 3 remote 3" in out
    assert "DIFF" not in out
    assert "counts only" not in out
    # same count and the same 'a' and 'b': only the null slice's hash sees it
    with duckdb.connect() as con:
        con.execute("attach ? as remote", [remote])
        con.execute("update remote.main.parts set x = 5 where filename is null")
    assert dd_flock.verify(remote) is False


def test_a_publish_reads_only_the_files_the_last_manifest_lacks(
    published: Path, flock_lake: tuple[Path, str], capsys: pytest.CaptureFixture[str]
) -> None:
    url, previous = str(flock_lake[0] / "duckdata"), str(published / "manifest.json")
    first = dd_flock.stage(url, published, LAKE, previous)  # nothing published: every file is new
    assert first.new
    assert first.served == {k: pages.asset_hash(f) for k, f in first.new.items()}
    held = next(f for k, f in first.new.items() if "delete" not in k)
    held.rename(published / "elsewhere")  # a published file this machine no longer holds
    try:
        again = dd_flock.stage(url, published, LAKE, previous)
        assert (again.served, again.new) == (first.served, {})
        with pytest.raises(ValueError, match="neither in"):
            dd_flock.stage(url, published, LAKE, str(published / "nothing.json"))
        assert dd_flock.verify(f"ducklake:{published / 'catalog.duckdb'}") is True
        assert "(counts only: 1 files not local)" in capsys.readouterr().out
    finally:
        (published / "elsewhere").rename(held)


def test_a_partition_value_with_a_space_is_served_under_its_decoded_path(
    published: Path, flock_lake: tuple[Path, str]
) -> None:
    url, previous = str(flock_lake[0] / "duckdata"), str(published / "manifest.json")
    new = dd_flock.stage(url, published, LAKE, previous).new
    [(served, file)] = [(k, f) for k, f in new.items() if "/spaced/" in k]
    assert "/filename=Q 1/" in served  # what Pages looks up when asked for filename=Q%201
    assert "/filename=Q%201/" in file.as_posix()
    assert file.is_file()
