"""duckflow: defines the DBOS workers that poll the duckdata lake's queues.

Configuration is two sets of environment variables, read by ``environment``: ``DBOS_*`` for raw DBOS
details and ``DD_*`` for duckdata details.

DBOS keeps its state in schema ``dbos`` of the Postgres database that holds the lake's catalog. The
incubator creates it (``incubator/V29__dbos_system_tables.sql``). The worker never migrates it and
does not launch on one older than its dbos needs, so ``just migrate``, not the workflow ``migrate``,
hatches a lake or follows a new dbos.

A workflow is started by enqueueing it on the worker's queue, from anything that reaches that
database: ``select dbos.enqueue_workflow('check', 'duckflow')`` returns the workflow's id,
``dbos.workflow_status`` holds its ``status`` and ``dbos.workflow_output`` its ``output``.
"""

import os
import signal
import threading
from typing import Final, TypedDict

import duckdb
from dbos import DBOS, DBOSConfig

import duckify
import incubate
from dd_flock import publish
from dd_scrape._dataset import Result, drive
from dd_scrape.bls import DATASETS, Name, fresh

NAME: Final = "duckflow"
"""The DBOS application name and version, and the name of the one queue the worker takes workflows
from. The version is pinned because DBOS otherwise hashes the workflows' source, and a worker whose
hash is not the newest launched never takes a workflow enqueued from SQL."""

app: Final = duckify.App(
    name=NAME, help="Run the DBOS worker that polls the duckdata lake's queue."
)


class DbosEnv(TypedDict):
    """The ``DBOS_*`` variables: raw DBOS details, passed to ``DBOSConfig`` as they are."""

    system_database_url: str
    """``DBOS_SYSTEM_DATABASE_URL``: the Postgres database holding schema ``dbos``, which is the
    lake's catalog database. ``postgresql:///<database>`` suffices: libpq reads the rest from
    ``PG*``."""


class DuckdataEnv(TypedDict):
    """The ``DD_*`` variables: duckdata details."""

    duckdb_threads: int
    """``DD_DUCKDB_THREADS``: the threads of ``check``'s DuckDB connection. DuckDB otherwise
    starts one per core."""


def environment() -> tuple[DbosEnv, DuckdataEnv]:
    """Read both sets of variables from the environment.

    Returns
    -------
    tuple[DbosEnv, DuckdataEnv]
        The ``DBOS_*`` set, then the ``DD_*`` set.

    Raises
    ------
    KeyError
        A variable is not set; the error names it.
    ValueError
        ``DD_DUCKDB_THREADS`` is not an integer.
    """
    return (
        {"system_database_url": os.environ["DBOS_SYSTEM_DATABASE_URL"]},
        {"duckdb_threads": int(os.environ["DD_DUCKDB_THREADS"])},
    )


@DBOS.step()
def select_one() -> int:
    """Run ``select 1`` on a fresh in-memory DuckDB connection with nothing attached.

    Returns
    -------
    int
        The ``1`` DuckDB answered with.
    """
    _, dd = environment()
    with duckdb.connect(config={"threads": dd["duckdb_threads"]}) as con:
        rows: list[tuple[int]] = con.execute("select 1").fetchall()
    return rows[0][0]


@DBOS.workflow()
def check() -> int:
    """Prove the worker runs workflows and DuckDB answers.

    Returns
    -------
    int
        ``1``, from ``select_one``.
    """
    return select_one()


@DBOS.step(name="bls.scrape")
def scrape(dataset: Name, files: list[str]) -> list[Result]:
    """Land ``files`` of BLS's ``dataset``, as ``dd-scrape bls DATASET scrape --if-changed`` does.

    Returns
    -------
    list[Result]
        The rows landed.
    """
    return drive("scrape", [DATASETS[dataset]], tuple(files), if_changed=True)


@DBOS.workflow()
def update_bls(dataset: Name) -> list[str]:
    """Land what BLS has uploaded anew of ``dataset``, then publish the lake; else do nothing.

    The recorded check gates the publish, not what the scrape returns: a scrape run again after a
    crash finds its files landed and returns none.

    Returns
    -------
    list[str]
        The fresh files.
    """
    if files := fresh(dataset):
        scrape(dataset, files)
        publish()
    return files


@DBOS.step()
def pending() -> list[str]:
    """Line the checkout's migrations up against the lake, applying none.

    Returns
    -------
    list[str]
        The files ``incubate.migrate`` would apply, in order.
    """
    state: incubate.MigrationState = incubate.discover(incubate.load_incubator())
    with state.storage.connection:
        return [file.filename for file, status in state.migrations.items() if status == "pending"]


@DBOS.workflow()
def migrate() -> list[str]:
    """Apply the checkout's pending migrations to the lake; do nothing if there are none.

    Returns
    -------
    list[str]
        The files that were pending.
    """
    if files := pending():
        incubate.migrate()
    return files


@app.default
def work() -> None:
    """Run the worker until SIGINT or SIGTERM.

    Reads ``DBOS_SYSTEM_DATABASE_URL`` and ``DD_DUCKDB_THREADS``. Launch fails if schema
    ``dbos`` is missing or older than this dbos needs: ``just migrate`` brings it up to date.
    """
    dbos, _ = environment()
    config: DBOSConfig = {
        "name": NAME,
        "application_version": NAME,
        "system_database_url": dbos["system_database_url"],
        "dbos_system_schema": "dbos",
        "run_migrations": False,
    }
    stop = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda _signum, _frame: stop.set())
    DBOS(config=config)
    DBOS.launch()
    DBOS.register_queue(NAME, worker_concurrency=1)  # one scrape of a dataset, one publish
    stop.wait()
    DBOS.destroy()
    os._exit(0)  # else Python waits for the step still running; the next start runs it again
