"""A lake transaction whose files are on Cloudflare before it commits.

===  ==================================  =====================================================
no.  step                                if it fails
===  ==================================  =====================================================
1    the caller's writes                 rolled back, as in ``duckdata.transaction``
2    their files into the asset store    rolled back; what went up is unused
3    a preview deployment of them        rolled back; ``pages.sweep`` deletes the preview
4    the commit, naming that preview     the lake is asked: kept, files put back; not kept, as 3
5    ``dd-flock publish``: production    rerun it, on any machine: the snapshot holds the hashes
===  ==================================  =====================================================

The snapshot carries its files' asset hashes (``lakes.STAGER``), so they are committed with the rows
or not at all, and no publish has to find or read a preview. The preview is what keeps the files on
Cloudflare until production lists them. Publish before expiring the lake's snapshots, which drops
the hashes: a file then has to be published from a machine holding it.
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

import duckdb

import duckdata
from dd_flock import lakes, pages

PROJECT_ENV: Final = "DD_FLOCK_STAGE_PROJECT"
"""The environment variable naming the Pages project to stage in. Unset or empty, nothing is staged
and ``transaction`` is ``duckdata.transaction``."""
BEAT_S: Final = 60
"""How often a stage uses its transaction's Postgres session, in seconds: Neon ends one left idle in
a transaction for 5 minutes."""


def stage(con: duckdb.DuckDBPyConnection, root: str, project: str) -> tuple[str, list[Path]]:
    """Steps 2 and 3: put the files of ``con``'s open transaction in a preview of their own.

    ``root`` is the lake's data path as DuckLake spells it, and ``con`` must have logged its file
    system since before the transaction: the log is the only record of the delete files it wrote.
    Names the preview, and each file's hash, in the snapshot to come. Returns the preview's URL and
    the files; an empty URL if the transaction wrote none. A preview is public, so a file of a table
    in ``lakes.UNPUBLISHED`` is a ``ValueError`` before anything is sent.
    """
    # raises, too, if the block caught an error that had already ended the transaction
    wrote: list[tuple[str]] = con.execute(
        "select distinct path from duckdb_logs_parsed('FileSystem') where op = 'WRITE' "
        "and transaction_id = txid_current() and path like '%.parquet' "
        "and starts_with(path, ?) order by path",
        [root],
    ).fetchall()
    # a file the transaction itself replaced is off the disk already
    files = {
        pages.served_path(path.removeprefix(root)): Path(path)
        for (path,) in wrote
        if Path(path).is_file()
    }
    if not files:
        return "", []
    for name, folder in lakes.unpublished(con).items():
        if any(file.is_relative_to(Path(root, folder)) for file in files.values()):
            raise ValueError(f"no publish carries {name}: write it without `just staged`")
    with ThreadPoolExecutor(8) as pool:
        hashes = dict(zip(files, pool.map(pages.asset_hash, files.values()), strict=True))
    pages.check_count(hashes)

    up = threading.Event()

    def beat() -> None:
        while not up.wait(BEAT_S):
            con.execute("select count(*) from lake.snapshots()").fetchall()

    with ThreadPoolExecutor(1) as pool:  # the only user of con until up is set
        beating = pool.submit(beat)
        try:
            pages.upload(hashes, files, project)
            preview = pages.deploy(hashes, project, pages.STAGE + secrets.token_hex(8))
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

    With ``DD_FLOCK_STAGE_PROJECT`` set, every parquet file the block wrote and did not itself
    replace is uploaded and deployed to a preview of its own once the block ends; only then does the
    transaction commit. An upload that fails, or a file over ``pages.PAGES_ASSET_LIMIT``, rolls it
    back. A block that wrote no file (a drop, a delete of whole files) commits as it would unstaged.

    DuckLake's own answer to the commit is not enough: it deletes the files of one whose reply was
    lost, though Postgres kept it. So hardlinks of them are held under the data path, and the lake
    is asked for the snapshot. There, the files are put back and the block has succeeded; not there,
    it raises. The links stay, with what to do on stderr, where that answer may not be final.

    One file can still escape: DuckLake renames a delete file that adds to an older one if another
    writer commits first. It is then local only, and the next ``dd-flock publish`` here uploads it.
    """
    project: str = os.environ.get(PROJECT_ENV, "")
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
            for file in files:
                link = links / file.relative_to(root)
                link.parent.mkdir(parents=True, exist_ok=True)
                os.link(file, link)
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
    ask = "select snapshot_id from lake.snapshots() where commit_message = "
    unsure = (
        f"unsure if the lake kept the transaction staged at {preview}. In a few minutes, ask it\n"
        f"  {ask}'{preview}'\n"
        f"A row: `cp -rln {links}/. {root}` puts its files back. None: rerun the write.\n"
        f"Then delete {links}"
    )
    try:
        kept: list[tuple[int]] = con.execute(f"{ask}?", [preview]).fetchall()
    except duckdb.Error as e:
        print(unsure, file=sys.stderr)
        raise e from failed
    if kept:
        for file in files if failed else []:  # the reply was lost, and DuckLake deleted them
            if not file.is_file():
                file.parent.mkdir(parents=True, exist_ok=True)
                os.link(links / file.relative_to(root), file)
        shutil.rmtree(links)
        print(f"snapshot {kept[0][0]}: {len(files)} files staged at {preview}")
        if failed is None or isinstance(failed, duckdb.Error):
            return
        raise failed  # an interrupt still ends the run
    if failed is None or "Transaction conflict" in str(failed):
        shutil.rmtree(links)  # refused for good
    else:  # if its connection dropped, Postgres may yet commit it
        print(unsure, file=sys.stderr)
    raise failed or duckdb.TransactionException(f"the lake kept nothing of {preview}")
