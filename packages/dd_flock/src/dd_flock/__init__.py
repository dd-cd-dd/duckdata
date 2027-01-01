"""dd_flock: put the duckdata lake on the web, check that the copy matches, and pull files back.

A writer may stage its files first: ``staging.transaction`` has them on Cloudflare, in a preview
deployment, before its lake transaction commits, so any machine can publish the snapshot.

``lakes.UNPUBLISHED`` names the tables no publish carries, each with the reason.

A publish is five steps, and ``verify`` a sixth. The machine running it reaches the lake's catalog
but need not hold its files: only those neither published nor staged are read.

===  ==================  ============================  ==========================================
no.  step                lakes attached                what it does
===  ==================  ============================  ==========================================
1    ``lakes.copy``      ``lake``, ``fresh``, ``cat``  the local catalog into ``catalog.duckdb``
2    ``lakes.prune``     ``pub``, ``old``, ``new``     leaves out tables; lists the live files
3    ``pages.manifest``  none                          each live file's hash, known or computed
4    ``pages.upload``    none                          the files the asset store lacks
5    ``pages.deploy``    none                          the manifest as a Pages deployment
6    ``lakes.compare``   ``lake``, ``remote``          the published lake against the local one
===  ==================  ============================  ==========================================

``mirror`` runs 1 and 2 for a local server and publishes nothing. ``pull``, a function and not a
command, brings the files a machine lacks back from the published copy and the staging previews.
"""

import json
import os
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import niquests

import duckdata
import duckify
from dd_flock import lakes, pages

app = duckify.App(
    name="dd-flock",
    help="Publish the duckdata lake over HTTPS and verify the copy against the local one.",
)

OUT: Final = Path("apps/lake-site")
"""The lake's Pages directory: ``_headers`` and ``404.html`` are checked in beside what a publish
writes."""


def prepare(
    url: str,
    out: Path,
    local: str,
    previous: str,
    rival: dict[str, str],
    *,
    without: Sequence[str] = (),
) -> tuple[lakes.Copy, pages.Manifest]:
    """Steps 1 to 3: write ``out/catalog.duckdb``, data path ``url``, and ``out/manifest.json``.

    ``previous`` is read after the copy, so a file another machine published before it is known;
    ``rival`` is the manifest of a deployment that lost to an older one, empty for none. The tables
    of ``without`` are left out, as those of ``lakes.UNPUBLISHED`` always are.
    """
    copy = lakes.copy(local, out / "catalog.duckdb", url)
    live = lakes.prune(out / "catalog.duckdb", without)
    known = copy.staged | rival | pages.published(previous)
    manifest = pages.manifest(live, copy.root, known)
    (out / "manifest.json").write_text(json.dumps(manifest.served, indent=0) + "\n")
    return copy, manifest


def pull(scope: str, *, local: str = duckdata.LAKE, previous: str = pages.PUBLISHED) -> None:
    """Download the live files under ``scope`` that this machine lacks, or holds at another size.

    ``scope`` is ``lake.raw.bls``, ``lake.data.fred.series`` or a table; every landing the lake
    keeps comes, current or not. Each file is taken from the site whose manifest is the URL
    ``previous``, or from the preview it was staged at if that does not list it. It needs no
    Cloudflare token and deletes nothing; after a failure, a rerun downloads the rest. Files of a
    table in ``lakes.UNPUBLISHED`` can be had from neither: it names the table and brings the rest.

    A ``ValueError``, before any download, if the lake holds no file under ``scope`` or one of them
    is neither published nor staged; an ``OSError`` if the disk lacks room or a download fails.
    """
    with duckdata.open_lake("read", target=local) as con:
        live = lakes.live(con, scope)
        staged: list[tuple[str, str, str]] = con.execute(
            "select c.commit_message, f.key, f.value->>'$' "
            "from __ducklake_metadata_lake.ducklake_snapshot_changes c, "
            "json_each(c.commit_extra_info) f where c.author = ?",
            [lakes.STAGER],
        ).fetchall()
    if not live:
        raise ValueError(f"the lake holds no file of {scope}")
    absent = lakes.missing(live)
    print(
        f"{scope}: {len(absent)} of {len(live)} files to download, "
        f"{sum(f.size for f in absent) / 1e6:,.0f} MB",
        flush=True,
    )
    if not absent:
        return
    site = previous.removesuffix("/manifest.json")
    held = {path: (preview, digest) for preview, path, digest in staged} | {
        path: (site, digest) for path, digest in pages.published(previous).items()
    }
    lost = [f for f in absent if pages.served_path(f.path) not in held]
    for name in sorted({f.table for f in lost} & lakes.UNPUBLISHED.keys()):
        print(
            f"{name}: no publish carries it ({lakes.UNPUBLISHED[name]}): copy its files from the "
            "machine that has them"
        )
    if nowhere := [f.path for f in lost if f.table not in lakes.UNPUBLISHED]:
        raise ValueError(
            f"{len(nowhere)} files are neither published nor staged, e.g. {nowhere[0]}: run "
            "`just publish-lake` on the machine that wrote them, or copy them here from it"
        )
    root = Path(str(absent[0].local).removesuffix(absent[0].path))
    root.mkdir(parents=True, exist_ok=True)
    pages.download(
        [
            pages.Wanted(f"{base}/duckdata/{f.path}", digest, f.size, f.local)
            for f in absent
            if pages.served_path(f.path) in held
            for base, digest in [held[pages.served_path(f.path)]]
        ],
        root,
    )


@app.command
def publish(
    url: str = pages.DATA_URL,
    *,
    out: Path = OUT,
    local: str = duckdata.LAKE,
    previous: str = pages.PUBLISHED,
    project: str = pages.PROJECT,
    branch: str = "main",
    without: tuple[str, ...] = (),
    dry_run: bool = False,
) -> None:
    """Upload the live files Cloudflare lacks, then deploy the lake's latest snapshot.

    A file ``previous`` lists, or one staged with its snapshot, need not be on this machine. One
    that Cloudflare lacks and this machine does not hold is an error before anything is sent, and so
    are more files than a Pages deployment takes. The tables of ``lakes.UNPUBLISHED`` are left out.
    Rerun after a failure: what went up stays up, and the deployed lake is whole until replaced.

    Two machines may publish at once. Once this deployment is up, if the branch serves an older
    snapshot than one deployed beside it, the lake is copied and deployed again. A production
    deploy then deletes the staging previews it makes redundant.

    Parameters
    ----------
    url
        The data path of the deployed catalog: ``<site>/duckdata/`` of the site ``branch`` serves.
    out
        Where ``catalog.duckdb`` and ``manifest.json`` are written, beside ``404.html`` and
        ``_headers``. One publish at a time may use it.
    local
        The lake to publish.
    previous
        The manifest of the lake as published: a URL, or a local path.
    project
        The Pages project.
    branch
        ``main`` deploys production; any other branch a preview at
        ``https://<branch>.<project>.pages.dev``, which needs ``url`` to be that and ``/duckdata/``.
    without
        A table to leave out of this publish only, as ``lake.raw.senate.gift_travel.documents``: the
        next one carries it again. May be given more than once.
    dry_run
        Write ``out`` and check it, then stop. Nothing is sent; the only request reads ``previous``,
        and none is made if that is a local path.
    """
    headers = out / "_headers"
    rival, wanted = dict[str, str](), -1
    try:
        while True:
            since = datetime.now(UTC)
            copy, manifest = prepare(url, out, local, previous, rival, without=without)
            if copy.snapshot < wanted:
                raise ValueError(
                    f"snapshot {wanted} was deployed to {branch}, but {local} is only at "
                    f"{copy.snapshot}: another lake is published there"
                )
            site = {f"/{f.name}": f for f in sorted(out.iterdir()) if f.is_file() and f != headers}
            served = manifest.served | {k: pages.asset_hash(f) for k, f in site.items()}
            pages.check_count(served)
            if dry_run:
                size = sum(f.stat().st_size for f in manifest.new.values())
                print(
                    f"dry run: snapshot {copy.snapshot}, {len(served):,} files, of which "
                    f"{len(manifest.new):,} of the lake ({size / 1e9:,.2f} GB) are neither "
                    "published nor staged; nothing was sent",
                    flush=True,
                )
                return
            sent = pages.upload(served, manifest.held | site, project)
            deployed = pages.deploy(
                served,
                project,
                branch,
                headers=headers.read_bytes() if headers.is_file() else b"",
                snapshot=copy.snapshot,
            )
            print(
                f"{deployed}: snapshot {copy.snapshot}, {len(served)} files ({sent} uploaded), "
                f"branch {branch}, data path {url}",
                flush=True,
            )
            newer = pages.superseded(project, branch, since)
            if newer is None:
                break
            print(f"{branch} serves an older snapshot than {newer.snapshot}, {newer.url}: again")
            wanted = newer.snapshot
            # a new deployment answers 404 on and off, for 39 s at the longest seen
            for _ in range(60):
                rival = pages.published(f"{newer.url}/manifest.json")
                if rival:
                    break
                time.sleep(1)
        if branch == "main":
            print(f"{pages.sweep(project, copy.previews)} staging previews deleted", flush=True)
    except niquests.exceptions.RequestException as e:  # it holds the request, token and all
        raise pages.CloudflareError(repr(e)) from e


@app.command
def verify(
    remote: str = pages.CATALOG, local: str = duckdata.LAKE, *, without: tuple[str, ...] = ()
) -> bool:
    """Check that the remote lake holds the same data as the local one.

    Every table must have the same columns and row count on both sides and, where all its
    files are on this machine, the same hash of its rows. Prints one line per table; the process
    exits non-zero unless every table matches. One in ``lakes.UNPUBLISHED`` must be absent from the
    remote lake.

    Parameters
    ----------
    remote
        The published lake to attach.
    local
        The lake to compare it against.
    without
        A table the publish left out by its own ``without``.
    """
    return lakes.compare(remote, local, without)


@app.command
def mirror(url: str, *, out: Path, local: str = duckdata.LAKE) -> None:
    """Write ``out/catalog.duckdb`` and hardlink beside it the live files this machine holds.

    For a local server; nothing is published. The links go under ``out/duckdata/``, so ``out`` must
    be on the lake's filesystem. Links that are no longer live are removed. The tables of
    ``lakes.UNPUBLISHED`` are left out, as in a publish.

    Parameters
    ----------
    url
        Where ``out/duckdata/`` will be served from: the catalog's data path.
    out
        The directory to serve.
    local
        The lake to mirror.
    """
    root = lakes.copy(local, out / "catalog.duckdb", url).root
    live = set(lakes.prune(out / "catalog.duckdb"))
    links = out / "duckdata"
    held = [path for path in live if (root / path).is_file()]
    for path in held:
        if not (links / path).exists():  # parquet names are unique, so an existing link is current
            (links / path).parent.mkdir(parents=True, exist_ok=True)
            os.link(root / path, links / path)
    for link in [f for f in links.rglob("*") if f.is_file()]:
        if link.relative_to(links).as_posix() not in live:
            link.unlink()
    print(
        f"{out / 'catalog.duckdb'}: {len(held)} of {len(live)} live files linked, data path {url}"
    )
