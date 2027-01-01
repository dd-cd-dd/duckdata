"""The steps of a publish that attach a lake, and which of its files this machine holds.

Nothing here talks to Cloudflare. Each step has a connection of its own, so nothing stays attached
from one to the next. Only ``compare`` opens a data file, and only for a table whose files are all
on this machine.
"""

import shutil
import tempfile
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Final, NamedTuple

import duckdb

import duckdata
from duckdata.registry import DuckdataLocator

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

UNPUBLISHED: Final = {
    "lake.raw.house.disbursement_scans.documents": (
        "scans that GPO keeps online, too many files for the room a deployment has left"
    ),
    "lake.raw.house.printed_financial_disclosures.documents": (
        "scans that GPO keeps online, too many files for the room a deployment has left"
    ),
    "lake.raw.senate.financial_disclosures.report_pages": (
        "some pages hold signed links into the Senate's file store: whether to republish them "
        "is not decided"
    ),
}
"""The tables no publish carries, each with the reason. This is the one place to add or remove one.

Such a table stays whole in the lake, where scrapes and builds read it, and is not in the published
catalog at all: a catalog that named it would answer a read with an HTTP error. One the lake does
not have yet may be listed. Its bytes are then only where they were landed and at the source, so
its dataset's pages say where the source serves them. To leave a table out of one publish only, see
``without`` of ``dd_flock.publish``.
"""
SCHEMAS: Final = """
    recursive s(schema_id, name, path) as (
        select schema_id, 'lake.' || schema_name, path
        from __ducklake_metadata_lake.ducklake_schema
        where end_snapshot is null and parent_schema_id is null
        union all
        select c.schema_id, s.name || '.' || c.schema_name, c.path
        from __ducklake_metadata_lake.ducklake_schema c
        join s on c.parent_schema_id = s.schema_id
        where c.end_snapshot is null
    )
"""
"""The common table ``s``: every schema of the lake, its dotted name and its directory."""


class File(NamedTuple):
    """One live file of the lake."""

    table: str
    """``lake.raw.bls.ces.series``."""
    local: Path
    """Where this machine holds it, or would."""
    path: str
    """Its path under the data path, as the catalog spells it: what a request asks for."""
    size: int


def live(con: duckdb.DuckDBPyConnection, *scopes: str) -> list[File]:
    """Every live file of the tables under ``scopes``: ``lake.raw.bls``, a table, or ``lake``.

    A data file is live in the latest snapshot, a delete file while its data file is too: DuckLake
    can leave one open that belongs to a data file no longer in the lake.
    """
    found: list[tuple[str, str, str, int]] = con.execute(
        f"""
        with {SCHEMAS},
        d as (from __ducklake_metadata_lake.ducklake_data_file where end_snapshot is null),
        f as (
            select table_id, path, file_size_bytes from d
            union all
            select x.table_id, x.path, x.file_size_bytes
            from __ducklake_metadata_lake.ducklake_delete_file x
            semi join d using (data_file_id)
            where x.end_snapshot is null
        )
        select s.name || '.' || t.table_name, m.value, s.path || t.path || f.path,
               f.file_size_bytes
        from f
        join __ducklake_metadata_lake.ducklake_table t using (table_id)
        join s using (schema_id)
        join __ducklake_metadata_lake.ducklake_metadata m on m.key = 'data_path'
        where t.end_snapshot is null
          and list_bool_or(list_transform($scopes, lambda x:
              starts_with(s.name || '.' || t.table_name || '.', x || '.')))
        order by all
        """,  # noqa: S608
        {"scopes": list(scopes)},
    ).fetchall()
    return [File(name, Path(root, path), path, size) for name, root, path, size in found]


def unpublished(con: duckdb.DuckDBPyConnection) -> dict[str, str]:
    """The tables of ``UNPUBLISHED`` the lake has, each to its directory under the data path."""
    found: list[tuple[str, str]] = con.execute(
        f"""
        with {SCHEMAS}
        select s.name || '.' || t.table_name as full_name, s.path || t.path
        from __ducklake_metadata_lake.ducklake_table t join s using (schema_id)
        where t.end_snapshot is null and full_name in (select unnest($names))
        """,  # noqa: S608
        {"names": list(UNPUBLISHED)},
    ).fetchall()
    return dict(found)


def missing(files: Iterable[File]) -> list[File]:
    """Those of ``files`` this machine lacks, or holds at another size than the catalog's."""
    return [f for f in files if not f.local.is_file() or f.local.stat().st_size != f.size]


def require(con: duckdb.DuckDBPyConnection, *scopes: str) -> None:
    """``FileNotFoundError`` unless every live file under ``scopes`` is on this machine.

    One line per dataset, with the command that downloads its files, and one per table of
    ``UNPUBLISHED``, which no command downloads. A scope with no file passes.
    """
    lacking: dict[str, list[int]] = {}
    for f in missing(live(con, *scopes)):
        key = f.table if f.table in UNPUBLISHED else f.table.rpartition(".")[0]
        lacking.setdefault(key, []).append(f.size)
    lines: list[str] = []
    for schema, sizes in lacking.items():
        loc = DuckdataLocator(schema)
        lines.append(
            f"{len(sizes)} files ({sum(sizes) / 1e6:,.0f} MB) of {schema} are not on this machine"
        )
        if schema in UNPUBLISHED:
            lines[-1] += ", and no publish carries them: copy them from the machine that has them"
        elif isinstance(loc.dataset, str):  # what no command scrapes, none pulls
            layer = "clean" if loc.layer == "data" else loc.layer
            lines[-1] += f": just pull {layer} {loc.dataset.replace('.', ' ')}"
    if lines:
        raise FileNotFoundError("\n".join(lines))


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
    """Step 1: write ``catalog``, the lake ``local``'s catalog as a DuckDB file, data path ``url``.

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


def prune(catalog: Path, without: Sequence[str] = ()) -> list[str]:
    """Step 2: expire ``catalog`` to its latest snapshot; the paths of its live files.

    Attached: ``pub`` alone (``catalog`` as a DuckLake, written), then ``old`` and ``new``, to write
    the file afresh. No data file is opened, and the lake it was copied from is not touched.

    The tables of ``UNPUBLISHED`` and of ``without`` are dropped from it first, so neither the
    catalog nor the files listed know them. One of ``without`` that is not in the lake is a
    ``duckdb.CatalogException``, as a name misspelt would publish what it was to leave out. What
    DuckDB deletes stays in its file until written over, the least and the greatest value of each
    column of a dropped table among it: hence the fresh file.

    Once expired the catalog names exactly the live data and delete files, so the published lake
    has no time travel. Each is given by its path under the data path; a file elsewhere (an
    absolute path) cannot be served from the data path's URL and is a ``ValueError``.
    """
    with duckdb.connect() as con:
        con.execute("attach ? as pub", [f"ducklake:{catalog}"])
        for name in UNPUBLISHED:
            con.execute(f"drop table if exists pub.{name.removeprefix('lake.')}")
        for name in without:
            if name not in UNPUBLISHED:
                con.execute(f"drop table pub.{name.removeprefix('lake.')}")
        con.execute("call ducklake_expire_snapshots('pub', older_than => now())")
        live: list[tuple[str, bool]] = con.execute(
            """
            select s.path || t.path || f.path,
                   f.path_is_relative and t.path_is_relative and s.path_is_relative
            from (from __ducklake_metadata_pub.ducklake_data_file
                  union all by name from __ducklake_metadata_pub.ducklake_delete_file) f
            join __ducklake_metadata_pub.ducklake_table t using (table_id)
            join __ducklake_metadata_pub.ducklake_schema s using (schema_id)
            where f.end_snapshot is null and t.end_snapshot is null and s.end_snapshot is null
            order by 1
            """
        ).fetchall()
    if not all(relative for _, relative in live):
        raise ValueError("absolute file paths cannot be published")
    # not beside the catalog: every file there is published
    with tempfile.TemporaryDirectory() as aside, duckdb.connect() as con:
        old = shutil.move(catalog, Path(aside, catalog.name))
        con.execute("attach ? as old (read_only)", [str(old)])
        con.execute("attach ? as new", [str(catalog)])
        con.execute("copy from database old to new")
    return [path for path, _ in live]


def compare(remote: str, local: str, without: Sequence[str] = ()) -> bool:
    """Step 6: whether the lake ``remote`` holds the same data as the lake ``local``.

    Attached: ``lake`` (``local``, read-only) and ``remote`` (the published lake, read-only).

    Every table must have the same columns and row count on both sides, which DuckLake answers
    from the two catalogs. A table whose live files are all on this machine must also have the
    same order-independent hash of its rows; one with a file elsewhere is compared on columns and
    count alone, and its line says so. A table with a ``filename`` column is hashed one filename
    at a time, as a single scan of the largest ran out of memory: the slices are the local
    filenames, and the row count catches remote rows under any other. Prints one line per table.

    A table of ``UNPUBLISHED`` or ``without`` must be absent from ``remote``, and is printed as left
    out.
    """
    left_out = {name.removeprefix("lake.") for name in (*UNPUBLISHED, *without)}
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
        absent = Counter(f.table for f in missing(live(con, "lake")))
        for name in sorted({n for rows in tables.values() for n, _ in rows}):
            columns = {db: [c for n, c in rows if n == name] for db, rows in tables.items()}
            if name in left_out:
                ok &= not columns["remote"]
                print(
                    f"DIFF {name}: published, and was to be left out"
                    if columns["remote"]
                    else f"out  {name}: left out"
                )
                continue
            if columns["lake"] != columns["remote"]:  # a table missing on one side is an empty list
                print(f"DIFF {name}: columns local {columns['lake']} remote {columns['remote']}")
                ok = False
                continue
            slices: list[tuple[str, list[str]]] = [("true", [])]
            if elsewhere := absent[f"lake.{name}"]:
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
                + (f" (counts only: {elsewhere} files not local)" if elsewhere else "")
            )
    return ok
