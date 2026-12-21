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
    """The session's lake, which ``incubate init`` then ``incubate migrate`` hatched from the repo's
    own ``incubator`` (the root conftest's ``hatched``): every shipped migration is recorded as
    applied, and another run has nothing to do, down to writing no snapshot (so it runs on the
    shared lake itself, which every later clone copies). The lake has
    ``lake.<layer>.<source>.<dataset>`` schemas three deep: the three ``time.series`` raw schemas
    empty (their sinks create the tables), ``raw.bls.qcew`` holding V5's seven tables,
    ``raw.ffiec.hmda`` V6's two, ``raw.fred.catalog`` V15's six, ``raw.fred.series`` V16's four,
    ``raw.fanniemae.sflp`` V25's one, ``raw.ukec.pef`` V27's sixteen, ``raw.orcl.rcl`` V28's
    eighteen, and a ``data`` schema per cleaned dataset.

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
            ("raw.orcl", None),
            ("raw.orcl.rcl", "accounts_content"),
            ("raw.orcl.rcl", "accounts_media"),
            ("raw.orcl.rcl", "accounts_search"),
            ("raw.orcl.rcl", "annual_returns_downloads"),
            ("raw.orcl.rcl", "client_profile"),
            ("raw.orcl.rcl", "client_profile_lobbyists"),
            ("raw.orcl.rcl", "client_profile_quarters"),
            ("raw.orcl.rcl", "client_profile_withheld"),
            ("raw.orcl.rcl", "currentregister"),
            ("raw.orcl.rcl", "public_profile"),
            ("raw.orcl.rcl", "public_profile_clients"),
            ("raw.orcl.rcl", "public_profile_officers"),
            ("raw.orcl.rcl", "public_profile_returns"),
            ("raw.orcl.rcl", "quarter"),
            ("raw.orcl.rcl", "search"),
            ("raw.orcl.rcl", "search_clients"),
            ("raw.orcl.rcl", "search_lobbyists"),
            ("raw.orcl.rcl", "yearly_report"),
            ("raw.ukec", None),
            ("raw.ukec.pef", "csv_accounts"),
            ("raw.ukec.pef", "csv_assetsandliabilities"),
            ("raw.ukec.pef", "csv_donations"),
            ("raw.ukec.pef", "csv_loans"),
            ("raw.ukec.pef", "csv_registrations"),
            ("raw.ukec.pef", "csv_registrations_descriptions"),
            ("raw.ukec.pef", "csv_spending"),
            ("raw.ukec.pef", "registrations_emblems"),
            ("raw.ukec.pef", "reportingperiods"),
            ("raw.ukec.pef", "search"),
            ("raw.ukec.pef", "search_accounts"),
            ("raw.ukec.pef", "search_assetsandliabilities"),
            ("raw.ukec.pef", "search_donations"),
            ("raw.ukec.pef", "search_loans"),
            ("raw.ukec.pef", "search_registrations"),
            ("raw.ukec.pef", "search_spending"),
        ]
