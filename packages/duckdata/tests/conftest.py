"""A real lake shared by the module: a clone of the repo's egg, hatched by ``incubate init`` once a
session (the root conftest's ``egg``), in a Postgres database of its own and chdir'd into so
``duckdata.LAKE`` resolves to it."""

from collections.abc import Callable
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def module_lake(
    clone: Callable[[tuple[Path, str], Path], str],
    egg: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """An empty lake for the module's tests to write to: each test makes and reads only its own
    tables and schemas, so they pass in any order without a database each."""
    root: Path = tmp_path_factory.mktemp("lake")
    return root, clone(egg, root)


@pytest.fixture
def lake(monkeypatch: pytest.MonkeyPatch, module_lake: tuple[Path, str]) -> None:
    """``module_lake``, chdir'd into with ``PGDATABASE`` naming its catalog."""
    monkeypatch.chdir(module_lake[0])
    monkeypatch.setenv("PGDATABASE", module_lake[1])
