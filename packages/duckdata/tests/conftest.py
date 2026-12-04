"""A real lake in ``tmp_path``, hatched by the repo's ``egg.sql`` exactly as ``incubate init``
would, in a Postgres database of its own (``catalog``) and chdir'd into so ``duckdata.LAKE``
resolves to it."""

from pathlib import Path
from typing import Final

import duckdb
import pytest

INCUBATOR: Final = Path(__file__).resolve().parents[3] / "incubator"


@pytest.fixture
def lake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, catalog: str) -> Path:
    """Hatch the lake in ``tmp_path`` with one table, ``lake.main.t``: ``x`` = 1. Returns its
    ``duckdata`` directory."""
    (tmp_path / "duckdata").mkdir()
    monkeypatch.chdir(tmp_path)
    with duckdb.connect() as con:
        con.execute((INCUBATOR / "egg.sql").read_text(encoding="utf-8"))
        con.execute("create table lake.main.t as select 1::integer as x")
    return tmp_path / "duckdata"
