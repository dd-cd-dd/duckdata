# Architecture

## Conceptual

Every table lives at `duckdata.<layer>.<source>.<dataset>.<table>`: DuckLake schemas nested three deep.
The layer comes first (`raw`: each source file as published; `data`: the analysis-ready tables built
from raw), then the source (the publishing organisation), then the dataset. The cache mirrors the
path of what it feeds.

```mermaid
flowchart LR
    src(["source<br/>one publisher, many datasets"])
    cache[/".cache/raw/&lt;source&gt;/&lt;dataset&gt;/"/]

    subgraph lake["lake"]
        subgraph raw["schema duckdata.raw"]
            subgraph raw_source["nested schema duckdata.raw.&lt;source&gt;"]
                raw_a[("duckdata.raw.&lt;source&gt;.&lt;dataset a&gt;<br/>tables as published")]
                raw_b[("duckdata.raw.&lt;source&gt;.&lt;dataset b&gt;<br/>tables as published")]
                raw_n[("...")]
            end
        end
        subgraph data["schema duckdata.data"]
            subgraph data_source["nested schema duckdata.data.&lt;source&gt;"]
                data_a[("duckdata.data.&lt;source&gt;.&lt;dataset a&gt;<br/>analysis-ready tables")]
                data_b[("duckdata.data.&lt;source&gt;.&lt;dataset b&gt;<br/>analysis-ready tables")]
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

## One dataset, end to end

The same shape for every dataset; OEWS is the example. The datasets that exist are the members of
`duckdata.DataSet`, and each producer's sourcing README
([bls](../sourcing/bls/README.md), [fanniemae](../sourcing/fanniemae/README.md),
[ffiec](../sourcing/ffiec/README.md), [fred](../sourcing/fred/README.md), [orcl](../sourcing/orcl/README.md),
[ukec](../sourcing/ukec/README.md)) lists their tables.

```mermaid
flowchart LR
    src(["bls.gov"])
    cache[/".cache/raw/bls/oews/"/]

    subgraph lake["lake · DuckLake (Postgres catalog + parquet)"]
        raw_oews[("duckdata.raw.bls.oews<br/>series · data_1_alldata · ...<br/>oesm11all .. oesm25all")]
        data_oews[("duckdata.data.bls.oews<br/>national_occupation · state · metro · ...<br/>series")]
    end

    src -- "dd-scrape bls fetch --db oe" --> cache
    cache --> raw_oews
    raw_oews -- "dd-clean bls build oews.state ..." --> data_oews
```

A dataset with no clean tables has a `raw` schema only: no empty `data` schema is created for it.
A data schema may be named for what it holds rather than mirror its raw path: HMDA's clean tables are
`duckdata.data.ffiec.hmda`, built from `duckdata.raw.ffiec.hmda`.

## Publishing

The lake (its catalog on Neon, its parquet under `duckdata/`) is canonical. `just publish-lake` uploads the files written since the last publish and deploys a new catalog to
Cloudflare Pages, where a DuckDB (2.0.1 or newer) reads it at `https://lake.mallard.fish`. The lake has a host and
a Pages project to itself, and five more sites each have their own: the landing page that explains the project
(`site/`, `https://mallard.fish`), the lake console (`apps/dd-console`, `https://console.mallard.fish`), the chart
dashboards (`apps/dd-chart`, `https://chart.mallard.fish`), a JupyterLite site (`https://notebook.mallard.fish`,
[notebook-patterns.md](notebook-patterns.md)) and these docs (`apps/dd-docs`, `https://docs.mallard.fish`; full-text
search by Pagefind, indexed at build time and run in the browser). `just publish` deploys the lake, the landing page,
the console and the docs; each app also deploys alone with its `deploy` script (`pnpm exec vp run dd-chart#deploy`).
The console, the chart dashboards and the notebook kernel run DuckDB in the browser and read the lake cross-origin. `infra/`
declares the six projects as instances of one OpenTofu module, `infra/modules/pages_site`, and the zone
rules that only the lake needs. The patterns tried and their measurements are in
[lake-patterns.md](lake-patterns.md#publishing).

```mermaid
flowchart LR
    subgraph local["the lake · canonical, full history"]
        sqlite[("Postgres catalog<br/>Neon · .pgconn/catalog.conf")]
        parquet[/"duckdata/&lt;uuid&gt;/.../*.parquet<br/>live and ended files"/]
    end

    subgraph site["apps/lake-site/ · what each publish writes"]
        catalog[("catalog.duckdb<br/>DuckDB-file copy, latest snapshot only<br/>data_path https://lake.mallard.fish/duckdata/")]
        manifest["manifest.json<br/>each live file to its asset hash"]
        static["_headers · 404.html<br/>checked in"]
    end

    pages["Cloudflare Pages<br/>project duckdata-lake<br/>ignores Range"]

    rule{{"zone Cache Rule · infra/cf.tf<br/>host lake.mallard.fish<br/>cacheable, TTLs from _headers"}}
    cache[("Cloudflare zone cache<br/>lake.mallard.fish<br/>serves Range")]

    client(["DuckDB<br/>attach 'ducklake:https://lake.mallard.fish/catalog.duckdb'"])
    console(["console.mallard.fish<br/>the lake console, Pages project duckdata-console"])
    notebook(["notebook.mallard.fish<br/>JupyterLite, Pages project duckdata-notebook"])
    landing(["mallard.fish<br/>the landing page, Pages project duckdata-site"])

    sqlite -- "copy, prune" --> catalog
    pages -. "/manifest.json as published:<br/>the hashes of the files already up" .-> manifest
    parquet -- "dd-flock append<br/>only the files that manifest lacks" --> pages
    catalog -- "dd-flock catalog<br/>deploys the full manifest" --> pages
    manifest --> pages
    static --> pages
    pages -- "miss: whole file<br/>catalog: revalidated every request" --> cache
    rule -. "makes cacheable" .-> cache
    cache <-- "HEAD: Content-Length<br/>GET Range: bytes=a-b → 206" --> client
    cache <-- "cross-origin: CORS headers" --> console
    cache <-- "cross-origin: CORS headers" --> notebook
    landing -. "links" .-> console
    landing -. "links" .-> notebook
```

- **Copy and prune** (`dd_flock.lakes`): the Postgres catalog is copied into a DuckDB file, because a browser
  reads only a file over HTTPS. The copy's data path is the lake's URL and it is expired to the
  latest snapshot, so it names exactly the live data and delete files. The published lake has no time travel.
- **Manifest** (`dd_flock.pages`): every deployment lists the whole lake, each file by the hash of its content.
  A live file's hash comes from the `manifest.json` the last publish served; only the files that does not list
  are read and hashed, so only the files written since the last publish need be on the publishing machine.
- **Stage** (`dd_flock.staging.transaction`, used by every writer; on only where `DD_FLOCK_STAGE` names the Pages
  project, as `just refresh-publish` sets it): a transaction's files are uploaded and deployed to a preview of their
  own, `stage-<random>`, before it commits, and the snapshot it commits carries their asset hashes and the preview's
  URL. So a file the catalog names is already on Cloudflare, and any machine can publish it.

  | Failure | What is left |
  |---|---|
  | Before the commit: the write, the upload, the preview | The lake as it was; a preview nothing names, deleted by the first production publish a day later |
  | The commit is refused for a conflict | The same |
  | The commit fails otherwise (the connection dropped, Ctrl-C) and the lake holds no snapshot | The same, and hardlinks of the files in `duckdata/.stage-<random>/`, named on stderr: Postgres may commit it yet |
  | The commit is kept but its reply is lost | The snapshot; the files DuckLake deleted are put back from hardlinks |
  | After the commit, before production is deployed | Production one snapshot behind, itself consistent: `just publish-lake` on any machine |

- **Upload and deploy** (`dd-flock append`, then `dd-flock catalog`): `append` sends the new files and deploys
  nothing; `catalog` deploys the catalog and the manifest over them, and is refused while Cloudflare lacks a file
  the catalog names. Of two machines deploying at once Cloudflare serves the one that finishes last, so `catalog` then
  checks that no newer snapshot was deployed beside its own, and deploys again if one was, reading that deployment's
  manifest for files it does not hold. A production deploy
  deletes the previews of the snapshots it serves. A publish with no lake change sends just the catalog. The other five sites are deployed by
  wrangler, each to its own project, so none touches the lake.
- **Serve**: Cloudflare serves Range only from the zone cache, and `.parquet` and `.duckdb` are not
  cacheable by default, so without the Cache Rule Pages answers every ranged GET with the whole
  file. DuckDB HEADs a file for its length, then GETs one byte range at a time, each answered 206.
  `_headers` sets the TTLs the rule respects: a data file is `immutable` for a year (its name is
  never reused), and the catalog is `no-cache`, revalidated against Pages on every request, so a
  publish is visible at once with no purge. Zone rules are keyed to the host, so the lake is read at
  `lake.mallard.fish` and never at the project's `pages.dev` name.
- **Check** (`just publish-lake --verify`): `dd-flock verify` compares every table of the
  published lake with the local one: columns and row count always, and a hash of the rows where every
  file of the table is on this machine.

## Schema hierarchy

- **Paths come from `duckdata`.** `table(layer, dataset, name)` builds the path
  (`table("raw", "bls.oews", "series")` -> `duckdata.raw.bls.oews.series`) and `tables(con, layer,
  dataset)` lists a schema's tables. `DataSet` is `<source>.<dataset>` as one literal (`"bls.oews"`,
  `"ffiec.hmda"`, ...), so an invalid pair cannot be spelled.
- **The schema carries what a prefix used to.** A raw table is named after its source file without
  the source's own prefix: `oe.series` -> `duckdata.raw.bls.oews.series`, `ce.data.0.AllCESSeries` ->
  `duckdata.raw.bls.ces.data_0_allcesseries`, `qcew.2024_qtrly_singlefile` ->
  `duckdata.raw.bls.qcew.qtrly_singlefile`, `hmda.snapshot_2025_lar` -> `duckdata.raw.ffiec.hmda.lar`. Leaf
  names therefore repeat across schemas (`series` six times, `industry` three times, `release`
  twice). A table filled from an API is named after its endpoint: `fred/release/series` ->
  `duckdata.raw.fred.catalog.release_series`, `fred/series/observations` ->
  `duckdata.raw.fred.series.observations`.
- **Source file names do not change.** The CLI, the cache file names and the `filename` partition
  column spell a file as its source does (`oe.series`, `sm.data_type`, `qcew.2024_qtrly_singlefile`),
  and `dd-scrape bls --db` takes BLS's own database codes (`oe`, `ce`, `sm`, `qcew`). Raw mirrors
  the source, down to `datatype` (CES) beside `data_type` (SAE). Our own names are dataset names:
  `dd-clean bls build oews.state`.
- **Always fully qualify.** `use duckdata.raw.bls.oews` at this depth is a parser error.
- **Comments live in the catalog.** `comment on column` says why each column exists and `comment on table`
  why to use the table (`incubator/V20`, `V21`): `duckdb_columns().comment` and `duckdb_tables().comment`.
- **One catalog query.** `duckdb_schemas().parent_schema` names only the immediate parent and
  `duckdb_tables().schema_name` only the leaf, so `raw.bls.oews` and `data.bls.oews` look the same
  there. `duckdata.tables` walks the schema tree by oid and is the only catalog query in the
  workspace's source.
- **Migrations.** `incubator/V1__lake.sql` makes the layers and the sources under them; each
  dataset's schema in each layer, and its tables where they are declared, is one file
  (`V2__raw_bls_oews.sql`, `V7__data_bls_oews.sql`), and a later schema change is a later file
  (`V10__data_bls_oews_by_question.sql` replaces V7's tables). A nested schema needs its parent first.
- **On disk** nested schemas get UUID directories under `duckdata/`: the directory tree does not
  mirror the hierarchy.

## Cache

```
.cache/raw/<source>/<dataset>/<dd_sourced_at as %Y%m%dT%H%M%SZ>/<source file name>_<dd_as_at_date as %Y%m%dT%H%M%SZ>.gz

.cache/raw/bls/oews/20261111T180000Z/oe.series_20260515T140000Z.gz
.cache/raw/bls/oews/20261111T180000Z/oe.oesm25all_20260515T130817Z.gz
.cache/raw/bls/ces/20261111T180000Z/ce.data.0.AllCESSeries_20261110T133000Z.gz
.cache/raw/ffiec/hmda/20261111T180012Z/hmda.dynamic_2025_lar_20261108T120030Z.gz
```

Every `fetch` invocation is a run (`dd_scrape._run.Run`), and `Run.dir(dataset)` is its directory
for one dataset. The directory stamp is `dd_sourced_at` and the file stamp `dd_as_at_date`, so a
cache path states two of the three lineage values. One `dd-scrape bls fetch` over several datasets
shares one `dd_sourced_at` across its dataset directories; the directories are created up front,
and an existing one is an error (two runs of one dataset in the same second must not share a
directory). The cache is lineage only: nothing reads an earlier run, and old run directories can be
deleted freely. The one exception is a crawl of API responses (`dd-scrape fred catalog fetch`,
`dd-scrape fred series fetch`): its run directory holds one file per response,
`<endpoint>/<request>.json.gz` (the response's `Last-Modified` is a key in the file, not a stamp in
its name), and `--resume` re-enters the latest one, reading what it holds instead of fetching it
again. The crawl of the UK lobbying register (`dd-scrape orcl rcl fetch`) works the same way, one
file per page named `<kind>/<id>_<stamp>.gz`. A new run still refuses an existing directory.

## Lineage

Every raw and every data table ends with the same three columns, in this order, all never null.
This section is the canonical description of the model. It does not list every dataset: each
dataset's rule and values are in its sourcing file and data dictionaries, which link here.

| Order | Column | DuckDB type | polars dtype | Grain |
|---|---|---|---|---|
| 1 | `dd_effective_date` | `date` | `pl.Date` | per row |
| 2 | `dd_as_at_date` | `timestamptz` | `pl.Datetime("us", "UTC")` | per upload of a source file: of a table, or of a `filename` partition where files share a table; per value version in `data.fred.series.observations`; per series (the max over its observations) in `data.fred.series.series`; per raw response its row states in the other FRED series metadata tables (the later of two in `_sources`) |
| 3 | `dd_sourced_at` | `timestamptz` | `pl.Datetime("us", "UTC")` | per run that actually downloaded the rows |

- **`dd_effective_date`**: according to the source, when the datapoint was meant to be available.
  A May publication date maps to a May effective date, even if the data was really published in
  June or revised in July.
- **`dd_as_at_date`**: according to the source, when the data was last modified: the server's
  `Last-Modified` of the file that delivered the row (for a zipped file, of the zip). It is a
  timestamp despite its name: change detection compares it for equality, to the second, with the
  `Last-Modified` a HEAD returns, and a `date` would miss a same-day re-upload. One exception, in
  `data.fred.series.observations`: the value's publication date, its ALFRED vintage at 00:00
  America/Chicago stored as UTC, or FRED's `Last-Modified` where ALFRED holds none (the row's
  `as_at_basis` says which). The raw table keeps the API's timestamp; the clean table dates each
  value by its own vintage ([clean_tables.md](../knowledge-base/fred/series/clean_tables.md)).
  The fallback, where a source sends no `Last-Modified` and states no modification time in the
  data (`raw.ukec.pef`): the response's `Date`, the time of the download.
- **`dd_sourced_at`**: when we started to fetch the batch: the start of the run that downloaded
  the row, whole UTC seconds, which is also the stamp of the run's cache directories (see
  "Cache"). A file skipped as unchanged keeps the `dd_sourced_at` of the run that downloaded it. It
  is never a build's own clock.

The names are defined once, in `duckdata` (`EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT`, and
`LINEAGE`, the three in order); the frame dtypes (`LINEAGE_SCHEMA`) and the one function that
appends the columns (`stamp`) are in `dd_scrape._lineage`. Every sink calls `stamp`, and nothing
else spells the strings.

Never null is a constraint, not a convention. Tables declared in a migration (every data table,
and the raw tables partitioned by `filename`) declare the three `not null`. A table its first sink
creates with `create table ... as` (one raw table per BLS `time.series` file or OEWS workbook) gets
`alter table ... alter column ... set not null` for each of the three in the same transaction,
straight after the CTAS; every later sink inserts into it and meets the constraint. A null in any
of them fails the sink and rolls it back.

### Effective date

`dd_effective_date` is the first day of the month in which the source schedules the first release
of the datapoint: its reference period plus one documented lag per dataset. OEWS May 2025 is
`2026-04-01` although it really came out on 2026-05-15, whatever is revised later. A row the source
labels with no period (a code list, a series catalogue, a title file) is defined as available when
the source posted the file: the UTC calendar date of its own `dd_as_at_date`. A FRED observation is
the exception to the lag: FRED's series come from 127 sources with no lag in common, and FRED states
the vintage each value was published in, so the effective date is the period FRED dates the
observation by and its availability is the `realtime_start` column
([as_at_dates.md](../knowledge-base/fred/series/as_at_dates.md)).

Each dataset has exactly one rule, cited in the final table of its sourcing file. The rules take
five shapes:

| Kind of row | Rule | Example |
|---|---|---|
| a monthly series (CES) | reference month + 1 month; an annual average is filed with its last period | `(2026, M10)` -> `2026-11-01`; `(2025, M13)` -> `2026-01-01` |
| a yearly file whose name carries the period (an OEWS workbook) | a constant per file, from its name | `oe.oesm24all` -> `2025-04-01` |
| any file with no period | the UTC date of `dd_as_at_date` | `ce.period` -> `2019-11-01` |
| an observation of a source that keeps its own vintages (`raw.fred.series.observations`, and `data.fred.series.observations` unchanged: `= date`) | the observation's own date: the period, with no lag | `GDP` `2026-07-01` -> `2026-07-01`; `SP500` `2026-12-03` -> `2026-12-03` |
| a row the source stamps with its own publication date (`raw.ukec.pef`) | that date in the source's time zone, with no lag; where the stamp is null or a placeholder, the date the row was reported to the source, then the end of its reporting period; a registration's approval date. Not nominal: the source restamps some old rows, which moves them | `/Date(1782860400000)/`, 2026-06-30 23:00 UTC -> `2026-07-01` |

`dd_scrape.bls.effective_date(name, as_at)` derives it for every BLS file from the shape of the
file name; a source with one rule for all its files (HMDA) passes the constant in its own sink.
What follows is the same for every dataset:

- It is computed from the row's period columns or the file name plus the one constant rule above.
  No release calendar is scraped or hand-kept; slips (the 2025 lapse), holidays and older schedules
  are deliberately ignored, so the value is nominal, not historical.
- For a period-labelled row, a revision or a re-upload never moves it: that moves `dd_as_at_date`,
  and a refetch moves `dd_sourced_at`. It varies per row and sorts in period order; an annual row
  sorts with the last period it summarises (`M13` with `M12`).
- For a row with no period it is the as-at date, so it moves with every re-upload and sibling
  tables disagree (`ce.period` `2019-11-01`, `ce.industry` `2026-11-10`). That is by definition:
  the source gives nothing better for a code list.
- The mapping is strict. An unknown period code raises in polars, a file name of no known shape is
  a `ValueError` (nothing falls through to the as-at date), and a null year or period becomes a
  null date, which the `not null` constraint rejects.
- Invariants: `dd_as_at_date <= dd_sourced_at` on every row (but in `raw.fred.catalog`,
  `raw.fred.series` and `data.fred.series`: a FRED run, and
  a `--resume` of it, keeps its start as `dd_sourced_at` for responses fetched hours or days
  later, which carry a later `Last-Modified` or vintage, and raw never restamps a held value;
  `data.fred.series.observations` instead checks `dd_as_at_date` against the commit time of the
  raw snapshot it read; in `raw.ukec.pef`, whose `dd_as_at_date` is the time of each download,
  after the run's start; and in `raw.orcl.rcl` and `data.orcl.rcl` but their GOV.UK-dated tables: the register renders
  each page on request and its other hosts send only `Date`, so a stamp falls near its download,
  mostly after the run's start
  ([lineage](../sourcing/orcl/RCL_register_of_consultant_lobbyists.md#lineage-columns)));
  on a no-period table
  `dd_effective_date = (dd_as_at_date at time zone 'UTC')::date` (always spelled with `at time zone
  'UTC'`: a bare `::date` uses the session zone; but `raw.orcl.rcl.accounts_content` and
  `accounts_media`, and the statements' tables of `data.orcl.rcl`, dated by GOV.UK's
  `first_published_at`); on period rows
  `day(dd_effective_date) = 1` (but in
  `raw.fred.series.observations` and `data.fred.series.observations`, dated by FRED's own day: day
  1 for a month, quarter, half or year, the last day of a month for a fiscal year, which FRED dates
  at its end, any day of a daily, weekly or biweekly series; and so in `data.fred.series.series`,
  whose `dd_effective_date` is the max over the series' observations; nor in `raw.ukec.pef`, dated
  by the day of publication, report or registration).
  Nothing relates a period row's effective date to its as-at date: a file can be stamped before
  its release, and old files are restamped years later.

Two alternatives were rejected. The first day of the reference period itself (`2025-05-01` for
OEWS May 2025) restates the `year` and `period` columns and is not when anything was meant to be
available (FRED observations take it all the same, for want of one lag: above). The actual
scheduled day from the source's release calendars is in no file we fetch,
is undocumented before about 2021, and would be a hand-kept table.

### Clean tables

- Lineage comes from the fact rows only. Joined label tables (industry names, area titles)
  contribute none: a title re-upload must not mask the data's vintage.
- A row-preserving build (one raw row in, one clean row out: QCEW, `oews.series`, the HMDA
  loan-grain tables, `applicants` two rows from one) carries the three through unchanged; an aggregating build (several raw rows merged into one: the OEWS
  workbook tables, CES, SAE, HMDA `census_tracts`, RCL's client lists) takes the `max` of each over the rows it merges. FRED observations
  are the exception: their `dd_as_at_date` is re-derived from the value's vintage (above), their
  `dd_effective_date` and `dd_sourced_at` carried from raw. `data.fred.series.series` is an
  aggregating build over them: one row per series, the `max` of each lineage column over its rows
  in `data.fred.series.observations` (its latest publication, the last period FRED dates, the last
  run that downloaded a value); its metadata and catalog rows are labels and contribute none. The
  other FRED series metadata tables (`_releases`, `_categories`, `_sources`, `_fred_tags`) are
  row-preserving: each row carries the lineage of the raw release, filing or tag row it states,
  with the no-period `dd_effective_date`; a `_sources` row states two fact rows (series to
  release, release to source) and takes the `max` of each column over the two.
- `dd_sourced_at` therefore still names a fetch run. It is never the build's own clock.
- Each table's checks include `effective_matches_period`, which asserts the dataset's rule against
  the built row's own period columns.

### What `dd_as_at_date` does and does not say

It is an upper bound on when a row last changed, not a per-row revision date, because sources
restamp files without changing them:

- all fifteen OEWS workbooks `oesm11all` to `oesm25all` read 2026-05-15 13:07 to 13:23 (BLS
  re-posts every older zip at each release), so 2011 data reads as modified in 2026;
- every CES file is restamped on Real Earnings day as well as Employment Situation day, whether or
  not payroll values changed.

Dates a source publishes outside the files we fetch (a release calendar, a snapshot's "published
date") are not used.

### Change detection

Only `dd_as_at_date` takes part. Before downloading a file, `fetch` reads the `dd_as_at_date` of
every upload the lake holds of it and issues one HEAD. If the served `Last-Modified` is one of them
the file is `unchanged`: no download, no sink. It is a membership test, not "newer": the upload
served is one the lake holds, the latest or an older one, so a rollback to an upload held lands
nothing and the newer stays current (see below). `--force` skips the lookup and the HEAD and lands
the file again: a second copy of the upload, the same `dd_as_at_date` and a later `dd_sourced_at`.
Where the file's URL is presigned for GET only (a HEAD would be refused), a ranged GET of the
file's last bytes plays the HEAD's part: one request, the same `Last-Modified`.
Because the no-period effective date is a pure function of `dd_as_at_date`, a file skipped as
unchanged can never hold a stale effective date. The cache directory is never consulted.

A sink inserts and never deletes: a raw table keeps every upload ("landing") of a file it was
given, and a reader takes the current one. `duckdata.file_key` says which rows are one file's,
`duckdata.current` which landing of each is current, and every clean build reads raw through it:

- **The file**: the rows agreeing on its key. One table per file (the BLS `time.series` files, the
  OEWS workbooks) has the empty key; a `filename` partition per file (QCEW titles, HMDA, Fannie Mae
  SFLP) the key `filename`; a QCEW singlefile `filename`, `year`, `qtr`, since its quarters land
  apart (below); FRED's series metadata the series (`id` or `series_id`).
- **A landing**: the file's rows of one `dd_sourced_at`. A sink refuses a file that already holds
  rows of its run, so one run lands a file once and no two landings share a stamp. It looks in its
  own transaction, which `duckdata.exclusive` makes conflict with any other landing in the table
  ([concurrency.md](concurrency.md)): a run that started in the same second elsewhere, or a FRED
  `--resume` beside the run it continues, either sees the other's rows or fails its commit. The
  same lookup lands nothing (0 rows) when another run landed the upload since the fetch looked, so
  an upload lands twice only under `--force`. A QCEW data file is refused if a row is of another
  year than its name's, as `year` stands for the file in a period's read.
- **The current landing**: the one with the latest `dd_as_at_date`, ties (a `--force` copy) to the
  latest `dd_sourced_at`. A landing's `dd_as_at_date` is its rows' latest, since a FRED pull's
  pages carry each their own. An older upload landed after a newer one is held but not current.
- **Part of a partition** (`dd-scrape bls fetch --quarter`, QCEW only): the sink lands that
  quarter's rows and every quarter of the file the partition holds no row of, so a quarter is never
  without rows of an upload its file was sunk from. A whole-file fetch is `unchanged` only when
  every quarter held has rows of the upload served, else it lands the quarters lacking it. A
  quarter a newer upload no longer has stays current from the older one.

A table holding one landing per file, as every raw table did before these sinks inserted, reads the
same under `duckdata.current` as without it.

The FRED crawls test nothing before they ask: a run requests its whole plan again. What changed is
settled at landing: `raw.fred.catalog` is replaced whole; `raw.fred.series.observations` gains only
the rows whose value the lake does not hold for their key
([extraction-patterns.md](extraction-patterns.md#crawling-an-api)); `series`, `release` and `tags`
gain a series' pull unless they hold one of the same latest `dd_as_at_date` (`--force` lands it
anyway). The RCL crawl is the same: its pages state no change date, so each run asks for everything
and replaces every table but the two partitioned by `filename`, whose run files replace their own
partitions. PEF, RCL and the FRED catalog keep replacing: their stamps are when a response was
generated, not when a file changed, so equal stamps would never mark an unchanged file.

## Patterns

The rest of `dev/` is an index of the patterns investigated, one file per stage, each row marked used, rejected
or not done with the reason and what was measured, and a runbook for the one procedure run again and again. They
hold what is general; what is specific to one dataset is in its [sourcing file](../sourcing/) or its
[knowledge-base](../knowledge-base/) directory.

| File | Holds |
|---|---|
| [extraction-patterns.md](extraction-patterns.md) | Source -> cache -> `duckdata.raw`: change detection, downloading, reading, how a file lands |
| [lake-patterns.md](lake-patterns.md) | DuckLake through `packages/duckdata`: connections, transactions, constraints, reading the lake into polars, streaming a polars frame in, storage, publishing (`dd_flock`, CORS) |
| [notebook-patterns.md](notebook-patterns.md) | The JupyterLite site at `notebook.mallard.fish`: hosting, build, visitors' saved copies, notebook conventions |
| [concurrency.md](concurrency.md) | No cross-process locking of our own: what DuckLake and the Postgres catalog guarantee, and what still conflicts |
| [clean-table-patterns.md](clean-table-patterns.md) | `duckdata.raw` -> `duckdata.data`: table shape, columns, nulls and flags, build and write, checks |
| [lake-refresh-runbook.md](lake-refresh-runbook.md) | Refreshing every dataset: preconditions, parallel lanes, wall times, failures, the merge after QCEW and HMDA, verification, known issues |
