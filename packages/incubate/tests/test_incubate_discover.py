"""Discovery: naming, ordering, what is ignored, and the version-path checks."""

from pathlib import Path

import pytest

from incubate import (
    Incubator,
    MigrationState,
    Repeatable,
    Versioned,
    discover,
    init,
    load_incubator,
    run,
)


def touch(directory: Path, *names: str) -> None:
    for name in names:
        (directory / name).write_text("", encoding="utf-8")


def ready(sandbox: Path) -> Incubator:
    inc: Incubator = load_incubator(sandbox.name)
    init(inc)
    return inc


def test_discover_orders_versioned_numerically_and_repeatables_by_filename(sandbox: Path) -> None:
    touch(
        sandbox,
        "V10__ten.sql",
        "V2_1__two_one.sql",
        "V2__two.sql",
        "V1__one.sql",
        "R__020_second.sql",
        "R__010_first.sql",
        "notes.txt",
        "stray.sql",
        "v1__lowercase.sql",
    )
    state: MigrationState = discover(ready(sandbox))
    with state.storage.connection:
        assert state.directory == sandbox
        assert list(state.migrations) == [
            Versioned("V1__one.sql", (1,), "one"),
            Versioned("V2__two.sql", (2,), "two"),
            Versioned("V2_1__two_one.sql", (2, 1), "two_one"),
            Versioned("V10__ten.sql", (10,), "ten"),
            Repeatable("R__010_first.sql", "010_first"),
            Repeatable("R__020_second.sql", "020_second"),
        ]
        assert set(state.migrations.values()) == {"pending"}
        assert state.version_path == ()
        assert state.results == []
        assert len(state.git_commit) == 40


def test_discover_empty_and_missing(sandbox: Path) -> None:
    inc: Incubator = ready(sandbox)
    state: MigrationState = discover(inc)
    with state.storage.connection:
        assert not state.migrations
    with pytest.raises(FileNotFoundError):
        discover(inc._replace(directory=sandbox / "nope"))


@pytest.mark.parametrize(
    "name", ["V2024.01.01__dated.sql", "V1_a__x.sql", "Vx__a.sql", "V1_a.sql", "V__a.sql"]
)
def test_discover_rejects_bad_versions(sandbox: Path, name: str) -> None:
    touch(sandbox, "V1__ok.sql", name)
    with pytest.raises(ValueError, match=name.replace(".", r"\.")):
        discover(ready(sandbox))


@pytest.mark.parametrize(
    ("a", "b"), [("V1__a.sql", "V01__b.sql"), ("V2_1__a.sql", "V02_01__b.sql")]
)
def test_discover_rejects_duplicate_versions(sandbox: Path, a: str, b: str) -> None:
    touch(sandbox, a, b)
    with pytest.raises(
        ValueError, match=rf"duplicate version .*{a}.*{b}|duplicate version .*{b}.*{a}"
    ):
        discover(ready(sandbox))


def test_discover_marks_applied_versioned_and_never_repeatables(sandbox: Path) -> None:
    touch(sandbox, "V1__a.sql", "V2__b.sql", "V3__c.sql", "R__v.sql")
    inc: Incubator = ready(sandbox)
    state: MigrationState = discover(inc)
    with state.storage.connection:
        assert [m.filename for m in state.pending("versioned")] == [
            "V1__a.sql",
            "V2__b.sql",
            "V3__c.sql",
        ]
    run(inc, limit=1, repeatables=True)
    state = discover(inc)
    with state.storage.connection:
        assert [m.filename for m in state.pending("versioned")] == ["V2__b.sql", "V3__c.sql"]
        assert [m.filename for m in state.pending("repeatable")] == ["R__v.sql"]
        assert [m.filename for m in state.version_path] == ["V1__a.sql"]
    run(inc, limit=None, repeatables=False)
    state = discover(inc)
    with state.storage.connection:
        assert state.pending("versioned") == ()
        assert [m.filename for m in state.version_path] == ["V1__a.sql", "V2__b.sql", "V3__c.sql"]


def test_discover_applied_but_missing(sandbox: Path) -> None:
    touch(sandbox, "V1__a.sql", "V2__b.sql", "V9__z.sql")
    inc: Incubator = ready(sandbox)
    run(inc, limit=None, repeatables=False)
    (sandbox / "V1__a.sql").unlink()
    (sandbox / "V9__z.sql").unlink()
    with pytest.raises(ValueError, match=r"applied but no longer in .*: V1__a\.sql, V9__z\.sql"):
        discover(inc)


def test_discover_out_of_order(sandbox: Path) -> None:
    touch(sandbox, "V2_1__b.sql")
    inc: Incubator = ready(sandbox)
    run(inc, limit=None, repeatables=False)
    touch(sandbox, "V1__a.sql")
    with pytest.raises(ValueError, match=r"V1__a\.sql is out of order: version \(1,\) .* \(2, 1\)"):
        discover(inc)


def test_discover_closes_the_storage_when_it_fails(sandbox: Path) -> None:
    touch(sandbox, "V1__a.sql")
    inc: Incubator = ready(sandbox)
    run(inc, limit=None, repeatables=False)
    (sandbox / "V1__a.sql").unlink()
    with pytest.raises(ValueError, match="applied but no longer"):
        discover(inc)
    touch(sandbox, "V1__a.sql")
    state: MigrationState = discover(inc)  # would be "already attached" if the failure leaked
    state.storage.connection.close()
