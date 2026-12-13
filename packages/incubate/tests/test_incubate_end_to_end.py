"""The repo's own incubator: a real DuckLake with a Postgres catalog, hatched by the shipped egg
and migrated into."""

from pathlib import Path

import duckdb
import pytest

from incubate import Incubator, MigrationState, init, load_incubator, run

REPO: Path = Path(__file__).resolve().parents[3]


def test_migrate_before_init_says_so_and_init_is_safe_to_rerun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, catalog: str
) -> None:
    """``incubate migrate`` with the repo's own ``incubator`` in an empty directory before ``init``
    fails, telling the user to run ``init``; the egg then hatches the lake and is safe to re-run."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(REPO))
    inc: Incubator = load_incubator("incubator")
    with pytest.raises(RuntimeError) as uninitialised:
        run(inc, limit=None, repeatables=True)
    # a handle conflict had the failed run leaked its connection: the traceback keeps it alive
    init(inc)
    uninitialised.match("run `incubate init` first")
    init(inc)  # the egg is safe to re-run


@pytest.mark.usefixtures("migrated")
def test_the_repo_incubator_migrated_a_fresh_lake_and_has_nothing_left(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The session's lake, which ``incubate init`` then ``incubate migrate`` hatched from the repo's
    own ``incubator`` (the root conftest's ``hatched``): every shipped migration is recorded as
    applied, and another run has nothing to do, down to writing no snapshot (so it runs on the
    shared lake itself, which every later clone copies). The lake has
    ``lake.<layer>.<source>.<dataset>`` schemas three deep: the three ``time.series`` raw schemas
    empty (their sinks create the tables), ``raw.bls.qcew`` holding V5's seven tables,
    ``raw.ffiec.hmda`` V6's two, ``raw.fred.catalog`` V15's six, ``raw.fred.series`` V16's four,
    ``raw.fanniemae.sflp`` V25's one, and the ``data`` datasets whose tables
    ``test_the_migrations_declare_every_data_table_as_its_build_writes_it`` lists from the builds.

    The egg makes a Postgres-catalog DuckLake with the relative data path ``duckdata/``.
    ``duckdb_schemas()`` names only a schema's leaf and immediate parent, so the full path is
    rebuilt with the recursive CTE of ``duckdata.tables``, inlined: ``incubate`` does not depend on
    ``duckdata``.
    """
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
        assert con.execute(
            "WITH RECURSIVE s(oid, path) AS ("
            "SELECT oid, schema_name FROM duckdb_schemas() "
            "WHERE database_name = 'lake' AND parent_schema_oid IS NULL "
            "UNION ALL "
            "SELECT c.oid, s.path || '.' || c.schema_name "
            "FROM duckdb_schemas() c JOIN s ON c.parent_schema_oid = s.oid "
            "WHERE c.database_name = 'lake') "
            "SELECT s.path, t.table_name "
            "FROM s LEFT JOIN duckdb_tables() t "
            "ON t.schema_oid = s.oid AND t.database_name = 'lake' AND s.path NOT LIKE 'data.%' "
            "WHERE s.path <> 'main' ORDER BY ALL"
        ).fetchall() == [
            ("data", None),
            ("data.bls", None),
            ("data.bls.ces", None),
            ("data.bls.oews", None),
            ("data.bls.qcew", None),
            ("data.bls.sae", None),
            ("data.ffiec", None),
            ("data.ffiec.hmda", None),
            ("data.fred", None),
            ("data.fred.series", None),
            ("raw", None),
            ("raw.bls", None),
            ("raw.bls.ces", None),
            ("raw.bls.oews", None),
            ("raw.bls.qcew", "agglevel_titles"),
            ("raw.bls.qcew", "annual_singlefile"),
            ("raw.bls.qcew", "area_titles"),
            ("raw.bls.qcew", "industry_titles"),
            ("raw.bls.qcew", "ownership_titles"),
            ("raw.bls.qcew", "qtrly_singlefile"),
            ("raw.bls.qcew", "size_titles"),
            ("raw.bls.sae", None),
            ("raw.fanniemae", None),
            ("raw.fanniemae.sflp", "performance"),
            ("raw.ffiec", None),
            ("raw.ffiec.hmda", "lar"),
            ("raw.ffiec.hmda", "ts"),
            ("raw.fred", None),
            ("raw.fred.catalog", "category_children"),
            ("raw.fred.catalog", "category_series"),
            ("raw.fred.catalog", "release_series"),
            ("raw.fred.catalog", "releases"),
            ("raw.fred.catalog", "source_releases"),
            ("raw.fred.catalog", "sources"),
            ("raw.fred.series", "observations"),
            ("raw.fred.series", "release"),
            ("raw.fred.series", "series"),
            ("raw.fred.series", "tags"),
        ]
