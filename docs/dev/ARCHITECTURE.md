# Architecture

duckdata is a uv monorepo around one local [DuckLake](https://ducklake.select/). Scrapers land
source files in `<producer>.raw`, and cleaners build `<producer>.data` from them.

```mermaid
flowchart LR
    src["source<br/>bls.gov, files.ffiec.cfpb.gov"]
    cache[".cache/"]
    raw["lake.&lt;producer&gt;.raw"]
    data["lake.&lt;producer&gt;.data"]
    src -- "dd-scrape" --> cache
    cache -- "dd-scrape" --> raw
    raw -- "dd-clean" --> data
```

`dd-scrape` downloads each source file into `.cache/` and loads the raw table from that cached copy.
The raw tables stay close to the source; the data tables are the analysis-ready ones. Today the lake
holds `bls.raw`, `bls.data` (OEWS only) and `hmda.raw`.

## Where things live

| path | what |
|---|---|
| `duckdata/` | the lake: a SQLite catalog, the parquet data, and the migration state |
| `.cache/` | raw downloads, one directory per fetch run |
| `incubator/` | the SQL migrations that create the lake and its schemas |

Both `duckdata/` and `.cache/` are generated and git-ignored.

## Packages

| package | role |
|---|---|
| `packages/incubate` | migration tool: creates the lake and applies `incubator/` |
| `packages/duckdata` | shared lake access for the other packages |
| `packages/dd_scrape` | source -> cache -> `<producer>.raw` |
| `packages/dd_clean` | `<producer>.raw` -> `<producer>.data` |

## Other docs

The plans and design notes alongside this file cover each piece in depth: the `*-extraction-plan.md`
files for the scrapers, [oews-clean-schema.md](oews-clean-schema.md) for the cleaned OEWS tables,
[incubate-plan.md](incubate-plan.md) for migrations, and
[duckdata-lake-tooling.md](duckdata-lake-tooling.md),
[ducklake-streaming-sink.md](ducklake-streaming-sink.md) and [qcew-lake-fit.md](qcew-lake-fit.md)
for the lake itself.

What the source data is and means is documented in [`../sourcing/`](../sourcing/) and
[`../knowledge-base/`](../knowledge-base/).
