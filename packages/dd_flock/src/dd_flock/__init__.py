"""dd_flock: put the duckdata lake on the web, and check that the copy there matches.

A writer may stage its files first: ``staging.transaction`` has them on Cloudflare, in a preview
deployment, before its lake transaction commits, so any machine can publish the snapshot.

A publish is six stages. The machine running it reaches the lake's catalog but need not hold its
files: only those written since the last publish are read.

===  ==================  ============================  ==========================================
no.  stage               lakes attached                what it does
===  ==================  ============================  ==========================================
1    ``lakes.copy``      ``lake``, ``fresh``, ``cat``  the local catalog into ``catalog.duckdb``
2    ``lakes.prune``     ``pub``                       expires that copy; lists its live files
3    ``pages.manifest``  none                          each live file's hash, known or computed
4    ``pages.upload``    none                          the files the asset store lacks
5    ``pages.deploy``    none                          the manifest as a Pages deployment
6    ``lakes.compare``   ``lake``, ``remote``          the published lake against the local one
===  ==================  ============================  ==========================================

``append`` runs 1 to 4 and deploys nothing, ``catalog`` runs 1 to 5 but uploads no data file, and
``verify`` is 6. ``mirror`` runs 1 and 2 for a local server and publishes nothing.
"""

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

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


def stage(
    url: str, out: Path, local: str, previous: str, beside: dict[str, str]
) -> tuple[lakes.Copy, pages.Manifest]:
    """Stages 1 to 3, which every publish starts with.

    Writes ``out/catalog.duckdb``, data path ``url``, and ``out/manifest.json``. ``previous`` is
    read after the copy, so a file another machine published before it is known; ``beside`` is the
    manifest of a deployment that lost to an older one, empty for none.
    """
    copy = lakes.copy(local, out / "catalog.duckdb", url)
    live = lakes.prune(out / "catalog.duckdb")
    known = copy.staged | beside | pages.published(previous)
    manifest = pages.manifest(live, copy.root, known)
    (out / "manifest.json").write_text(json.dumps(manifest.served, indent=0) + "\n")
    return copy, manifest


@app.command
def append(
    url: str = pages.DATA_URL,
    *,
    out: Path = OUT,
    local: str = duckdata.LAKE,
    previous: str = pages.PUBLISHED,
    project: str = pages.PROJECT,
) -> None:
    """Upload the live files Cloudflare lacks. Deploys nothing.

    Stages 1 to 4. A file ``previous`` lists, or one staged with its snapshot, need not be on this
    machine, and is read only if the asset store has lost it.
    Rerun after a failure: what went up stays up.

    Parameters
    ----------
    url
        The data path of the catalog written to ``out``.
    out
        Where ``catalog.duckdb`` and ``manifest.json`` are written.
    local
        The lake to publish.
    previous
        The manifest of the lake as published: a URL, or a local path.
    project
        The Pages project.
    """
    _, manifest = stage(url, out, local, previous, {})
    sent = pages.upload(manifest.served, manifest.held, project)
    print(
        f"{sent} files uploaded; {len(manifest.served) - len(manifest.new)} hashes taken "
        f"from {previous} and the staged snapshots"
    )


@app.command
def catalog(
    url: str = pages.DATA_URL,
    *,
    out: Path = OUT,
    local: str = duckdata.LAKE,
    previous: str = pages.PUBLISHED,
    project: str = pages.PROJECT,
    branch: str = "main",
) -> None:
    """Deploy a new catalog and manifest over the data files already in the asset store.

    Stages 1 to 5, uploading only the files directly in ``out``. A data file the store lacks is
    an error before anything is deployed: ``append`` it first.

    Two machines may deploy at once. Once this deployment is up, if the branch serves an older
    snapshot than one deployed beside it, the lake is copied and deployed again, the other's
    manifest read too. A lake that still holds only the older snapshot is an error: the two
    machines publish different lakes. A production deploy then deletes the staging previews it
    makes redundant.

    Parameters
    ----------
    url
        The data path of the deployed catalog: ``<site>/duckdata/`` of the site ``branch`` serves.
    out
        Where ``catalog.duckdb`` and ``manifest.json`` are written, beside ``404.html`` and
        ``_headers``.
    local
        The lake to publish.
    previous
        The manifest of the lake as published: a URL, or a local path.
    project
        The Pages project.
    branch
        ``main`` deploys production; any other branch a preview at
        ``https://<branch>.<project>.pages.dev``.
    """
    headers = out / "_headers"
    beside, last = dict[str, str](), -1
    while True:
        since = datetime.now(UTC)
        copy, manifest = stage(url, out, local, previous, beside)
        if copy.snapshot <= last:
            raise ValueError(
                f"{branch} serves snapshot {last} over a newer one deployed beside it, which "
                f"{local} does not hold: another lake is published there"
            )
        site = {f"/{f.name}": f for f in sorted(out.iterdir()) if f.is_file() and f != headers}
        served = manifest.served | {k: pages.asset_hash(f) for k, f in site.items()}
        pages.upload(served, site, project)
        deployed = pages.deploy(
            served,
            headers.read_bytes() if headers.is_file() else b"",
            project,
            branch,
            copy.snapshot,
        )
        print(
            f"{deployed}: snapshot {copy.snapshot}, {len(served)} files, branch {branch}, "
            f"data path {url}"
        )
        rival = pages.superseded(project, branch, since)
        if rival is None:
            break
        print(f"{branch} serves an older snapshot than {rival.snapshot}, {rival.url}: again")
        last = copy.snapshot
        for _ in range(30):  # a new deployment answers 404 on and off for some seconds
            beside = pages.published(f"{rival.url}/manifest.json")
            if beside:
                break
            time.sleep(1)
    if branch == "main":
        print(f"{pages.sweep(project, copy.previews)} staging previews deleted")


@app.command
def verify(remote: str, local: str = duckdata.LAKE) -> bool:
    """Check that the remote lake holds the same data as the local one.

    Stage 6. Every table must have the same columns and row count on both sides and, where all its
    files are on this machine, the same hash of its rows. Prints one line per table; the process
    exits non-zero unless every table matches.

    Parameters
    ----------
    remote
        The published lake to attach, e.g. ``ducklake:https://lake.mallard.fish/catalog.duckdb``.
    local
        The lake to compare it against.
    """
    return lakes.compare(remote, local)


@app.command
def mirror(url: str, *, out: Path, local: str = duckdata.LAKE) -> None:
    """Write ``out/catalog.duckdb`` and hardlink beside it the live files this machine holds.

    Stages 1 and 2, for a local server; nothing is published. The links go under ``out/duckdata/``,
    so ``out`` must be on the lake's filesystem. Links that are no longer live are removed.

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
    live = lakes.prune(out / "catalog.duckdb")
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
