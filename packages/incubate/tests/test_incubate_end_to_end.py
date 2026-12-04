"""A real DuckLake with a Postgres catalog, hatched by the shipped egg and migrated into."""

import shutil
import subprocess
from pathlib import Path

import duckdb
import pytest

from incubate import Incubator, init, load_incubator, run

REPO: Path = Path(__file__).resolve().parents[3]
REPO_EGG: Path = REPO / "incubator" / "egg.sql"
DUCKLAKE_INIT: str = '''"""Test incubator over a real ducklake."""


def lake_database() -> str:
    return "ducklake:postgres:"


def migration_storage() -> tuple[str, str]:
    return ("duckdata/incubator.duckdb", "incubator")
'''


def test_ducklake_end_to_end(sandbox: Path, catalog: str) -> None:
    (sandbox / "__init__.py").write_text(DUCKLAKE_INIT, encoding="utf-8")
    shutil.copyfile(REPO_EGG, sandbox / "egg.sql")
    (sandbox / "V1__t.sql").write_text(
        "CREATE TABLE lake.t AS SELECT range AS x FROM range(10);", encoding="utf-8"
    )
    (sandbox / "R__010_v.sql").write_text(
        "CREATE OR REPLACE VIEW lake.v AS SELECT count(*) AS n FROM lake.t;", encoding="utf-8"
    )
    inc: Incubator = load_incubator(sandbox.name)
    with pytest.raises(RuntimeError, match="incubate init"):
        run(inc, limit=None, repeatables=True)
    init(inc)
    init(inc)
    assert [a.filename for a in run(inc, limit=None, repeatables=True).results] == [
        "V1__t.sql",
        "R__010_v.sql",
    ]

    con: duckdb.DuckDBPyConnection = duckdb.connect()
    with con:
        con.execute("ATTACH 'ducklake:postgres:' AS lake")
        assert con.execute(
            "SELECT type FROM duckdb_databases() WHERE database_name = 'lake'"
        ).fetchall() == [("ducklake",)]
        assert con.execute("SELECT n FROM lake.v").fetchall() == [(10,)]
        assert con.execute(
            "SELECT catalog_type, data_path FROM ducklake_settings('lake')"
        ).fetchall() == [("postgres", "duckdata/")]
        con.execute("ATTACH 'duckdata/incubator.duckdb' AS storage")
        sha: str = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=sandbox, capture_output=True, text=True, check=True
        ).stdout.strip()
        assert con.execute(
            'SELECT migration_filename, applied_at_git_commit FROM "storage"."incubator".migrations'
        ).fetchall() == [("V1__t.sql", sha)]
        assert con.execute(
            "SELECT repeatable_filename, applied_at_git_commit "
            'FROM "storage"."incubator".repeatables'
        ).fetchall() == [("R__010_v.sql", sha)]


def test_the_repo_incubator_migrates_a_fresh_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, catalog: str
) -> None:
    """``incubate init`` then ``incubate migrate`` with the repo's own ``incubator`` in an empty
    directory: every shipped migration applies, in version order, and a second run has nothing to
    do. The lake ends up with ``lake.<layer>.<source>.<dataset>`` schemas three deep: the three
    ``time.series`` raw schemas empty (their sinks create the tables), ``raw.bls.qcew`` holding
    V5's seven tables, ``raw.ffiec.hmda`` V6's two, ``raw.fred.catalog`` V15's six,
    ``raw.fred.series`` V16's four, ``data.bls.oews`` V10's eight (V7's two dropped), ``.ces``
    V12's four (V8's two dropped), ``.qcew`` V14's twelve (V9's two dropped) and ``.sae`` V13's
    nine, each raw QCEW and HMDA table partitioned by ``filename``.

    ``duckdb_schemas()`` names only a schema's leaf and immediate parent, so the full path is
    rebuilt with the recursive CTE of ``duckdata.tables``, inlined: ``incubate`` does not depend on
    ``duckdata``.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(REPO))
    inc: Incubator = load_incubator("incubator")
    assert inc.directory == REPO / "incubator"
    init(inc)
    assert [a.filename for a in run(inc, limit=None, repeatables=True).results] == [
        "V1__lake.sql",
        "V2__raw_bls_oews.sql",
        "V3__raw_bls_ces.sql",
        "V4__raw_bls_sae.sql",
        "V5__raw_bls_qcew.sql",
        "V6__raw_ffiec_hmda.sql",
        "V7__data_bls_oews.sql",
        "V8__data_bls_ces.sql",
        "V9__data_bls_qcew.sql",
        "V10__data_bls_oews_by_question.sql",
        "V11__file_size_cap.sql",
        "V12__data_bls_ces_by_question.sql",
        "V13__data_bls_sae_by_question.sql",
        "V14__data_bls_qcew_by_geography.sql",
        "V15__raw_fred_catalog.sql",
        "V16__raw_fred_series.sql",
        "V17__raw_fred_catalog_row_groups.sql",
    ]
    assert run(inc, limit=None, repeatables=False).results == []

    with duckdb.connect() as con:
        con.execute("ATTACH 'ducklake:postgres:' AS lake")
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
            "ON t.schema_oid = s.oid AND t.database_name = 'lake' "
            "WHERE s.path <> 'main' ORDER BY ALL"
        ).fetchall() == [
            ("data", None),
            ("data.bls", None),
            ("data.bls.ces", "annual"),
            ("data.bls.ces", "collection_rates"),
            ("data.bls.ces", "diffusion"),
            ("data.bls.ces", "monthly"),
            ("data.bls.oews", "metro"),
            ("data.bls.oews", "metro_division"),
            ("data.bls.oews", "national_industry"),
            ("data.bls.oews", "national_occupation"),
            ("data.bls.oews", "national_ownership"),
            ("data.bls.oews", "nonmetro"),
            ("data.bls.oews", "series"),
            ("data.bls.oews", "state"),
            ("data.bls.qcew", "county_annual"),
            ("data.bls.qcew", "county_quarterly"),
            ("data.bls.qcew", "csa_annual"),
            ("data.bls.qcew", "csa_quarterly"),
            ("data.bls.qcew", "microsa_annual"),
            ("data.bls.qcew", "microsa_quarterly"),
            ("data.bls.qcew", "msa_annual"),
            ("data.bls.qcew", "msa_quarterly"),
            ("data.bls.qcew", "national_annual"),
            ("data.bls.qcew", "national_quarterly"),
            ("data.bls.qcew", "state_annual"),
            ("data.bls.qcew", "state_quarterly"),
            ("data.bls.sae", "diffusion_index"),
            ("data.bls.sae", "metro_annual"),
            ("data.bls.sae", "metro_division_annual"),
            ("data.bls.sae", "metro_division_monthly"),
            ("data.bls.sae", "metro_monthly"),
            ("data.bls.sae", "new_york_city_annual"),
            ("data.bls.sae", "new_york_city_monthly"),
            ("data.bls.sae", "state_annual"),
            ("data.bls.sae", "state_monthly"),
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
        assert con.execute(  # every partition key in the lake: filename, per QCEW and HMDA table
            "SELECT c.column_name, count(DISTINCT pc.table_id) "
            "FROM __ducklake_metadata_lake.ducklake_partition_column pc "
            "JOIN __ducklake_metadata_lake.ducklake_column c "
            "ON c.table_id = pc.table_id AND c.column_id = pc.column_id GROUP BY ALL"
        ).fetchall() == [("filename", 9)]
