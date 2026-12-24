"""A lake transaction whose files are on Cloudflare before it commits.

===  ==================================  =====================================================
no.  step                                if it fails
===  ==================================  =====================================================
1    the caller's writes                 rolled back, as in ``duckdata.transaction``
2    their files into the asset store    rolled back; what went up is unused
3    a preview deployment of them        rolled back; ``pages.sweep`` deletes the preview
4    the commit, naming that preview     nothing is in the lake; as 3
5    ``dd-flock catalog``: production    rerun it, on any machine: the snapshot holds the hashes
===  ==================================  =====================================================

The snapshot carries its files' asset hashes (``lakes.STAGER``), so they are committed with the rows
or not at all, and no publish has to find or read a preview. The preview is what keeps the files on
Cloudflare until production lists them.
"""

import json
import os
import secrets
import shutil
import sys
import threading
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Final
from urllib.parse import unquote

import duckdb

import duckdata
from dd_flock import lakes, pages

PROJECT: Final = "DD_FLOCK_STAGE"
"""The environment variable naming the Pages project to stage in. Unset or empty, nothing is staged
and ``transaction`` is ``duckdata.transaction``."""
BEAT_S: Final = 60
"""How often a stage uses its transaction's Postgres session, in seconds."""


def stage(con: duckdb.DuckDBPyConnection, root: str, project: str) -> tuple[str, list[Path]]:
    """Steps 2 and 3: put the files of ``con``'s open transaction in a preview of their own.

    ``root`` is the lake's data path as DuckLake spells it, and ``con`` must have logged its file
    system since before the transaction: the log is the only record of the delete files it wrote.
    Names the preview, and each file's hash, in the snapshot to come. Returns the preview's URL and
    the files; an empty URL if the transaction wrote none.
    """
    wrote: list[tuple[str]] = con.execute(
        "select distinct path from duckdb_logs_parsed('FileSystem') where op = 'WRITE' "
        "and transaction_id = txid_current() and path like '%.parquet' "
        "and starts_with(path, ?) order by path",
        [root],
    ).fetchall()
    # a file the transaction itself replaced is off the disk already
    files = {
        f"/duckdata/{unquote(path.removeprefix(root))}": Path(path)
        for (path,) in wrote
        if Path(path).is_file()
    }
    if not files:
        return "", []
    for file in files.values():
        if file.stat().st_size > pages.PAGES_ASSET_LIMIT:
            raise ValueError(f"{file} exceeds the Pages limit of {pages.PAGES_ASSET_LIMIT} bytes")
    with ThreadPoolExecutor(8) as pool:
        hashes = dict(zip(files, pool.map(pages.asset_hash, files.values()), strict=True))

    up = threading.Event()

    def beat() -> None:
        """Ask Postgres something: Neon ends a session idle in a transaction for 5 minutes."""
        while not up.wait(BEAT_S):
            con.execute("select count(*) from lake.snapshots()").fetchall()

    with ThreadPoolExecutor(1) as pool:  # the only user of con until up is set
        beating = pool.submit(beat)
        try:
            pages.upload(hashes, files, project)
            preview = pages.deploy(hashes, b"", project, pages.STAGE + secrets.token_hex(8), -1)
        finally:
            up.set()
    beating.result()
    con.execute(
        "call lake.set_commit_message(?, ?, extra_info => ?)",
        [lakes.STAGER, preview, json.dumps(hashes)],
    )
    return preview, list(files.values())


@contextmanager
def transaction(con: duckdb.DuckDBPyConnection) -> Generator[duckdb.DuckDBPyConnection]:
    """``duckdata.transaction``, its files staged in a Pages preview before the commit.

    With ``DD_FLOCK_STAGE`` set, every parquet file the block wrote and did not itself replace is
    uploaded and deployed to a preview of its own once the block ends; only then does the
    transaction commit. An upload that fails, or a file over ``pages.PAGES_ASSET_LIMIT``, rolls it
    back. A block that wrote no file (a drop, a delete of whole files) commits as it would unstaged.

    DuckLake's own answer to the commit is not enough. It deletes the files of a commit whose reply
    was lost though Postgres kept it, and returns normally from one that kept nothing, after an
    error the block caught. So the lake is asked for the snapshot: there, a deleted file is put back
    from a hardlink held under the data path; not there, the block raises. The links stay, named on
    stderr, where the answer is not final: the lake could not be asked, or it holds no snapshot but
    the commit failed for something other than a conflict, as Postgres may yet finish it.

    One file can still escape: DuckLake renames a delete file that adds to an older one if another
    writer commits first. It is then local only, and the next ``dd-flock append`` here uploads it.
    """
    project: str = os.environ.get(PROJECT, "")
    if not project:
        with duckdata.transaction(con):
            yield con
        return
    meta = "__ducklake_metadata_lake"
    roots: list[tuple[str]] = con.execute(
        f"select value from {meta}.ducklake_metadata where key = 'data_path'"  # noqa: S608
    ).fetchall()
    root: str = roots[0][0]
    links: Path = Path(root) / f".stage-{secrets.token_hex(8)}"
    files: list[Path] = []
    preview = ""
    failed: BaseException | None = None
    con.execute("call enable_logging('FileSystem')")
    try:
        with duckdata.transaction(con):
            yield con
            staged, files = stage(con, root, project)
            if staged:
                links.mkdir()
                for n, file in enumerate(files):
                    os.link(file, links / str(n))
            preview = staged  # set last: from here on, only the commit can fail
    except BaseException as e:  # a Ctrl-C in the commit too: Postgres may have kept it
        if not preview:
            shutil.rmtree(links, ignore_errors=True)
            raise
        failed = e
    finally:
        con.execute("call disable_logging()")
    if not preview:
        return
    try:
        kept: list[tuple[int]] = con.execute(
            f"select snapshot_id from {meta}.ducklake_snapshot_changes "  # noqa: S608
            "where commit_message = ?",
            [preview],
        ).fetchall()
    except duckdb.Error as e:
        print(f"unknown if the lake kept {preview}: its files are in {links}", file=sys.stderr)
        raise e from failed
    if failed is not None and kept:
        for n, file in enumerate(files):
            if not file.is_file():
                file.parent.mkdir(parents=True, exist_ok=True)
                os.link(links / str(n), file)
    if kept or failed is None or "Transaction conflict" in str(failed):
        shutil.rmtree(links)
    else:
        print(
            f"the lake does not hold {preview}. If its connection dropped, Postgres may yet commit "
            f"it: its files are in {links}, to delete once `dd-flock append` finds none missing",
            file=sys.stderr,
        )
    if not kept:
        raise failed or duckdb.TransactionException(
            f"the commit of {preview} kept nothing: the block caught an error of its own"
        )
    print(f"snapshot {kept[0][0]}: {len(files)} files staged at {preview}")
    if failed is not None and not isinstance(failed, duckdb.Error):  # an interrupt still ends it
        raise failed
