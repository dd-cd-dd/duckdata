"""A real DuckLake with a SQLite catalog, hatched by the shipped egg and migrated into."""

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
    return "ducklake:sqlite:duckdata/catalog.sqlite"


def migration_storage() -> tuple[str, str]:
    return ("duckdata/incubator.duckdb", "incubator")
'''


def test_ducklake_end_to_end(sandbox: Path) -> None:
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
    assert (Path("duckdata") / "catalog.sqlite").is_file()
    assert [a.filename for a in run(inc, limit=None, repeatables=True).results] == [
        "V1__t.sql",
        "R__010_v.sql",
    ]

    con: duckdb.DuckDBPyConnection = duckdb.connect()
    with con:
        con.execute("ATTACH 'ducklake:sqlite:duckdata/catalog.sqlite' AS lake")
        assert con.execute(
            "SELECT type FROM duckdb_databases() WHERE database_name = 'lake'"
        ).fetchall() == [("ducklake",)]
        assert con.execute("SELECT n FROM lake.v").fetchall() == [(10,)]
        assert con.execute(
            "SELECT catalog_type, data_path FROM ducklake_settings('lake')"
        ).fetchall() == [("sqlite", "duckdata/")]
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
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``incubate init`` then ``incubate migrate`` with the repo's own ``incubator`` in an empty
    directory: every shipped migration applies, in version order, and a second run has nothing to
    do. The lake ends up with ``bls.raw`` holding exactly V4's seven QCEW tables, ``bls.data`` V2's
    two OEWS tables, V6's two CES tables and V7's two QCEW tables, and ``hmda.raw`` V5's two HMDA
    tables, each raw QCEW and HMDA table partitioned by ``filename``.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(REPO))
    inc: Incubator = load_incubator("incubator")
    assert inc.directory == REPO / "incubator"
    init(inc)
    assert [a.filename for a in run(inc, limit=None, repeatables=True).results][:5] == [
        "V1__bls_raw_schema.sql",
        "V2__bls_data_oews.sql",
        "V3__lake_target_file_size.sql",
        "V4__bls_raw_qcew.sql",
        "V5__hmda_raw.sql",
    ]
    assert run(inc, limit=None, repeatables=False).results == []

    with duckdb.connect() as con:
        con.execute("ATTACH 'ducklake:sqlite:duckdata/catalog.sqlite' AS lake")
        assert con.execute(
            "SELECT s.schema_name, t.table_name FROM duckdb_tables() t "
            "JOIN duckdb_schemas() s ON t.schema_oid = s.oid "
            "WHERE s.database_name = 'lake' AND s.parent_schema IN ('bls', 'hmda') ORDER BY ALL"
        ).fetchall() == [
            ("data", "ces_annual"),
            ("data", "ces_monthly"),
            ("data", "oews_geo"),
            ("data", "oews_national"),
            ("data", "qcew_annual"),
            ("data", "qcew_quarterly"),
            ("raw", "lar"),
            ("raw", "qcew_agglevel_titles"),
            ("raw", "qcew_annual_singlefile"),
            ("raw", "qcew_area_titles"),
            ("raw", "qcew_industry_titles"),
            ("raw", "qcew_ownership_titles"),
            ("raw", "qcew_qtrly_singlefile"),
            ("raw", "qcew_size_titles"),
            ("raw", "ts"),
        ]
        assert con.execute(  # every partition key in the lake: filename, per QCEW and HMDA table
            "SELECT c.column_name, count(DISTINCT pc.table_id) "
            "FROM __ducklake_metadata_lake.ducklake_partition_column pc "
            "JOIN __ducklake_metadata_lake.ducklake_column c "
            "ON c.table_id = pc.table_id AND c.column_id = pc.column_id GROUP BY ALL"
        ).fetchall() == [("filename", 9)]
