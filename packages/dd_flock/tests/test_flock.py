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


def test_build_then_verify_matches(published: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dd_flock.build(
        str(published / "duckdata"), out=published, previous=str(published / "manifest.json")
    )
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
    dd_flock.build(
        str(published / "duckdata"), out=published, previous=str(published / "manifest.json")
    )
    with duckdb.connect() as con:
        con.execute("attach ? as remote", [f"ducklake:{published / 'catalog.duckdb'}"])
        con.execute(change)
    assert dd_flock.verify(f"ducklake:{published / 'catalog.duckdb'}") is False


def test_build_refuses_an_oversized_file(published: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dd_flock, "PAGES_ASSET_LIMIT", 1)
    with pytest.raises(ValueError, match="exceed the Pages limit"):
        dd_flock.build(
            str(published / "duckdata"), out=published, previous=str(published / "manifest.json")
        )


def test_asset_hash_is_wranglers(tmp_path: Path) -> None:
    """BLAKE3 of the base64 content, then the extension: pinned once ``check-missing`` had found
    the live lake's hashes, as computed here, in the asset store wrangler filled."""
    (tmp_path / "a.parquet").write_bytes(b"duckdata")
    (tmp_path / "a").write_bytes(b"duckdata")
    assert dd_flock.asset_hash(tmp_path / "a.parquet") == "0abfa1faecd45e74a730726817e2b1cb"
    assert dd_flock.asset_hash(tmp_path / "a") == "fe835bff269efe1489644d6e44d6898c"


def test_build_writes_the_manifest_it_deploys(published: Path) -> None:
    dd_flock.build(
        str(published / "duckdata"), out=published, previous=str(published / "manifest.json")
    )
    manifest: dict[str, str] = json.loads((published / "manifest.json").read_text())
    staged = sorted(
        f"/duckdata/{f.relative_to(published / 'duckdata').as_posix()}"
        for f in (published / "duckdata").rglob("*")
        if f.is_file()
    )
    assert sorted(manifest) == staged
    assert all(manifest[k] == dd_flock.asset_hash(published / k[1:]) for k in staged)


def test_plan_borrows_hashes_for_files_that_are_not_local(
    published: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The lake's data path is cwd-relative, so from an empty directory no file is local: every
    hash must come from the previous manifest, and none is read."""
    dd_flock.build(
        str(published / "duckdata"), out=published, previous=str(published / "manifest.json")
    )
    known: dict[str, str] = json.loads((published / "manifest.json").read_text())
    borrowed = {k: f"fake-{i}" for i, k in enumerate(known)}
    (tmp_path / "previous.json").write_text(json.dumps(borrowed))
    monkeypatch.chdir(tmp_path)
    found = dd_flock.plan(
        str(published / "duckdata"),
        tmp_path / "out",
        dd_flock.duckdata.LAKE,
        str(tmp_path / "previous.json"),
    )
    assert {k: h for k, h in found.manifest.items() if k.startswith("/duckdata/")} == borrowed
    assert sorted(found.files) == ["/catalog.duckdb", "/manifest.json"]
    assert json.loads((tmp_path / "out" / "manifest.json").read_text()) == borrowed


def test_plan_refuses_a_file_neither_local_nor_published(
    published: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match=r"neither in .* nor local"):
        dd_flock.plan(
            str(published / "duckdata"),
            tmp_path / "out",
            dd_flock.duckdata.LAKE,
            str(tmp_path / "none.json"),
        )
