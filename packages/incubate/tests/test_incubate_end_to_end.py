"""A real DuckLake with a SQLite catalog, hatched by the shipped egg and migrated into."""

import shutil
import subprocess
from pathlib import Path

import duckdb
import pytest

from incubate import Incubator, init, load_incubator, run

REPO_EGG: Path = Path(__file__).resolve().parents[3] / "incubator" / "egg.sql"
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
