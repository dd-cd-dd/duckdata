"""dd_flock: put the duckdata lake on the web, and check that the copy there matches.

The lake is one Cloudflare Pages project (``duckdata-lake``), and a Pages deployment is a full
manifest: every path it serves, to the hash of that file in the project's asset store. Cloudflare's
API never hands an old manifest back, so each publish also serves its data entries as
``/manifest.json``, and the next publish takes a published file's hash from there rather than from
the file. Parquet names are unique and a file never changes, so a hash once known stays right, and
only the files written since the last publish need be local: a machine holding part of the lake,
or none of it but a new table, publishes as well as the one holding all of it.

``build`` stages the whole lake for wrangler (``just publish-lake``). ``append`` uploads the live
files the asset store lacks, from those that are local, and deploys nothing; ``catalog`` deploys a
new catalog once every file it names is in the asset store. ``verify`` compares a local and a
remote lake table by table.
"""

import base64
import contextlib
import json
import math
import mimetypes
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Final, NamedTuple

import blake3
import cyclopts
import duckdb
import niquests

import duckdata

app = cyclopts.App(
    name="dd-flock",
    help="Publish the duckdata lake over HTTPS and verify the copy against the local one.",
)

PAGES_ASSET_LIMIT: Final = 25 * 1024 * 1024
"""Cloudflare Pages refuses a deployment holding any file over 25 MiB."""

DATA_URL: Final = "https://lake.mallard.fish/duckdata/"
"""The production data path: the published catalog's ``data_path``."""
PUBLISHED: Final = "https://lake.mallard.fish/manifest.json"
"""The production manifest: each published data file, ``/duckdata/<path>``, to its asset hash."""
PROJECT: Final = "duckdata-lake"
"""The lake's Pages project. Its production branch is ``main``; any other branch is a preview at
``https://<branch>.duckdata-lake.pages.dev``, sharing production's asset store."""
API: Final = "https://api.cloudflare.com/client/v4"
SESSION: Final = niquests.Session(timeout=300)
BUCKET_BYTES: Final = 40 * 1024 * 1024
"""At most this many bytes of files (before base64) in one ``/pages/assets/upload``, as wrangler."""
TOKEN_S: Final = 20 * 60
"""An upload token lasts 30 minutes: one older than this is replaced before the next request."""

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


type Json = dict[str, Json] | list[Json] | str | int | float | bool | None
"""A parsed JSON value, which ``match`` takes apart."""


class Plan(NamedTuple):
    """One publish: what the deployment serves, and which of it this machine holds."""

    manifest: dict[str, str]
    """Every served path (``/catalog.duckdb``, ``/duckdata/<path>``) to its asset hash."""
    files: dict[str, Path]
    """The served paths hashed here, each to its local file: all this machine can upload. Every
    other data path's hash was borrowed from the previous manifest, its file never read."""
    root: Path
    """The lake's data path: a live file's relative path resolves locally under it."""


def asset_hash(path: Path) -> str:
    """``path``'s Pages asset hash, as wrangler's ``createFileHasher`` computes it.

    BLAKE3 of the file's base64 then its extension without the dot, the first 32 hex digits.
    """
    content = base64.b64encode(path.read_bytes()) + path.suffix.removeprefix(".").encode()
    return blake3.blake3(content, max_threads=blake3.blake3.AUTO).hexdigest()[:32]


def published(previous: str) -> dict[str, str]:
    """The manifest at ``previous``: each published data file, ``/duckdata/<path>``, to its hash.

    Parameters
    ----------
    previous
        An ``http(s)://`` URL, where a 404 is an empty manifest (nothing published yet), or a local
        path, where no file is an empty manifest.

    Returns
    -------
    dict[str, str]
        The served paths and their asset hashes.

    Raises
    ------
    ValueError
        ``previous`` is not a JSON object of strings.
    """
    if previous.startswith(("https://", "http://")):
        resp: niquests.Response = SESSION.get(previous)
        raw = b"{}" if resp.status_code == 404 else resp.raise_for_status().content
    else:
        raw = Path(previous).read_bytes() if Path(previous).is_file() else b"{}"
    match json.loads(raw or b"null"):
        case dict() as entries if all(
            isinstance(k, str) and isinstance(v, str) for k, v in entries.items()
        ):
            return {str(k): str(v) for k, v in entries.items()}
        case _:
            raise ValueError(f"{previous} is not a JSON object of path to hash")


def plan(url: str, out: Path, local: str, previous: str) -> Plan:
    """Write ``out/catalog.duckdb``, data path ``url``, and ``out/manifest.json``; hash them all.

    The published catalog is a DuckDB file, not the Postgres one: a browser reads only a file over
    HTTPS. It keeps only the latest snapshot, so it names exactly the live data and delete files.
    Each one's hash is ``previous``'s when it lists the file, else the local file's: a file in
    neither is a ``ValueError``. ``manifest.json`` maps each of them, as ``/duckdata/<path>``, to
    its hash. Every regular file directly in ``out`` but ``_headers`` (``catalog.duckdb``,
    ``manifest.json``, a ``404.html``) is served at ``/<name>``, as wrangler would serve it;
    ``_headers`` goes with the deployment, not into the asset store.

    Parameters
    ----------
    url
        Where the data files are served from, e.g. ``https://lake.mallard.fish/duckdata/``. A local
        directory works too, which lets ``verify`` check a build without a server.
    out
        The directory to write into.
    local
        The lake to publish.
    previous
        The manifest of the lake as published (``published``).

    Returns
    -------
    Plan
        The deployment's manifest, and the local files behind the hashes computed here.

    Raises
    ------
    ValueError
        The lake holds an absolute file path, a live file is over the Pages asset limit (lower
        ``target_file_size`` and rewrite the table), a live file is neither in ``previous`` nor
        local, or ``previous`` is not a JSON object of strings.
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
    oversized = [path for path, size, _ in live if size > PAGES_ASSET_LIMIT]
    if oversized:
        raise ValueError(
            f"{len(oversized)} live files exceed the Pages limit of {PAGES_ASSET_LIMIT} bytes, "
            f"e.g. {oversized[0]}: lower target_file_size and rewrite the table"
        )
    known = published(previous)
    root = Path(roots[0][0])
    served = {f"/duckdata/{path}": root / path for path, _, _ in live}
    absent = [k for k, f in served.items() if k not in known and not f.is_file()]
    if absent:
        raise ValueError(
            f"{len(absent)} live files are neither in {previous} nor local, e.g. {absent[0]}: "
            "publish from a machine holding them, or name a manifest that lists them"
        )
    files = {k: f for k, f in served.items() if k not in known}
    with ThreadPoolExecutor(8) as pool:
        hashed = dict(zip(files, pool.map(asset_hash, files.values()), strict=True))
    manifest = {k: known[k] if k in known else hashed[k] for k in served}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=0) + "\n")
    site = {f"/{f.name}": f for f in sorted(out.iterdir()) if f.is_file() and f.name != "_headers"}
    return Plan(manifest | {k: asset_hash(f) for k, f in site.items()}, files | site, root)


def cloudflare(resp: niquests.Response) -> Json:
    """The ``result`` of a Cloudflare API answer; a ``RuntimeError`` naming its errors otherwise."""
    match json.loads(resp.content or b"null"):
        case {"success": True, "result": result}:
            return result
        case {"errors": list(errors)}:
            raise RuntimeError(f"{resp.url}: HTTP {resp.status_code}, errors {errors}")
        case _:
            raise RuntimeError(f"{resp.url}: HTTP {resp.status_code}, not a Cloudflare answer")


def mint(project: str) -> str:
    """A fresh upload token (a JWT, 30 minutes) for ``project``'s asset store.

    Minted with the ``CLOUDFLARE_API_TOKEN`` and ``CLOUDFLARE_ACCOUNT_ID`` of the environment.
    """
    match cloudflare(
        SESSION.get(
            f"{API}/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/pages/projects/{project}"
            "/upload-token",
            headers={"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}"},
        )
    ):
        case {"jwt": str(jwt)}:
            return jwt
        case _:
            raise RuntimeError(f"{project}: an upload-token answer with no jwt")


def send(manifest: dict[str, str], files: dict[str, Path], project: str) -> int:
    """Upload what ``project``'s asset store lacks of ``manifest``, then register every hash.

    The store is asked which hashes it lacks (``check-missing``); each must have a local file in
    ``files``, else nothing is sent. They go up in requests of at most ``BUCKET_BYTES``, each
    bucket registered (``upsert-hashes``) as soon as it is up, so a run that dies keeps what it
    sent; every hash of ``manifest`` is registered at the end, as wrangler does.

    Parameters
    ----------
    manifest
        Served paths to asset hashes.
    files
        The served paths this machine holds, each to its local file.
    project
        The Pages project whose asset store to fill.

    Returns
    -------
    int
        How many files were uploaded.

    Raises
    ------
    ValueError
        The store lacks a hash with no local file here.
    """
    jwt, minted = mint(project), time.monotonic()
    found = cloudflare(
        SESSION.post(
            f"{API}/pages/assets/check-missing",
            json={"hashes": sorted(set(manifest.values()))},
            headers={"Authorization": f"Bearer {jwt}"},
        )
    )
    missing = {h for h in found if isinstance(h, str)} if isinstance(found, list) else set[str]()
    stray = [k for k, h in manifest.items() if h in missing and k not in files]
    if stray:
        raise ValueError(
            f"{len(stray)} files are not in {project}'s asset store and not uploadable here, e.g. "
            f"{stray[0]}: upload them with dd-flock append, from a machine holding them"
        )
    todo = sorted({h: files[k] for k, h in manifest.items() if h in missing}.items())
    buckets: list[list[tuple[str, Path]]] = []
    size = math.inf
    for h, f in todo:
        if size + f.stat().st_size > BUCKET_BYTES:
            buckets.append([])
            size = 0
        buckets[-1].append((h, f))
        size += f.stat().st_size
    for i, bucket in enumerate(buckets, 1):
        if time.monotonic() - minted > TOKEN_S:
            jwt, minted = mint(project), time.monotonic()
        cloudflare(
            SESSION.post(
                f"{API}/pages/assets/upload",
                json=[
                    {
                        "key": h,
                        "value": base64.b64encode(f.read_bytes()).decode(),
                        "metadata": {
                            "contentType": mimetypes.guess_type(f.name)[0]
                            or "application/octet-stream"
                        },
                        "base64": True,
                    }
                    for h, f in bucket
                ],
                headers={"Authorization": f"Bearer {jwt}"},
            )
        )
        cloudflare(
            SESSION.post(
                f"{API}/pages/assets/upsert-hashes",
                json={"hashes": [h for h, _ in bucket]},
                headers={"Authorization": f"Bearer {jwt}"},
            )
        )
        print(f"bucket {i} of {len(buckets)}: {len(bucket)} files up")
    if time.monotonic() - minted > TOKEN_S:
        jwt = mint(project)
    cloudflare(
        SESSION.post(
            f"{API}/pages/assets/upsert-hashes",
            json={"hashes": sorted(set(manifest.values()))},
            headers={"Authorization": f"Bearer {jwt}"},
        )
    )
    return len(todo)


@app.command
def build(
    url: str = DATA_URL,
    *,
    out: Path = Path("apps/lake-site"),
    local: str = duckdata.LAKE,
    previous: str = PUBLISHED,
) -> None:
    """Write ``out/catalog.duckdb`` and ``out/manifest.json`` and link the live files beside them.

    The live data and delete files are hardlinked into ``out/duckdata/`` at their paths under the
    lake's data path (no extra disk, but ``out`` must be on the lake's filesystem): pass ``url`` as
    ``<site>/duckdata/``. Links from an earlier build that are no longer live are removed. Every
    live file must be local here; only those missing from ``previous`` are hashed.

    Parameters
    ----------
    url
        Where the data files are served from.
    out
        The directory to deploy: by default ``apps/lake-site``, the lake's Pages deploy directory.
    local
        The lake to publish.
    previous
        The manifest of the lake as published (``plan``).
    """
    found = plan(url, out, local, previous)
    keep = {k.removeprefix("/duckdata/") for k in found.manifest if k.startswith("/duckdata/")}
    stage = out / "duckdata"
    for path in keep:
        if not (stage / path).exists():  # parquet names are unique, so an existing link is current
            (stage / path).parent.mkdir(parents=True, exist_ok=True)
            os.link(found.root / path, stage / path)
    for staged in [
        f for f in stage.rglob("*") if f.is_file() and f.relative_to(stage).as_posix() not in keep
    ]:
        staged.unlink()
    print(f"{out / 'catalog.duckdb'}: {len(keep)} files, data path {url}")


@app.command
def append(
    url: str = DATA_URL,
    *,
    out: Path = Path("apps/lake-site"),
    local: str = duckdata.LAKE,
    previous: str = PUBLISHED,
    project: str = PROJECT,
) -> int:
    """Upload the lake's live files that the asset store lacks, from this machine. Deploys nothing.

    Only files missing from ``previous`` are read and hashed: the rest, local or not, keep the
    hash it lists, so this runs where only the new part of the lake is local. A file the store
    lacks that is not local is a ``ValueError``, before anything is sent. Rerun after a failure:
    what went up stays up. ``catalog`` then serves the files.

    Parameters
    ----------
    url
        The data path of the catalog written to ``out`` (``plan``); nothing is deployed.
    out
        Where ``plan`` writes ``catalog.duckdb`` and ``manifest.json``.
    local
        The lake to publish.
    previous
        The manifest of the lake as published (``plan``).
    project
        The Pages project.

    Returns
    -------
    int
        How many files were uploaded.
    """
    found = plan(url, out, local, previous)
    sent = send(
        {k: h for k, h in found.manifest.items() if k.startswith("/duckdata/")},
        found.files,
        project,
    )
    print(
        f"{sent} files uploaded; {len(found.manifest) - len(found.files)} hashes taken "
        f"from {previous}"
    )
    return sent


@app.command
def catalog(
    url: str = DATA_URL,
    *,
    out: Path = Path("apps/lake-site"),
    local: str = duckdata.LAKE,
    previous: str = PUBLISHED,
    project: str = PROJECT,
    branch: str = "main",
) -> str:
    """Deploy a new catalog (and ``manifest.json``) over the files already in the asset store.

    Uploads only the files directly in ``out`` (``catalog.duckdb``, ``manifest.json``,
    ``404.html``): a data file the catalog names that the store lacks is a ``ValueError`` before
    anything is deployed, so ``append`` it first. The deployment serves the catalog's live files
    and nothing else, with ``out/_headers``.

    Parameters
    ----------
    url
        The data path of the deployed catalog: ``<site>/duckdata/`` of the site ``branch`` serves.
    out
        Where ``plan`` writes ``catalog.duckdb`` and ``manifest.json``, beside ``404.html`` and
        ``_headers``.
    local
        The lake to publish.
    previous
        The manifest of the lake as published (``plan``).
    project
        The Pages project.
    branch
        ``main`` deploys production; any other branch a preview at
        ``https://<branch>.<project>.pages.dev``, whose ``url`` is then that site's.

    Returns
    -------
    str
        The deployment's own URL.
    """
    found = plan(url, out, local, previous)
    send(
        found.manifest,
        {k: f for k, f in found.files.items() if not k.startswith("/duckdata/")},
        project,
    )
    headers = out / "_headers"
    match cloudflare(
        SESSION.post(
            f"{API}/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/pages/projects/{project}"
            "/deployments",
            data={"manifest": json.dumps(found.manifest), "branch": branch},
            files={"_headers": ("_headers", headers.read_bytes())} if headers.is_file() else {},
            headers={"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}"},
        )
    ):
        case {"url": str(deployed)}:
            print(f"{deployed}: {len(found.manifest)} files, branch {branch}, data path {url}")
            return deployed
        case _:
            raise RuntimeError(f"{project}: a deployment answer with no url")


@app.command
def verify(remote: str, local: str = duckdata.LAKE) -> bool:
    """Check that the remote lake holds the same data as the local one.

    Every table must exist on both sides with the same columns, row count and order-independent
    hash of its rows. Snapshots are not compared: the published lake keeps only the latest.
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
        for name in sorted({n for rows in tables.values() for n, _ in rows}):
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
