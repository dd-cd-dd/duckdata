"""The duckdata incubator: where the lake is and where ``incubate`` keeps its state.

The ``.sql`` files beside this module are the migrations; ``egg.sql`` creates the lake. Paths are
relative to the repo root, so run ``incubate`` from there.
"""


def lake_database() -> str:
    """The DuckDB ``ATTACH`` target of the lake.

    Returns
    -------
    str
        A DuckLake over the Postgres catalog (``PGSERVICEFILE`` and ``PGSERVICE`` in ``.env``).
    """
    return "ducklake:postgres:"


def migration_storage() -> tuple[str, str]:
    """Where ``incubate`` records applied migrations.

    Returns
    -------
    tuple[str, str]
        The DuckDB file and the schema holding ``migrations`` and ``repeatables``.
    """
    return ("duckdata/incubator.duckdb", "incubator")
