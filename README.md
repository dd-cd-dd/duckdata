# DuckData - a sample ducklake project showing best practices

This is a uv monorepo for *duckdata*, a full scale prod-ready ducklake designed to showcase the end-to-end data lifecycle. Python lives in `packages/` (uv: `pyproject.toml`, `uv.lock`); the browser apps live in `apps/`, a [Vite+](https://viteplus.dev) pnpm workspace beside it whose shared config sits at the root as uv's does: `package.json` (the toolchain and shared devDependencies, the node and pnpm pins), `pnpm-workspace.yaml` (`apps/*`, the one `pnpm-lock.yaml`), `vite.config.ts` (oxfmt), `eslint.config.js` and `tsconfig.base.json`. `just check`, `just fix` and `just test` cover both; one app's script runs from the root with `pnpm exec vp run <app>#<script>` (`pnpm exec vp run dd-console#build`).

## Packages
### `packages/duckdata`
- The library every other package shares for whatever is not extraction, cleaning or analysis; for now the lake, the paths of its tables and the names of its lineage columns: `LAKE` (its `ATTACH` target, which `incubator.lake_database()` must match), `open_lake(mode="read" | "write")` (a UTC connection with the lake attached as `lake`), `transaction(con)` (begin, commit, or roll back on any exception), `table(layer, dataset, name)` (the path `lake.<layer>.<source>.<dataset>.<table>`: `table("raw", "bls.oews", "series")` -> `lake.raw.bls.oews.series`) and `tables(con, layer, dataset)` (the tables of one schema)
- See `docs/dev/lake-patterns.md`

### `packages/dd_scrape`
- Pulls the publicly accessible BLS flat files (the OEWS, CES national and CES state and metro `time.series` databases, the yearly OEWS all-data workbooks, May 2011 on, and the opt-in QCEW CSVs) from bls.gov
- Enumerates series and sinks each BLS file into its own table of its dataset's schema under `lake.raw.bls` (`oe.series` -> `lake.raw.bls.oews.series`, `ce.series` -> `lake.raw.bls.ces.series`, `sm.series` -> `lake.raw.bls.sae.series`), replaced whole on every fetch; it reaches the lake only through `duckdata` (`open_lake`, `transaction`, `table`, `tables`)
- Keeps every download gzipped under `.cache/raw/<source>/<dataset>/<run stamp>/`, mirroring the lake path it feeds: the directory stamp is the rows' `dd_sourced_at`, the file stamp their `dd_as_at_date`
- CLI+python package, containing functionality for discovery and download of series. Handles retries with tenacity, i/o and basic cleaning with polars, streamed into the lake via DuckDB
- `dd-scrape ffiec hmda` pulls the HMDA national loan-level files (2018+ public LAR and transmittal sheet, snapshot and dynamic) from `files.ffiec.cfpb.gov` into `lake.raw.ffiec.hmda.lar` / `lake.raw.ffiec.hmda.ts`, one `filename` partition per file, kept close to source (text but the year and `lar_count`, no nulls); a bare `fetch` is every published year of both products (~15.4 GB of zips; `--product` and `--year` narrow it; the 2025 snapshot alone is 13,543,606 LAR rows in 1 min 27 s). It shares nothing with the BLS code. See `docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md`
- `dd-scrape fred catalog fetch` crawls FRED's catalog (needs `FRED_API_KEY`; about 12,000 requests, 100 minutes at the 120 a minute FRED allows) into `lake.raw.fred.catalog`: one table per endpoint (`releases`, `sources`, `source_releases`, `release_series`, `category_children`, `category_series`), one row per item as FRED sent it. Every response is kept in the run directory, a run that died continues with `--resume`, and the six tables are replaced together or not at all
- `dd-scrape fred series fetch SP500 DFF ...` pulls all FRED holds about the series ids given, or with none about the series listed in `dd_scrape.fred.included` (needs `FRED_API_KEY`; 5 requests for most series) into `lake.raw.fred.series`: every value each observation has held (`observations`, insert-only: a second pull adds only what changed), the versions of its metadata (`series`), its release over time (`release`) and its `tags`. Resumable like the catalog crawl and behind the same limiter (`dd_scrape.fred._api`). See `docs/sourcing/fred/series.md`

### `packages/dd_clean`
- Turns `lake.raw.bls` into friendly, analysis-ready tables in `lake.data.bls`: from OEWS one table per question an analyst asks, so no query over one table double counts across geographies, seven of them from the yearly workbooks (May 2011 on) with the OEWS datatypes as typed measure columns, `lake.data.bls.oews.national_occupation` (year x occupation, the nation), `national_industry` (year x industry x occupation), `national_ownership` (year x industry x owner x occupation), `state`, `metro`, `metro_division` (through May 2017) and `nonmetro` (year x area x occupation), and `lake.data.bls.oews.series` (the current `time.series` release, one row per BLS series); and from CES national `lake.data.bls.ces.monthly` (month x industry x seasonal adjustment, 1939 on) and `lake.data.bls.ces.annual` (BLS annual averages by year x industry), 27 measures as typed columns, thousands stored whole, plus `lake.data.bls.ces.diffusion` (diffusion indexes by month) and `lake.data.bls.ces.collection_rates` (survey collection rates by month); and from CES state and area `lake.data.bls.sae`, one table per geography and grain so no table nests geographies: `state_monthly` / `state_annual`, `metro_monthly` / `metro_annual`, `metro_division_monthly` / `metro_division_annual`, `new_york_city_monthly` / `new_york_city_annual` (month or year x area x industry, 1939 on, every published measure as a column, adjusted employment beside unadjusted) and `diffusion_index`
- Opt-in, as its fetch is: twelve QCEW tables, one per geography (`national`, `state`, `county`, `msa`, `microsa`, `csa`) and grain (`quarterly`, `annual`), `lake.data.bls.qcew.county_quarterly` (year x quarter x county x ownership x industry) and so on, so no query over one table double counts across area types; built one period of each yearly file at a time by `dd-clean bls build qcew.<geography>_<grain>`
- From the HMDA snapshot files, `lake.data.ffiec.hmda`: `loans`, one row per LAR record keyed by `loan_id` (the raw row's DuckLake `rowid`), and the tables that join it on that key, `applicants` (the applicant and, if any, the first co-applicant), `underwriting`, `repayment_terms`, `origination_fees` (originated and purchased loans) and `subject_properties`, with `census_tracts` (tract and year) and `filers` (the Transmittal Sheet). Codes become labels, each exemptable number has a `_status`; built one table and year per transaction by `dd-clean ffiec build`, a year streamed in bands of 1M rowids into one sorted insert (14.5 GB peak on `applicants` 2021). See `docs/knowledge-base/ffiec/hmda/clean_tables.md`
- Reads and writes the lake through `duckdata` (`open_lake`, `transaction`). The OEWS, CES and SAE builds are lazy polars, DuckDB only reading the lake (projection and filter pushed into its scan) and writing the result (`dd_clean._polars`); the QCEW builds too, one quarter at a time; every read and write is checked against an exact schema
- CLI: `uv run dd-clean bls describe | build` (`build` takes `<dataset>.<table>` names: `oews.national_occupation`, ..., `oews.nonmetro`, `oews.series`, `ces.monthly`, `ces.annual`, `ces.diffusion`, `ces.collection_rates`, `sae.state_monthly`, ..., `sae.diffusion_index`, `qcew.national_quarterly`, ..., `qcew.csa_annual`); `uv run dd-clean fred build`, `uv run dd-clean ffiec build [hmda.<table> ...] [--year YYYY ...]`; also usable as a python library (`dd_clean.bls`, `dd_clean.fred`, `dd_clean.ffiec.hmda`)

### `packages/dd_flock`
- Publishes the lake over HTTPS, one file and two commands. `uv run dd-flock build <url> --out lake-site` writes `lake-site/catalog.duckdb`, a DuckDB-file copy of the catalog whose data path is `<url>`, expired to its latest snapshot, and hardlinks the live data and delete files into `lake-site/duckdata/` (it refuses a file over the Pages limit of 25 MiB). `uv run dd-flock verify <remote>` compares every table of a remote lake with the local one (columns, row count, a hash of every row) and exits 1 on any difference
- `scripts/publish-lake.sh` runs both around a `wrangler pages deploy` of `lake-site/`; see "Publishing" below and `docs/dev/lake-patterns.md` ("Publishing")

### `apps/dd-chart`
- The chart dashboards: a Svelte 5 + LayerChart app on Vite+, one self-contained dashboard per `src/dashboards/<name>/Dashboard.svelte` (the index page globs them, so adding one edits nothing else), `src/access/` (duckdb-wasm helpers for reading the lake, nothing presentational) and `src/palette/` (the only code dashboards share); `just chart-dev` serves it on http://localhost:5173/. A Vite+ workspace app, not a uv member

### `apps/dd-console`
- The lake console: a browser-only SQL console (Svelte 5, TypeScript) over a lake `dd-flock` published, with duckdb-wasm in a Web Worker and results cached in OPFS; `just console-dev` serves it with the local lake on http://localhost:5173/, and `https://console.mallard.fish` is the published one, which reads the lake cross-origin from `https://lake.mallard.fish/`. A Vite+ workspace app, not a uv member; see `apps/dd-console/README.md`

### `packages/ddb_notebook_host`
- The lake from a notebook on `https://notebook.mallard.fish`: `lake = await Lake.connect()`, then `lake.sql(query)` returns a polars frame and `lake.register(name, frame)` makes a frame a table SQL can join with the lake. The kernel's own duckdb cannot read the lake, so `Lake` runs duckdb-wasm (the console's DuckDB) inside the kernel; see `packages/ddb_notebook_host/README.md`. A uv member that runs only in that kernel, so it needs Python 3.14, not 3.15

### `packages/incubate`
- A lean, data-agnostic, up-only SQL migration tool for the lake: flyway-named files, `V<version>__<description>.sql` (run once, in version order, on a single version path) and `R__<description>.sql` (re-run every time, in filename order), plus a special `egg.sql` that `incubate init` runs to create the lake itself
- Reads where the lake and the state live from a python module (default `incubator`): `lake_database() -> str` is the DuckDB `ATTACH` target, `migration_storage() -> tuple[str, str]` is the DuckDB file and schema holding `migrations` / `repeatables` (filename, applied_at, applied_at_git_commit); the module's directory is the migrations directory
- Migration SQL runs as-is with the lake attached as `lake` (`CREATE TABLE lake.main.t ...`); no transaction wraps a file, so a failing file is not recorded but its earlier statements stay applied
- CLI: `uv run incubate init | migrate | repeatable | step <n>` (from the repo root: paths are cwd-relative); also usable as a python library

### `incubator/`
- The repo's incubator module: the lake is `ducklake:postgres:` (the compose Postgres catalog, its connection details in `.env`) with its data under `duckdata/`, and migration state lives in `duckdata/incubator.duckdb` schema `incubator`
- `egg.sql` hatches the ducklake; versioned migrations live alongside it and build `lake.<layer>.<source>.<dataset>.<table>`, DuckLake schemas nested three deep, from an empty lake (plain `create schema` / `create table`, no `if not exists`), so run `uv run incubate init && uv run incubate migrate` before the first fetch. Every declared table ends with the three lineage columns `dd_effective_date` (`date`), `dd_as_at_date` and `dd_sourced_at` (`timestamptz`), all NOT NULL
- `V1__lake.sql` sets DuckLake's `target_file_size` to 20 MB for every table (`V11` lowers it), then creates the layers and the sources under them: `lake.raw`, `lake.data`, `lake.raw.bls`, `lake.raw.ffiec`, `lake.data.bls` (a nested schema needs its parent first)
- `V2__raw_bls_oews.sql`, `V3__raw_bls_ces.sql` and `V4__raw_bls_sae.sql` create only the schemas `lake.raw.bls.oews`, `lake.raw.bls.ces` and `lake.raw.bls.sae`: each holds one table per `oe.*` / `ce.*` / `sm.*` file, created or replaced whole by every `dd-scrape bls fetch` sink, which also sets the lineage columns NOT NULL
- `V5__raw_bls_qcew.sql` creates `lake.raw.bls.qcew` and declares the seven tables `dd-scrape bls fetch --db qcew` writes (one per file kind: `qtrly_singlefile`, `annual_singlefile` and the five titles), NOT NULL on every column but the three `*disclosure_code`, each partitioned by `filename`; their columns must match the sink's typed frame (`qcew.file_schema(name)` then the three lineage columns) exactly
- `V6__raw_ffiec_hmda.sql` creates `lake.raw.ffiec.hmda` and declares the two tables `dd-scrape ffiec hmda fetch` writes: `lar` (the 99 public LAR columns) and `ts` (the 10 transmittal sheet columns), each followed by `filename` and the three lineage columns, every column NOT NULL, varchar but `activity_year` (smallint) and `lar_count` (bigint), each partitioned by `filename`; their columns must match `dd_scrape.ffiec.hmda.SCHEMAS` exactly
- `V7__data_bls_oews.sql` creates `lake.data.bls.oews` and declares its first two tables, `national` and `geo`, which `V10` drops
- `V8__data_bls_ces.sql` creates `lake.data.bls.ces` and declares its first `monthly` and `annual`, which `V12` replaces
- `V9__data_bls_qcew.sql` creates `lake.data.bls.qcew` and declares its first two tables, `quarterly` and `annual`, which `V14` drops
- `V10__data_bls_oews_by_question.sql` drops `national` and `geo` and declares the eight tables `dd-clean bls build` writes to `lake.data.bls.oews`, NOT NULL on every column but the measures (and `series.value`); their columns must match the schemas in `dd_clean.bls.OEWS_TABLES` and `dd_clean.bls.OEWS_SERIES` exactly (`docs/knowledge-base/bls/oews/clean_tables.md`)
- `V11__file_size_cap.sql` lowers `target_file_size` to 15 MB: the lake is published on Cloudflare Pages, which serves no file over 25 MiB, and DuckLake overshoots its target by up to one row group (the largest file is now 22.6 MiB). It applies to new writes only: a lake written before it needs its big files rewritten (`docs/dev/lake-patterns.md`, "Storage")
- `V12__data_bls_ces_by_question.sql` drops V8's `monthly` and `annual` and declares the four tables `dd-clean bls build` writes to `lake.data.bls.ces` (`monthly`, `annual`, `diffusion`, `collection_rates`), NOT NULL on every column but the measures and the supersector and NAICS columns; their columns must match the schemas in `dd_clean.bls.CES_TABLES` exactly (`docs/knowledge-base/bls/ces/clean_tables.md`)
- `V13__data_bls_sae_by_question.sql` creates `lake.data.bls.sae` and declares the nine tables `dd-clean bls build` writes there, NOT NULL on every column but the measures (never `employment_not_seasonally_adjusted`); their columns must match the schemas in `dd_clean.bls.SAE_TABLES` exactly (`docs/knowledge-base/bls/sae/clean_tables.md`)
- `V14__data_bls_qcew_by_geography.sql` drops `quarterly` and `annual` and declares the twelve tables `dd-clean bls build` writes to `lake.data.bls.qcew`, NOT NULL on every column but the measures (and on every column of `csa_*`); their columns must match the schemas in `dd_clean.bls.QCEW_TABLES` exactly (`docs/knowledge-base/bls/qcew/clean_tables.md`)
- `V15__raw_fred_catalog.sql` creates `lake.raw.fred` and `lake.raw.fred.catalog` and declares the six tables `dd-scrape fred catalog fetch` replaces together, NOT NULL on every column but `link` and `notes` (null where FRED omits the key); their columns must match each `dd_scrape.fred.catalog.SWEEPS[table].columns` exactly
- `V16__raw_fred_series.sql` creates `lake.raw.fred.series` and declares the four tables that hold any FRED series: `observations` (one row per value an observation has held: `date` is the effective date and `realtime_start` the as-at date, the ALFRED vintage, null for a series ALFRED does not hold; insert-only, because FRED stops serving old observations of licence-windowed series), and `series`, `release` and `tags` (the versions of a series' metadata, its release over time and its tags). NOT NULL on every column but the realtime columns, `link` and `notes` (`docs/knowledge-base/fred/series/as_at_dates.md`); `dd-scrape fred series fetch` fills them, and their columns must match each `dd_scrape.fred.series.COLUMNS[table]` exactly
- `V17__raw_fred_catalog_row_groups.sql` sets `parquet_row_group_size` to 20,000 rows for `lake.raw.fred.catalog`: FRED's `notes` make a default row group of `category_series` up to 16.6 MB, which carried one file past the Pages limit (29.3 MiB); the largest is now 16.3 MiB
- `V18__data_fred_series.sql` creates `lake.data.fred` and `lake.data.fred.series` and declares `observations`, which `dd-clean fred build` replaces whole: one row per published version of each value, keyed (`series_id`, `date`, `dd_as_at_date`), `latest` marking the current one; `dd_as_at_date` is the value's ALFRED vintage at 00:00 America/Chicago (FRED's `Last-Modified` where ALFRED holds none, `as_at_basis`), `dd_effective_date` FRED's `date`. NOT NULL on every column but `value` (null where FRED sent `.`); its columns must match `dd_clean.fred.OBSERVATIONS` exactly (`docs/knowledge-base/fred/series/clean_tables.md`)
- `V19__data_fred_series_metadata.sql` turns data inlining off for `lake.data.fred.series` (before the creates: dd_flock cannot publish an inlined `LIST` column) and declares, with their column and table comments, the five flat metadata tables `dd-clean fred build` replaces whole after `observations`, each keyed `series_id` first and holding exactly `observations`' series: `series` (one row per series: current labels and notes, `first_date`/`last_date` of its latest values, `publications`, `last_publication` and `publication_periodicity`, catalog `group_popularity`, `dd_tags`, an empty `varchar[]` placeholder; lineage the max of its observations'), `_releases` (one row per release interval, today's marked `current`), `_categories` (one row per category filing, its path over `major`, `minor`, `detail_1`..`detail_7`), `_sources` (one row per source of the current release) and `_fred_tags` (one row per FRED tag, the `cc` one the licence). `series`, `_categories` and `_sources` need `lake.raw.fred.catalog` fetched. NOT NULL on every column but those FRED may leave unstated; their columns must match `dd_clean.fred.SERIES`, `RELEASES`, `CATEGORIES`, `SOURCES` and `FRED_TAGS` exactly
- `V22__data_ffiec_hmda.sql` creates `lake.data.ffiec` and `lake.data.ffiec.hmda` (the raw path `ffiec.hmda` under `data`), turns data inlining off for it before the creates (`applicants` and `underwriting` hold `varchar[]` columns), declares the eight tables `dd-clean ffiec build` writes, NOT NULL on every column but the numbers, the exempt-able flags and the location codes, and comments every column and table; their columns must match `dd_clean.ffiec.hmda.TABLES` exactly (`docs/knowledge-base/ffiec/hmda/clean_tables.md`)
- A schema change ships as a new `V25+` file beside the Python schema it must match; a test per table compares the two on a freshly hatched lake
- `duckdata/` is generated state and git-ignored. The lake's catalog is a Postgres on port 6543 (`compose.yaml`), its data in `duckdata/postgres/`: `cp .env.example .env`, then `just postgres` (creates `duckdata/postgres` and starts it) before anything else. `just` loads `.env` and starts Postgres for every recipe that needs it; a bare `uv run` needs `--env-file .env` or `export UV_ENV_FILE=.env`. `just migrate` runs `incubate init` (idempotent: it hatches the lake only if new) and `incubate migrate`; `just seed` runs that, then fetches and builds OEWS, CES and SAE. `just` with no arguments lists every recipe

### `site/`, `lake-site/`
- `site/` is the landing page at `https://mallard.fish`: one self-contained `index.html` (styles and icon inline, no script, no request to anywhere else, which `site/_headers` enforces with a Content-Security-Policy) that explains the project, shows the attach statement and links the console and the notebooks, plus `404.html`. It is deployed as committed, with no build. Its list of datasets (tables and coverage of each) is written by hand: edit it when a dataset or a table is added
- `lake-site/` is the lake's deploy directory. `_headers` (data files immutable for a year, the catalog `no-cache`) and `404.html` are committed; `catalog.duckdb` and `duckdata/` are what `dd-flock build` stages there, and are git-ignored

### `infra/`
- OpenTofu for the Cloudflare side, its state in an R2 bucket (`backend.tf`). `modules/pages_site` is one static site: a direct-upload Pages project, the proxied CNAME that points a hostname at it, and that hostname as the project's custom domain, created after the CNAME. `main.tf` instantiates it six times (`module.site`, `module.lake`, `module.console`, `module.chart`, `module.notebook`, `module.docs`) and holds what only the lake needs, keyed to the host `lake.mallard.fish`: the cache rule that gets Range served, the CORS response headers, and the `OPTIONS` rewrite to the preflight Worker (`cors-preflight.js`) with its route. Its comments record what was measured. See "Publishing" below

## Rebuilding the lake from nothing

The short form; the commands per dataset, the rules and the verification queries are in `packages/dd_scrape/README.md` ("Full rebuild"). Run from the repo root (the lake path and `.cache` are cwd-relative), never with `python -O` (the checks are `assert`s). Needs about 35 GB of cache and more than 45 GB of lake; about 35-40 minutes with the five BLS and HMDA datasets in parallel.

```sh
# 1. serial preamble: finish it before anything else starts (incubate locks duckdata/incubator.duckdb)
just clean-slate                      # asks first; rm -rf .cache/ duckdata/ (cache, lake, catalog, migration state), restarts Postgres, then init + migrate (V1..V24)

# 2. one shell per dataset, in parallel; each fetches, then builds its lake.data tables
just refresh oews
just refresh ces
just refresh sae
just refresh qcew
just refresh hmda
just refresh fred-catalog fred-series # needs FRED_API_KEY; about 5 hours: ~100 min catalog crawl, then ~3.5 h for the 4,904 default series; the catalog first: fred-series builds series.series, _categories and _sources from it
```

- One writer process per table: never split one dataset across processes. A dataset's build starts only after its own fetch has exited 0 ([docs/dev/concurrency.md](docs/dev/concurrency.md))
- Full history needs no flag: on an empty lake every file is "never sunk". On a non-zero exit rerun the same command (after 30 s, 60 s, then 120 s): a rerun fetches only what the lake lacks. A FRED rerun starts over instead, so a dead FRED run continues with `--resume` (`refresh` prints the command). Never `--force`; stop on a 403

## Publishing

Six Cloudflare Pages projects, one per host, each deployed by its own script. `infra/` declares them with OpenTofu: one module, `infra/modules/pages_site` (a direct-upload project, its proxied CNAME and its custom domain), instantiated once per site, and `tofu output sites` lists them.

| Host | Pages project | Deploy directory | Recipe |
|---|---|---|---|
| `https://mallard.fish` | `duckdata-site` | `site/`: the landing page that explains the project, deployed as committed, no build | `just publish-site` (`scripts/publish-site.sh`) |
| `https://lake.mallard.fish` | `duckdata-lake` | `lake-site/`: `_headers` and `404.html` are committed, `catalog.duckdb` and `duckdata/` are staged by `dd-flock build` and git-ignored | `just publish-lake [--verify]` (`scripts/publish-lake.sh`) |
| `https://console.mallard.fish` | `duckdata-console` | `apps/dd-console/dist/`: the lake console, built by the script | `just publish-console` (`scripts/publish-console.sh`) |
| `https://chart.mallard.fish` | `duckdata-chart` | `apps/dd-chart/dist/`: the chart dashboards, built by the script | `just publish-chart` (`scripts/publish-chart.sh`) |
| `https://notebook.mallard.fish` | `duckdata-notebook` | `notebook-site/`: the JupyterLite site, built by the script | `just publish-notebooks` (`scripts/publish-notebooks.sh`) |
| `https://docs.mallard.fish` | `duckdata-docs` | `apps/dd-docs/dist/`: `docs/` rendered by Astro and indexed by Pagefind, `docs/README.md` as the index, built by the script | `just publish-docs` (`scripts/publish-docs.sh`) |

The lake is served read-only, and a DuckDB 2.0.1 or newer (the lake is written with 2.0.1; 1.5.1 refuses its catalog) attaches it with no credentials:

```sql
attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only);
from duckdata.data.bls.ces.annual limit 10;
```

```sh
just publish                          # asks once, then all five: the lake, the landing page, the console, the notebooks, the docs (needs CLOUDFLARE_API_TOKEN)
just publish --verify                 # the same, but dd-flock verify the published lake against the local one before the other four (downloads the whole published lake)
just publish-lake                     # asks first; scripts/publish-lake.sh: dd-flock build into lake-site/, upload in batches, then wrangler pages deploy lake-site; takes --verify too
just publish-site                     # asks first; scripts/publish-site.sh: wrangler pages deploy site, refused if site/ differs from HEAD
just publish-console                  # asks first; scripts/publish-console.sh: vp build with VITE_LAKE_URL=https://lake.mallard.fish/, then wrangler pages deploy
just publish-chart                    # asks first; scripts/publish-chart.sh: vp build of apps/dd-chart, then wrangler pages deploy
just publish-docs                     # asks first; scripts/publish-docs.sh: astro build of docs/ + pagefind, then wrangler pages deploy
```

- A deployment is one project's full manifest, so a publish of one site never restages or replaces another. Only `publish-lake` needs the lake and Postgres
- Every lake deployment lists the whole lake, but wrangler uploads only the files Cloudflare does not hold yet: a publish with no lake change uploads just the rebuilt catalog (12.6 MB on 2026-12-10), while the first upload to an empty project sends the whole lake (45.7 GB in 3,741 files, 3 hours on 2026-12-11). `scripts/publish-lake.sh` uploads in 2 GiB batches and then deploys, because one `wrangler pages deploy` cannot finish an upload that large and keeps nothing of one it does not finish; after a failure rerun it, and it resumes at the first batch that is not up (`docs/dev/lake-patterns.md`, "Publishing")
- The published lake has one snapshot (no time travel); the local lake keeps its history
- A Cache Rule on the zone (`infra/main.tf`) makes everything on `lake.mallard.fish` cacheable, which is what gets HTTP Range served: DuckDB reads only the byte ranges it needs (an attach plus a query of `ces.annual` was 19 ranged GETs, 5.8 MB). Without it Pages answers a ranged GET with the whole file, as it does at the project's `pages.dev` name, where no zone rule applies: read the lake at `lake.mallard.fish` only. The catalog stays `no-cache` and is revalidated on every request, so a publish needs no cache purge
- Every deploy directory carries a `404.html` (`site/404.html`, `lake-site/404.html`, `apps/dd-console/pages/404.html`, `apps/dd-chart/public/404.html`, `jupyterlite/404.html`, `apps/dd-docs/src/pages/404.astro`), and each is load-bearing: without it Pages answers a missing path with `index.html` and a 200
- The console and the notebooks read the lake from other origins, as any browser page may: zone rules in `infra/` add CORS headers to everything on `lake.mallard.fish` (never exposing `ETag`) and answer CORS preflights with a small Worker, which GET and HEAD never reach (`docs/dev/lake-patterns.md`, "Publishing")

### Notebooks

`https://notebook.mallard.fish` is a JupyterLite site: Jupyter with a Pyodide kernel (CPython 3.14, duckdb, polars) running entirely in the visitor's browser, opening `welcome.ipynb`. It is a Pages project of its own (`duckdata-notebook`, declared in `infra/`), so publishing it never touches the lake, which a notebook reads cross-origin from `https://lake.mallard.fish/`.

```sh
just notebooks-duckdb                 # once: build the kernel's duckdb wheel into dist/duckdb-pyodide (about 5 minutes cold); a site build fails without it
just notebooks-dev                    # build into notebook-site/ (scripts/publish-notebooks.sh --build-only) and serve it as Pages would on http://localhost:8844/
just publish-notebooks                # asks first; scripts/publish-notebooks.sh: build, check, then wrangler pages deploy (needs CLOUDFLARE_API_TOKEN; not the lake or Postgres)
```

- `import duckdb`, `import polars` and `from ddb_notebook_host import Lake` need no `%pip install`: polars comes with Pyodide, and the site's `pyodide-lock.json` lists the other two as the site's own wheels: the duckdb that `just notebooks-duckdb` builds (the lake's DuckDB, 2.0.1, in place of Pyodide's 1.5.1) and the `ddb-notebook-host` the publish script builds (`uv build --package ddb-notebook-host`)
- `jupyterlite/` configures the site; `notebooks/` is published whole as the site's files, so put nothing else there. A deploy refuses a `notebooks/` that differs from HEAD
- A committed notebook has no outputs or execution counts, the full `language_info` the kernel reports (copy `welcome.ipynb`'s, or it opens marked unsaved), an ASCII name at the top of `notebooks/`, and code that runs on the kernel's Python 3.14, duckdb 2.0.1 and polars 1.33.1 (ruff checks `notebooks/` as py314)
- A visitor's saved copy of a notebook lives in their browser and shadows the published one from then on; autosave is off, so only an explicit save makes one. Changing `contentsStorageName` in `jupyterlite/jupyter-lite.json` shows every visitor the published notebooks again but hides everything they saved: do it only when a republished notebook must reach them
- The patterns tried and their measurements are in `docs/dev/notebook-patterns.md`

## Documentation
- `docs/dev/`: how this project is built. Start with `docs/dev/ARCHITECTURE.md` (the layout, and the lineage model: what `dd_effective_date`, `dd_as_at_date` and `dd_sourced_at` mean on every table); beside it, an index of the patterns investigated, used and unused, per stage (`extraction-patterns.md`, `lake-patterns.md`, `clean-table-patterns.md`, `notebook-patterns.md`). Nothing there is specific to one dataset
- `docs/sourcing/<producer>/`: how each dataset is extracted. A `README.md` per producer (`bls`, `ffiec`, `fred`) with its access rules, and one `<DATASET>_<long_name>.md` per dataset: where the files are, their format and quirks, sizes, update cadence and what is not collected
- `docs/knowledge-base/<producer>/<dataset>/`: what the data means. A `README.md`, a `<dataset>_data_dictionary.md` for the lake tables, and detail files on identifiers, methodology, suppression, revisions and comparability

### The rest is //TODO
