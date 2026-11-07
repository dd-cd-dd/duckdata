"""Lean, data-agnostic, up-only, flyway-named SQL migrations into a DuckLake.

The library surface: ``load_incubator`` reads the incubator module, ``discover`` lines the
directory up against the storage as a ``MigrationState``, whose ``apply_next`` moves the lake
forward one file at a time while ``record`` writes each result; ``run`` / ``init`` compose them.
``app`` / ``main`` are the CLI.
"""

from incubate._engine import (
    EGG,
    LAKE,
    MODULE,
    STORAGE,
    Applied,
    IncubationDiscoveryError,
    Incubator,
    IncubatorModule,
    Kind,
    MigrationState,
    Repeatable,
    Status,
    Storage,
    Version,
    Versioned,
    discover,
    git_commit,
    init,
    load_incubator,
    open_storage,
    read_state,
    record,
    run,
)
from incubate.cli import app, main

__all__ = [
    "EGG",
    "LAKE",
    "MODULE",
    "STORAGE",
    "Applied",
    "IncubationDiscoveryError",
    "Incubator",
    "IncubatorModule",
    "Kind",
    "MigrationState",
    "Repeatable",
    "Status",
    "Storage",
    "Version",
    "Versioned",
    "app",
    "discover",
    "git_commit",
    "init",
    "load_incubator",
    "main",
    "open_storage",
    "read_state",
    "record",
    "run",
]
