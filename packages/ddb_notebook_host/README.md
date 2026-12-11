# ddb-notebook-host

Query the published duckdata DuckLake (https://lake.mallard.fish) from a notebook on
https://notebook.mallard.fish, as polars frames.

```python
from ddb_notebook_host import Lake

lake = await Lake.connect()  # https://lake.mallard.fish/; or Lake.connect("https://other.host/")
lake.sql("select count(*) from duckdata.data.bls.ces.annual")
lake.register("mine", frame)  # a polars frame, as a table SQL can join with the lake
```

`Lake.connect()` attaches `ducklake:https://lake.mallard.fish/catalog.duckdb` as `duckdata`; a URL
passed to it must end in `/` and name a lake published the same way, which allows the notebook
site's origin with CORS. The kernel's own `duckdb` cannot read the lake, so `Lake` starts
duckdb-wasm's blocking build (the DuckDB the console runs, `DUCKDB_WASM_VERSION`) inside the
kernel's worker. It runs only in that kernel: the module imports `pyodide`.

`scripts/publish-notebooks.sh` builds the wheel (`uv build --package ddb-notebook-host`) and the
site build lists it in the site's `pyodide-lock.json`, so the import needs no `%pip install`.
