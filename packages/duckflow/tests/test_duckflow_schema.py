"""The DBOS system schema the incubator makes (V29): it is exactly the one the installed dbos would
make for itself, and the worker runs ``check`` on it."""

import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Final

import duckdb
import pytest
from dbos import DBOS

INCUBATOR: Final = Path(__file__).resolve().parents[3] / "incubator"

OBJECTS: Final = """
    select 'relation', relname::text, relkind::text
    from pg_class where relnamespace = 'dbos'::regnamespace
    union all
    select 'column', c.relname || '.' || a.attname,
           row_number() over (partition by c.oid order by a.attnum) || ' '
           || format_type(a.atttypid, a.atttypmod)
           || case when a.attnotnull then ' not null' else '' end
           || coalesce(' default ' || pg_get_expr(d.adbin, d.adrelid), '')
    from pg_attribute a
    join pg_class c on c.oid = a.attrelid and c.relkind = 'r'
    left join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
    where c.relnamespace = 'dbos'::regnamespace and a.attnum > 0 and not a.attisdropped
    union all
    select 'constraint', conrelid::regclass || '.' || conname, pg_get_constraintdef(oid)
    from pg_constraint where connamespace = 'dbos'::regnamespace
    union all
    select 'index', indexname::text, indexdef from pg_indexes where schemaname = 'dbos'
    union all
    select 'function', oid::regprocedure::text, pg_get_functiondef(oid)
    from pg_proc where pronamespace = 'dbos'::regnamespace
    union all
    select 'trigger', tgrelid::regclass || '.' || tgname, pg_get_triggerdef(oid)
    from pg_trigger
    where not tgisinternal
      and tgrelid in (select oid from pg_class where relnamespace = 'dbos'::regnamespace)
    union all
    select 'version', 'dbos_migrations', version::text from dbos.dbos_migrations
    order by 1, 2
"""
"""Every object of schema ``dbos`` as (kind, name, definition), in Postgres's own words."""


@pytest.fixture(scope="session")
def template(database: Callable[[str], str], tmp_path_factory: pytest.TempPathFactory) -> str:
    """A catalog database holding a hatched lake and V29's schema, which ``catalog`` copies.

    Applied as ``incubate`` applies every migration (one ``execute`` of the whole file on the
    connection ``egg.sql`` attached the lake on), but V29 alone: it needs nothing of V1 to V28,
    which ``hatched`` takes most of a minute over.
    """
    name: str = database("template1")
    root: Path = tmp_path_factory.mktemp("hatched")
    (root / "duckdata").mkdir()
    with pytest.MonkeyPatch.context() as mp, duckdb.connect() as con:
        mp.chdir(root)
        mp.setenv("PGDATABASE", name)
        for migration in ("egg.sql", "V29__dbos_system_tables.sql"):
            con.execute((INCUBATOR / migration).read_text(encoding="utf-8"))
    return name


@pytest.fixture
def catalog(monkeypatch: pytest.MonkeyPatch, database: Callable[[str], str], template: str) -> str:
    """A copy of ``template`` of the test's own, with ``PGDATABASE`` naming it."""
    name: str = database(template)
    monkeypatch.setenv("PGDATABASE", name)
    return name


def test_v26_makes_the_schema_dbos_makes(catalog: str, database: Callable[[str], str]) -> None:
    """A dbos release that changes its schema fails here until a new migration catches up."""
    reference: str = database("template1")
    DBOS.migrate(f"postgresql:///{reference}")
    made: dict[str, list[tuple[str, str, str]]] = {}
    with duckdb.connect() as con:
        for name in (catalog, reference):
            con.execute(f"attach 'dbname={name}' as pg (type postgres)")
            made[name] = con.execute("select * from postgres_query('pg', ?)", [OBJECTS]).fetchall()
            con.execute("detach pg")
    assert made[catalog]
    assert made[catalog] == made[reference]


def test_the_worker_runs_an_enqueued_check(catalog: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The console script launches on V29's schema without migrating, takes ``check`` off its queue
    (enqueued in plain SQL through V29's ``enqueue_workflow``), records ``1`` and exits 0 on
    SIGTERM."""
    monkeypatch.setenv("DBOS_SYSTEM_DATABASE_URL", f"postgresql:///{catalog}")
    monkeypatch.setenv("DD_DUCKDB_THREADS", "1")
    ran: list[tuple[str, str]] = []
    with (
        duckdb.connect() as con,
        subprocess.Popen([Path(sys.executable).with_name("duckflow")]) as worker,
    ):
        try:
            con.execute("attach '' as pg (type postgres)")
            con.execute(
                "call postgres_execute('pg', $$select dbos.enqueue_workflow('check', 'duckflow')$$)"
            )
            deadline: float = time.monotonic() + 60
            while ran != [("SUCCESS", "1")] and worker.poll() is None:
                assert time.monotonic() < deadline, ran
                time.sleep(0.1)
                ran = con.execute(
                    "select * from postgres_query('pg', $$select s.status, o.output "
                    "from dbos.workflow_status s join dbos.workflow_output o using (workflow_uuid) "
                    "where s.name = 'check'$$)"
                ).fetchall()
        finally:
            worker.terminate()
    assert ran == [("SUCCESS", "1")]
    assert worker.returncode == 0
