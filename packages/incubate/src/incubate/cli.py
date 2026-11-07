"""``incubate``: the cyclopts entrypoint: ``init`` | ``migrate`` | ``repeatable`` | ``step``."""

import sys
from typing import Annotated, Final

import duckdb
from cyclopts import App, Parameter, validators
from loguru import logger

from incubate._engine import MODULE, IncubationDiscoveryError, MigrationState, load_incubator, run
from incubate._engine import init as init_lake

app: Final = App(
    name="incubate",
    help="Apply flyway-style SQL migrations (V1__description.sql, R__description.sql) to the lake "
    "an incubator module describes; state lives in a DuckDB file.",
)
type Module = Annotated[
    str,
    Parameter(
        help="Python module (importable from the cwd) exposing lake_database() and "
        "migration_storage(); its directory holds the SQL files."
    ),
]
_FAILURES: Final = (
    IncubationDiscoveryError,
    ValueError,
    TypeError,
    OSError,
    RuntimeError,
    duckdb.Error,
)
"""Everything a command reports as a one-line error and exit status 1."""


@app.meta.default
def _launcher(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)], verbose: bool = False
) -> None:
    """Configure logging, then dispatch.

    Parameters
    ----------
    verbose
        Log at DEBUG instead of INFO.
    """
    logger.remove()
    logger.add(
        sys.stderr, level="DEBUG" if verbose else "INFO", format="{time:HH:mm:ss} {level} {message}"
    )
    try:
        app(tokens)
    except _FAILURES as e:
        logger.error(f"{e}")
        sys.exit(1)


@app.command
def init(*, module: Module = MODULE) -> None:
    """Create the lake: run egg.sql from the module's directory and ensure the state tables.

    Never calls lake_database(); safe to re-run.
    """
    init_lake(load_incubator(module))


@app.command
def migrate(*, module: Module = MODULE) -> None:
    """Apply every pending versioned migration in order, then every repeatable."""
    state: MigrationState = run(load_incubator(module), limit=None, repeatables=True)
    logger.info(f"applied {len(state.results)} migration(s)")


@app.command
def repeatable(*, module: Module = MODULE) -> None:
    """Apply only the repeatable migrations, in filename order."""
    state: MigrationState = run(load_incubator(module), limit=0, repeatables=True)
    logger.info(f"applied {len(state.results)} repeatable(s)")


@app.command
def step(
    n: Annotated[int, Parameter(validator=validators.Number(gte=1))], *, module: Module = MODULE
) -> None:
    """Apply the next N pending versioned migrations, then log the current migration.

    Parameters
    ----------
    n
        How many to apply (fewer pending is fine).
    """
    state: MigrationState = run(load_incubator(module), limit=n, repeatables=False)
    logger.info(
        f"current migration: {state.version_path[-1].filename}"
        if state.version_path
        else "no versioned migration applied"
    )


def main() -> None:
    """The ``incubate`` console script."""
    app.meta()
