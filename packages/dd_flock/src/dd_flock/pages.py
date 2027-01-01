"""The Cloudflare Pages half of a publish, steps 3 to 5, and of a pull. No lake is attached here.

The lake is one Pages project, and a Pages deployment is a full manifest: every path it serves, to
the hash of that file in the project's asset store. Cloudflare never hands a manifest back, so each
deployment also serves its data entries as ``/manifest.json``. A parquet file never changes and its
name is never reused, so a published hash stays right: the next publish borrows it, and reads only
the files written since.
"""

import base64
import itertools
import json
import math
import mimetypes
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final, Literal, NamedTuple
from urllib.parse import unquote

import blake3
import niquests

DATA_URL: Final = "https://lake.mallard.fish/duckdata/"
"""The production data path: the published catalog's ``data_path``."""
CATALOG: Final = "ducklake:https://lake.mallard.fish/catalog.duckdb"
"""The published lake, as DuckDB attaches it."""
PUBLISHED: Final = "https://lake.mallard.fish/manifest.json"
"""The production manifest: each published data file, ``/duckdata/<path>`` percent-decoded, to its
asset hash."""
PROJECT: Final = "duckdata-lake"
"""The lake's Pages project. Its production branch is ``main``; any other branch is a preview at
``https://<branch>.duckdata-lake.pages.dev``, sharing production's asset store."""
API: Final = "https://api.cloudflare.com/client/v4"
SESSION: Final = niquests.Session(
    timeout=300,
    retries=niquests.RetryConfiguration(
        total=6,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=None,
        raise_on_status=False,
        retry_after_max=300,  # how long Cloudflare blocks a caller over its rate limit
    ),
)
"""Every method is retried, a POST too: an asset upload is keyed by its content, and a deployment
made twice serves the same files. A stage that fails rolls back its writer's transaction, so a
passing fault must not fail it."""

type Json = dict[str, Json] | list[Json] | str | int | float | bool | None
"""A parsed JSON value, which ``match`` takes apart."""


class CloudflareError(OSError):
    """Cloudflare refused, failed or answered nonsense.

    An ``OSError``, as niquests' own are, so a writer that logs a failed table and carries on treats
    a failed stage the same.
    """


class Manifest(NamedTuple):
    """The lake's share of a deployment, and the part of it this machine supplies."""

    served: dict[str, str]
    """Every live data and delete file, ``/duckdata/<path>`` percent-decoded, to its asset hash."""
    new: dict[str, Path]
    """The served paths whose hash was not known, each to its local file: the only files read to
    make the manifest."""
    held: dict[str, Path]
    """Every served path whose file is here: what this machine can upload, if the store lacks it."""


class Deployment(NamedTuple):
    """One deployment of the project, as the API lists it."""

    id: str
    url: str
    """Its own URL, which only ever serves this deployment."""
    branch: str
    snapshot: int
    """The lake snapshot ``deploy`` was given; -1 for a deployment that names none."""
    created: datetime
    serving: bool
    """Whether it is the one its branch's address serves."""


def account(project: str) -> tuple[str, dict[str, str]]:
    """The API's root for ``project``, and the headers every request under it needs."""
    return (
        f"{API}/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/pages/projects/{project}",
        {"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}"},
    )


def served_path(path: str) -> str:
    """Where the lake file at ``path``, relative to the data path, is served: its manifest key.

    DuckLake percent-encodes a partition value in a file's name on disk and in the catalog
    (``filename=Quarter%20One%202023/``), and DuckDB requests that path as it stands. Pages decodes
    a request's path before it looks it up, so a file is served under its decoded path.
    """
    return f"/duckdata/{unquote(path)}"


PAGES_ASSET_LIMIT: Final = 25 * 1024 * 1024
"""Cloudflare Pages refuses a deployment holding any file over 25 MiB."""


def asset_hash(path: Path) -> str:
    """``path``'s Pages asset hash, as wrangler's ``createFileHasher`` computes it.

    BLAKE3 of the file's base64 then its extension without the dot, the first 32 hex digits. Every
    file is hashed before it goes up, so one over ``PAGES_ASSET_LIMIT`` is a ``ValueError`` here.
    """
    if path.stat().st_size > PAGES_ASSET_LIMIT:
        raise ValueError(
            f"{path} exceeds the Pages limit of {PAGES_ASSET_LIMIT} bytes: if a table's, lower its "
            "target_file_size and rewrite it"
        )
    content = base64.b64encode(path.read_bytes()) + path.suffix.removeprefix(".").encode()
    return blake3.blake3(content, max_threads=blake3.blake3.AUTO).hexdigest()[:32]


def published(previous: str) -> dict[str, str]:
    """The manifest at ``previous``, an ``http(s)://`` URL or a local path.

    A 404, or no file, is an empty manifest: nothing is published yet. Anything but a JSON object
    of strings is a ``ValueError``.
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


class Wanted(NamedTuple):
    """One file ``download`` is to put on this machine."""

    url: str
    digest: str
    """Its asset hash, as the manifest or its snapshot states it."""
    size: int
    local: Path


def download(files: Sequence[Wanted], root: Path) -> None:
    """GET ``files``, eight at a time, each checked and then renamed into place under ``root``.

    ``root`` exists. An ``OSError`` before the first request if its disk lacks room, and for a file
    that cannot be had or is not the one wanted: the rest are then cancelled, and those already in
    place stay.
    """
    need, free = sum(f.size for f in files), shutil.disk_usage(root).free
    if need > free:
        raise OSError(f"{need:,} bytes to download, {free:,} free under {root}")
    with (
        niquests.Session(
            timeout=60, pool_maxsize=8, disable_http3=True, retries=SESSION.retries
        ) as http,
        tempfile.TemporaryDirectory(prefix=".pull-", dir=root) as aside,
        ThreadPoolExecutor(8) as pool,
    ):

        def one(f: Wanted) -> None:
            resp: niquests.Response = http.get(f.url).raise_for_status()
            got = Path(aside, f.local.name)
            got.write_bytes(resp.content or b"")
            if got.stat().st_size != f.size or asset_hash(got) != f.digest:
                raise OSError(
                    f"{f.url}: {got.stat().st_size:,} bytes that are not the {f.size:,} published"
                )
            f.local.parent.mkdir(parents=True, exist_ok=True)
            got.replace(f.local)

        try:
            for done in [pool.submit(one, f) for f in files]:
                done.result()
        except BaseException:
            pool.shutdown(cancel_futures=True)
            raise


def manifest(live: list[str], root: Path, known: dict[str, str]) -> Manifest:
    """Step 3: what the next deployment serves of the lake, and which of it is new.

    ``live`` is each live file's path under the data path, and ``root`` the data path on this
    machine. ``known`` is the hashes held already, by served path: those of the published manifest
    and those staged with their snapshots. Any other file must be under ``root``, and is hashed; one
    that is not there is a ``ValueError``.
    """
    paths = {served_path(path): root / path for path in live}
    new = {k: f for k, f in paths.items() if k not in known}
    absent = [k for k, f in new.items() if not f.is_file()]
    if absent:
        raise ValueError(
            f"{len(absent)} live files are neither published, staged nor local, e.g. {absent[0]}: "
            "publish from a machine holding them all, copy them here from those that wrote them, "
            "or name a manifest that lists them"
        )
    with ThreadPoolExecutor(8) as pool:
        hashed = dict(zip(new, pool.map(asset_hash, new.values()), strict=True))
    held = {k: f for k, f in paths.items() if f.is_file()}
    return Manifest({k: hashed[k] if k in hashed else known[k] for k in paths}, new, held)


def cloudflare(resp: niquests.Response) -> Json:
    """The ``result`` of a Cloudflare API answer; a ``CloudflareError`` naming its errors otherwise.

    ``upsert-hashes`` answers ``{"success": true}`` alone: its result is ``None``.
    """
    match json.loads(resp.content or b"null"):
        case {"success": True, "result": result}:
            return result
        case {"success": True}:
            return None
        case {"errors": list(errors)}:
            raise CloudflareError(f"{resp.url}: HTTP {resp.status_code}, errors {errors}")
        case _:
            raise CloudflareError(f"{resp.url}: HTTP {resp.status_code}, not a Cloudflare answer")


def mint(project: str) -> str:
    """A fresh upload token (a JWT) for ``project``'s asset store."""
    root, auth = account(project)
    match cloudflare(SESSION.get(f"{root}/upload-token", headers=auth)):
        case {"jwt": str(jwt)}:
            return jwt
        case _:
            raise CloudflareError(f"{project}: an upload-token answer with no jwt")


PAGES_FILE_LIMIT: Final = 20_000
"""The most files in one deployment, on the free plan. Cloudflare refuses more with no reason. On a
paid plan it is 100,000."""
PAGES_FILE_WARNING: Final = 18_000
"""From this many files on, a publish warns: a Fannie Mae release alone adds 1,788."""


def check_count(served: dict[str, str]) -> None:
    """Refuse a deployment of more files than Pages takes, and warn of one that comes near.

    Called before ``upload``, as Cloudflare counts only after it, hours later for a large one. More
    than ``PAGES_FILE_LIMIT`` is a ``ValueError``.
    """
    if len(served) > PAGES_FILE_LIMIT:
        raise ValueError(
            f"{len(served):,} files exceed the Pages limit of {PAGES_FILE_LIMIT:,} a deployment, "
            "so nothing was uploaded: merge the tables of many small ones, or leave a raw table "
            "out (dd_flock.lakes.UNPUBLISHED)"
        )
    if len(served) >= PAGES_FILE_WARNING:
        print(
            f"warning: {len(served):,} files of the {PAGES_FILE_LIMIT:,} a Pages deployment takes: "
            "over that, no dataset can be published",
            file=sys.stderr,
            flush=True,
        )


BUCKET_BYTES: Final = 40 * 1024 * 1024
"""At most this many bytes of files (before base64) in one ``/pages/assets/upload``, as wrangler."""
TOKEN_S: Final = 20 * 60
"""An upload token lasts 30 minutes: one older than this is replaced before the next request."""


def upload(served: dict[str, str], files: dict[str, Path], project: str) -> int:
    """Step 4: upload what ``project``'s asset store lacks of ``served``; how many files went up.

    ``files`` is the served paths this machine may send, each to its local file. A hash the store
    lacks with no file there is a ``ValueError``, before anything is sent. Files go up in requests
    of at most ``BUCKET_BYTES``, each registered (``upsert-hashes``) as soon as it lands:
    ``check-missing`` still reports an upload that was never registered, so a run that dies keeps
    only what it registered. Every hash of ``served`` is registered at the end, as wrangler does.
    """
    jwt, minted = mint(project), time.monotonic()

    def post(endpoint: str, body: dict[str, list[str]] | list[dict[str, Json]]) -> Json:
        nonlocal jwt, minted
        if time.monotonic() - minted > TOKEN_S:
            jwt, minted = mint(project), time.monotonic()
        return cloudflare(
            SESSION.post(
                f"{API}/pages/assets/{endpoint}",
                json=body,
                headers={"Authorization": f"Bearer {jwt}"},
            )
        )

    found = post("check-missing", {"hashes": sorted(set(served.values()))})
    missing = {h for h in found if isinstance(h, str)} if isinstance(found, list) else set[str]()
    stray = [k for k, h in served.items() if h in missing and k not in files]
    if stray:
        raise ValueError(
            f"{len(stray)} files are not in {project}'s asset store and not uploadable here, e.g. "
            f"{stray[0]}: publish from a machine holding them"
        )
    todo = sorted({h: files[k] for k, h in served.items() if h in missing}.items())
    buckets: list[list[tuple[str, Path]]] = []
    size = math.inf
    for h, f in todo:
        if size + f.stat().st_size > BUCKET_BYTES:
            buckets.append([])
            size = 0
        buckets[-1].append((h, f))
        size += f.stat().st_size
    for i, bucket in enumerate(buckets, 1):
        post(
            "upload",
            [
                {
                    "key": h,
                    "value": base64.b64encode(f.read_bytes()).decode(),
                    "metadata": {
                        "contentType": mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                    },
                    "base64": True,
                }
                for h, f in bucket
            ],
        )
        post("upsert-hashes", {"hashes": [h for h, _ in bucket]})
        print(f"bucket {i} of {len(buckets)}: {len(bucket)} files up", flush=True)
    post("upsert-hashes", {"hashes": sorted(set(served.values()))})
    return len(todo)


def deploy(
    served: dict[str, str],
    project: str,
    branch: str,
    *,
    headers: bytes = b"",
    snapshot: int = -1,
) -> str:
    """Step 5: deploy ``served`` to ``branch`` of ``project``, and wait until it is up; its URL.

    ``served`` is the whole deployment, every path to a hash already in the asset store: Cloudflare
    does not check that, and answers 500 for a file it lacks. ``headers`` is the site's ``_headers``
    file, empty for none, which goes with the deployment rather than into the store. ``snapshot``
    is the lake snapshot served, kept as the deployment's commit hash for ``superseded`` to read;
    -1 for none.
    The caller has had ``check_count`` pass it. A deployment that fails, or is not up in 5 minutes,
    is a ``CloudflareError``.
    """
    root, auth = account(project)
    answer = cloudflare(
        SESSION.post(
            f"{root}/deployments",
            data={
                "manifest": json.dumps(served),
                "branch": branch,
                "commit_hash": str(snapshot) if snapshot >= 0 else "",
            },
            files={"_headers": ("_headers", headers)},  # always a file: the API takes multipart
            headers=auth,
        )
    )
    until = time.monotonic() + 300
    while time.monotonic() < until:
        match answer:
            case {"id": str(ident), "url": str(url), "latest_stage": dict(stage)}:
                match stage.get("name"), stage.get("status"):
                    case "deploy", "success":
                        return url
                    case _, "failure" | "canceled":
                        raise CloudflareError(f"{url}: the deployment ended in {stage}")
                    case _:
                        time.sleep(1)
                        answer = cloudflare(
                            SESSION.get(f"{root}/deployments/{ident}", headers=auth)
                        )
            case _:
                raise CloudflareError(f"{project}: a deployment answer with no id, url or stage")
    raise CloudflareError(f"{project}: a deployment to {branch} was not up after 5 minutes")


def deployments(project: str, env: Literal["production", "preview"]) -> Iterator[Deployment]:
    """Every deployment of ``project`` to ``env``, the newest first, 25 to a request."""
    root, auth = account(project)
    for page in itertools.count(1):
        listed = cloudflare(
            SESSION.get(
                f"{root}/deployments",
                params={"env": env, "page": str(page), "per_page": "25"},
                headers=auth,
            )
        )
        if not isinstance(listed, list):
            raise CloudflareError(f"{project}: a deployment listing that is not a list")
        for item in listed:
            match item if isinstance(item, dict) else dict[str, Json]():
                case {
                    "id": str(ident),
                    "url": str(url),
                    "created_on": str(created),
                    "aliases": aliases,
                    "deployment_trigger": dict(trigger),
                }:
                    source = trigger.get("metadata")
                    match source if isinstance(source, dict) else dict[str, Json]():
                        case {"branch": str(branch), "commit_hash": str(commit)}:
                            snapshot = int(commit) if commit.isdecimal() else -1
                        case _:
                            raise CloudflareError(f"{url}: a deployment with no branch")
                    made = datetime.fromisoformat(created)
                    yield Deployment(ident, url, branch, snapshot, made, bool(aliases))
                case _:
                    raise CloudflareError(f"{project}: a listed deployment of an unknown shape")
        if len(listed) < 25:
            return


SKEW: Final = timedelta(minutes=5)
"""How far this machine's clock is allowed to be from Cloudflare's."""


def superseded(project: str, branch: str, since: datetime) -> Deployment | None:
    """The deployment ``branch`` should serve instead of the older snapshot it does, if any.

    Cloudflare compares nothing: of two deployments made at once, the one that finishes last is
    served, whichever lake snapshot it holds. So whoever deploys asks this once theirs is up, and
    deploys the lake afresh if there is one, their own included: an older one may have finished
    after it. The last to finish always asks after every other is up; if its machine dies before it
    asks, the older snapshot is served until the next publish.

    ``since`` is when the caller began to copy the lake: a snapshot newer than its copy was deployed
    after that. An earlier deployment is no rival, and may hold a higher snapshot of a lake since
    wiped. This machine's clock may be ``SKEW`` ahead of Cloudflare's.
    """
    env = "production" if branch == "main" else "preview"
    made = [d for d in deployments(project, env) if d.branch == branch]
    serving = max((d.snapshot for d in made if d.serving), default=-1)
    rivals = [d for d in made if d.created >= since - SKEW and d.snapshot > serving]
    return max(rivals, key=lambda d: d.snapshot, default=None)


STAGE: Final = "stage-"
"""What the branch of every staging preview starts with."""
ABANDONED: Final = timedelta(days=1)
"""How old a staging preview named by no snapshot must be before ``sweep`` takes its transaction for
dead rather than still open."""
SWEEP: Final = 500
"""The most previews one ``sweep`` deletes: Cloudflare allows 1,200 requests in 5 minutes."""


def sweep(project: str, taken: frozenset[str]) -> int:
    """Delete the staging previews production no longer needs; how many.

    Those whose URL is in ``taken``, the previews of the snapshots production now serves, and those
    older than ``ABANDONED``, whose transaction never committed. A file production also serves stays
    in the asset store. At most ``SWEEP`` go at once; the next publish takes the rest.
    """
    root, auth = account(project)
    before = datetime.now(UTC) - ABANDONED
    done = [
        d
        for d in deployments(project, "preview")
        if d.branch.startswith(STAGE) and (d.url in taken or d.created < before)
    ][:SWEEP]
    for d in done:
        resp: niquests.Response = SESSION.delete(
            f"{root}/deployments/{d.id}",
            params={"force": "true"},  # it holds its branch's alias
            headers=auth,
        )
        if resp.status_code != 404:  # another machine's sweep had it first
            cloudflare(resp)
    return len(done)
