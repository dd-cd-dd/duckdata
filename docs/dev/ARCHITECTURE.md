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
`duckdata.registry.KnownDatasetName`, and each producer's sourcing README
([bls](../sourcing/bls/README.md), [fanniemae](../sourcing/fanniemae/README.md),
[ffiec](../sourcing/ffiec/README.md), [fred](../sourcing/fred/README.md), [gleif](../sourcing/gleif/README.md),
[house](../sourcing/house/README.md), [orcl](../sourcing/orcl/README.md), [senate](../sourcing/senate/README.md),
[ukec](../sourcing/ukec/README.md)) lists their tables.

```mermaid
flowchart LR
    src(["bls.gov"])
    cache[/".cache/raw/bls/oews/"/]

    subgraph lake["lake · DuckLake (Postgres catalog + parquet)"]
        raw_oews[("duckdata.raw.bls.oews<br/>series · data_1_alldata · ...<br/>oesm11all .. oesm25all")]
        data_oews[("duckdata.data.bls.oews<br/>national_occupation · state · metro · ...<br/>series")]
    end

    src -- "just scrape --if-changed bls oews" --> cache
    cache --> raw_oews
    raw_oews -- "just build bls oews" --> data_oews
```

Three commands work on the lake's layers, a dataset at a time ([runbook](scrape-and-build-runbook.md)):

- `just scrape` asks a source and lands the answer in `lake.raw` ([landings](#landings)); one invocation is a *run*.
- `just build` makes a dataset's `lake.data` tables from its raw ones.
- `just pull` downloads the lake files, raw or clean, that are published and not on this machine. A few raw tables
  [are not published](#publishing).

A dataset with no clean tables has a `raw` schema only: no empty `data` schema is created for it.
A dataset's files that are documents, such as PDFs, are in the lake as they are served, in its raw table `documents`;
their text is in the clean tables `documents` and `pages` ([patterns](extraction-patterns.md#documents)).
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
the console and the docs; `just deploy chart` builds and deploys one site alone, and pushing the tag
`pages-chart` has CI do the same at the tagged commit (`.github/workflows/pages.yml`: every site but the lake).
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
    parquet -- "dd-flock publish<br/>only the files that manifest lacks" --> pages
    catalog -- "dd-flock publish<br/>deploys the full manifest" --> pages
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
- **Left out** (`dd_flock.lakes.UNPUBLISHED`): these tables are in the canonical lake and not in the published one,
  neither their files nor their names. The clean tables built from them are published, and hold the address and, for
  documents, the `sha256` of what the source serves.

  | Table | Why | Where its content is |
  |---|---|---|
  | `raw.senate.financial_disclosures.report_pages` | Some pages hold signed links into the Senate's file store; whether to republish them is not decided | [The clean tables](../knowledge-base/senate/financial_disclosures/clean_tables.md#deliberately-left-out), and the page at `reports.url` |
  | `raw.house.disbursement_scans.documents`, `raw.house.printed_financial_disclosures.documents` | Scans of 77 GB, which GPO keeps online | At GPO, at the `url` of their clean `documents`; the text in `pages` and `scanned_pages` |

- **Count** (`dd_flock.pages.check_count`): a deployment takes 20,000 files, each of at most 25 MiB. More are refused
  before anything is uploaded, and from 18,000 on a publish warns.
- **Manifest** (`dd_flock.pages`): every deployment lists the whole lake, each file by the hash of its content.
  A live file's hash comes from the `manifest.json` the last publish served, or from the snapshot it was
  staged with; only the others are read and hashed, so only they need be on the publishing machine.
- **Stage** (`dd_flock.staging.transaction`, used by every writer; on only where `DD_FLOCK_STAGE_PROJECT` names the Pages
  project, as `just staged <recipe>` sets it): a transaction's files are uploaded and deployed to a preview of their
  own, `stage-<random>`, before it commits, and the snapshot it commits carries their asset hashes and the preview's
  URL. So a file the catalog names is already on Cloudflare, and any machine can publish it.

  | Failure | What is left |
  |---|---|
  | Before the commit: the write, the upload, the preview | The lake as it was; a preview nothing names, deleted by the first production publish a day later |
  | The commit is refused for a conflict | The same |
  | The commit fails otherwise (the connection dropped, Ctrl-C) and the lake holds no snapshot | The same, and hardlinks of the files in `duckdata/.stage-<random>/`, as Postgres may commit it yet: stderr says how to check, and put them back |
  | The commit is kept but its reply is lost | The snapshot; the files DuckLake deleted are put back from hardlinks |
  | After the commit, before production is deployed | Production one snapshot behind, itself consistent: `just publish-lake` on any machine |

- **Upload and deploy** (`dd-flock publish`): the new files go up, then the catalog and the manifest are deployed
  over them; a live file neither here nor on Cloudflare is refused before anything is sent. Of two machines
  deploying at once Cloudflare serves the one that finishes last, so `publish` then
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
- **Pull** (`dd_flock.pull`, `just pull`): the catalog says which files are live and how long each is, so a
  machine without them fetches those it lacks from the published lake, or from the preview they were staged in, and
  checks each against its asset hash. A lake of which one dataset is pulled can scrape and build that dataset.
- **Check** (`just publish-lake --verify`): `dd-flock verify` compares every table of the
  published lake with the local one: columns and row count always, and a hash of the rows where every
  file of the table is on this machine. A table left out must be absent.

## Schema hierarchy

- **Names come from `duckdata.registry`.** It alone lists the layers, the sources and the datasets
  (`LayerName`, `SourceName`, `KnownDatasetName`). A dataset is `<source>.<dataset>` as one literal
  (`"bls.oews"`, `"ffiec.hmda"`, ...), so an invalid pair cannot be spelled. `table(layer, dataset, name)` builds a
  path (`table("raw", "bls.oews", "series")` -> `duckdata.raw.bls.oews.series`) and
  `DuckdataLocator`, a `str`, reads one back, or that of a schema above a table. `duckdata.tables(con, layer,
  dataset)` lists a schema's tables.
- **A path need not be registered.** `DuckdataLocator` gives `None` for a name the registry does not know, and what takes a
  path takes a `str`, so a table of an investigation is read and written like any other. Only the landing
  rules of a raw table (`duckdata.unit_key`) need its dataset registered.
- **The schema carries the source's prefix.** A raw table is named after its source file without
  the source's own prefix: `oe.series` -> `duckdata.raw.bls.oews.series`, `ce.data.0.AllCESSeries` ->
  `duckdata.raw.bls.ces.data_0_allcesseries`, `qcew.2024_qtrly_singlefile` ->
  `duckdata.raw.bls.qcew.qtrly_singlefile`, `hmda.snapshot_2025_lar` -> `duckdata.raw.ffiec.hmda.lar`. Leaf
  names therefore repeat across schemas (`series` six times, `industry` three times, `release`
  twice). A table filled from an API is named after its endpoint: `fred/release/series` ->
  `duckdata.raw.fred.catalog.release_series`, `fred/series/observations` ->
  `duckdata.raw.fred.series.observations`.
- **Source file names do not change.** The CLI, the cache file names and the `filename` partition
  column spell a file as its source does (`oe.series`, `sm.data_type`, `qcew.2024_qtrly_singlefile`).
  Raw mirrors the source, down to `datatype` (CES) beside `data_type` (SAE). Our own names are
  dataset names: `just build bls oews.state`.
- **Always fully qualify**, so that a table is spelled one way everywhere. The one case that needs `use` is
  the `rdf` extension, whose mapping names a table by one bare word
  ([GLEIF](../knowledge-base/gleif/golden_copy/rdf.md)).
- **Comments live in the catalog.** `comment on column` says why each column exists and `comment on table`
  why to use the table (`incubator/V20`, `V21`): `duckdb_columns().comment` and `duckdb_tables().comment`.
- **One catalog query.** `duckdb_schemas().parent_schema` names only the immediate parent and
  `duckdb_tables().schema_name` only the leaf, so `raw.bls.oews` and `data.bls.oews` look the same
  there. `duckdata.tables` walks the schema tree by oid; `dd_flock.lakes.compare` walks two
  whole lakes the same way.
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

`Run.dir(dataset)` (`dd_scrape._run`) is a run's directory for one dataset. The directory stamp is
`dd_sourced_at` and the file stamp `dd_as_at_date`, so a cache path states two of the three lineage
values. A run over several datasets shares one `dd_sourced_at` across their directories, and an
existing directory is an error (two runs of one dataset in the same second must not share one).

The cache is lineage only: nothing reads an earlier run, and its directories can be deleted freely.
The exception is a [crawl](#landings), whose directory holds one file per response
(`<endpoint>/<request>.json.gz` for FRED) so that `--resume` can continue the latest one, asking only
for what it lacks. Keep a crawl's directory until it has landed. The Golden Copy's zips are kept as
sent, so their names end in `.zip`.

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
  timestamp despite its name: [change detection](#change-detection) compares it for equality, to the
  second, and a `date` would miss a same-day re-upload. Four exceptions. In
  `data.fred.series.observations`: the value's publication date, its ALFRED vintage at 00:00
  America/Chicago stored as UTC, or FRED's `Last-Modified` where ALFRED holds none (the row's
  `as_at_basis` says which). The raw table keeps the API's timestamp; the clean table dates each
  value by its own vintage ([clean_tables.md](../knowledge-base/fred/series/clean_tables.md)).
  In `raw.gleif.golden_copy`: the publish stamp GLEIF's API states, the UTC cut-off the three files
  of a publish share, as their `Last-Modified` differs by up to half an hour
  ([sourcing](../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md)).
  In the CSV tables of `raw.gleif.code_lists`: when GLEIF put the file on its site, from the
  address that serves it, as its `Last-Modified` is that of a cache ([sourcing](../sourcing/gleif/CODE_LISTS_names_behind_the_codes.md#lineage-columns)).
  In `raw.house.lobbying_disclosures`: the time of the filing's own file in its ZIP, as the House builds the ZIPs anew
  ([sourcing](../sourcing/house/LD_lobbying_disclosures.md#lineage-columns)).
  The fallback, where a source sends no `Last-Modified` and states no modification time in the
  data (`raw.ukec.pef`, the API's lists in `raw.gleif.code_lists`, the searches of `raw.house.financial_disclosures` and
  `raw.house.gift_travel`, the list and pages of `raw.senate.financial_disclosures`, the roll calls and committee sheet of
  `raw.house.members`, the web pages in `documents` of it and of `raw.senate.members`, the `reports` and `pages` of
  `raw.senate.post_employment`, the lists of `raw.house.foreign_travel`, the `listing` of `raw.house.disbursement_scans` and
  `raw.house.printed_financial_disclosures`, `report_files`, `senate_documents` and the Senate's page in `documents` of
  `raw.senate.disbursements`, all of `raw.senate.lobbying_disclosures`): the response's `Date`, the time of the download.
- **`dd_sourced_at`**: the start of the run that downloaded the row, whole UTC seconds, which is
  also the stamp of the run's [cache](#cache) directories. It is never a build's own clock.

The names are defined once, in `duckdata` (`EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT`, and
`LINEAGE`, the three in order); the frame dtypes (`LINEAGE_SCHEMA`) and the one function that
appends the columns (`stamp`) are in `dd_scrape._lineage`. Every sink calls `stamp`.

Never null is a constraint, not a convention. Tables declared in a migration (every data table,
and most raw ones) declare the three `not null`. A table its first landing creates (one per BLS
`time.series` file or OEWS workbook) is created empty and gets `alter table ... alter column ... set
not null` for each of the three, in the landing's own transaction. A null in any of them fails the
landing and rolls it back.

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
eleven shapes:

| Kind of row | Rule | Example |
|---|---|---|
| a monthly series (CES) | reference month + 1 month; an annual average is filed with its last period | `(2026, M10)` -> `2026-11-01`; `(2025, M13)` -> `2026-01-01` |
| a yearly file whose name carries the period (an OEWS workbook) | a constant per file, from its name | `oe.oesm24all` -> `2025-04-01` |
| any file with no period | the UTC date of `dd_as_at_date` | `ce.period` -> `2019-11-01` |
| an observation of a source that keeps its own vintages (`raw.fred.series.observations`, and `data.fred.series.observations` unchanged: `= date`) | the observation's own date: the period, with no lag | `GDP` `2026-07-01` -> `2026-07-01`; `SP500` `2026-12-03` -> `2026-12-03` |
| a row the source stamps with its own publication date (`raw.ukec.pef`) | that date in the source's time zone, with no lag; where the stamp is null or a placeholder, the date the row was reported to the source, then the end of its reporting period; a registration's approval date. Not nominal: the source restamps some old rows, which moves them | `/Date(1782860400000)/`, 2026-06-30 23:00 UTC -> `2026-07-01` |
| a filing (`raw.house.financial_disclosures`, `raw.house.lobbying_disclosures`, `raw.senate.financial_disclosures`, `raw.senate.gift_travel`, `raw.senate.lobbying_disclosures`) | the day it was filed or received, or for lobbying signed (House) or posted (Senate, the Eastern day), with no lag, for its documents too; where none is stated or it is in the future, an upper bound that the sourcing file gives; for searches, code lists and lists of files, the UTC date of `dd_as_at_date` | `1/23/2026` -> `2026-01-23` |
| a list of Members, a roll call, an issue or volume (`raw.house.members`, `raw.senate.members`; the day of the Congressional Record in `raw.house.foreign_travel`) | the day the list is of, of the vote or of issue, with no lag; where none is stated, the UTC date of `dd_as_at_date` | `publish-date` `December 22, 2026` -> `2026-12-22` |
| a notice dated by what it tells of (`raw.house.post_employment`, `raw.senate.post_employment.separations`) | the day the person left, in the Senate the first day barred, with no lag; for the Senate's `reports` and `pages`, the UTC date of `dd_as_at_date` | `12/03/2026` -> `2026-12-03` |
| a printed volume (`raw.house.disbursement_scans`, `raw.house.printed_financial_disclosures`) | the day of issue in GPO's record, with no lag; for a committee print, which GPO dates by the first day of its period, the day after that period | January to June 1969 -> `1969-07-01` |
| a printed report (`raw.senate.disbursements`) | the day of issue in GPO's record, with no lag; for a scan without a known day GPO puts January 1, or the end of the period; for `senate_documents`, GPO's `publish_date` | S. Doc. 119-8 -> `2026-11-24` |
| a filing whose day is not stated, with a legal deadline (`raw.house.gift_travel`) | the day it was due: the return date plus 15 days, not moved for weekends; a withdrawn filing, without a date, takes the UTC date of `dd_as_at_date` | return `12/14/2026` -> `2026-12-29` |

`dd_scrape.bls.effective_date(name, as_at)` derives it for every BLS file from the shape of the
file name; a source with one rule for all its files (HMDA) passes the constant in its own sink.
What follows is the same for every dataset:

- It is computed from the row's period columns or the file name plus the one constant rule above.
  No release calendar is scraped or hand-kept; slips (the 2025 lapse), holidays and older schedules
  are deliberately ignored, so the value is nominal, not historical.
- For a period-labelled row, a revision or a re-upload never moves it: that moves `dd_as_at_date`,
  and scraping again moves `dd_sourced_at`. It varies per row and sorts in period order; an annual row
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
  later, which carry a later `Last-Modified` or vintage;
  `data.fred.series.observations` instead checks `dd_as_at_date` against the commit time of the
  raw snapshot it read; in `raw.ukec.pef` and for the API's lists in `raw.gleif.code_lists` and
  `data.gleif.code_lists`, whose `dd_as_at_date` is the time of each download, after the run's start; for the same
  reason in `raw.house.financial_disclosures` (the searches, the asset codes and `documents_missing`),
  `raw.house.gift_travel.search_results`, `raw.senate.financial_disclosures` (all but `documents`), and the roll calls,
  committee sheet and web pages of `raw.house.members` and `raw.senate.members`, `reports` and `pages` of
  `raw.senate.post_employment`, the lists of `raw.house.foreign_travel`, the `listing` of `raw.house.disbursement_scans`
  and `raw.house.printed_financial_disclosures`, `report_files`, `senate_documents` and the Senate's page in `documents`
  of `raw.senate.disbursements`, and all of `raw.senate.lobbying_disclosures`, whose crawl lasts days, and in the
  tables of `data` built from them; and in `raw.orcl.rcl` and `data.orcl.rcl` but their GOV.UK-dated tables: the register renders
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
  by the day of publication, report or registration, nor in `raw` and `data` of `house.financial_disclosures`,
  `house.gift_travel`, `house.lobbying_disclosures`, `senate.financial_disclosures`, `senate.gift_travel` and
  `senate.lobbying_disclosures`, dated by the day a filing was filed, received, signed, posted or due, nor of `house.members`, `senate.members`,
  `house.foreign_travel`, `house.disbursement_scans`, `house.printed_financial_disclosures` and `senate.disbursements`, dated by the day of
  a list, vote or issue, of `house.post_employment` and `senate.post_employment`, by the day somebody left, and of
  `house.disbursements`, 60 days after the quarter's end).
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
- `dd_sourced_at` therefore names a scrape's run, never the build's own clock.
- The checks of a table whose rows state a period include `effective_matches_period`, which asserts
  the dataset's rule against the built row's own period columns. The tables of RCL and GLEIF have no
  such check and carry raw's date.

### What `dd_as_at_date` does and does not say

It is an upper bound on when a row last changed, not a per-row revision date, because sources
restamp files without changing them:

- all fifteen OEWS workbooks `oesm11all` to `oesm25all` read 2026-05-15 13:07 to 13:23 (BLS
  re-posts every older zip at each release), so 2011 data reads as modified in 2026;
- every CES file is restamped on Real Earnings day as well as Employment Situation day, whether or
  not payroll values changed.

Dates a source publishes outside the files we fetch (a release calendar, a snapshot's "published
date") are not used, but for GLEIF's publish stamp, the cut-off its three files share, and the time it put a code
list on its site.

## Landings

Raw tables only gain rows: a scrape adds what it got beside what the lake holds and deletes nothing. These words
have one meaning here and in the other docs.

- A **unit** is what is landed whole and read whole: a source file, a whole crawled table, a document, or one FRED
  series.
- A **landing** is a unit's rows of one `dd_sourced_at`. It commits whole, in one transaction, or not at all, and a
  unit lands once per run.
- A **crawl** is a scrape of a whole dataset page by page. All its tables land in one transaction, but for `documents`,
  whose documents land after the rest, in batches, and so do the report pages of `senate.financial_disclosures`, the
  texts of `house.foreign_travel` and, 500 at a time, GPO's records of `house.members` and the responses of
  `senate.lobbying_disclosures`.
- The **current** landing of a unit is the one readers take, whole. Older ones stay, told apart by the lineage columns.

| Raw tables | Unit | Current landing |
|---|---|---|
| `bls.oews`, `bls.ces`, `bls.sae`, `gleif.golden_copy` | The table: one source file each. The Golden Copy's three tables land together, in one transaction | The greatest `dd_as_at_date`, then `dd_sourced_at` |
| `bls.qcew`, `ffiec.hmda`, `fanniemae.sflp` | A `filename` | The same |
| `fred.catalog`, `orcl.rcl`, `ukec.pef`, `gleif.code_lists`, `senate.gift_travel` | The table; of `gleif.code_lists`, one list | The greatest `dd_sourced_at`, in each table on its own |
| `fred.series`: `series`, `release`, `tags` | A series (`id` or `series_id`) | The greatest `dd_sourced_at` |
| `house.financial_disclosures`: `member_search`, `candidate_search`, `asset_type_codes` | The table | The greatest `dd_sourced_at`, in each table on its own |
| `house.financial_disclosures`: `yearly_index` | A `filename` | The greatest `dd_sourced_at` |
| `house.financial_disclosures`: `documents_missing` | A `document_id` | The greatest `dd_sourced_at` |
| `house.gift_travel` | In `yearly_index` a `filename`; in `search_results` the whole table | The greatest `dd_sourced_at` |
| `house.lobbying_disclosures` | A `filename`: a ZIP, or in `listings` a list | The greatest `dd_sourced_at`; of `unreadable`, the rows of the ZIP's current landing in `archives` |
| `house.disbursements`: `detail`, `summary`; `files` | A `quarter`; `files` the whole table | The greatest `dd_sourced_at` |
| `house.post_employment` | The table: both land together, in one transaction | The greatest `dd_sourced_at` |
| `house.members` | A `filename` (the Clerk's lists and sheet, roll calls) or a `package_id` (the Directory, hearings, the Record, the History of Bills). Detail tables are read at the landing of their head: `member_files`, `directory_editions`, `roll_calls`, `gpo_records` | The greatest `dd_sourced_at` |
| `senate.members` | The five list tables together: one snapshot | The greatest `dd_sourced_at` |
| `senate.post_employment`: `reports` | The table | The greatest `dd_sourced_at` |
| `senate.post_employment`: `separations`, `pages` | A `filename` | The greatest `dd_sourced_at` |
| `senate.disbursements`: `report_files`, `senate_documents` | The table | The greatest `dd_sourced_at`, in each table on its own |
| `senate.disbursements`: `packages`, `package_files` | A `package_id` | The greatest `dd_sourced_at` |
| `senate.financial_disclosures`: `searches`, `reports` | The table | The greatest `dd_sourced_at` |
| `senate.financial_disclosures`: `report_pages`, `reports_not_opened` | A `report_id` | The greatest `dd_sourced_at` |
| `senate.lobbying_disclosures` | A `filing_uuid` in `filings` and `contributions`; an `id` in `registrants`, `clients` and `lobbyists`; a `list` in `constants`; a `listing` in `listings`; an `endpoint` and `id` in `unlisted` | The greatest `dd_sourced_at`, without records that `unlisted` names later |
| `house.foreign_travel`: `searches`, `search_results`, `record_sections` | The table | The greatest `dd_sourced_at` |
| `house.foreign_travel`: `report_texts` | A `filename` | The greatest `dd_sourced_at` |
| `house.disbursement_scans`, `house.printed_financial_disclosures` | `listing`: the table. `packages`, `files`: a `package_id` | The greatest `dd_sourced_at` |
| `documents`, of any dataset | A `document_id` | The greatest `dd_sourced_at` |
| `fred.series.observations` | The row | None: readers take the last `dd_sourced_at` of each `series_id`, `date` and `realtime_start` |

A file is dated by its upload, so an older upload that lands after a newer one is held but not current. A crawl's
pages are stamped one by one, and a newer crawl's latest stamp can be the earlier one: only `dd_sourced_at` orders
crawls. GLEIF's code lists are ordered so too: the list last read is the one GLEIF publishes, even where it went back to
an older file.

`duckdata.unit_key` and `duckdata.current` are these rules in code: `current(name)` is what a query reads `from`, the
table and the predicate on it, and every clean build reads raw through it. In SQL by hand, for a table of files and a
crawled one:

```sql
from duckdata.raw.ffiec.hmda.ts
qualify dense_rank() over (partition by filename order by dd_as_at_date desc, dd_sourced_at desc) = 1;

from duckdata.raw.orcl.rcl.quarter
where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.orcl.rcl.quarter);
```

What follows from them:

- A crawl that finds nothing for a table adds no rows to it, so readers go on reading the previous crawl's rows of
  that table.
- A QCEW file is one unit: a quarter that a newer upload of the file lacks is not current.
- A value FRED withdraws outright, together with its vintage, stays in `observations` and is read as before.
- A file the RCL index stops linking leaves the current crawl like any other page; its rows stay in raw.
- When the lake is rolled back to an earlier snapshot on purpose, scrape from scratch what the rollback removed.

A landing's transaction begins with `duckdata.claim`, which makes it conflict with any other landing in the same table
([concurrency.md](concurrency.md)) and refuses a unit this run has landed already. It ends by comparing the rows the
lake wrote with the rows the source holds. A file of no rows is refused.

### Change detection

A scrape names one of two modes. Not every dataset has both, and some take a subset
([the table](scrape-and-build-runbook.md#datasets)).

- **`--from-scratch`** lands everything asked for. It opens no data file the lake held before, so none need be on this
  machine. What the lake holds already lands again, as the newer landing that readers take. Documents are the
  exception: in either mode one lands only when it is new or its `sha256` has changed, and the files of `documents`
  must be on this machine. A report page of `senate.financial_disclosures`, which cannot be edited, lands once too, and a record of
  `senate.lobbying_disclosures` when it is new or has changed.
  (`fred.series` leaves out
  a series that a run started later has landed: when an old run is resumed, or two runs overlap. The next
  `--if-changed` lands what FRED has updated since.)
- **`--if-changed`** leaves out what the lake holds already, as well as the source lets it tell. It needs all the
  dataset's raw files on this machine, and names the `just pull` that fetches them.

| Dataset | `--if-changed` leaves out | It cannot see |
|---|---|---|
| BLS, HMDA, SFLP | A file whose served `Last-Modified` equals the `dd_as_at_date` of any landing held. One request asks; a file the lake holds nothing of is downloaded without asking | Content changed under the same `Last-Modified`; an upload replaced by another between two runs |
| `gleif.golden_copy` | A publish whose cut-off is the `dd_as_at_date` of a landing held. One request finds the latest; a publish named is not asked for | A file replaced under the same cut-off |
| `gleif.code_lists` | A list whose rows, version and address equal the current landing's. It is downloaded to tell | An issuer's accreditation that changes while the others are read |
| `house.financial_disclosures` | An index file, a search or the codes whose rows equal the current landing's; they are downloaded to tell. A PDF the lake holds, unasked | A PDF replaced under the same number: `--from-scratch` with a folder's year asks again |
| `house.gift_travel` | A yearly file, or the search result, whose rows equal the current landing's: both are downloaded to tell. A PDF the lake holds, unasked | A PDF replaced at its address: `--from-scratch` asks each for its `Last-Modified` |
| `house.lobbying_disclosures` | A ZIP whose listed time is that of its newest file and whose `Content-Length` is the current landing's, by one request each; of the others, one whose files have the same names, checksums, sizes and times | A filing changed in a ZIP that keeps its length while the list lags |
| `house.disbursements` | A CSV or PDF whose size and `ETag` time equal the landing held: two pages and a HEAD of every file tell, about 160 requests | A file changed under the same size and time |
| `house.post_employment` | The list, if its rows equal the current landing's. It is downloaded to tell | Nothing in the rows |
| `house.members` | A list of the Clerk's whose rows equal the current landing's; a record of GPO's whose sitemap date has not moved; a roll call held; a document with the same `Last-Modified` or the same bytes | A roll call corrected after its year was read once the session had ended: `--from-scratch` asks again |
| `senate.members` | The whole snapshot, when the rows of its five tables are unchanged but for when the files were written; a document with the same bytes | A change made and undone between two runs |
| `senate.post_employment` | A report whose rows, mark and footnote equal the current landing's. All are downloaded to tell | A change to a page's other text |
| `senate.disbursements` | A package whose MODS and PREMIS records GPO answers 304 to or sends unchanged, a list equal to the one held, and a file whose SHA-256 the lake has | A title corrected in GPO's list while its counts stay the same |
| `senate.financial_disclosures` | The list, where its rows equal the last landed and no page or file is missing. A page or file held | Nothing known: a filed report cannot be edited, and an amendment is a report of its own |
| `senate.gift_travel` | The index, where its rows equal those last landed. A PDF held, unless its filing has changed or is dated after the file held, and its `Last-Modified` has moved | A PDF replaced with no change to its filing: `--from-scratch` finds it |
| `senate.lobbying_disclosures` | Filings posted and registrants updated up to the last day covered, and lobbyists and clients up to the last new id held, unasked | An old filing, client or lobbyist edited in place: `--from-scratch` finds it |
| `house.foreign_travel` | A list whose rows equal the current landing's, and every text and PDF the lake holds under its name | A file replaced under its name: `--from-scratch` asks for it, by `Last-Modified` and then `sha256` |
| `house.disbursement_scans`, `house.printed_financial_disclosures` | The list, where its rows equal the current landing's; a package neither of whose records was modified since; a file held with the hash the record gives | A package that is in no branch of GPO's browse page |
| `fred.series` | A series whose `last_updated`, as its release lists it, equals the one held. Of a series it does crawl, the observations that equal the last sourced ones. A series not held, or that its release does not list, is crawled | An edit of a title, note, popularity or tag that leaves `last_updated` alone |

The test on a file is equality with any landing held, not "newer": where a source goes back to an older upload the lake
holds, nothing lands and the newer one stays current. Contents and checksums are not compared but where the table
says so, for lists and ZIPs with no date to go by, or one that moves when nothing else does: there one that goes back
lands once more, and is current. The cache is not consulted.

The FRED catalog, RCL and PEF have `--from-scratch` only.

## Patterns

The rest of `dev/` is an index of the patterns investigated, one file per stage, each row marked used, rejected
or not done with the reason and what was measured, and a runbook for the one procedure run again and again. They
hold what is general; what is specific to one dataset is in its sourcing file or its
knowledge-base directory, both listed in the [index](../README.md).

| File | Holds |
|---|---|
| [extraction-patterns.md](extraction-patterns.md) | Source -> cache -> `duckdata.raw`: finding, downloading, crawling, reading and landing |
| [lake-patterns.md](lake-patterns.md) | DuckLake through `packages/duckdata`: connections, transactions, constraints, reading the lake into polars, streaming a polars frame in, storage, publishing (`dd_flock`, CORS) |
| [notebook-patterns.md](notebook-patterns.md) | The JupyterLite site at `notebook.mallard.fish`: hosting, build, visitors' saved copies, notebook conventions |
| [concurrency.md](concurrency.md) | No cross-process locking of our own: what DuckLake and the Postgres catalog guarantee, and what still conflicts |
| [clean-table-patterns.md](clean-table-patterns.md) | `duckdata.raw` -> `duckdata.data`: table shape, columns, nulls and flags, build and write, checks |
| [scrape-and-build-runbook.md](scrape-and-build-runbook.md) | Bringing datasets up to date: the commands, what each dataset takes, failures, the merge after QCEW and HMDA, verification |
