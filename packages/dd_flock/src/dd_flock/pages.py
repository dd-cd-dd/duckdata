"""The Cloudflare Pages half of a publish: stages 3 to 5. No lake is attached anywhere here.

The lake is one Pages project, and a Pages deployment is a full manifest: every path it serves, to
the hash of that file in the project's asset store. Cloudflare never hands a manifest back, so each
deployment also serves its data entries as ``/manifest.json``. A parquet file never changes and its
name is never reused, so a published hash stays right: the next publish borrows it, and reads only
the files written since.
"""

import base64
import json
import math
import mimetypes
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Final, NamedTuple
from urllib.parse import unquote

import blake3
import niquests

PAGES_ASSET_LIMIT: Final = 25 * 1024 * 1024
"""Cloudflare Pages refuses a deployment holding any file over 25 MiB."""
DATA_URL: Final = "https://lake.mallard.fish/duckdata/"
"""The production data path: the published catalog's ``data_path``."""
PUBLISHED: Final = "https://lake.mallard.fish/manifest.json"
"""The production manifest: each published data file, ``/duckdata/<path>`` percent-decoded, to its
asset hash."""
PROJECT: Final = "duckdata-lake"
"""The lake's Pages project. Its production branch is ``main``; any other branch is a preview at
``https://<branch>.duckdata-lake.pages.dev``, sharing production's asset store."""
API: Final = "https://api.cloudflare.com/client/v4"
SESSION: Final = niquests.Session(timeout=300)
BUCKET_BYTES: Final = 40 * 1024 * 1024
"""At most this many bytes of files (before base64) in one ``/pages/assets/upload``, as wrangler."""
TOKEN_S: Final = 20 * 60
"""An upload token lasts 30 minutes: one older than this is replaced before the next request."""

type Json = dict[str, Json] | list[Json] | str | int | float | bool | None
"""A parsed JSON value, which ``match`` takes apart."""


class Manifest(NamedTuple):
    """The lake's share of a deployment, and the part of it this machine supplies."""

    served: dict[str, str]
    """Every live data and delete file, ``/duckdata/<path>`` percent-decoded, to its asset hash."""
    new: dict[str, Path]
    """The served paths the published manifest does not list, each to its local file: the only
    files read, and all the data this machine uploads."""


def asset_hash(path: Path) -> str:
    """``path``'s Pages asset hash, as wrangler's ``createFileHasher`` computes it.

    BLAKE3 of the file's base64 then its extension without the dot, the first 32 hex digits.
    """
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


def manifest(live: dict[str, int], root: Path, previous: str) -> Manifest:
    """Stage 3: what the next deployment serves of the lake, and which of it is new.

    ``live`` is each live file's path under the data path to its size, and ``root`` the data path
    on this machine. A file ``previous`` lists keeps the hash it has there; any other must be
    under ``root``, and is hashed. A live file over ``PAGES_ASSET_LIMIT``, or one neither listed
    nor local, is a ``ValueError``.

    DuckLake percent-encodes a partition value in a file's name on disk and in the catalog
    (``filename=Quarter%20One%202023/``), and DuckDB requests that path as it stands. Pages decodes
    a request's path before it looks it up, so a file is served under its decoded path.
    """
    oversized = [path for path, size in live.items() if size > PAGES_ASSET_LIMIT]
    if oversized:
        raise ValueError(
            f"{len(oversized)} live files exceed the Pages limit of {PAGES_ASSET_LIMIT} bytes, "
            f"e.g. {oversized[0]}: lower target_file_size and rewrite the table"
        )
    known = published(previous)
    paths = {f"/duckdata/{unquote(path)}": root / path for path in live}
    new = {k: f for k, f in paths.items() if k not in known}
    absent = [k for k, f in new.items() if not f.is_file()]
    if absent:
        raise ValueError(
            f"{len(absent)} live files are neither in {previous} nor local, e.g. {absent[0]}: "
            "publish from a machine holding them, or name a manifest that lists them"
        )
    with ThreadPoolExecutor(8) as pool:
        hashed = dict(zip(new, pool.map(asset_hash, new.values()), strict=True))
    return Manifest({k: hashed[k] if k in hashed else known[k] for k in paths}, new)


def cloudflare(resp: niquests.Response) -> Json:
    """The ``result`` of a Cloudflare API answer; a ``RuntimeError`` naming its errors otherwise.

    ``upsert-hashes`` answers ``{"success": true}`` alone: its result is ``None``.
    """
    match json.loads(resp.content or b"null"):
        case {"success": True, "result": result}:
            return result
        case {"success": True}:
            return None
        case {"errors": list(errors)}:
            raise RuntimeError(f"{resp.url}: HTTP {resp.status_code}, errors {errors}")
        case _:
            raise RuntimeError(f"{resp.url}: HTTP {resp.status_code}, not a Cloudflare answer")


def mint(project: str) -> str:
    """A fresh upload token (a JWT) for ``project``'s asset store."""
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


def upload(served: dict[str, str], files: dict[str, Path], project: str) -> int:
    """Stage 4: upload what ``project``'s asset store lacks of ``served``; how many files went up.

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
            f"{stray[0]}: upload them with dd-flock append, from a machine holding them"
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
        print(f"bucket {i} of {len(buckets)}: {len(bucket)} files up")
    post("upsert-hashes", {"hashes": sorted(set(served.values()))})
    return len(todo)


def deploy(served: dict[str, str], headers: Path, project: str, branch: str) -> str:
    """Stage 5: deploy ``served`` to ``branch`` of ``project``; the deployment's URL.

    ``served`` is the whole deployment, every path to a hash already in the asset store.
    ``headers`` is the site's ``_headers`` file, which goes with the deployment rather than into
    the store, and is left out when there is no such file.
    """
    match cloudflare(
        SESSION.post(
            f"{API}/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/pages/projects/{project}"
            "/deployments",
            data={"manifest": json.dumps(served), "branch": branch},
            files={"_headers": ("_headers", headers.read_bytes())} if headers.is_file() else {},
            headers={"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}"},
        )
    ):
        case {"url": str(url)}:
            return url
        case _:
            raise RuntimeError(f"{project}: a deployment answer with no url")
