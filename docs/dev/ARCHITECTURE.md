# Architecture

## Conceptual

Every table lives at `lake.<layer>.<source>.<dataset>.<table>`: DuckLake schemas nested three deep.
The layer comes first (`raw`: each source file as published; `data`: the analysis-ready tables built
from raw), then the source (the publishing organisation), then the dataset. The cache mirrors the
path of what it feeds.

```mermaid
flowchart LR
    src(["source<br/>one publisher, many datasets"])
    cache[/".cache/raw/&lt;source&gt;/&lt;dataset&gt;/"/]

    subgraph lake["lake"]
        subgraph raw["schema lake.raw"]
            subgraph raw_source["nested schema lake.raw.&lt;source&gt;"]
                raw_a[("lake.raw.&lt;source&gt;.&lt;dataset a&gt;<br/>tables as published")]
                raw_b[("lake.raw.&lt;source&gt;.&lt;dataset b&gt;<br/>tables as published")]
                raw_n[("...")]
            end
        end
        subgraph data["schema lake.data"]
            subgraph data_source["nested schema lake.data.&lt;source&gt;"]
                data_a[("lake.data.&lt;source&gt;.&lt;dataset a&gt;<br/>analysis-ready tables")]
                data_b[("lake.data.&lt;source&gt;.&lt;dataset b&gt;<br/>analysis-ready tables")]
                data_n[("...")]
            end
        end
    end

    src -- "dd-scrape" --> cache
    cache --> raw_a
    cache --> raw_b
    cache --> raw_n
    raw_a -- "dd-clean" --> data_a
    raw_b -- "dd-clean" --> data_b
    raw_n -- "dd-clean" --> data_n
```

## Materialized

```mermaid
flowchart LR
    bls_src(["bls.gov"])
    hmda_src(["files.ffiec.cfpb.gov"])
    cache[/".cache/raw/"/]

    subgraph lake["lake · DuckLake (duckdata/catalog.sqlite + parquet)"]
        subgraph raw["raw"]
            subgraph raw_bls["raw.bls"]
                raw_oews[("raw.bls.oews<br/>area · series · data_1_alldata · ...<br/>oesm11all .. oesm25all")]
                raw_ces[("raw.bls.ces<br/>industry · series · data_0_allcesseries · ...")]
                raw_sae[("raw.bls.sae<br/>area · series · data_1_alldata · ...")]
                raw_qcew[("raw.bls.qcew<br/>qtrly_singlefile · annual_singlefile<br/>five *_titles")]
            end
            subgraph raw_ffiec["raw.ffiec"]
                raw_hmda[("raw.ffiec.hmda<br/>lar · ts")]
            end
        end
        subgraph data["data"]
            subgraph data_bls["data.bls"]
                data_oews[("data.bls.oews<br/>national · geo")]
                data_ces[("data.bls.ces<br/>monthly · annual")]
                data_qcew[("data.bls.qcew<br/>quarterly · annual")]
            end
        end
    end

    bls_src -- "dd-scrape bls" --> cache
    hmda_src -- "dd-scrape ffiec hmda" --> cache
    cache --> raw_oews
    cache --> raw_ces
    cache --> raw_sae
    cache --> raw_qcew
    cache --> raw_hmda
    raw_oews -- "dd-clean bls" --> data_oews
    raw_ces -- "dd-clean bls" --> data_ces
    raw_qcew -- "dd-clean bls" --> data_qcew
```

SAE and HMDA have no clean tables, so there is no `lake.data.bls.sae` or `lake.data.ffiec.hmda`
schema.

## Schema hierarchy

```
lake
├── raw
│   ├── bls
│   │   ├── oews    area areatype datatype footnote industry occupation release seasonal sector
│   │   │           series data_1_alldata oesm11all .. oesm25all
│   │   ├── ces     datatype footnote industry period seasonal supersector series data_0_allcesseries
│   │   ├── sae     area data_type footnote industry period seasonal state supersector series
│   │   │           data_1_alldata
│   │   └── qcew    qtrly_singlefile annual_singlefile area_titles industry_titles
│   │               ownership_titles size_titles agglevel_titles
│   └── ffiec
│       └── hmda    lar ts
└── data
    └── bls
        ├── oews    national geo
        ├── ces     monthly annual
        └── qcew    quarterly annual
```

- **Paths come from `duckdata`.** `table(layer, dataset, name)` builds the path
  (`table("raw", "bls.oews", "series")` -> `lake.raw.bls.oews.series`) and `tables(con, layer,
  dataset)` lists a schema's tables. `DataSet` is `<source>.<dataset>` as one literal (`"bls.oews"`,
  `"bls.ces"`, `"bls.sae"`, `"bls.qcew"`, `"ffiec.hmda"`), so an invalid pair cannot be spelled.
- **The schema carries what a prefix used to.** A raw table is named after its source file without
  the source's own prefix: `oe.series` -> `lake.raw.bls.oews.series`, `ce.data.0.AllCESSeries` ->
  `lake.raw.bls.ces.data_0_allcesseries`, `qcew.2024_qtrly_singlefile` ->
  `lake.raw.bls.qcew.qtrly_singlefile`, `hmda.snapshot_2025_lar` -> `lake.raw.ffiec.hmda.lar`. Leaf
  names therefore repeat across schemas (`series` three times, `industry` three times, `annual`
  twice).
- **Source file names do not change.** The CLI, the cache file names and the `filename` partition
  column spell a file as its source does (`oe.series`, `sm.data_type`, `qcew.2024_qtrly_singlefile`),
  and `dd-scrape bls --db` takes BLS's own database codes (`oe`, `ce`, `sm`, `qcew`). Raw mirrors
  the source, down to `datatype` (CES) beside `data_type` (SAE). Our own names are dataset names:
  `dd-clean bls build oews.national`.
- **Always fully qualify.** `use lake.raw.bls.oews` and `comment on table` at this depth are parser
  errors.
- **One catalog query.** `duckdb_schemas().parent_schema` names only the immediate parent and
  `duckdb_tables().schema_name` only the leaf, so `raw.bls.oews` and `data.bls.oews` look the same
  there. `duckdata.tables` walks the schema tree by oid and is the only catalog query in the
  workspace's source.
- **Migrations.** `incubator/V1__lake.sql` makes the layers and the sources under them; each
  dataset's schema, and its tables where they are declared, is one file (`V2__raw_bls_oews.sql` to
  `V9__data_bls_qcew.sql`). A nested schema needs its parent first.
- **On disk** nested schemas get UUID directories under `duckdata/`: the directory tree does not
  mirror the hierarchy.

## Cache

```
.cache/raw/<source>/<dataset>/<dd_sourced_at as %Y%m%dT%H%M%SZ>/<source file name>_<dd_as_at_date as %Y%m%dT%H%M%SZ>.gz

.cache/raw/bls/oews/20261111T180000Z/oe.series_20260515T140000Z.gz
.cache/raw/bls/oews/20261111T180000Z/oe.oesm25all_20260515T130817Z.gz
.cache/raw/bls/ces/20261111T180000Z/ce.data.0.AllCESSeries_20261110T133000Z.gz
.cache/raw/bls/sae/20261111T180005Z/sm.series_20261020T140000Z.gz
.cache/raw/bls/qcew/20261111T180010Z/qcew.2026_qtrly_singlefile_20260821T153622Z.gz
.cache/raw/ffiec/hmda/20261111T180012Z/hmda.dynamic_2025_lar_20261108T120030Z.gz
```

Every `fetch` invocation is a run (`dd_scrape._run.Run`), and `Run.dir(dataset)` is its directory
for one dataset. The directory stamp is `dd_sourced_at` and the file stamp `dd_as_at_date`, so a
cache path states two of the three lineage values. One `dd-scrape bls fetch` over several datasets
shares one `dd_sourced_at` across its dataset directories; the directories are created up front,
and an existing one is an error (two runs of one dataset in the same second must not share a
directory). The cache is lineage only: nothing reads an earlier run, and old run directories can be
deleted freely.

## Lineage

Every raw and every data table ends with the same three columns, in this order, all never null.
This section is the canonical description; the sourcing files and data dictionaries give each
dataset's values and link here.

| Order | Column | DuckDB type | polars dtype | Grain |
|---|---|---|---|---|
| 1 | `dd_effective_date` | `date` | `pl.Date` | per row |
| 2 | `dd_as_at_date` | `timestamptz` | `pl.Datetime("us", "UTC")` | per source file (per `filename` partition, or per quarter after a `--quarter` sink) |
| 3 | `dd_sourced_at` | `timestamptz` | `pl.Datetime("us", "UTC")` | per run that actually downloaded the rows |

- **`dd_effective_date`**: according to the source, when the datapoint was meant to be available.
  A May publication date maps to a May effective date, even if the data was really published in
  June or revised in July.
- **`dd_as_at_date`**: according to the source, when the data was last modified: the server's
  `Last-Modified` of the file that delivered the row (for a zipped file, of the zip). It is a
  timestamp despite its name: change detection compares it for equality, to the second, with the
  `Last-Modified` a HEAD returns, and a `date` would miss a same-day re-upload.
- **`dd_sourced_at`**: when we started to fetch the batch: the start of the run that downloaded
  the row, whole UTC seconds, which is also the stamp of the run's cache directories (see
  "Cache"). A file skipped as unchanged keeps the `dd_sourced_at` of the run that downloaded it. It
  is never a build's own clock.

The names are defined once, in `duckdata` (`EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT`, and
`LINEAGE`, the three in order); the frame dtypes (`LINEAGE_SCHEMA`) and the one function that
appends the columns (`stamp`) are in `dd_scrape._lineage`. Every sink calls `stamp`, and nothing
else spells the strings.

Never null is a constraint, not a convention. Tables declared in a migration (QCEW raw, HMDA raw,
every data table) declare the three `not null`. Tables the sink creates with `create or replace
table ... as` (every OEWS, CES and SAE raw table) get `alter table ... alter column ... set not
null` for each of the three in the same transaction, straight after the CTAS, on every sink (the
constraint does not survive the next replace). A null in any of them fails the sink and rolls it
back.

### Effective date

`dd_effective_date` is the first day of the month in which the source schedules the first release
of the datapoint: its reference period plus one documented lag per dataset. OEWS May 2025 is
`2026-04-01` although it really came out on 2026-05-15, whatever is revised later. A row the source
labels with no period (a code list, a series catalogue, a title file) is defined as available when
the source posted the file: the UTC calendar date of its own `dd_as_at_date`.

| Dataset | Rule | Example | Source of the rule |
|---|---|---|---|
| CES, SAE | reference month + 1 month; the annual average `M13` of year Y is January Y+1 (it first exists with December's release) | `(2026, M10)` -> `2026-11-01`; `(2025, M13)` -> `2026-01-01` | Employment Situation / State Employment releases, the month after the reference month |
| OEWS | May of year Y -> April Y+1 | `(2025, A01)` -> `2026-04-01`; workbook `oe.oesm24all` -> `2025-04-01` | BLS FAQ: "generally released in late March or early April" |
| QCEW | Q1 -> August Y, Q2 -> December Y, Q3 -> March Y+1, Q4 and the annual file -> June Y+1 | `(2026, 1)` -> `2026-08-01`; `(2025, 4)` -> `2026-06-01` | the QCEW sourcing file's update-frequency table |
| HMDA | activity year Y -> March 1, Y+1, snapshot and dynamic alike | `hmda.snapshot_2025_lar` and `hmda.dynamic_2025_lar` -> `2026-03-01` | the filing deadline, 12 CFR 1003.5(a) |
| any file with no period | the UTC date of `dd_as_at_date` | `ce.period` -> `2019-11-01` | by definition |

One function derives it for every BLS file, `dd_scrape.bls.effective_date(name, as_at)`, from the
shape of the file name; HMDA's sink passes the constant for the file's year. What follows is the
same for every dataset:

- It is computed from the row's period columns or the file name plus the one constant rule above.
  No release calendar is scraped or hand-kept; slips (the 2025 lapse), holidays and older schedules
  are deliberately ignored, so the value is nominal, not historical.
- For a period-labelled row, a revision or a re-upload never moves it: that moves `dd_as_at_date`,
  and a refetch moves `dd_sourced_at`. It varies per row and sorts in period order; an annual row
  sorts with the last period it summarises (`M13` with `M12`, the QCEW annual file with Q4).
- For a row with no period it is the as-at date, so it moves with every re-upload and sibling
  tables disagree (`ce.period` `2019-11-01`, `ce.industry` `2026-11-10`). That is by definition:
  the source gives nothing better for a code list.
- The mapping is strict. An unknown period code raises in polars, a file name of no known shape is
  a `ValueError` (nothing falls through to the as-at date), and a null year or period becomes a
  null date, which the `not null` constraint rejects.
- Invariants: `dd_as_at_date <= dd_sourced_at` on every row; on a no-period table
  `dd_effective_date = (dd_as_at_date at time zone 'UTC')::date` (always spelled with `at time zone
  'UTC'`: a bare `::date` uses the session zone); on period rows `day(dd_effective_date) = 1`.
  Nothing relates a period row's effective date to its as-at date: QCEW zips are stamped a week
  before their release, and old files are restamped years later.

Two alternatives were rejected. The first day of the reference period itself (`2025-05-01` for
OEWS May 2025) restates the `year` and `period` columns and is not when anything was meant to be
available. The actual scheduled day from the source's release calendars is in no file we fetch,
is undocumented before about 2021, and would be a hand-kept table.

### Clean tables

- Lineage comes from the fact rows only. Joined label tables (CES industry and supersector, QCEW
  titles) contribute none: a title re-upload must not mask the data's vintage.
- A row-preserving build (QCEW) carries the three through unchanged; an aggregating build (OEWS,
  CES) takes the `max` of each over the rows it merges.
- Each table's checks include `effective_matches_period`, which asserts the rule above against the
  built row's own period columns.

### What `dd_as_at_date` does and does not say

It is an upper bound on when a row last changed, not a per-row revision date, because sources
restamp files without changing them:

- all fifteen OEWS workbooks `oesm11all` to `oesm25all` read 2026-05-15 13:07 to 13:23 (BLS
  re-posts every older zip at each release), so 2011 data reads as modified in 2026;
- the HMDA snapshots for 2018 to 2024 all read 2025-11-21 (a re-upload with no content change);
- every CES file is restamped on Real Earnings day as well as Employment Situation day, whether or
  not payroll values changed.

HMDA also publishes a snapshot "published date" and a data-cut date outside the files we fetch;
they are not used.

### Change detection

Only `dd_as_at_date` takes part. Before downloading a file, `fetch` reads the `dd_as_at_date` the
lake holds for it (the file's table for OEWS, CES and SAE; its `filename` partition for QCEW and
HMDA) and issues one HEAD. If the two are the same instant the file is `unchanged`: no download,
no sink. It is an equality test, not "newer", so a rolled-back upload is sunk again. Because the
no-period effective date is a pure function of `dd_as_at_date`, a file skipped as unchanged can
never hold a stale effective date. The cache directory is never consulted.

## Other dev files

| File | Holds |
|---|---|
| [lineage-and-schema-refactor-plan.md](lineage-and-schema-refactor-plan.md) | The plan that introduced the three lineage columns and the `lake.<layer>.<source>.<dataset>.<table>` hierarchy, with every old name -> new name and the full rebuild runbook. The only file that still spells the old names |
| [duckdata-lake-tooling.md](duckdata-lake-tooling.md) | `packages/duckdata`: the lake's connection, transaction, table paths and lineage column names |
| [ducklake-streaming-sink.md](ducklake-streaming-sink.md) | How a polars lazy frame is streamed into one DuckLake transaction, with the measurements and traps |
| [incubate-plan.md](incubate-plan.md) | The design of the `incubate` migration tool |
| [oews-extraction-plan.md](oews-extraction-plan.md), [ces-extraction-plan.md](ces-extraction-plan.md), [qcew-extraction-plan.md](qcew-extraction-plan.md), [hmda-extraction-plan.md](hmda-extraction-plan.md) | Per-dataset extraction designs (`dd_scrape`) |
| [qcew-lake-fit.md](qcew-lake-fit.md) | How the QCEW raw files fit the lake and the BLS engine |
| [oews-clean-schema.md](oews-clean-schema.md), [ces-clean-schema.md](ces-clean-schema.md), [qcew-clean-schema.md](qcew-clean-schema.md), [qcew-clean-notes.md](qcew-clean-notes.md) | Per-dataset clean-table designs (`dd_clean`) and the measurements behind them |
