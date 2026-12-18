"""A real lake: a clone of the repo's egg, hatched by ``incubate init`` once a session (the root
conftest's ``egg``), in a Postgres database of its own and chdir'd into so ``duckdata.LAKE``
resolves to it."""

from collections.abc import Callable
from pathlib import Path

import pytest


@pytest.fixture
def lake(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    egg: tuple[Path, str],
) -> None:
    """An empty lake of the test's own, chdir'd into with ``PGDATABASE`` naming its catalog."""
    monkeypatch.setenv("PGDATABASE", clone(egg, tmp_path))
    monkeypatch.chdir(tmp_path)
