"""The incubator's migrations declare every table a sink inserts into exactly as the sink writes it.

The sinks of QCEW (V5), HMDA (V6) and FRED (V15, V16) insert ``by name`` into declared tables, which
casts silently and leaves an undeclared column out: the names, order and types read back here, and
``not null`` everywhere but the columns a source leaves empty.
"""

from collections.abc import Callable
from pathlib import Path

import polars as pl
import pytest

from dd_scrape._lineage import LINEAGE_SCHEMA
from dd_scrape.bls import qcew
from dd_scrape.ffiec import hmda
from dd_scrape.fred import catalog, series
from duckdata import LAKE, table
from incubate import load_incubator

type Lake = Callable[[str], pl.DataFrame]


def test_each_declared_table_is_what_its_sink_writes(lake: Lake) -> None:
    declared: list[tuple[str, pl.Schema, set[str]]] = [
        *(
            (
                qcew.qcew_table(n),
                pl.Schema({**qcew.file_schema(n), **LINEAGE_SCHEMA}),
                {"disclosure_code", "lq_disclosure_code", "oty_disclosure_code"},
            )
            for n in (
                "qcew.1990_qtrly_singlefile",
                "qcew.2026_annual_singlefile",
                *qcew.QCEW_SCHEMAS,
            )
        ),
        *((table("raw", "ffiec.hmda", k), s, set[str]()) for k, s in hmda.SCHEMAS.items()),
        *(
            (table("raw", "fred.catalog", t), s.columns, {"link", "notes"})
            for t, s in catalog.SWEEPS.items()
        ),
        *(
            (table("raw", "fred.series", t), s, {"realtime_start", "realtime_end", "link", "notes"})
            for t, s in series.COLUMNS.items()
        ),
    ]
    for name, schema, nullable in declared:
        assert lake(f"from {name} limit 0").schema == schema, name
        assert set(lake(f"describe {name}").filter(pl.col("null") == "YES")["column_name"]) == (
            nullable & set(schema)
        ), name
    # a file's sink replaces its own filename partition
    leaves: list[str] = [
        *(n.removeprefix("qcew.") for n in qcew.QCEW_SCHEMAS),
        *("qtrly_singlefile", "annual_singlefile", "lar", "ts"),
    ]
    assert sorted(
        lake(
            "select t.table_name, c.column_name, pc.transform "  # noqa: S608
            "from __ducklake_metadata_lake.ducklake_partition_column pc "
            "join __ducklake_metadata_lake.ducklake_partition_info pi using (partition_id) "
            "join __ducklake_metadata_lake.ducklake_table t on t.table_id = pc.table_id "
            "join __ducklake_metadata_lake.ducklake_column c "
            "on c.table_id = pc.table_id and c.column_id = pc.column_id "
            "where pi.end_snapshot is null and t.end_snapshot is null "
            f"and t.table_name in ({', '.join(f"'{t}'" for t in leaves)})"
        ).rows()
    ) == sorted((t, "filename", "identity") for t in leaves)


def test_lake_is_a_copy_of_the_incubators_lake_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """``duckdata.LAKE`` is a copy of ``incubator.lake_database()``: incubate does not depend on
    duckdata."""
    monkeypatch.syspath_prepend(repo := Path(__file__).resolve().parents[3])
    monkeypatch.chdir(repo)
    assert load_incubator().lake() == LAKE
