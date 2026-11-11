# DuckData - a sample ducklake project showing best practices

This is a uv monorepo for *duckdata*, a full scale prod-ready ducklake designed to showcase the end-to-end data lifecycle.

## Packages
### `packages/duckdata`
- The library every other package shares for whatever is not extraction, cleaning or analysis; for now only the lake: `LAKE` (its `ATTACH` target, which `incubator.lake_database()` must match), `open_lake(mode="read" | "write")` (a UTC connection with the lake attached as `lake`) and `transaction(con)` (begin, commit, or roll back on any exception)
- See `docs/dev/duckdata-lake-tooling.md`

### `packages/dd_scrape`
- Pulls the publicly accessible BLS flat files (the OEWS, CES national and CES state and metro `time.series` databases, and the opt-in QCEW CSVs) from bls.gov
- Enumerates series and sinks each BLS file into its own table of the lake's `bls.raw` schema (`oe.series` -> `lake.bls.raw.oe_series`), replaced whole on every fetch; it reaches the lake only through `duckdata` (`open_lake`, `transaction`)
- CLI+python package, containing functionality for discovery and download of series. Handles retries with tenacity, i/o and basic cleaning with polars, streamed into the lake via DuckDB
- `dd-scrape hmda` pulls the HMDA national loan-level files (2018+ public LAR and transmittal sheet, snapshot and dynamic) from `files.ffiec.cfpb.gov` into `lake.hmda.raw.lar` / `lake.hmda.raw.ts`, one `filename` partition per file, kept close to source (text but the year and `lar_count`, no nulls); a bare `fetch` is every published year of both products (~15.4 GB of zips; `--product` and `--year` narrow it; the 2025 snapshot alone is 13,543,606 LAR rows in 1 min 27 s). It shares nothing with the BLS code. See `docs/dev/hmda-extraction-plan.md`

### `packages/dd_clean`
- Turns `bls.raw` into friendly, analysis-ready tables in `bls.data`: `oews_national` (year x industry x occupation, all 444 national industries) and `oews_geo` (year x area x occupation for the nation, states, metros and nonmetros), the OEWS datatypes as typed measure columns; and from CES national `ces_monthly` (month x industry x seasonal adjustment, 1939 on) and `ces_annual` (BLS annual averages by year x industry), 27 measures as typed columns, thousands stored whole
- Opt-in, as its fetch is: `qcew_quarterly` and `qcew_annual` (year x area x ownership x industry, every area type and industry level), built one yearly file at a time by `dd-clean bls build qcew_quarterly qcew_annual`
- Reads and writes the lake through `duckdata` (`open_lake`, `transaction`); all wrangling is narwhals over DuckDB relations, so the six-million-row raw tables never leave DuckDB; every read and write is checked against an exact `nw.Schema`
- CLI: `uv run dd-clean bls describe | build`; also usable as a python library (`dd_clean.bls`)

### `packages/incubate`
- A lean, data-agnostic, up-only SQL migration tool for the lake: flyway-named files, `V<version>__<description>.sql` (run once, in version order, on a single version path) and `R__<description>.sql` (re-run every time, in filename order), plus a special `egg.sql` that `incubate init` runs to create the lake itself
- Reads where the lake and the state live from a python module (default `incubator`): `lake_database() -> str` is the DuckDB `ATTACH` target, `migration_storage() -> tuple[str, str]` is the DuckDB file and schema holding `migrations` / `repeatables` (filename, applied_at, applied_at_git_commit); the module's directory is the migrations directory
- Migration SQL runs as-is with the lake attached as `lake` (`CREATE TABLE lake.main.t ...`); no transaction wraps a file, so a failing file is not recorded but its earlier statements stay applied
- CLI: `uv run incubate init | migrate | repeatable | step <n>` (from the repo root: paths are cwd-relative); also usable as a python library

### `incubator/`
- The repo's incubator module: the lake is `ducklake:sqlite:duckdata/catalog.sqlite` with its data under `duckdata/`, and migration state lives in `duckdata/incubator.duckdb` schema `incubator`
- `egg.sql` hatches the ducklake; versioned migrations live alongside it: `V1__bls_raw_schema.sql` creates the `bls` schema and the `raw` schema nested in it, `bls.raw`, that `dd-scrape` writes into (its `time.series` tables are created by `dd-scrape` itself; QCEW's by V4), so run `uv run incubate init && uv run incubate migrate` before the first fetch
- `V2__bls_data_oews.sql` creates `bls.data` and declares the two tables `dd-clean bls build` writes, `oews_national` and `oews_geo`, NOT NULL on every column but the measures; their columns must match the schemas in `dd_clean.bls.OEWS_TABLES` exactly, so a schema change ships as a V3+ alongside it
- `V3__lake_target_file_size.sql` sets DuckLake's `target_file_size` to 20 MB for every table
- `V4__bls_raw_qcew.sql` declares the seven `bls.raw.qcew_*` tables `dd-scrape bls fetch --db qcew` writes (one per file kind: `qcew_qtrly_singlefile`, `qcew_annual_singlefile` and the five titles), NOT NULL on every column but the three `*disclosure_code`, each partitioned by `filename`; their columns must match the sink's typed frame (`qcew.file_schema(name)` then the three lineage columns `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at`) exactly, so a schema change ships as a V5+ alongside it
- `V5__hmda_raw.sql` creates `hmda` and `hmda.raw` and declares the two tables `dd-scrape hmda fetch` writes: `hmda.raw.lar` (the 99 public LAR columns) and `hmda.raw.ts` (the 10 transmittal sheet columns), each followed by `filename` and the three lineage columns, every column NOT NULL, varchar but `activity_year` (smallint) and `lar_count` (bigint), each partitioned by `filename`; their columns must match `dd_scrape.hmda.SCHEMAS` exactly, so a schema change ships as a V6+
- `V6__bls_data_ces.sql` declares the two CES tables `dd-clean bls build` writes, `ces_monthly` and `ces_annual`, NOT NULL on every column but `naics_code` and the measures other than `employment`; their columns must match the schemas in `dd_clean.bls.CES_TABLES` exactly, so a schema change ships as a V8+
- `V7__bls_data_qcew.sql` declares the two QCEW tables of `bls.data`, `qcew_quarterly` and `qcew_annual`, NOT NULL on every column but the measures; their columns must match the schemas in `dd_clean.bls.QCEW_TABLES` exactly (`docs/dev/qcew-clean-schema.md`)
- `duckdata/` is generated state and git-ignored: `uv run incubate init` recreates it, and `just seed` runs `init`, `migrate` and the default `dd-scrape bls fetch` in one go

## Documentation
- `docs/dev/`: how this project is built. Start with `docs/dev/ARCHITECTURE.md` (the layout, and the lineage model: what `dd_effective_date`, `dd_as_at_date` and `dd_sourced_at` mean on every table); the per-dataset extraction plans, the cleaning design and the lake tooling notes sit beside it
- `docs/sourcing/<producer>/`: how each dataset is extracted. A `README.md` per producer (`bls`, `ffiec`) with its access rules, and one `<DATASET>_<long_name>.md` per dataset: where the files are, their format and quirks, sizes, update cadence and what is not collected
- `docs/knowledge-base/<producer>/<dataset>/`: what the data means. A `README.md`, a `<dataset>_data_dictionary.md` for the lake tables, and detail files on identifiers, methodology, suppression, revisions and comparability

### The rest is //TODO
