"""Read the published lake with the duckdb this interpreter has, and print what it returned.

Run unchanged in two places, whose `rows` must be equal: the notebook site's kernel (check.mjs
pastes this file into the site's REPL, where duckdb is the wheel build.sh makes) and native DuckDB
(`uv run python packages/duckdb_pyodide/check.py`). Nothing here is specific to the kernel: that is
the point.
"""

import json
import sys
import time

import duckdb
import polars as pl

QUERY = (
    "select year, employment from duckdata.data.bls.ces.annual "
    "where industry_code = '00000000' order by year desc limit 5"
)

started = time.perf_counter()
duckdb.sql("attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only)")
attached = time.perf_counter()
# Through the Arrow C stream interface: .pl() and .arrow() need pyarrow, which the kernel would
# have to download with numpy and pandas (about 17 MB).
first = pl.DataFrame(duckdb.sql(QUERY))
queried = time.perf_counter()
again = pl.DataFrame(duckdb.sql(QUERY))
repeated = time.perf_counter()
print(
    "CHECK",
    json.dumps(
        {
            "duckdb": duckdb.__version__,
            "platform": duckdb.execute("pragma platform").fetchall()[0][0],
            "extensions": [
                name
                for (name,) in duckdb.execute(
                    "select extension_name from duckdb_extensions() where loaded order by all"
                ).fetchall()
            ],
            "rows": first.rows(),
            "same_again": first.equals(again),
            "attach_s": round(attached - started, 3),
            "first_query_s": round(queried - attached, 3),
            "repeat_query_s": round(repeated - queried, 3),
            # A timestamptz into Python needs zoneinfo's data: the wheel's tzdata dependency.
            "now": duckdb.execute("select now()").fetchall()[0][0].isoformat(),
            "pyarrow": "pyarrow" in sys.modules,
            "ddb_notebook_host": "ddb_notebook_host" in sys.modules,
        }
    ),
)
