"""dd_flock: put the duckdata lake on the web, and check that the copy there matches.

``build`` writes a DuckDB-file catalog whose data path is a URL, and stages the lake's live data
files beside it, so the output directory is exactly what gets deployed. ``verify`` compares a local
and a remote lake table by table.
"""

import contextlib
import os
from pathlib import Path
from typing import Final

import cyclopts
import duckdb

import duckdata

app = cyclopts.App(
    name="dd-flock",
    help="Publish the duckdata lake over HTTPS and verify the copy against the local one.",
)

PAGES_ASSET_LIMIT: Final = 25 * 1024 * 1024
"""Cloudflare Pages refuses a deployment holding any file over 25 MiB."""

UNPUBLISHED: Final = ("raw.fanniemae", "data.fanniemae")
"""Fannie Mae's dataset terms forbid distribution to third parties without its written consent:
these schemas stay in the local lake. ``build`` drops them from the published catalog before it
expires snapshots, so none of their files is staged, and ``verify`` skips them on both sides."""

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
"""DuckLake column type to the DuckDB type of its inlined-data column. A Postgres catalog stores
an inlined string as BLOB and a date or timestamp as VARCHAR, and DuckLake rejects that in a
DuckDB-file catalog, so the columns are cast back (a BLOB decoded as UTF-8: a cast would escape
it). A type missing here is a ``KeyError``, never a silent mis-cast."""


@app.command
def build(url: str, out: Path = Path("apps/lake-site"), local: str = duckdata.LAKE) -> None:
    """Write ``out/catalog.duckdb`` with data path ``url`` and link the live files beside it.

    The published catalog is a DuckDB file, not the Postgres one: a browser reads only a file
    over HTTPS. It keeps only the latest snapshot, so it names exactly the live data and delete
    files, which are hardlinked into ``out/duckdata/`` at their paths under the lake's data path
    (no extra disk, but ``out`` must be on the lake's filesystem): pass ``url`` as
    ``<site>/duckdata/``. Links from an earlier build that are no longer live are removed. A local
    directory also works as ``url``, which lets ``verify`` check a build without a server.

    Parameters
    ----------
    url
        Where the data files are served from, e.g. ``https://lake.mallard.fish/duckdata/``.
    out
        The directory to deploy: by default ``apps/lake-site``, the lake's Pages deploy directory.
    local
        The lake to publish.

    Raises
    ------
    ValueError
        The lake holds an absolute file path, or a live file is over the Pages asset limit (lower
        ``target_file_size`` and rewrite the table).
    KeyError
        An inlined column has a type missing from ``INLINED_TYPES``.
    """
    url = url.rstrip("/") + "/"
    catalog = out / "catalog.duckdb"
    catalog.unlink(missing_ok=True)
    catalog.parent.mkdir(parents=True, exist_ok=True)
    meta = "__ducklake_metadata_lake"
    with duckdata.open_lake("read", target=local) as con:
        # A fresh DuckDB-file DuckLake gives the exact metadata DDL; fill it from the local one.
        con.execute("attach ? as fresh (data_path ?)", [f"ducklake:{catalog}", url])
        con.execute("detach fresh")
        con.execute("attach ? as cat", [str(catalog)])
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
        tids: list[tuple[int]] = con.execute(
            f"select distinct table_id from {meta}.ducklake_table"  # noqa: S608
        ).fetchall()
        for (table_id,) in tids:  # deletes of inlined rows live in tables the catalog never lists
            with contextlib.suppress(duckdb.CatalogException):
                name = f"ducklake_inlined_delete_{table_id}"
                con.execute(f"create table cat.{name} as select * from {meta}.{name}")  # noqa: S608
        roots: list[tuple[str]] = con.execute(
            f"select value from {meta}.ducklake_metadata where key = 'data_path'"  # noqa: S608
        ).fetchall()
        con.execute("detach cat")
        con.execute("attach ? as pub", [f"ducklake:{catalog}"])
        for schema in UNPUBLISHED:
            con.execute(f"drop schema if exists pub.{schema} cascade")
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
            """
        ).fetchall()
    if not all(relative for _, _, relative in live):
        raise ValueError("absolute file paths cannot be published")
    oversized = [path for path, size, _ in live if size > PAGES_ASSET_LIMIT]
    if oversized:
        raise ValueError(
            f"{len(oversized)} live files exceed the Pages limit of {PAGES_ASSET_LIMIT} bytes, "
            f"e.g. {oversized[0]}: lower target_file_size and rewrite the table"
        )
    keep = {path for path, _, _ in live}
    stage = out / "duckdata"
    for path in keep:
        if not (stage / path).exists():  # parquet names are unique, so an existing link is current
            (stage / path).parent.mkdir(parents=True, exist_ok=True)
            os.link(Path(roots[0][0]) / path, stage / path)
    for staged in [
        f for f in stage.rglob("*") if f.is_file() and f.relative_to(stage).as_posix() not in keep
    ]:
        staged.unlink()
    print(f"{catalog}: {len(keep)} files, data path {url}")


@app.command
def verify(remote: str, local: str = duckdata.LAKE) -> bool:
    """Check that the remote lake holds the same data as the local one.

    Every table must exist on both sides with the same columns, row count and order-independent
    hash of its rows, but those under ``UNPUBLISHED``, which are never published. Snapshots are not
    compared: the published lake keeps only the latest.
    Prints one line per table, and the process exits non-zero unless every table matches.

    Parameters
    ----------
    remote
        The published lake to attach, e.g. ``ducklake:https://lake.mallard.fish/catalog.duckdb``.
    local
        The lake to compare it against.

    Returns
    -------
    bool
        Whether the two lakes match.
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
        local_only = tuple(f"{schema}." for schema in UNPUBLISHED)
        for name in sorted(
            {n for rows in tables.values() for n, _ in rows if not n.startswith(local_only)}
        ):
            columns = {db: [c for n, c in rows if n == name] for db, rows in tables.items()}
            if columns["lake"] != columns["remote"]:  # a table missing on one side is an empty list
                print(f"DIFF {name}: columns local {columns['lake']} remote {columns['remote']}")
                ok = False
                continue
            # One scan of a huge table ran out of memory while Pages served whole files (before the
            # zone Cache Rule gave Range): a table with a ``filename`` column is hashed one filename
            # at a time.
            # The slices are the local filenames; the whole-table count (DuckLake answers it from
            # metadata, nothing downloaded) catches remote rows under any other filename.
            slices: list[tuple[str, list[str]]] = [("true", [])]
            if any(c.startswith("filename ") for c in columns["lake"][0].split(", ")):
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
            )
    return ok
