# Architecture

duckdata is a uv monorepo around one local [DuckLake](https://ducklake.select/): scrapers land
source files in `<producer>.raw`, cleaners build `<producer>.data` from them, and SQL migrations
own the schemas. Every tool runs from the repo root, because all lake paths are cwd-relative.

```mermaid
flowchart LR
    src["source files<br/>bls.gov, files.ffiec.cfpb.gov"]
    cache[".cache/&lt;producer&gt;_&lt;stamp&gt;/<br/>&lt;name&gt;_&lt;Last-Modified&gt;.gz"]
    raw["lake.&lt;producer&gt;.raw.*<br/>bls.raw, hmda.raw"]
    data["lake.&lt;producer&gt;.data.*<br/>bls.data (OEWS only)"]
    src -- "dd-scrape: 1. download" --> cache
    cache -- "dd-scrape: 2. polars stream, 1 txn" --> raw
    raw -. "Last-Modified held, vs HEAD" .-> src
    raw -- "dd-clean bls build" --> data
```

The cache and the raw sink are sequential, not parallel: `fetch` first writes the whole file
gzipped into the run directory, then polars scans that cached file and DuckDB pulls it as an Arrow
stream into the lake. The cache is write-only lineage: no later run reads it, and "is this file
unchanged?" is answered by the lake (the `dd_src_modified_at` its rows carry, compared for equality
with a `HEAD`'s `Last-Modified`; `--force` skips the check). An unchanged file is neither downloaded
nor sunk. HMDA stops at `lake.hmda.raw`; `bls.data` holds only the OEWS tables so far.

## Physical layout

| path | what | written by |
|---|---|---|
| `duckdata/catalog.sqlite` | DuckLake catalog (SQLite); attach target `ducklake:sqlite:duckdata/catalog.sqlite` | `incubate init` (`incubator/egg.sql`) |
| `duckdata/` (other files) | the lake's parquet data (`data_path 'duckdata/'`, must never change) | DuckLake |
| `duckdata/incubator.duckdb` | migration state, schema `incubator`: tables `migrations`, `repeatables` | `incubate` |
| `.cache/<producer>_<YYYYMMDDTHHMMSSZ>/` | one directory per `fetch` run, raw downloads as `.gz` | `dd-scrape` |

`duckdata/` and `.cache/` are git-ignored generated state; `just clean-slate` deletes both and
`just seed` rebuilds (`incubate init`, `incubate migrate`, `dd-scrape bls fetch`). The attach target
is spelled in three places that must agree: `duckdata.LAKE`, `incubator.lake_database()` and
`incubator/egg.sql`. The lake is always attached under the alias `lake`.

## Schemas

DuckLake schemas are nested: `lake.<producer>.raw.<table>` and `lake.<producer>.data.<table>`.

- `<producer>.raw`: one source file (or file kind) per table, close to source, plus lineage.
  `oe.series` -> `lake.bls.raw.oe_series`; `hmda.snapshot_2025_lar` -> a partition of `lake.hmda.raw.lar`.
- `<producer>.data`: analysis-ready tables (`lake.bls.data.oews_national`, `oews_geo`), typed
  measures, NOT NULL on everything but the measures.

## Packages

| package | step | notes |
|---|---|---|
| `packages/incubate` + `incubator/` | create the lake, apply migrations | data-agnostic; does not depend on `duckdata` |
| `packages/duckdata` | shared lake access | `LAKE`, `open_lake("read" \| "write")` (UTC session), `transaction(con)` |
| `packages/dd_scrape` | source -> cache -> `<producer>.raw` | `dd-scrape bls \| hmda`; polars, streamed into DuckDB |
| `packages/dd_clean` | `<producer>.raw` -> `<producer>.data` | `dd-clean bls describe \| build`; narwhals over DuckDB relations |

`dd_scrape` and `dd_clean` reach the lake only through `duckdata`. Each sink is one transaction, so
one DuckLake snapshot or nothing: a sink commits only if the rows written equal an independent count
of the file, and a failed run is repaired by rerunning it.

## Raw table conventions

- Lineage stamps, the last two columns of every raw table, `timestamptz`, never null:
  `dd_extracted_at` (run start, whole UTC seconds, same instant as the run directory's stamp) and
  `dd_src_modified_at` (the server's `Last-Modified`, same instant as the cached file's stamp).
- BLS `time.series` files (`oe`, `ce`, `sm`): one unpartitioned table per file, created by the sink
  itself with `create or replace table`, replaced whole on every fetch.
- QCEW and HMDA: files of one kind share a migration-declared table with a `filename` column,
  `partitioned by (filename)`; a sink deletes and inserts exactly one file's rows (QCEW `--quarter`:
  one quarter of them). The sink never creates these tables.
- `bls.data` writes replace whole years (`delete ... where year in (...)` then insert) and carry
  the latest lineage stamps of the raw rows they were built from.
- `target_file_size` is 20 MB lake-wide (V3). Replaced data stays on disk as time-travel history
  until snapshots are expired.

## Migrations

`incubate` is flyway-named and up-only: `V<n>__<desc>.sql` runs once in version order,
`R__<desc>.sql` re-runs on every `migrate` (none exist yet), and `egg.sql` (run by `incubate init`,
idempotent, never recorded) hatches the lake. Each applied file is recorded with `applied_at` and
the repo's git commit. Files are not wrapped in a transaction: a failing file is not recorded, but
its earlier statements stay applied.

Schema changes are gated by exact-match checks rather than by the sinks adapting: every declared
table's columns (names, order, types) must equal the schema constant in code (`qcew.file_schema`,
`dd_scrape.hmda.SCHEMAS`, `dd_clean.bls.OEWS_SCHEMAS`), sinks `insert ... by name` into existing
tables, and a `fetch` or `build` against a lake that is not migrated far enough fails. So a schema
change ships as a new `V<n+1>` file together with the code change. `incubate` keeps no checksums, so editing an already-applied file changes nothing in
an existing lake.

| migration | creates |
|---|---|
| `V1__bls_raw_schema` | schemas `bls`, `bls.raw` |
| `V2__bls_data_oews` | schema `bls.data`; `oews_national`, `oews_geo` |
| `V3__lake_target_file_size` | lake option `target_file_size = 20MB` |
| `V4__bls_raw_qcew` | seven `bls.raw.qcew_*` tables, partitioned by `filename` |
| `V5__hmda_raw` | schemas `hmda`, `hmda.raw`; `lar`, `ts`, partitioned by `filename` |

## Other docs in this directory

Plans, kept as written with later changes noted inline:

- [oews-extraction-plan.md](oews-extraction-plan.md), [ces-extraction-plan.md](ces-extraction-plan.md),
  [qcew-extraction-plan.md](qcew-extraction-plan.md), [hmda-extraction-plan.md](hmda-extraction-plan.md):
  how each `dd-scrape` dataset is discovered, fetched and sunk, and why.
- [oews-clean-schema.md](oews-clean-schema.md): design of `bls.data.oews_national` and `oews_geo` and of `dd-clean bls build`.
- [incubate-plan.md](incubate-plan.md): the plan the `incubate` migration tool was built from.

Design notes:

- [duckdata-lake-tooling.md](duckdata-lake-tooling.md): the shared `duckdata` package (`LAKE`, `open_lake`, `transaction`).
- [ducklake-streaming-sink.md](ducklake-streaming-sink.md): measurements behind the polars-to-DuckLake streaming sink.
- [qcew-lake-fit.md](qcew-lake-fit.md): QCEW volume and how it fits the lake (partitioning, file sizes).

What the source data is and means is not documented here: extraction facts are in
[`../sourcing/`](../sourcing/bls/README.md), semantics in [`../knowledge-base/`](../knowledge-base/bls/qcew/README.md).
