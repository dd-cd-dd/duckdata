"""The steps of a publish on a real DuckLake: a clone of the egg, local data path."""

import contextlib
import json
import subprocess
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import duckdb
import niquests
import pytest

import dd_flock
import duckdata
from dd_flock import pages, staging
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
    """``flock_lake`` itself, chdir'd into: every step attaches it read-only, so every test shares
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
    # nothing published: every file is new
    _, first = dd_flock.prepare(url, published, LAKE, previous, {})
    assert first.new
    assert first.served == {k: pages.asset_hash(f) for k, f in first.new.items()}
    held = next(f for k, f in first.new.items() if "delete" not in k)
    held.rename(published / "elsewhere")  # a published file this machine no longer holds
    try:
        _, again = dd_flock.prepare(url, published, LAKE, previous, {})
        assert (again.served, again.new) == (first.served, {})
        with pytest.raises(ValueError, match="neither published"):
            dd_flock.prepare(url, published, LAKE, str(published / "nothing.json"), {})
        assert dd_flock.verify(f"ducklake:{published / 'catalog.duckdb'}") is True
        assert "(counts only: 1 files not local)" in capsys.readouterr().out
    finally:
        (published / "elsewhere").rename(held)


def test_a_partition_value_with_a_space_is_served_under_its_decoded_path(
    published: Path, flock_lake: tuple[Path, str]
) -> None:
    url, previous = str(flock_lake[0] / "duckdata"), str(published / "manifest.json")
    new = dd_flock.prepare(url, published, LAKE, previous, {})[1].new
    [(served, file)] = [(k, f) for k, f in new.items() if "/spaced/" in k]
    assert "/filename=Q 1/" in served  # what Pages looks up when asked for filename=Q%201
    assert "/filename=Q%201/" in file.as_posix()
    assert file.is_file()


@pytest.fixture
def cloud(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    flock_lake: tuple[Path, str],
) -> dict[str, dict[str, str]]:
    """A lake of the test's own, chdir'd into, staging in a Cloudflare that is this dict: each
    deployment's URL to what it serves."""
    monkeypatch.setenv("PGDATABASE", clone(flock_lake, tmp_path))
    monkeypatch.setenv(staging.PROJECT_ENV, "project")
    monkeypatch.chdir(tmp_path)
    previews: dict[str, dict[str, str]] = {}

    def upload(served: dict[str, str], files: dict[str, Path], _: str) -> int:
        assert all(pages.asset_hash(files[k]) == h for k, h in served.items())
        time.sleep(0.2)  # the transaction's session is used meanwhile
        return len(files)

    def deploy(served: dict[str, str], project: str, branch: str) -> str:
        url = f"https://{branch}.{project}"
        previews[url] = served
        return url

    monkeypatch.setattr(staging, "BEAT_S", 0.01)
    monkeypatch.setattr(pages, "upload", upload)
    monkeypatch.setattr(pages, "deploy", deploy)
    return previews


def data(root: Path) -> set[Path]:
    """Every file under the lake's data path, links held by a stage included."""
    return {f for f in (root / "duckdata").rglob("*") if f.is_file() and f.suffix != ".duckdb"}


def test_a_staged_snapshot_publishes_from_a_machine_without_its_files(
    cloud: dict[str, dict[str, str]], tmp_path: Path
) -> None:
    before = data(tmp_path)
    with open_lake("write") as con, staging.transaction(con):
        con.execute("insert into lake.main.big select range from range(9000, 9100)")
        con.execute("delete from lake.main.spaced where x < 2000")  # a delete file
        con.execute("insert into lake.main.spaced select 'Q 2', range from range(3000)")
        con.execute("create table lake.main.fresh as select range as y from range(3000)")
    [(preview, served)] = cloud.items()
    written = data(tmp_path) - before
    assert len(served) == len(written) == 4
    assert any("/filename=Q 2/" in path for path in served)
    published = tmp_path / "manifest.json"
    out = tmp_path / "out"
    known = {
        pages.served_path(f.relative_to(tmp_path / "duckdata").as_posix()): "hash" for f in before
    }
    published.write_text(json.dumps(known))
    for f in written:
        f.unlink()
    copy, manifest = dd_flock.prepare("https://x/duckdata", out, LAKE, str(published), {})
    assert not manifest.new
    assert served.items() <= manifest.served.items()
    assert (copy.staged, copy.previews) == (served, {preview})
    with open_lake() as con:
        assert con.execute("select max(snapshot_id) from lake.snapshots()").fetchall() == [
            (copy.snapshot,)
        ]


def test_a_stage_that_fails_leaves_the_lake_as_it_was(
    cloud: dict[str, dict[str, str]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = data(tmp_path)

    def refuse(*_: object) -> str:
        raise RuntimeError("no deployment today")

    monkeypatch.setattr(pages, "deploy", refuse)
    with open_lake("write") as con:
        with pytest.raises(RuntimeError, match="no deployment"), staging.transaction(con):
            con.execute("insert into lake.main.big select range from range(5000)")
        monkeypatch.setattr(pages, "PAGES_ASSET_LIMIT", 100)
        with pytest.raises(ValueError, match="exceeds the Pages limit"), staging.transaction(con):
            con.execute("insert into lake.main.big select range from range(5000)")
        assert con.execute("select count(*) from lake.main.big").fetchall() == [(4000,)]
    assert data(tmp_path) == before
    assert not cloud


@pytest.mark.parametrize("error", [duckdb.TransactionException, KeyboardInterrupt])
@pytest.mark.parametrize("committed", [True, False])
def test_a_commit_that_reports_failure_is_settled_by_the_catalog(  # noqa: PLR0917
    cloud: dict[str, dict[str, str]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    committed: bool,
    error: type[BaseException],
) -> None:
    """DuckLake deletes the files of a commit it thinks failed, whether or not Postgres kept it."""
    before = data(tmp_path)
    real = duckdata.transaction

    @contextmanager
    def lossy(con: duckdb.DuckDBPyConnection) -> Generator[duckdb.DuckDBPyConnection]:
        with contextlib.suppress(ZeroDivisionError), real(con):
            yield con
            if not committed:
                raise ZeroDivisionError
        for f in data(tmp_path) - before:
            if ".stage-" not in f.as_posix():
                f.unlink()
        raise error("Failed to commit")

    monkeypatch.setattr(duckdata, "transaction", lossy)
    swallowed = committed and error is duckdb.TransactionException
    with open_lake("write") as con:
        with (
            contextlib.nullcontext() if swallowed else pytest.raises(error),
            staging.transaction(con),
        ):
            con.execute("insert into lake.main.big select range from range(5000)")
        rows = con.execute("select count(*), count(x) from lake.main.big").fetchall()
    assert rows == [(9000, 9000) if committed else (4000, 4000)]
    # one file either way: put back in its place, or a link kept in case Postgres is not done
    [left] = data(tmp_path) - before
    assert (".stage-" in left.as_posix()) is not committed
    # what stderr says to run, where the answer is not final, is what puts it there
    err = capsys.readouterr().err
    assert ("cp -rln" in err) is not committed
    if not committed:
        [command] = [line.split("`")[1] for line in err.splitlines() if "cp -rln" in line]
        subprocess.run(command.split(), check=True)
        [back] = data(tmp_path) - before - {left}
        assert back.samefile(left)
        lake = tmp_path / "duckdata"
        assert left.relative_to(lake).parts[1:] == back.relative_to(lake).parts
    assert len(cloud) == 1


def test_a_conflict_or_a_full_disk_leaves_no_links(
    cloud: dict[str, dict[str, str]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = data(tmp_path)
    with open_lake("write") as con, open_lake("write") as other:
        with (  # noqa: PT012
            pytest.raises(duckdb.TransactionException, match="Transaction conflict"),
            staging.transaction(con),
        ):
            con.execute("delete from lake.main.big where x < 500")
            other.execute("delete from lake.main.big where x < 500")
        kept = data(tmp_path)
        assert not list((tmp_path / "duckdata").glob(".stage-*"))
        link = Mock(side_effect=[None, OSError("No space left on device")])
        monkeypatch.setattr(staging.os, "link", link)
        with pytest.raises(OSError, match="No space"), staging.transaction(con):  # noqa: PT012
            con.execute("create table lake.main.a as select range as x from range(3000)")
            con.execute("create table lake.main.b as select range as x from range(3000)")
    assert data(tmp_path) == kept > before
    assert not list((tmp_path / "duckdata").glob(".stage-*"))
    assert len(cloud) == 2


def test_an_error_the_block_caught_is_not_a_silent_rollback(
    cloud: dict[str, dict[str, str]],
) -> None:
    with open_lake("write") as con:
        with pytest.raises(duckdb.Error), staging.transaction(con):  # noqa: PT012
            con.execute("insert into lake.main.big select range from range(5000)")
            with contextlib.suppress(duckdb.Error):
                con.execute("select * from lake.main.missing")
        assert con.execute("select count(*) from lake.main.big").fetchall() == [(4000,)]


@pytest.fixture
def branch(
    cloud: dict[str, dict[str, str]], monkeypatch: pytest.MonkeyPatch
) -> tuple[list[pages.Deployment], list[Callable[[int], None]]]:
    """A branch as Cloudflare keeps it: its deployments, the last to finish served, and what other
    machines do while one of ours, of the given snapshot, is going up: one entry a deploy."""
    monkeypatch.delenv(staging.PROJECT_ENV)
    old = datetime.now(UTC) - pages.SKEW * 2
    made = [pages.Deployment("z", "https://z", "scratch", 3000, old, serving=False)]  # a wiped lake
    meanwhile: list[Callable[[int], None]] = []

    def deploy(
        served: dict[str, str], _: str, branch: str, *, headers: bytes, snapshot: int
    ) -> str:
        assert not headers
        url, now = f"https://{len(cloud)}", datetime.now(UTC)
        cloud[f"{url}/manifest.json"] = served
        made.append(pages.Deployment(url, url, branch, snapshot, now, serving=False))
        if meanwhile:
            meanwhile.pop(0)(snapshot)
        made[:] = [d._replace(serving=d is made[-1]) for d in made]
        return url

    def published_(url: str) -> dict[str, str]:
        return cloud.get(url, {})

    monkeypatch.setattr(pages, "deploy", deploy)
    monkeypatch.setattr(pages, "deployments", Mock(return_value=made))
    monkeypatch.setattr(pages, "upload", Mock())
    monkeypatch.setattr(pages, "published", published_)
    return made, meanwhile


def test_a_newer_deployment_ours_beat_is_made_again(
    cloud: dict[str, dict[str, str]],
    tmp_path: Path,
    branch: tuple[list[pages.Deployment], list[Callable[[int], None]]],
) -> None:
    """The other machine's file, unstaged, is known from the manifest of its beaten deployment."""
    made, meanwhile = branch
    theirs: dict[str, str] = {}

    def write_and_deploy(snapshot: int) -> None:
        before = data(tmp_path)
        with open_lake("write") as con:
            con.execute("insert into lake.main.big select range from range(5000)")
        [file] = data(tmp_path) - before
        path = pages.served_path(file.relative_to(tmp_path / "duckdata").as_posix())
        theirs[path] = pages.asset_hash(file)
        cloud["https://b/manifest.json"] = theirs
        file.unlink()
        rival = pages.Deployment(
            "b", "https://b", "scratch", snapshot + 1, datetime.now(UTC), serving=False
        )
        made.insert(-1, rival)  # finished before ours

    meanwhile.append(write_and_deploy)
    dd_flock.publish("https://x/duckdata", out=tmp_path / "out", branch="scratch")
    first, _, second = cloud.values()
    assert theirs.items() <= second.items()
    assert not theirs.items() <= first.items()


def test_our_deployment_an_older_one_beat_is_made_again(
    tmp_path: Path, branch: tuple[list[pages.Deployment], list[Callable[[int], None]]]
) -> None:
    made, meanwhile = branch
    meanwhile.append(lambda snapshot: made.append(made[-1]._replace(id="b", snapshot=snapshot - 1)))
    dd_flock.publish("https://x/duckdata", out=tmp_path / "out", branch="scratch")
    _, ours, theirs, again = made
    assert ours.snapshot == again.snapshot == theirs.snapshot + 1
    assert again.serving


def test_a_lake_without_the_snapshot_deployed_beside_it_is_refused(
    tmp_path: Path, branch: tuple[list[pages.Deployment], list[Callable[[int], None]]]
) -> None:
    """Not deployed for ever: two lakes are published to one branch."""
    made, meanwhile = branch
    meanwhile.append(lambda _: made.insert(-1, made[-1]._replace(id="b", snapshot=9000)))
    with pytest.raises(ValueError, match="another lake"):
        dd_flock.publish("https://x/duckdata", out=tmp_path / "out", branch="scratch")


def test_only_the_previews_production_no_longer_needs_are_swept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime.now(UTC)
    old = now - pages.ABANDONED * 2
    listed = [
        pages.Deployment("d", "https://d", "stage-1", -1, now, serving=True),
        pages.Deployment("e", "https://e", "stage-2", -1, now, serving=True),
        pages.Deployment("f", "https://f", "stage-3", -1, old, serving=True),
        pages.Deployment("g", "https://g", "decoded-paths", -1, old, serving=True),
    ]
    gone = niquests.Response()
    gone.status_code = 404  # another machine's sweep had it first
    delete = Mock(return_value=gone)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token")
    monkeypatch.setattr(pages, "deployments", Mock(return_value=listed))
    monkeypatch.setattr(pages.SESSION, "delete", delete)
    assert pages.sweep("project", frozenset({"https://d"})) == 2
    # e may still be open, g is not a stage
    assert [call.args[0].rpartition("/")[2] for call in delete.call_args_list] == ["d", "f"]
