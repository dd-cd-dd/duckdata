"""``migrate``: the checkout's pending migrations are applied, if there are any."""

from collections.abc import Callable
from pathlib import Path

import duckdb
import pytest
from dbos import DBOS

import duckflow
import incubate


def test_what_is_pending_is_applied(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, database: Callable[[str], str]
) -> None:
    """The real steps on a plain DuckDB lake, its files changing under one running worker."""
    lake: str = str(tmp_path / "lake.duckdb")

    def load_incubator(module: str = incubate.MODULE) -> incubate.Incubator:
        return incubate.Incubator(
            module, tmp_path, tmp_path / "incubator.duckdb", "incubator", lambda: lake
        )

    def git_commit(_directory: Path) -> str:
        return "HEAD"

    monkeypatch.setattr(incubate, "load_incubator", load_incubator)
    monkeypatch.setattr(incubate, "git_commit", git_commit)
    (tmp_path / "V1__t.sql").write_text("create table lake.t(x int);", encoding="utf-8")
    (tmp_path / "V2__u.sql").write_text("create table lake.u(x int);", encoding="utf-8")
    DBOS(config={"name": "test", "system_database_url": f"postgresql:///{database('template1')}"})
    DBOS.launch()
    try:
        first = DBOS.start_workflow(duckflow.migrate)
        assert first.get_result() == ["V1__t.sql", "V2__u.sql"]
        nothing = DBOS.start_workflow(duckflow.migrate)
        assert nothing.get_result() == []
        assert [
            [step["function_name"] for step in DBOS.list_workflow_steps(run.workflow_id)]
            for run in (first, nothing)
        ] == [["pending", "incubate.migrate"], ["pending"]]

        (tmp_path / "V3__v.sql").write_text("create table lake.t(x int);", encoding="utf-8")
        failed = DBOS.start_workflow(duckflow.migrate)
        with pytest.raises(duckdb.CatalogException, match="already exists"):
            failed.get_result()
        assert failed.get_status().status == "ERROR"
        (tmp_path / "V3__v.sql").write_text("create table lake.v(x int);", encoding="utf-8")
        assert duckflow.migrate() == ["V3__v.sql"]
    finally:
        DBOS.destroy()
    with duckdb.connect(lake) as con:
        assert con.execute("select table_name from duckdb_tables() order by 1").fetchall() == [
            ("t",),
            ("u",),
            ("v",),
        ]
