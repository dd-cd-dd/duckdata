"""The repo's own incubator: a real DuckLake with a Postgres catalog, hatched by the shipped egg
and migrated into."""

from pathlib import Path

import duckdb
import pytest

from incubate import MigrationState, load_incubator, run

REPO: Path = Path(__file__).resolve().parents[3]


@pytest.mark.usefixtures("migrated")
def test_the_repo_incubator_migrated_a_fresh_lake_and_has_nothing_left(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The session's lake (the root conftest's ``hatched``): every migration of the repo's own
    ``incubator`` is recorded as applied, and another run has nothing to do, down to writing no
    snapshot (so it runs on the shared lake itself, which every later clone copies)."""
    monkeypatch.syspath_prepend(str(REPO))
    latest: str = "SELECT max(snapshot_id) FROM __ducklake_metadata_lake.ducklake_snapshot"
    with duckdb.connect() as con:
        con.execute("ATTACH 'ducklake:postgres:' AS lake (READ_ONLY)")
        before: list[tuple[object, ...]] = con.execute(latest).fetchall()
    state: MigrationState = run(load_incubator("incubator"), limit=None, repeatables=True)
    assert state.results == []
    assert sorted(v.filename for v in state.version_path) == sorted(
        p.name for p in (REPO / "incubator").glob("V*.sql")
    )

    with duckdb.connect() as con:
        con.execute("ATTACH 'ducklake:postgres:' AS lake (READ_ONLY)")
        assert con.execute(latest).fetchall() == before
        assert con.execute(
            "SELECT catalog_type, data_path FROM ducklake_settings('lake')"
        ).fetchall() == [("postgres", "duckdata/")]
