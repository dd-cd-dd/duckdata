# /// script
# requires-python = ">=3.15"
# dependencies = [
#     "cyclopts>=5.7.5",
#     "duckdata",
#     "duckdb>=2.0.1",
#     "loguru>=0.8.0",
# ]
#
# [tool.uv.sources]
# duckdata = { path = "../packages/duckdata", editable = true }
# ///

"""Judge candidate sort / partition / option layouts of one clean lake table without touching it.

The slice is read from the lake (read-only, at one pinned snapshot) and written once per layout
into a fresh DuckLake under ``--scratch`` that mirrors the lake's own options
(``target_file_size``, row group size, compression; global, then the table's schema, then the
table), one insert per period (``year[, quarter]`` or ``activity_year``) in period order, as the
builds write it, rows in the order the lake holds them. A candidate is applied the way DuckLake
applies it (measured on duckdb 2.0.1 / ducklake 1.1):

- ``set sorted by`` sorts each insert globally: an unpartitioned insert lands as files of
  disjoint key ranges, sorted inside, whatever the thread count; each insert is sorted on its
  own. With ``set partitioned by`` as well, each file holds up to one sorted run per writer
  thread, interleaved (the builds write at 16 threads, this script at ``--threads``).
- ``set partitioned by`` writes each partition value of each insert to files of its own, rolled
  at ``target_file_size`` (plus up to one row group), so a period delete still drops whole files.
- ``compact`` runs ``ducklake_merge_adjacent_files`` after the inserts: it merges adjacent files
  of one partition value while their summed size stays under ``target_file_size``, sorting each
  merged file by the table's sort key; it never splits a file. A later period delete then writes
  delete files.

Each layout is measured: files, bytes, row groups, bytes per column, compression against the
baseline (the slice as the build lays it out today: no sort, no partition, the lake's options)
and, per probe predicate, what a remote reader fetches. The scratch lake is served over HTTP
with Range by a local server and attached the way the published lake is read, so DuckLake's file
pruning on catalog stats and the parquet reader's row group pruning both happen for real; the
server's log gives the files opened, the row groups any byte was read of, the requests and the
bytes. A probe runs twice remotely, ``select *`` (hashing every column of the matched rows) and
``count(*)`` (the predicate's columns only), and three times locally for wall time (the best).
Sizes are projected to the whole table (bytes by rows; files by periods, or by bytes after
``compact``) and flagged against the 25 MiB Pages limit and the ~20 MB target.

The readable report goes to stderr, the JSON ``Report`` to stdout. The scratch directory is
deleted at the end unless ``--keep``.
"""

import json
import math
import re
import resource
import shutil
import sys
import threading
import time
import uuid
from collections.abc import Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Annotated, ClassVar, Final, Literal, NamedTuple, TypedDict, override
from urllib.parse import unquote

import duckdb
from cyclopts import App, Parameter
from loguru import logger

from duckdata import LINEAGE, open_lake
from duckdata.registry import table

SCRATCH: Final = Path("/tmp/claude-1000/s/356308408379/scratchpad/layout-eval")  # noqa: S108
"""Where each run makes a directory of its own, deleted at the end: the session's scratchpad."""
LIMIT_MIB: Final = 25.0
"""Cloudflare Pages serves no asset over 25 MiB, and the lake is published there."""
NEAR_LIMIT_MIB: Final = 23.5
"""A file this close to the limit is about one row group of overshoot away from it."""
TARGET_BYTES: Final = (15_000_000, 25_000_000)
"""The projected average file should land within 20 MB +- 5 MB."""

type Dataset = Literal["bls.qcew", "ffiec.hmda"]
type OptionName = Literal[
    "target_file_size",
    "parquet_row_group_size",
    "parquet_row_group_size_bytes",
    "parquet_compression",
    "parquet_compression_level",
    "parquet_version",
]
type Flag = Literal[
    "over_limit",  # a file over LIMIT_MIB
    "near_limit",  # a file over NEAR_LIMIT_MIB
    "avg_off_target",  # the projected average file outside TARGET_BYTES
    "interleaved_runs",  # sorted + partitioned + not compacted, at threads > 1
    "delete_files",  # a delete file in the layout
    "rows_differ",  # the layout's (count, hash) is not the baseline's
]
MIRRORED: Final[frozenset[str]] = frozenset(
    {
        "target_file_size",
        "parquet_row_group_size",
        "parquet_row_group_size_bytes",
        "parquet_compression",
        "parquet_compression_level",
        "parquet_version",
    }
)
"""The lake options a scratch DuckLake copies, at the most specific scope that applies."""


class Candidate(NamedTuple):
    """One layout: ``name|sort=a,b|partition=c|target_file_size=20MB|compact`` on the CLI."""

    name: str
    sort: tuple[str, ...]
    partition: tuple[str, ...]
    options: tuple[tuple[OptionName, str], ...]
    compact: bool


class Slice(NamedTuple):
    """What the run reads of the lake: the slice, the whole table's size, the lake's options."""

    source: str  # the table at the pinned snapshot
    columns: list[str]
    key: str  # the period columns, as SQL: "year, quarter"
    where: str
    periods: list[tuple[int, ...]]
    rows: int
    table_rows: int
    table_periods: list[int]  # the rows of each period of the whole table
    mirrored: dict[str, str]


class Written(NamedTuple):
    """One layout as written into the scratch lake."""

    seconds: float
    per_period: list[int]  # the files each period's insert wrote
    target: int  # the table's target_file_size, bytes
    table_groups: list[int]  # rows per file group of the whole table: (period, partition) or,
    slice_groups: list[int]  # compacted, partition alone; and of the slice
    files: list[tuple[int, int, int]]  # (rows, bytes, row groups) per live data file
    delete_files: int
    column_bytes: dict[str, int]
    max_row_group: int


class Fetch(TypedDict):
    """What a remote reader fetched for one query, from the HTTP server's log."""

    files: int
    row_groups: int
    requests: int
    bytes: int


class Probe(TypedDict):
    """One probe predicate against one layout."""

    where: str
    rows: int
    all_columns: Fetch
    filter_columns: Fetch
    local_ms: float


class Projection(TypedDict):
    """The layout's size scaled to the whole table."""

    files: int
    bytes: int
    avg_file_mib: float
    slice_model_files: int  # the same model run on the slice: compare with the layout's files


class Layout(TypedDict):
    """One candidate's measurements over the slice."""

    candidate: str
    sort: list[str]
    partition: list[str]
    options: dict[OptionName, str]
    compact: bool
    write_s: float
    files_per_period: list[int]
    files: int
    delete_files: int
    rows: int
    row_groups: int
    bytes: int
    max_file_mib: float
    avg_file_mib: float
    max_row_group_mib: float
    bytes_per_row: float
    vs_baseline: float
    column_bytes: dict[str, int]
    projected: Projection
    flags: list[Flag]
    probes: list[Probe]


class Live(TypedDict):
    """The table's live files in the lake today."""

    files: int
    bytes: int
    max_file_mib: float
    avg_file_mib: float


class Report(TypedDict):
    """The whole run, printed to stdout as JSON."""

    table: str
    snapshot: int
    slice: str
    periods: list[str]
    slice_rows: int
    table_rows: int
    table_periods: int
    mirrored_options: dict[str, str]
    memory_limit: str
    threads: int
    peak_rss_mib: int
    elapsed_s: float
    live: Live
    layouts: list[Layout]


class RangeServer(BaseHTTPRequestHandler):
    """Serve ``root`` read-only with single-range GETs, logging ``(path, start, length)``."""

    root: ClassVar[Path] = Path()
    fetched: ClassVar[list[tuple[str, int, int]]] = []

    @override
    def log_message(self, format: str, *args: object) -> None:
        """Quiet: the log that matters is ``fetched``."""

    def do_HEAD(self) -> None:
        """Headers only."""
        self._send(body=False)

    def do_GET(self) -> None:
        """The file, or the one byte range asked for."""
        self._send(body=True)

    def _send(self, *, body: bool) -> None:
        path: Path = (self.root / unquote(self.path.split("?")[0]).lstrip("/")).resolve()
        if not path.is_file() or not path.is_relative_to(self.root):
            self.send_error(404)
            return
        size: int = path.stat().st_size
        match re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or ""):
            case None:
                start, end = 0, size - 1
                self.send_response(200)
            case m:
                start = int(m[1]) if m[1] else size - int(m[2])
                end = min(int(m[2]), size - 1) if m[1] and m[2] else size - 1
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        if body:
            self.fetched.append((str(path.relative_to(self.root)), start, end - start + 1))
            with path.open("rb") as f:
                f.seek(start)
                self.wfile.write(f.read(end - start + 1))


def parse_candidate(spec: str, columns: Sequence[str]) -> Candidate:
    """``name|sort=a,b desc|partition=c|<option>=<value>|compact`` as a ``Candidate``.

    ``ValueError`` for a bad name, an unknown key, an expression naming no column of the table or
    naming a lineage column (``dd_*``): those are never sort or partition keys.
    """
    name, *parts = [p.strip() for p in spec.split("|")]
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", name) or name == "baseline":
        raise ValueError(f"{spec!r}: a candidate's name is [a-z_][a-z0-9_]*, not 'baseline'")
    sort: tuple[str, ...] = ()
    partition: tuple[str, ...] = ()
    options: list[tuple[OptionName, str]] = []
    compact: bool = False
    for part in parts:
        key, _, value = (s.strip() for s in part.partition("="))
        match key:
            case "compact":
                compact = True
            case "sort":
                sort = tuple(v.strip() for v in value.split(","))
            case "partition":
                partition = tuple(v.strip() for v in value.split(","))
            case (
                "target_file_size"
                | "parquet_row_group_size"
                | "parquet_row_group_size_bytes"
                | "parquet_compression"
                | "parquet_compression_level"
                | "parquet_version"
            ) as option:
                options.append((option, value))
            case _:
                raise ValueError(f"{spec!r}: unknown key {key!r}")
    for expr in (*sort, *partition):
        named: list[str] = [c for c in columns if re.search(rf"\b{c}\b", expr)]
        if not named or any(c in LINEAGE for c in named):
            raise ValueError(f"{spec!r}: {expr!r} names no column of the table, or a lineage one")
    return Candidate(name, sort, partition, tuple(options), compact)


def _ints(con: duckdb.DuckDBPyConnection, sql: str, params: Sequence[object] = ()) -> list[int]:
    """The one row ``sql`` returns, each value an int (``0`` for a null aggregate)."""
    match con.execute(sql, list(params)).fetchall():
        case [tuple() as row]:
            return [v if isinstance(v, int) else 0 for v in row]
        case other:
            raise ValueError(f"expected one row from {sql!r}, got {len(other)}")


def _sized(option: str, value: str) -> str:
    """A size option's bare byte count as ``<n>B``: the lake stores it bare, but refuses it so."""
    bytes_: bool = option in {"target_file_size", "parquet_row_group_size_bytes"}
    return f"{value}B" if bytes_ and value.isdigit() else value


def read_slice(
    con: duckdb.DuckDBPyConnection, dataset: Dataset, name: str, where: str | None
) -> tuple[Slice, int, Live]:
    """Pin the lake's snapshot and read what the run needs of ``name``: (slice, snapshot, live).

    ``where`` defaults to the two latest complete years of a QCEW table (the latest is partial),
    the latest activity year of an HMDA table. The lake's options are resolved global, then
    schema, then table; ``data_inlining_row_limit`` is not mirrored (the scratch lake inlines
    nothing).
    """
    full: str = table("data", dataset, name)
    schema: str = f"data.{dataset}"
    (snapshot,) = _ints(con, "select id from ducklake_current_snapshot('lake')")
    source: str = f"{full} at (version => {snapshot})"
    columns: list[str] = [
        c
        for (c, *_) in con.execute(f"describe select * from {source}").fetchall()  # noqa: S608
        if isinstance(c, str)
    ]
    key: str = (
        "year, quarter"
        if "quarter" in columns
        else "activity_year"
        if "activity_year" in columns
        else "year"
    )
    if where is None:
        (latest,) = _ints(con, f"select max({key.partition(',')[0]}) from {source}")  # noqa: S608
        where = (
            f"activity_year = {latest}"
            if dataset == "ffiec.hmda"
            else f"year between {latest - 2} and {latest - 1}"
        )
    periods: list[tuple[int, ...]] = [
        tuple(v if isinstance(v, int) else 0 for v in row)
        for row in con.execute(
            f"select distinct {key} from {source} where {where} order by all"  # noqa: S608
        ).fetchall()
    ]
    (rows,) = _ints(con, f"select count(*) from {source} where {where}")  # noqa: S608
    if not rows:
        raise ValueError(f"{full}: no row passes `{where}`")
    table_periods: list[int] = [
        n
        for (n,) in con.execute(
            f"select count(*) from {source} group by {key} order by all"  # noqa: S608
        ).fetchall()
        if isinstance(n, int)
    ]
    table_rows: int = sum(table_periods)
    files, size, biggest = _ints(
        con,
        "select count(*), sum(data_file_size_bytes), max(data_file_size_bytes) "
        "from ducklake_list_files('lake', ?, schema => ?)",
        [name, schema],
    )
    scopes: dict[str, int] = {"GLOBAL": 0, "SCHEMA": 1, "TABLE": 2}
    found: list[tuple[str, str, str, str]] = sorted(
        (
            (o, v, s, (e or "").replace('"', ""))
            for o, v, s, e in con.execute(
                "select option_name, value, scope, scope_entry from ducklake_options('lake')"
            ).fetchall()
            if isinstance(o, str)
            and isinstance(v, str)
            and isinstance(s, str)
            and (e is None or isinstance(e, str))
        ),
        key=lambda r: scopes.get(r[2], 3),
    )
    mirrored: dict[str, str] = {
        o: v
        for o, v, s, e in found
        if o in MIRRORED
        and (
            s == "GLOBAL"
            or (s == "SCHEMA" and e == schema)
            or (s == "TABLE" and e == f"{schema}.{name}")
        )
    }
    live: Live = Live(
        files=files,
        bytes=size,
        max_file_mib=round(biggest / 2**20, 2),
        avg_file_mib=round(size / max(files, 1) / 2**20, 2),
    )
    return (
        Slice(source, columns, key, where, periods, rows, table_rows, table_periods, mirrored),
        snapshot,
        live,
    )


def write(
    con: duckdb.DuckDBPyConnection, run: Path, s: Slice, candidates: Sequence[Candidate]
) -> tuple[dict[str, Written], dict[str, list[tuple[int, int]]]]:
    """Write the slice once per candidate into a scratch DuckLake at ``run``, measure, detach.

    Returns each candidate's ``Written`` and, per data file (its path under ``run/data``), each
    row group's byte span ``[first, last + 1)``: what maps a fetched range to row groups.
    """
    con.execute(
        "attach ? as scratch (data_path ?)",
        [f"ducklake:{run / 'catalog.ducklake'}", f"{run / 'data'}/"],
    )
    con.execute("call scratch.set_option('data_inlining_row_limit', 0)")
    for option, value in s.mirrored.items():
        con.execute("call scratch.set_option(?, ?)", [option, _sized(option, value)])
    written: dict[str, Written] = {}
    groups: dict[str, list[tuple[int, int]]] = {}
    for c in candidates:
        target: str = f"scratch.main.{c.name}"
        con.execute(f"create table {target} as from {s.source} limit 0")
        for option, value in c.options:
            con.execute(
                "call scratch.set_option(?, ?, table_name => ?)",
                [option, _sized(option, value), c.name],
            )
        if c.sort:
            con.execute(f"alter table {target} set sorted by ({', '.join(c.sort)})")
        if c.partition:
            con.execute(f"alter table {target} set partitioned by ({', '.join(c.partition)})")
        started: float = time.monotonic()
        per_period: list[int] = []
        held: int = 0
        for period in s.periods:  # one insert and snapshot per period, as the builds write
            con.execute(
                f"insert into {target} from {s.source} "
                f"where ({s.where}) and ({s.key}) = ({', '.join('?' * len(period))})",
                list(period),
            )
            (now,) = _ints(con, "select count(*) from ducklake_list_files('scratch', ?)", [c.name])
            per_period.append(now - held)
            held = now
        merges: int = 0
        while (
            c.compact
            and merges < 10
            and con.execute("call ducklake_merge_adjacent_files('scratch', ?)", [c.name]).fetchall()
        ):
            merges += 1
        seconds: float = time.monotonic() - started
        partitions: str = "".join(f", {p}" for p in c.partition)
        grouping: str = (
            (partitions.removeprefix(", ") or "true") if c.compact else s.key + partitions
        )
        paths: list[str] = [
            p
            for (p,) in con.execute(
                "select data_file from ducklake_list_files('scratch', ?)", [c.name]
            ).fetchall()
            if isinstance(p, str)
        ]
        biggest: int = 0
        for file, lo, hi in con.execute(
            "select file_name, min(coalesce(nullif(dictionary_page_offset, 0), data_page_offset)), "
            "max(coalesce(nullif(dictionary_page_offset, 0), data_page_offset) "
            "+ total_compressed_size) from parquet_metadata(?) group by file_name, row_group_id "
            "order by file_name, row_group_id",
            [paths],
        ).fetchall():
            if isinstance(file, str) and isinstance(lo, int) and isinstance(hi, int):
                groups.setdefault(str(Path(file).relative_to(run / "data")), []).append((lo, hi))
                biggest = max(biggest, hi - lo)
        written[c.name] = Written(
            seconds=seconds,
            per_period=per_period,
            target=_ints(
                con,
                "select value::bigint from ducklake_options('scratch') where option_name = "
                "'target_file_size' and (scope = 'GLOBAL' or scope_entry = ?) "
                "order by scope = 'TABLE' desc limit 1",
                [f"main.{c.name}"],
            )[0],
            table_groups=[
                n
                for (n,) in con.execute(
                    f"select count(*) from {s.source} group by {grouping}"  # noqa: S608
                ).fetchall()
                if isinstance(n, int)
            ],
            slice_groups=[
                n
                for (n,) in con.execute(
                    f"select count(*) from {s.source} where {s.where} group by {grouping}"  # noqa: S608
                ).fetchall()
                if isinstance(n, int)
            ],
            files=[
                (n, size, rgs)
                for n, size, rgs in con.execute(
                    "select f.record_count, f.file_size_bytes, f.row_group_count "
                    "from __ducklake_metadata_scratch.ducklake_data_file f "
                    "join __ducklake_metadata_scratch.ducklake_table t using (table_id) "
                    "where t.table_name = ? and t.end_snapshot is null and f.end_snapshot is null",
                    [c.name],
                ).fetchall()
                if isinstance(n, int) and isinstance(size, int) and isinstance(rgs, int)
            ],
            delete_files=_ints(
                con, "select count(delete_file) from ducklake_list_files('scratch', ?)", [c.name]
            )[0],
            column_bytes={
                col: n
                for col, n in con.execute(
                    "select path_in_schema, sum(total_compressed_size)::bigint "
                    "from parquet_metadata(?) group by all order by 2 desc",
                    [paths],
                ).fetchall()
                if isinstance(col, str) and isinstance(n, int)
            },
            max_row_group=biggest,
        )
        logger.info(
            f"{c.name}: {len(written[c.name].files)} files in {seconds:.1f} s, "
            f"{merges} merge passes"
        )
    con.execute("detach scratch")
    return written, groups


def probe(
    con: duckdb.DuckDBPyConnection,
    run: Path,
    candidates: Sequence[Candidate],
    probes: Sequence[str],
    groups: dict[str, list[tuple[int, int]]],
) -> tuple[dict[str, tuple[int, int]], dict[str, list[Probe]]]:
    """Each candidate's (count, hash) and its probes: local wall time, then fetches over HTTP.

    The scratch lake is attached read-only twice in turn: on its local files for the wall time
    (best of three), then with its ``data_path`` overridden to a local HTTP server with Range,
    as the published lake is read, for what each query fetches.
    """
    hashed: str = "select count(*), bit_xor(hash(t)) from scratch.main.{} t where {}"
    con.execute("attach ? as scratch (read_only)", [f"ducklake:{run / 'catalog.ducklake'}"])
    checks: dict[str, tuple[int, int]] = {}
    timed: dict[tuple[str, int], tuple[int, float]] = {}
    for c in candidates:
        n, h = _ints(con, hashed.format(c.name, "true"))
        checks[c.name] = (n, h)
        for i, p in enumerate(probes):
            best: float = float("inf")
            rows: int = 0
            for _ in range(3):
                started: float = time.monotonic()
                rows, _ = _ints(con, hashed.format(c.name, p))
                best = min(best, time.monotonic() - started)
            timed[c.name, i] = (rows, best * 1000)
    con.execute("detach scratch")
    RangeServer.root = run / "data"
    server: ThreadingHTTPServer = ThreadingHTTPServer(("127.0.0.1", 0), RangeServer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        con.execute("load httpfs")
        con.execute(
            "attach ? as scratch (read_only, data_path ?, override_data_path true)",
            [f"ducklake:{run / 'catalog.ducklake'}", f"http://127.0.0.1:{server.server_port}/"],
        )
        results: dict[str, list[Probe]] = {}
        for c in candidates:
            results[c.name] = []
            for i, p in enumerate(probes):
                pair: list[Fetch] = []
                for sql in (
                    hashed.format(c.name, p),
                    f"select count(*) from scratch.main.{c.name} where {p}",  # noqa: S608
                ):
                    RangeServer.fetched.clear()
                    con.execute(sql).fetchall()
                    log: list[tuple[str, int, int]] = list(RangeServer.fetched)
                    pair.append(
                        Fetch(
                            files=len({path for path, _, _ in log}),
                            row_groups=len(
                                {
                                    (path, g)
                                    for path, start, length in log
                                    for g, (lo, hi) in enumerate(groups.get(path, []))
                                    if start < hi and lo < start + length
                                }
                            ),
                            requests=len(log),
                            bytes=sum(n for _, _, n in log),
                        )
                    )
                results[c.name].append(
                    Probe(
                        where=p,
                        rows=timed[c.name, i][0],
                        all_columns=pair[0],
                        filter_columns=pair[1],
                        local_ms=round(timed[c.name, i][1], 1),
                    )
                )
        con.execute("detach scratch")
    finally:
        server.shutdown()
        server.server_close()
    return checks, results


def render(report: Report) -> str:
    """The report as tables: one row per layout, then one table per probe."""
    live: Live = report["live"]
    out: list[str] = [
        (
            f"{report['table']} @ snapshot {report['snapshot']}: slice `{report['slice']}`, "
            f"{report['slice_rows']:,} of {report['table_rows']:,} rows, "
            f"{len(report['periods'])} of {report['table_periods']} periods. Live: "
            f"{live['files']} files, {live['bytes'] / 1e6:,.1f} MB, max {live['max_file_mib']} "
            f"MiB, avg {live['avg_file_mib']} MiB. Lake options: {report['mirrored_options']}"
        ),
        "",
        (
            f"{'layout':<20}{'files':>6}{'MB':>9}{'maxMiB':>8}{'avgMiB':>8}{'rgs':>6}{'B/row':>8}"
            f"{'vs base':>8}{'write s':>8}{'proj files':>11}{'proj avgMiB':>12}  flags"
        ),
    ]
    out += [
        f"{lay['candidate']:<20}{lay['files']:>6}{lay['bytes'] / 1e6:>9.1f}"
        f"{lay['max_file_mib']:>8.2f}{lay['avg_file_mib']:>8.2f}{lay['row_groups']:>6}"
        f"{lay['bytes_per_row']:>8.2f}{lay['vs_baseline']:>8.3f}{lay['write_s']:>8.1f}"
        f"{lay['projected']['files']:>11}{lay['projected']['avg_file_mib']:>12.2f}  "
        f"{','.join(lay['flags'])}"
        for lay in report["layouts"]
    ]
    for i, where in enumerate(p["where"] for p in report["layouts"][0]["probes"]):
        out += [
            "",
            f"probe {i}: where {where}  (select *: files, row groups, GETs, MB; count(*): ...)",
            (
                f"{'layout':<20}{'rows':>11}{'files':>7}{'rgs':>6}{'GETs':>6}{'MB':>9}"
                f"{'files':>7}{'rgs':>6}{'MB':>9}{'local ms':>10}"
            ),
        ]
        out += [
            f"{lay['candidate']:<20}{pr['rows']:>11,}{pr['all_columns']['files']:>7}"
            f"{pr['all_columns']['row_groups']:>6}{pr['all_columns']['requests']:>6}"
            f"{pr['all_columns']['bytes'] / 1e6:>9.2f}{pr['filter_columns']['files']:>7}"
            f"{pr['filter_columns']['row_groups']:>6}{pr['filter_columns']['bytes'] / 1e6:>9.2f}"
            f"{pr['local_ms']:>10.1f}"
            for lay in report["layouts"]
            for pr in [lay["probes"][i]]
        ]
    out.append(f"\npeak RSS {report['peak_rss_mib']} MiB, {report['elapsed_s']} s")
    return "\n".join(out)


app: Final = App(
    name="layout_eval",
    help="Judge candidate sort/partition layouts of one clean lake table off the lake.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
)


@app.default
def evaluate(
    dataset: Dataset,
    name: str,
    *,
    candidate: Annotated[list[str], Parameter(alias="-c")] = [],  # noqa: B006 cyclopts reads it
    probe_: Annotated[list[str], Parameter(name="--probe", alias="-p")] = [],  # noqa: B006
    where: str | None = None,
    memory_limit: str = "1500MB",
    threads: int = 2,
    scratch: Path = SCRATCH,
    keep: bool = False,
) -> None:
    """Write a slice of lake.data.<dataset>.<name> once per layout into a scratch DuckLake; compare.

    Run from the repo root with the lake's .env loaded; the lake is only read. Prints a readable
    report on stderr and the JSON report on stdout.

    Parameters
    ----------
    dataset
        The table's ``<source>.<dataset>``.
    name
        The table, e.g. ``state_quarterly`` or ``loans``.
    candidate
        A layout, repeatable: ``name|sort=a,b|partition=c|<option>=<value>|compact``, ``|``
        between parts, ``,`` between columns. A sort item may be ``col desc``, a partition item
        ``col`` or ``year(col)``. Options are table-level: target_file_size,
        parquet_row_group_size, parquet_row_group_size_bytes, parquet_compression,
        parquet_compression_level, parquet_version. ``compact`` runs
        ducklake_merge_adjacent_files after the inserts. The baseline is always measured first.
    probe_
        A SQL where-clause over the table's columns, repeatable: what a typical query filters on.
    where
        The slice, a where-clause. Defaults to the two latest complete years of a QCEW table and
        the latest activity_year of an HMDA table.
    memory_limit, threads
        DuckDB's, for the run's connection; it spills under the run's scratch directory.
    scratch
        Where the run's own directory is made (and deleted).
    keep
        Keep the run's directory (its path is logged) instead of deleting it.
    """
    began: float = time.monotonic()
    run: Path = scratch.resolve() / f"{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
    (run / "data").mkdir(parents=True)
    (run / "tmp").mkdir()
    logger.info(f"scratch: {run}")
    try:
        with open_lake("read") as con:
            con.execute(f"set memory_limit = '{memory_limit}'")
            con.execute(f"set threads = {threads}")
            con.execute(f"set temp_directory = '{run / 'tmp'}'")
            con.execute("set enable_external_file_cache = false")
            s, snapshot, live = read_slice(con, dataset, name, where)
            logger.info(
                f"{s.source}: slice `{s.where}` = {s.rows:,} of {s.table_rows:,} rows, "
                f"{len(s.periods)} of {len(s.table_periods)} periods; lake options {s.mirrored}"
            )
            candidates: list[Candidate] = [
                Candidate("baseline", (), (), (), compact=False),
                *(parse_candidate(c, s.columns) for c in candidate),
            ]
            if len({c.name for c in candidates}) != len(candidates):
                raise ValueError("candidate names must be distinct")
            written, groups = write(con, run, s, candidates)
            checks, probes = probe(con, run, candidates, probe_, groups)
    finally:
        if keep:
            logger.info(f"kept {run}")
        else:
            shutil.rmtree(run, ignore_errors=True)
    base: int = sum(size for _, size, _ in written["baseline"].files)
    layouts: list[Layout] = []
    for c in candidates:
        w: Written = written[c.name]
        total: int = sum(size for _, size, _ in w.files)
        biggest: float = max(size for _, size, _ in w.files) / 2**20
        projected_bytes: int = round(total * s.table_rows / s.rows)
        # each insert writes each partition value of its period to files of its own, rolled at
        # the target: ceil(rows x bytes/row / target) per (period, partition value). Compacted,
        # the slice's files scale by rows, but no fewer than one per partition value.
        projected_files, slice_model = (
            (
                max(len(w.table_groups), round(len(w.files) * s.table_rows / s.rows)),
                max(len(w.slice_groups), len(w.files)),
            )
            if c.compact
            else (
                sum(max(1, math.ceil(n * total / s.rows / w.target)) for n in w.table_groups),
                sum(max(1, math.ceil(n * total / s.rows / w.target)) for n in w.slice_groups),
            )
        )
        flags: list[Flag] = [
            *(["over_limit"] if biggest > LIMIT_MIB else []),
            *(["near_limit"] if NEAR_LIMIT_MIB < biggest <= LIMIT_MIB else []),
            *(
                ["avg_off_target"]
                if not TARGET_BYTES[0] <= projected_bytes / projected_files <= TARGET_BYTES[1]
                else []
            ),
            *(
                ["interleaved_runs"]
                if c.sort and c.partition and not c.compact and threads > 1
                else []
            ),
            *(["delete_files"] if w.delete_files else []),
            *(["rows_differ"] if checks[c.name] != checks["baseline"] else []),
        ]
        layouts.append(
            Layout(
                candidate=c.name,
                sort=list(c.sort),
                partition=list(c.partition),
                options=dict(c.options),
                compact=c.compact,
                write_s=round(w.seconds, 2),
                files_per_period=w.per_period,
                files=len(w.files),
                delete_files=w.delete_files,
                rows=sum(n for n, _, _ in w.files),
                row_groups=sum(r for _, _, r in w.files),
                bytes=total,
                max_file_mib=round(biggest, 2),
                avg_file_mib=round(total / len(w.files) / 2**20, 2),
                max_row_group_mib=round(w.max_row_group / 2**20, 2),
                bytes_per_row=round(total / s.rows, 2),
                vs_baseline=round(total / base, 4),
                column_bytes=w.column_bytes,
                projected=Projection(
                    files=projected_files,
                    bytes=projected_bytes,
                    avg_file_mib=round(projected_bytes / projected_files / 2**20, 2),
                    slice_model_files=slice_model,
                ),
                flags=flags,
                probes=probes[c.name],
            )
        )
    report: Report = Report(
        table=table("data", dataset, name),
        snapshot=snapshot,
        slice=s.where,
        periods=["/".join(str(v) for v in p) for p in s.periods],
        slice_rows=s.rows,
        table_rows=s.table_rows,
        table_periods=len(s.table_periods),
        mirrored_options=s.mirrored,
        memory_limit=memory_limit,
        threads=threads,
        peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
        elapsed_s=round(time.monotonic() - began, 1),
        live=live,
        layouts=layouts,
    )
    print(render(report), file=sys.stderr)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    app()
