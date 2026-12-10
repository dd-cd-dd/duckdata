"""The worker's two sets of environment variables, and the one step of ``check``."""

import pytest

import duckflow


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both sets, the database one that does not exist."""
    monkeypatch.setenv("DBOS_SYSTEM_DATABASE_URL", "postgresql:///no_lake_here")
    monkeypatch.setenv("DD_DUCKDB_THREADS", "2")


def test_environment_reads_both_sets(env: None) -> None:
    assert duckflow.environment() == (
        {"system_database_url": "postgresql:///no_lake_here"},
        {"duckdb_threads": 2},
    )


@pytest.mark.parametrize("missing", ["DBOS_SYSTEM_DATABASE_URL", "DD_DUCKDB_THREADS"])
def test_the_worker_does_not_start_without_a_variable(
    env: None, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.delenv(missing)
    with pytest.raises(KeyError, match=missing):
        duckflow.work()


def test_select_one_answers_one(env: None) -> None:
    assert duckflow.select_one() == 1
