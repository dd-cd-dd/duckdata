"""The stages of a publish that attach a lake. Nothing here talks to Cloudflare.

Each stage has a connection of its own, so nothing stays attached from one to the next. Only
``compare`` opens a data file, and only for a table whose files are all on this machine.
"""

from collections import Counter
from pathlib import Path
from typing import Final, NamedTuple

import duckdb

import duckdata

INLINED_TYPES: Final = {
    "varchar": "VARCHAR",
    "boolean": "BOOLEAN",
    "int8": "TINYINT",
    "int16": "SMALLINT",
    "int32": "INTEGER",
    "int64": "BIGINT",
    "float64": "DOUBLE",
    "date": "DATE",
    "timestamptz": "TIMESTAMPTZ",
}
"""DuckLake column type to the DuckDB type of its inlined-data column. A type missing here is a
``KeyError`` in ``copy``, never a silent mis-cast."""
STAGER: Final = "dd-flock"
"""The author of every snapshot ``staging.transaction`` commits with files. Its message is the URL
of their preview, its extra info a JSON object of their served paths to asset hashes."""


class Copy(NamedTuple):
    """What ``copy`` read of the local lake beside its catalog, all as of one snapshot."""

    root: Path
    """The local data path, under which a live file's relative path resolves."""
    snapshot: int
    """The latest snapshot: the one the copy publishes."""
    staged: dict[str, str]
    """Every file staged with its snapshot, live or not: its served path to its asset hash."""
    previews: frozenset[str]
    """The URLs of the previews those files were staged at."""


def copy(local: str, catalog: Path, url: str) -> Copy:
    """Stage 1: write ``catalog``, the lake ``local``'s catalog as a DuckDB file, data path ``url``.

    Attached: ``lake`` (``local``, read-only: its catalog tables are ``__ducklake_metadata_lake``),
    then ``fresh`` (``catalog`` as a new DuckLake, detached once it has made the metadata tables),
    then ``cat`` (``catalog`` as a plain DuckDB file, whose tables are filled from ``lake``'s).

    A browser reads only a file over HTTPS, hence a DuckDB file and not the Postgres catalog. A
    Postgres catalog holds an inlined string as BLOB and a date or timestamp as VARCHAR, which
    DuckLake rejects in a DuckDB file, so inlined-data tables are rebuilt with ``INLINED_TYPES``
    (a BLOB decoded as UTF-8: a cast would escape it). No metadata table lists
    ``ducklake_inlined_delete_<table_id>``, so Postgres is asked for them.

    Everything is read in one transaction, which Postgres answers as of its start: a writer that
    commits meanwhile is wholly absent from the copy, never half in it.
    """
    url = url.rstrip("/") + "/"
    catalog.unlink(missing_ok=True)
    catalog.parent.mkdir(parents=True, exist_ok=True)
    meta = "__ducklake_metadata_lake"
    with duckdata.open_lake("read", target=local) as con:
        con.execute("attach ? as fresh (data_path ?)", [f"ducklake:{catalog}", url])
        con.execute("detach fresh")
        con.execute("attach ? as cat", [str(catalog)])
        con.begin()
        copied: list[tuple[str]] = con.execute(
            "select table_name from duckdb_tables() where database_name = 'cat'"
        ).fetchall()
        for (name,) in copied:
            con.execute(f"delete from cat.{name}")  # noqa: S608
            con.execute(f"insert into cat.{name} select * from {meta}.{name}")  # noqa: S608
        con.execute("update cat.ducklake_metadata set value = ? where key = 'data_path'", [url])
        inlined: list[tuple[str, int]] = con.execute(
            f"select table_name, table_id from {meta}.ducklake_inlined_data_tables"  # noqa: S608
        ).fetchall()
        for name, table_id in inlined:
            kinds = dict[str, str](
                con.execute(
                    f"select column_name, any_value(column_type) from {meta}.ducklake_column "  # noqa: S608
                    "where table_id = ? group by 1",
                    [table_id],
                ).fetchall()
            )
            described: list[tuple[str, str]] = con.execute(
                f"select column_name, column_type from (describe {meta}.{name})"  # noqa: S608
            ).fetchall()
            columns = ", ".join(
                column
                if column.startswith("_ducklake")
                else f'cast({"decode" if stored == "BLOB" else ""}("{column}") '
                f'as {INLINED_TYPES[kinds[column]]}) as "{column}"'
                for column, stored in described
            )
            con.execute(f"create table cat.{name} as select {columns} from {meta}.{name}")  # noqa: S608
        deletes: list[tuple[str]] = con.execute(
            "from postgres_query($meta, $$select tablename from pg_tables where schemaname = "
            r"current_schema() and tablename ~ '^ducklake_inlined_delete_\d+$'$$)",
            {"meta": meta},
        ).fetchall()
        for (name,) in deletes:
            con.execute(f"create table cat.{name} as select * from {meta}.{name}")  # noqa: S608
        roots: list[tuple[str]] = con.execute(
            f"select value from {meta}.ducklake_metadata where key = 'data_path'"  # noqa: S608
        ).fetchall()
        latest: list[tuple[int]] = con.execute(
            "select max(snapshot_id) from cat.ducklake_snapshot"
        ).fetchall()
        staged: list[tuple[str, str, str]] = con.execute(
            "select c.commit_message, f.key, f.value->>'$' "
            "from cat.ducklake_snapshot_changes c, json_each(c.commit_extra_info) f "
            "where c.author = ?",
            [STAGER],
        ).fetchall()
        con.commit()
    return Copy(
        Path(roots[0][0]),
        latest[0][0],
        {path: digest for _, path, digest in staged},
        frozenset(preview for preview, _, _ in staged),
    )


def prune(catalog: Path) -> dict[str, int]:
    """Stage 2: expire ``catalog`` to its latest snapshot; its live files, each to its size.

    Attached: ``pub`` alone (``catalog`` as a DuckLake, written). No data file is opened.

    Once expired the catalog names exactly the live data and delete files, so the published lake
    has no time travel. Each is keyed by its path under the data path; a file elsewhere (an
    absolute path) cannot be served from the data path's URL and is a ``ValueError``.
    """
    with duckdb.connect() as con:
        con.execute("attach ? as pub", [f"ducklake:{catalog}"])
        con.execute("call ducklake_expire_snapshots('pub', older_than => now())")
        live: list[tuple[str, int, bool]] = con.execute(
            """
            select s.path || t.path || f.path, f.file_size_bytes,
                   f.path_is_relative and t.path_is_relative and s.path_is_relative
            from (from __ducklake_metadata_pub.ducklake_data_file
                  union all by name from __ducklake_metadata_pub.ducklake_delete_file) f
            join __ducklake_metadata_pub.ducklake_table t using (table_id)
            join __ducklake_metadata_pub.ducklake_schema s using (schema_id)
            where f.end_snapshot is null and t.end_snapshot is null and s.end_snapshot is null
            order by 1
            """
        ).fetchall()
    if not all(relative for _, _, relative in live):
        raise ValueError("absolute file paths cannot be published")
    return {path: size for path, size, _ in live}


def compare(remote: str, local: str) -> bool:
    """Stage 6: whether the lake ``remote`` holds the same data as the lake ``local``.

    Attached: ``lake`` (``local``, read-only) and ``remote`` (the published lake, read-only).

    Every table must have the same columns and row count on both sides, which DuckLake answers
    from the two catalogs. A table whose live files are all on this machine must also have the
    same order-independent hash of its rows; one with a file elsewhere is compared on columns and
    count alone, and its line says so. A table with a ``filename`` column is hashed one filename
    at a time, as a single scan of the largest ran out of memory: the slices are the local
    filenames, and the row count catches remote rows under any other. Prints one line per table.
    """
    ok = True
    with duckdata.open_lake("read", target=local) as con:
        con.execute("set threads = 4; set memory_limit = '4GB'")
        con.execute("attach ? as remote (read_only)", [remote])
        listing = """
            with recursive s(oid, path) as (
                select oid, schema_name from duckdb_schemas()
                where database_name = $db and parent_schema_oid is null
                union all
                select c.oid, s.path || '.' || c.schema_name
                from duckdb_schemas() c join s on c.parent_schema_oid = s.oid
                where c.database_name = $db
            )
            select s.path || '.' || t.table_name,
                   (select string_agg(column_name || ' ' || data_type, ', ' order by column_index)
                    from duckdb_columns() k where k.table_oid = t.table_oid)
            from s join duckdb_tables() t on t.schema_oid = s.oid and t.database_name = $db
            order by 1
        """
        tables: dict[str, list[tuple[str, str]]] = {
            db: con.execute(listing, {"db": db}).fetchall() for db in ("lake", "remote")
        }
        files: list[tuple[str, str, str]] = con.execute(
            """
            with recursive s(schema_id, name, path) as (
                select schema_id, schema_name, path from __ducklake_metadata_lake.ducklake_schema
                where end_snapshot is null and parent_schema_id is null
                union all
                select c.schema_id, s.name || '.' || c.schema_name, c.path
                from __ducklake_metadata_lake.ducklake_schema c
                join s on c.parent_schema_id = s.schema_id
                where c.end_snapshot is null
            )
            select s.name || '.' || t.table_name, m.value, s.path || t.path || f.path
            from (from __ducklake_metadata_lake.ducklake_data_file
                  union all by name from __ducklake_metadata_lake.ducklake_delete_file) f
            join __ducklake_metadata_lake.ducklake_table t using (table_id)
            join s using (schema_id)
            join __ducklake_metadata_lake.ducklake_metadata m on m.key = 'data_path'
            where f.end_snapshot is null and t.end_snapshot is null
            """
        ).fetchall()
        absent = Counter(name for name, root, path in files if not (Path(root) / path).is_file())
        for name in sorted({n for rows in tables.values() for n, _ in rows}):
            columns = {db: [c for n, c in rows if n == name] for db, rows in tables.items()}
            if columns["lake"] != columns["remote"]:  # a table missing on one side is an empty list
                print(f"DIFF {name}: columns local {columns['lake']} remote {columns['remote']}")
                ok = False
                continue
            slices: list[tuple[str, list[str]]] = [("true", [])]
            if absent[name]:
                slices = []
            elif any(c.startswith("filename ") for c in columns["lake"][0].split(", ")):
                parts: list[tuple[str]] = con.execute(
                    f"select distinct filename from lake.{name} where filename is not null"  # noqa: S608
                ).fetchall()
                slices = [("filename is null", []), *(("filename = ?", [p]) for (p,) in parts)]
            sums: dict[str, tuple[int, int, int]] = {}
            for db in ("lake", "remote"):
                found: list[tuple[int, int]] = [
                    con.execute(
                        f"select count(*), coalesce(sum(hash(t)::hugeint), 0) from {db}.{name} t "  # noqa: S608
                        f"where {where}",
                        params,
                    ).fetchall()[0]
                    for where, params in slices
                ]
                total: list[tuple[int]] = con.execute(
                    f"select count(*) from {db}.{name}"  # noqa: S608
                ).fetchall()
                sums[db] = (total[0][0], sum(n for n, _ in found), sum(h for _, h in found))
            same = sums["lake"] == sums["remote"]
            ok &= same
            print(
                f"{'ok  ' if same else 'DIFF'} {name} "
                f"local {sums['lake'][0]} remote {sums['remote'][0]}"
                + (f" (counts only: {absent[name]} files not local)" if absent[name] else "")
            )
    return ok
