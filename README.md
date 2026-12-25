# DuckData - A complete data stack accessible from the browser

**[ducklake 1.1](https://ducklake.select/docs/stable/)** & **[duckdb 2.0](https://duckdb.org/docs/2.0/)**

`uv` & `vite+` managed monorepo.

## `uv` Packages/

`niquests` data extraction, type-checked with `pyrefly`.

- `dd_scrape` DuckData scrape, extracts data from sources landing it with minimal transformation into the lake, and pulls published lake files
- `dd_clean` DuckData clean, transformations and quality checks to turn raw data sources into analytics ready tables
- `packages/dd_flock` DuckData flock, publishes a ducklake to cloudflare pages
- `packages/incubate` DuckData incubation - migrations for the duckdata ducklake

## `vite+` Apps/

- [`apps/dd-chart`](https://chart.mallard.fish) Duckdata Charts - in-browser dashboards built with the lake data
- [`apps/dd-console`](https://console.mallard.fish) Duckdata Console - duckdb-wasm SQL console and schema inspection
- [`packages/duckdb_pyodide`](https://notebook.mallard.fish) Duckdata Notebooks - jupyterlite server with duckdb-2.0 & more
- [`apps/dd-docs`](https://docs.mallard.fish) Documentation and knowledge base as an Astro static site

## Working on the lake

```
just pull raw bls ces                # on a machine without the lake's files: download lake.raw's
just pull clean bls ces              # and lake.data's
just scrape --if-changed bls ces     # ask the source, land what is new in lake.raw
just build bls ces                   # build lake.data from it
just publish-lake                    # put it online
```

`just --list` has every recipe, [the runbook](docs/dev/scrape-and-build-runbook.md) what each dataset takes.

## `docs/` Documentation

- `docs/knowledge-base` Everything we know about the data we source
- `docs/sourcing` Where we source our data
