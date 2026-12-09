"""A throwaway incubator package on disk (plain DuckDB lake, tiny git repo), a log sink, and the
repo's own migrated lake (the root conftest's ``hatched``) to read."""

import secrets
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from loguru import logger

LAKE_INIT: str = '''"""Test incubator: a plain DuckDB file as the lake."""


def lake_database() -> str:
    return "duckdata/lake.duckdb"


def migration_storage() -> tuple[str, str]:
    return ("duckdata/incubator.duckdb", "incubator")
'''
LAKE_EGG: str = "ATTACH IF NOT EXISTS 'duckdata/lake.duckdb' AS lake;\n"


def run_git(directory: Path, *args: str) -> str:
    """Run git in ``directory`` and return its stdout."""
    done: subprocess.CompletedProcess[str] = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=directory,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


@pytest.fixture
def sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fresh incubator package ``tmp_path/inc_<hex>/`` with one commit, the cwd its parent.

    The schema (``incubator``) equals the storage file's catalog name on purpose: every test is a
    regression for the ambiguous-reference bug. Tests drop SQL files in; ``.name`` is the module.
    """
    package: Path = tmp_path / f"inc_{secrets.token_hex(4)}"
    package.mkdir()
    (package / "__init__.py").write_text(LAKE_INIT, encoding="utf-8")
    (package / "egg.sql").write_text(LAKE_EGG, encoding="utf-8")
    run_git(package, "init", "-q")
    run_git(package, "commit", "-q", "--allow-empty", "-m", "seed")
    monkeypatch.chdir(tmp_path)
    # a private sys.path: load_incubator must put the cwd on it itself, as for the console script
    monkeypatch.setattr(sys, "path", [*sys.path])
    return package


@pytest.fixture
def migrated(monkeypatch: pytest.MonkeyPatch, hatched: tuple[Path, str]) -> None:
    """The session's migrated repo lake itself, not a copy, chdir'd into with ``PGDATABASE`` naming
    its catalog: for a test that writes nothing to it, as a write would reach every later clone.
    Read it through ``open_lake()``, whose ``read_only`` attach makes a write raise; the one
    writable use, ``run`` with nothing pending, is checked to write no snapshot."""
    monkeypatch.chdir(hatched[0])
    monkeypatch.setenv("PGDATABASE", hatched[1])


@pytest.fixture
def logs() -> Iterator[list[str]]:
    """Every loguru message emitted during the test (the default sink is invisible to capsys)."""
    lines: list[str] = []
    sink: int = logger.add(lambda m: lines.append(str(m).rstrip("\n")), format="{message}")
    yield lines
    logger.remove(sink)
