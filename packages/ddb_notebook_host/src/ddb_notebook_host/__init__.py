"""The published duckdata DuckLake (https://lake.mallard.fish/) from the notebook site's kernel.

The kernel's own duckdb cannot read the lake (no httpfs or ducklake extension, and too old for the
catalog), so `Lake` runs duckdb-wasm's blocking build inside the kernel's Web Worker instead: httpfs
reads the lake with synchronous ranged requests, and each result crosses into polars as Arrow IPC
bytes. The engine's JS and wasm come from jsDelivr and its extensions from extensions.duckdb.org.
The notebook site is another origin than the lake, so every read is a CORS request: the lake's
headers and its preflight Worker (infra/main.tf) are what let it through.
"""

import io
from typing import Protocol, Self

import polars as pl
from pyodide.code import run_js
from pyodide.ffi import to_js

# Must match @duckdb/duckdb-wasm in packages/dd_console/package.json: the console's DuckDB.
DUCKDB_WASM_VERSION = "1.33.1-dev115.0"
_DIST = f"https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@{DUCKDB_WASM_VERSION}/dist"

# Returns run(sql) -> Arrow IPC stream and insert(ipc, name) on one open connection. The wasm is
# 33.75 MB, over the Pages file limit, so it comes from jsDelivr as it does for the console.
_BOOT_JS = """
(async (moduleUrl, wasmUrl) => {
  const m = await import(moduleUrl);
  const db = await m.createDuckDB(
    { base: { mainModule: wasmUrl, mainWorker: "" } }, new m.VoidLogger(), m.BROWSER_RUNTIME);
  await db.instantiate(() => {});
  db.open({});
  const id = db.connect().useUnsafe((_, id) => id);
  return {
    run: (sql) => db.runQuery(id, sql),
    insert: (ipc, name) => db.insertArrowFromIPCStream(id, ipc, { name, create: true }),
  };
})
"""


class _JsBytes(Protocol):
    def to_bytes(self) -> bytes: ...


class _JsDuckDB(Protocol):
    def run(self, sql: str) -> _JsBytes: ...
    def insert(self, ipc: object, name: str) -> None: ...


class Lake:
    """One duckdb-wasm connection with the lake attached read-only as `duckdata`."""

    def __init__(self, db: _JsDuckDB) -> None:
        self._db = db

    @classmethod
    async def connect(cls, lake_url: str = "https://lake.mallard.fish/") -> Self:
        """Start duckdb-wasm in this kernel and attach the lake at `lake_url` (ending in /).

        The default is the published lake. Another lake must be published the same way
        (`catalog.duckdb` and `duckdata/` under `lake_url`) and allow this page's origin with CORS.
        """
        db: _JsDuckDB = await run_js(_BOOT_JS)(
            f"{_DIST}/duckdb-browser-blocking.mjs/+esm", f"{_DIST}/duckdb-base.wasm"
        )
        for statement in (
            # As the console does (packages/dd_console/src/shared/sql.ts): with no spilling, an
            # over-limit query fails with DuckDB's Out of Memory Error instead of growing the tab.
            "SET memory_limit = '2GB'",
            "SET max_temp_directory_size = '0GB'",
            "LOAD httpfs",
            "LOAD ducklake",
            "LOAD json",
            "LOAD icu",
            "SET TimeZone = 'UTC'",
            (
                f"ATTACH 'ducklake:{lake_url}catalog.duckdb' AS duckdata (READ_ONLY, "
                f"DATA_PATH '{lake_url}duckdata/', OVERRIDE_DATA_PATH true)"
            ),
        ):
            db.run(statement)
        return cls(db)

    def sql(self, query: str) -> pl.DataFrame:
        """Run `query` and return its whole result as a polars frame."""
        frame = pl.read_ipc_stream(io.BytesIO(self._db.run(query).to_bytes()))
        # A text column as read panics in to_arrow (and to_pandas); rebuilt by polars, it converts.
        return frame.with_columns(pl.col(pl.String) + "")

    def register(self, name: str, frame: pl.DataFrame) -> None:
        """Copy `frame` into DuckDB as the table `name`, for SQL to join with the lake."""
        sink = io.BytesIO()
        frame.write_ipc_stream(sink, compat_level=pl.CompatLevel.oldest())
        self._db.insert(to_js(sink.getvalue()), name)
