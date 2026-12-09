"""The repo's migrations (``incubator/V*.sql``) declare every table as the code that writes it
writes it, and say why each data table and column is there.

The raw sinks of QCEW (V5), HMDA (V6) and FRED (V15, V16) insert ``by name`` into declared tables,
which casts silently and leaves an undeclared column out; each ``dd_clean`` build checks its table
against its own schema at write time, but only here against ``NOT NULL``. All read the session's
one migrated lake (``migrated``) through ``open_lake()``; these tests, not ``incubate`` itself,
import the packages whose schemas the migrations must match.
"""

from pathlib import Path

import polars as pl
import pytest

from dd_clean import fred
from dd_clean._polars import verified
from dd_clean.bls import (
    CES_NULLABLE,
    CES_TABLES,
    OEWS_MEASURES,
    OEWS_SERIES,
    OEWS_TABLES,
    QCEW_MEASURES,
    QCEW_TABLES,
    SAE_NULLABLE,
    SAE_TABLES,
)
from dd_clean.ffiec import hmda as clean_hmda
from dd_scrape._lineage import LINEAGE_SCHEMA
from dd_scrape.bls import qcew
from dd_scrape.ffiec import hmda
from dd_scrape.fred import catalog, series
from duckdata import LAKE, open_lake, table, tables
from incubate import load_incubator


@pytest.mark.usefixtures("migrated")
def test_each_declared_raw_table_is_what_its_sink_writes() -> None:
    """Names, order and dtypes; ``not null`` everywhere but the columns a source leaves empty; and
    the lake's only partitioning is each QCEW and HMDA table's by ``filename`` (identity), as a
    file's sink replaces its own partition."""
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
    leaves: list[str] = [
        *(n.removeprefix("qcew.") for n in qcew.QCEW_SCHEMAS),
        *("qtrly_singlefile", "annual_singlefile", "lar", "ts"),
    ]
    with open_lake() as con:
        for name, schema, nullable in declared:
            assert pl.DataFrame(con.sql(f"from {name} limit 0")).schema == schema, name
            assert {
                column
                for column, null in con.sql(
                    f'select column_name, "null" from (describe {name})'  # noqa: S608
                ).fetchall()
                if null == "YES"
            } == nullable & set(schema), name
        partitions: list[tuple[object, ...]] = con.sql(
            "select t.table_name, c.column_name, pc.transform "
            "from __ducklake_metadata_lake.ducklake_partition_column pc "
            "join __ducklake_metadata_lake.ducklake_partition_info pi using (partition_id) "
            "join __ducklake_metadata_lake.ducklake_table t on t.table_id = pc.table_id "
            "join __ducklake_metadata_lake.ducklake_column c "
            "on c.table_id = pc.table_id and c.column_id = pc.column_id "
            "where pi.end_snapshot is null and t.end_snapshot is null"
        ).fetchall()
    assert sorted(partitions) == sorted((t, "filename", "identity") for t in leaves)


_FRED_METADATA: list[tuple[str, pl.Schema, frozenset[str]]] = [
    (
        table("data", "fred.series", name),
        pl.Schema({**columns, **LINEAGE_SCHEMA}),
        frozenset(nullable),
    )
    for name, columns, nullable in (
        (
            "_series",
            {
                "series_id": pl.String,
                "title": pl.String,
                "units": pl.String,
                "units_short": pl.String,
                "frequency": pl.String,
                "frequency_short": pl.String,
                "seasonal_adjustment": pl.String,
                "seasonal_adjustment_short": pl.String,
                "observation_start": pl.Date,
                "observation_end": pl.Date,
                "first_date": pl.Date,
                "last_date": pl.Date,
                "latest_values": pl.Int64,
                "publications": pl.Int64,
                "last_publication": pl.Date,
                "publication_periodicity": pl.String,
                "last_updated": pl.Datetime("us", "UTC"),
                "popularity": pl.Int64,
                "group_popularity": pl.Int64,
                "notes": pl.String,
                "dd_tags": pl.List(pl.String),
                "as_at_basis": pl.String,
            },
            {"last_publication", "notes"},
        ),
        (
            "_releases",
            {
                "series_id": pl.String,
                "realtime_start": pl.Date,
                "realtime_end": pl.Date,
                "current": pl.Boolean,
                "release_id": pl.Int64,
                "release_name": pl.String,
                "release_link": pl.String,
                "release_notes": pl.String,
            },
            {"realtime_start", "realtime_end", "release_link", "release_notes"},
        ),
        (
            "_categories",
            {
                "series_id": pl.String,
                "id": pl.Int64,
                "major": pl.String,
                "minor": pl.String,
                **{f"detail_{n}": pl.String for n in range(1, 8)},
            },
            {"minor", *(f"detail_{n}" for n in range(1, 8))},
        ),
        (
            "_sources",
            {
                "series_id": pl.String,
                "source_id": pl.Int64,
                "source_name": pl.String,
                "source_link": pl.String,
            },
            {"source_link"},
        ),
        ("_fred_tags", {"series_id": pl.String, "group_id": pl.String, "name": pl.String}, set()),
    )
]
"""The FRED metadata tables V19 declares, which no build writes yet: as each gets its build, its
entry becomes ``(fred.<TABLE>.name, fred.<TABLE>.schema, fred.<TABLE>_NULLABLE)``."""


@pytest.mark.usefixtures("migrated")
def test_the_migrations_declare_every_data_table_as_its_build_writes_it() -> None:
    """Each table with its build's schema, order included, NOT NULL on all but the columns where
    null means "the source published no number"; no table a build does not write (V7's are
    gone)."""
    built: list[tuple[str, pl.Schema, frozenset[str]]] = [
        *((t.name, t.schema, frozenset(OEWS_MEASURES)) for t in OEWS_TABLES.values()),
        (OEWS_SERIES.name, OEWS_SERIES.schema, frozenset({"value"})),
        *((t.name, t.schema, CES_NULLABLE[name]) for name, t in CES_TABLES.items()),
        *((t.name, t.schema, SAE_NULLABLE) for t in SAE_TABLES.values()),
        *(
            (t.name, t.schema, frozenset(() if t.geography == "csa" else QCEW_MEASURES[t.grain]))
            for t in QCEW_TABLES.values()
        ),
        (fred.OBSERVATIONS.name, fred.OBSERVATIONS.schema, frozenset({"value"})),
        *_FRED_METADATA,
        *((t.name, t.schema, t.nullable) for t in clean_hmda.TABLES.values()),
    ]
    with open_lake() as con:
        for dataset in (
            "bls.oews",
            "bls.ces",
            "bls.sae",
            "bls.qcew",
            "ffiec.hmda",
            "fred.series",
        ):
            assert tables(con, "data", dataset) == sorted(
                leaf
                for name, _, _ in built
                for parent, _, leaf in [name.rpartition(".")]
                if parent == f"lake.data.{dataset}"
            )
        for name, schema, nullable in built:
            verified(con, name, schema)
            # describe of the full path: raw.bls.oews has a `series` too
            assert con.sql(
                f"select column_name, \"null\" = 'YES' from (describe {name})"  # noqa: S608
            ).fetchall() == [(c, c in nullable) for c in schema], name
        # V19 and V22 turned inlining off for their schema before the creates: no inlined table
        # behind a FRED metadata table or any HMDA table, whose list columns dd_flock could not
        # publish from one; observations, older than V19, keeps its own
        inlined: list[tuple[object, ...]] = con.sql(
            "select distinct t.table_name from __ducklake_metadata_lake.ducklake_table t "
            "join __ducklake_metadata_lake.ducklake_inlined_data_tables i using (table_id) "
            "where t.end_snapshot is null and t.schema_id in (select schema_id from "
            "__ducklake_metadata_lake.ducklake_table where table_name in ('_series', 'loans') and "
            "end_snapshot is null)"
        ).fetchall()
    assert inlined == [("observations",)]


@pytest.mark.usefixtures("migrated")
def test_every_data_table_and_column_says_why_it_is_there() -> None:
    """``comment on table`` (V21's layout: a summary of at most 60 characters, a blank line, then
    one to five lines) and ``comment on column`` (1 to 80 characters) on every table of
    ``lake.data``, so each says why it exists. The schema path is walked by oid, as
    ``duckdata.tables`` does: ``raw.fred.series`` and ``data.fred.series`` share a leaf name."""
    with open_lake() as con:
        found: list[tuple[object, ...]] = con.sql(
            """
            with recursive s(oid, path) as (
                select oid, schema_name from duckdb_schemas()
                where database_name = 'lake' and parent_schema_oid is null
                union all
                select c.oid, s.path || '.' || c.schema_name
                from duckdb_schemas() c join s on c.parent_schema_oid = s.oid
                where c.database_name = 'lake'
            )
            select s.path || '.' || t.table_name, t.comment, c.column_name, c.comment
            from s
            join duckdb_tables() t on t.schema_oid = s.oid and t.database_name = 'lake'
            join duckdb_columns() c on c.table_oid = t.table_oid
            where s.path like 'data.%'
            order by all
            """
        ).fetchall()
    assert {name for name, *_ in found} >= {
        t.name.removeprefix("lake.") for t in clean_hmda.TABLES.values()
    }
    for name, about, column, why in found:
        match about:
            case str():
                summary, blank, *body = about.split("\n")
                assert 0 < len(summary) <= 60, (name, summary)
                assert blank == "", name
                assert 0 < len(body) <= 5, (name, body)
            case _:
                raise AssertionError(f"{name} has no comment on table")
        assert isinstance(why, str), (name, column)
        assert 0 < len(why) <= 80, (name, column, why)


def test_lake_is_a_copy_of_the_incubators_lake_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """``duckdata.LAKE`` is a copy of ``incubator.lake_database()``: incubate does not depend on
    duckdata."""
    monkeypatch.syspath_prepend(repo := Path(__file__).resolve().parents[3])
    monkeypatch.chdir(repo)
    assert load_incubator().lake() == LAKE
