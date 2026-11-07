"""A throwaway incubator package on disk (plain DuckDB lake, tiny git repo) and a log sink."""

import contextlib
import secrets
import subprocess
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
    """A fresh incubator package ``tmp_path/inc_<hex>/`` with one commit; cwd and sys.path set.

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
    monkeypatch.syspath_prepend(str(tmp_path))
    return package


@pytest.fixture
def logs() -> Iterator[list[str]]:
    """Every loguru message emitted during the test (the default sink is invisible to capsys).

    The CLI launcher (``app.meta``) resets loguru and logs to ``sys.stderr``: read those lines with
    ``capsys`` instead, and the sink may already be gone at teardown.
    """
    lines: list[str] = []
    sink: int = logger.add(lambda m: lines.append(str(m).rstrip("\n")), format="{message}")
    yield lines
    with contextlib.suppress(ValueError):
        logger.remove(sink)
