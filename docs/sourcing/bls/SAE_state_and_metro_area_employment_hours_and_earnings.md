# SAE: CES State and Metro Area Employment, Hours and Earnings (BLS `sm`)

Index: <https://download.bls.gov/pub/time.series/sm/> (directory listing of every `sm.*` flat file; program data page: <https://www.bls.gov/sae/data/>).

Raw lake tables: `duckdata.raw.bls.sae.*`, one table per fetched file (`sm.series` -> `duckdata.raw.bls.sae.series`, `sm.data.1.AllData` -> `duckdata.raw.bls.sae.data_1_alldata`). Below, `sae.<table>` is short for `duckdata.raw.bls.sae.<table>`; an `sm.` name is always BLS's file.

SAE is the state and metropolitan-area half of the BLS Current Employment Statistics (CES) payroll survey: monthly employment, hours and earnings estimates by industry for the 50 states, DC, Puerto Rico, the Virgin Islands and about 430 metropolitan areas and divisions ([program home](https://www.bls.gov/sae/)). BLS publishes the whole database as tab-separated text files in the LABSTAT `time.series` directory `sm`. We fetch the series catalogue, the eight mapping files and the single all-history data file (10 files, about 549 MB uncompressed) and land each one unchanged, apart from trimming and typing, as its own table. Meaning of the codes, measures and revisions is in the [SAE knowledge base](../../knowledge-base/bls/sae/README.md); producer-wide notes are in the [BLS sourcing README](README.md).

Observations below are dated 2026-11-09 unless stated otherwise; the files served then were stamped `Tue, 20 Oct 2026 14:00:00 GMT` and carry data through September 2026.

## Where we source from

| Item | Value |
|---|---|
| Host | `download.bls.gov` (HTTPS, Akamai in front of IIS) |
| Directory | `https://download.bls.gov/pub/time.series/sm/` (the trailing slash is required; without it the server redirects) |
| File URL | directory + file name, e.g. `https://download.bls.gov/pub/time.series/sm/sm.series` |
| Code | `packages/dd_scrape/src/dd_scrape/bls/_ces.py` (descriptor `SM`), `_common.py` (session, sink), `_schemas.py` |
| CLI | `dd-scrape bls discover --db sm`; `dd-scrape bls fetch --db sm [--force]` (default files) or `dd-scrape bls fetch NAME... [--force]` (named files; the `sm.` prefix selects the database) |

### Files fetched by default

`dd-scrape bls fetch --db sm` with no names fetches these, in this order (mapping files, then the series file, then the data file):

| File | Lake table | Bytes | Rows | Columns as landed |
|---|---|---:|---:|---|
| `sm.area` | `sae.area` | 12,644 | 433 | `area_code`, `area_name` |
| `sm.data_type` | `sae.data_type` | 819 | 13 | `data_type_code`, `data_type_text` |
| `sm.footnote` | `sae.footnote` | 58 | 2 | `footnote_code`, `footnote_text` |
| `sm.industry` | `sae.industry` | 14,684 | 310 | `industry_code`, `industry_name` |
| `sm.period` | `sae.period` | 419 | 13 | `period`, `mm`, `month` |
| `sm.seasonal` | `sae.seasonal` | 79 | 2 | `seasonal_code`, `seasonal_text` |
| `sm.state` | `sae.state` | 809 | 55 | `state_code`, `state_name` |
| `sm.supersector` | `sae.supersector` | 566 | 22 | `supersector_code`, `supersector_name` |
| `sm.series` | `sae.series` | 1,880,196 | 22,927 | `series_id`, `state_code`, `area_code`, `supersector_code`, `industry_code`, `data_type_code`, `seasonal`, `benchmark_year`, `footnote_codes`, `begin_year`, `begin_period`, `end_year`, `end_period` |
| `sm.data.1.AllData` | `sae.data_1_alldata` | 546,929,070 | 9,943,746 | `series_id`, `year`, `period`, `value`, `footnote_codes` |

Total 548,839,344 bytes uncompressed. Byte sizes are from the directory listing; the `sm.data.1.AllData` row count was counted from the file.

Any other file in the directory can be fetched by name (`dd-scrape bls fetch sm.data.5a.California`). A name is accepted if it is one of the nine fixed tables above or has the shape `sm.data.<ASCII letters, digits, dots>`; anything else is rejected before any request. A well-formed name that BLS does not serve is an HTTP 404.

### Discovery

`discover` GETs the directory, an IIS `<pre>` index ([flat-file conventions](README.md#timeseries-flat-file-conventions)), and classifies each file as `table` (one of the nine fixed tables), `data` (`sm.data.*`), `doc` (`sm.txt`, `sm.contacts`; listed, never landed) or `unknown`. The subdirectory `arcsm/` is skipped. Data-file names are not hard-coded: the listing is their universe. The default fetch list itself is static and does not depend on the listing.

### Fetch and change detection

Per file, sequentially:

1. Read the `dd_as_at_date` of every upload the file's lake table holds. If there is one, send one `HEAD`; a `Last-Modified` equal to any of them means `unchanged`: nothing is downloaded or written. `--force` skips both the lookup and the `HEAD`, and lands a second copy of a held upload (same `dd_as_at_date`, newer `dd_sourced_at`) that readers then take.
2. Otherwise `GET` the file, stream it in 1 MiB chunks into `.cache/raw/bls/sae/<YYYYmmddTHHMMSSZ>/<name>_<Last-Modified stamp>.gz` (gzip level 1): the directory stamp is the run start (`dd_sourced_at`), the file stamp the `Last-Modified` (`dd_as_at_date`). A `GET` without `Last-Modified` is an error.
3. Scan the cached file with polars and, in one DuckLake transaction, `create table ... as` on the first landing or `insert into ... by name` beside the uploads held on every later one; nothing is deleted. The row count written must equal the count of the file, otherwise the transaction rolls back. A table already holding rows of this run's `dd_sourced_at` is refused, so a run lands a file at most once.

The comparison is membership rather than "newer": a file BLS rolls back to an older upload the lake holds lands nothing, and the newer upload stays current; one it does not hold is fetched. `dd_effective_date` and `dd_sourced_at` take no part in the comparison.

Every table ends with three lineage columns, in this order, never null (the first landing sets each `not null` inside its transaction, straight after the `create table`, and every later insert meets it, so a null rolls the sink back):

| Column | Type | Definition | In `duckdata.raw.bls.sae.*` |
|---|---|---|---|
| `dd_effective_date` | `date` | According to the source, when the datapoint was meant to be available: the first day of the month in which BLS schedules its first release. Nominal: a late release or a revision never moves it | `sm.data.*` rows: per row from (`year`, `period`), the month after the reference month (`(2026, M09)` -> `2026-10-01`); the annual average `M13` of year Y is January of Y+1, because it first exists with December's release (`(2025, M13)` -> `2026-01-01`). An unknown period code fails the fetch. `sm.series` and the mapping files carry no period, so they take the UTC calendar date of the file's own `dd_as_at_date` (`sm.period` `2020-05-29`, `sm.seasonal` `2018-10-12`) |
| `dd_as_at_date` | `timestamptz` (UTC, microseconds) | According to the source, when the data was last modified: the `Last-Modified` of the `GET` that delivered the file. A timestamp despite its name, because change detection compares it to the second | One value per landing. An upper bound on when a row last changed, not a per-row revision date: BLS restamps every data file, `sm.series` and six mapping files at each monthly publish, whether or not their content changed |
| `dd_sourced_at` | `timestamptz` (UTC, microseconds) | When we started to fetch this batch: the start of the `dd-scrape bls fetch` run, in whole UTC seconds (the stamp of the `.cache/raw/bls/sae/` run directory) | One value per landing: the run that actually downloaded it. A file skipped as `unchanged` gains no rows, so its current upload keeps the value of the earlier run |

`dd_as_at_date <= dd_sourced_at` on every row. Nothing relates a data row's `dd_effective_date` to its `dd_as_at_date`: the 1939 rows and the latest month share one `dd_as_at_date`.

The schema `duckdata.raw.bls.sae` is created by `incubator/V4__raw_bls_sae.sql` (its parents `duckdata.raw` and `duckdata.raw.bls` by `V1__lake.sql`); the tables are created by the sink and are not declared in SQL.

## The other files in the directory

97 files plus the subdirectory `arcsm/`, 1,773,677,506 bytes in total. All 86 `sm.data.*` files share the five-column data layout, sorted by `series_id`, `year`, `period` (a unique triple). The 85 we do not fetch are cuts of `sm.data.1.AllData`:

| Files | Count | Bytes | Content |
|---|---:|---:|---|
| `sm.data.0.Current` | 1 | 333,273,430 | `AllData` restricted to 2006 onward (sample comparison) |
| `sm.data.<n>[a-c].<State>` | 61 | 546,744,619 | One state per file. `<n>` is a file index, not the FIPS code (`sm.data.3.Arizona` is state `04`); six large states are split by era (`5a/5b/5c.California`, `45a/45b/45c.Texas`: origin to 1995, 1996 to 2004, 2005 on; `10a/10b.Florida`, `23a/23b.Michigan`, `33a/33b.NewYork`, `39a/39b.Pennsylvania`: origin to 2004, 2005 on) |
| `sm.data.54.TotalNonFarm.All`, `sm.data.55.TotalNonFarmStateWide.All` | 2 | 45,190,349 | Supersector `00`: all areas, and statewide only |
| `sm.data.56` .. `76.<Supersector>.Current` | 21 | 299,611,029 | One supersector per file, 2007 onward |

`AllData` is the union of the 61 state files plus the 8 series of the pseudo-states `00` and `99`, which appear in no state file. This rests on byte arithmetic (within 3 bytes of the `AllData` size) and a byte comparison of the first 26,418 Alabama rows; a full row-level anti-join of every subset against `AllData` has not been run (unverified).

## Source format

| Property | Value |
|---|---|
| Container | Plain text, one file per table; no archive |
| Delimiter | TAB |
| Header | One header row |
| Quoting | None. A `"` is data; the reader runs with quoting disabled |
| Encoding | Pure ASCII (no non-ASCII bytes observed) |
| Line endings | CRLF, except `sm.period`, which is LF-only |
| Padding | `series_id` right-padded with spaces to 30 characters in `sm.series` and `sm.data.*` (header included); `value` left-padded to 12 (header is 7 spaces + `value`); `mm` and `month` in `sm.period` right-padded |
| Empty fields | `footnote_codes` is an empty field when there is no footnote |
| Missing value | `value` is `-` (after trimming) for a missing observation |

Sample (`^I` = TAB, `^M$` = CRLF):

```
series_id                     ^Iyear^Iperiod^I       value^Ifootnote_codes^M$
SMS00000000000000021          ^I1991^IM01^I        38.2^I^M$
```

How the reader lands it (`_common.sink_raw_table`): every column is read as a string with no schema inference, header names are trimmed and must equal the expected column list exactly (a renamed, added or missing column fails the fetch), every value is trimmed of surrounding whitespace, then cast strictly.

| Column(s) | Landed type | Null |
|---|---|---|
| `year`, `benchmark_year`, `begin_year`, `end_year` | `SMALLINT` (polars `Int16`) | never |
| `value` | `DOUBLE` (`Float64`) | when the trimmed source token is `-` |
| `footnote_codes` (in `sm.series` and `sm.data.*`) | `VARCHAR` | when the source field is empty |
| everything else, including all codes | `VARCHAR` | never; an empty source field stays an empty string |
| `dd_effective_date` | `DATE` (`Date`) | never |
| `dd_as_at_date`, `dd_sourced_at` | `TIMESTAMP WITH TIME ZONE` (`Datetime("us", "UTC")`) | never |

Codes stay strings because they are zero-padded and positional (`state_code` `01`, `area_code` `00000`, `industry_code` `00000000`). A token that does not cast (for example a non-numeric `value` other than `-`) raises and aborts the file rather than becoming null.

`series_id` is 20 characters once trimmed: `SM` + seasonal (1) + state (2) + area (5) + industry (8, the first 2 being the supersector) + data type (2), e.g. `SMU19197802023800001` ([BLS series ID formats](https://www.bls.gov/help/hlpforma.htm)). The component columns of `sm.series` concatenate back to `series_id` exactly, so nothing has to be parsed out of the id at extraction time. Decoding is covered in the [knowledge base](../../knowledge-base/bls/sae/README.md).

Values observed in `sm.data.1.AllData`:

- `period`: `M01` to `M12` and `M13` (annual average; 659,020 rows). No quarterly or semiannual periods occur.
- `year`: 1939 to 2026.
- `footnote_codes`: empty on 9,920,778 rows, `P` (preliminary) on 22,927 rows (one per series, the latest month), `C` (correction) on 41 rows. Only single codes occur.
- `value` is `-` on 65 rows, all of series `SMU53451040000000001`, 1982 to 1986 including `M13`, with no footnote. These land as null `value` with null `footnote_codes`. BLS does not document this gap.
- Negative values are legitimate (data type `26`, three-month average change), so missing values must be detected by the whole trimmed token `-`, not by a leading minus sign.

## Quirks

- **`sm.txt` is stale.** The [README](https://download.bls.gov/pub/time.series/sm/sm.txt) is dated 2015-03-24 and disagrees with the files it describes:

  | `sm.txt` says | Actual |
  |---|---|
  | Puerto Rico is state `43`, Virgin Islands `52` | `72` and `78` in `sm.state` |
  | `sm.period` columns `period`, `period_abbr`, `period_name` | `period`, `mm`, `month` |
  | `sm.data.0.Current` is "all current year-to-date" | 2006 onward |
  | File names `TotalNonFarmStatewide`, `PrivateServiceProviding`, `MiningandLogging`, `LeisureandHospitality`, `New Hampshire` | `TotalNonFarmStateWide`, `PrivateSevcProviding`, `MiningAndLogging`, `LeisureAndHospitality`, `NewHampshire` |

  It also still says NAICS 2012, "nearly 19,000 series", annual averages coded `Q05` and `S03`, and updates "10 to 12 weeks following the survey week". Take file names from the directory listing, never from the README.
- **Mixed modification dates.** Data files, `sm.series` and six mapping files are restamped at every monthly publish. `sm.period` (2020-05-29) and `sm.seasonal` (2018-10-12) are not, so they stay `unchanged` across fetches. `sm.txt` is from 2015-03-24, `sm.contacts` from 2017-11-30.
- **`sm.series` has no title column** (the national `ce.series` has `series_title`) and its `footnote_codes` is empty on every row.
- **`sm.series` only lists live series.** Discontinued series are deleted from both `sm.series` and the data files rather than end-dated ([knowledge base](../../knowledge-base/bls/sae/methodology_and_comparability.md#deleted-series-and-missing-values)).
- **Mapping text differs from the national database.** The data type file is `sm.data_type` here and `ce.datatype` in `ce`; some `sm` industry and supersector codes mean something different from the same code in `ce`. The two databases are landed in separate tables and never merged at extraction.
- **Pseudo-states.** `state_code` `00` and `99` exist only for 8 seasonally adjusted diffusion-index series and appear in `AllData` but in no state file.

## Access

No account or key; User-Agent, pacing, retries, robots and change detection are the same for every BLS dataset: [access rules](README.md#access-rules-common-to-every-dataset). BLS content is in the public domain and BLS asks to be cited as the source ([copyright information](https://www.bls.gov/opub/copyright-information.htm)). Specific to these files:

- **Compression.** With `Accept-Encoding: gzip` (sent by the HTTP client by default) the server returns `Content-Encoding: gzip` and a `Content-Length`: `sm.data.1.AllData` transfers as 47,121,660 bytes, `sm.series` as 176,898. A default fetch is about 47 MB on the wire and about 549 MB decoded. Without it, large files arrive as `application/octet-stream` with no `Content-Length` on `GET` (`HEAD` always has one).
- **No resume.** `Range` is ignored, so an interrupted download restarts from zero.

## Not collected

| What | Where | Why not |
|---|---|---|
| 85 other `sm.data.*` files | same directory | Subsets of `sm.data.1.AllData` ([above](#the-other-files-in-the-directory)); fetchable by name |
| `sm.txt`, `sm.contacts` | same directory | Prose, not tabular |
| SIC-era state/metro archive | <https://download.bls.gov/pub/time.series/sm/arcsm/> | Frozen 2005-03-03; 18-character series ids on SIC industry codes, not joinable to current codes; no series or mapping files; 56 data files (`sm.data.ARC.0.Current`, 172,313,362 bytes, plus per-state files). The listing regex skips the directory |
| Discontinued SIC database `sa` | <https://download.bls.gov/pub/time.series/sa/> | Data through December 2002; BLS says SIC and NAICS series are not comparable ([data access tips](https://www.bls.gov/sae/data/ces-state-and-area-data-access-tips.htm)) |
| Benchmark revision file | `https://www.bls.gov/sae/tables/revisions/bmrk2025-revisions.zip` (52,809,418 bytes; described on the [benchmark revisions page](https://www.bls.gov/sae/tables/revisions/benchmark-revisions.htm)) | As-previously-published versus as-revised values for the 2025 benchmark; a separate product |
| Monthly preliminary-versus-final revision tables | [XLSX per year](https://www.bls.gov/sae/tables/revisions/estimates-revisions.htm) | Separate product, statewide only |
| First-published (vintage) values | [Archived news releases](https://www.bls.gov/bls/news-release/laus.htm) | BLS keeps no database of first-published numbers ([SAE Q&A](https://www.bls.gov/sae/questions-and-answers.htm)) |
| List of series discontinued in 2026 | [XLSX](https://www.bls.gov/sae/notices/2026/bmrk-2025-discontinued-series.xlsx) | Reference list only |
| BLS Public Data API | `https://api.bls.gov/publicAPI/v2/timeseries/data/` ([docs](https://www.bls.gov/developers/)) | Same data. At most 50 series and 20 years per query and 500 queries per day with a key ([API FAQ](https://www.bls.gov/developers/api_faqs.htm)), no series catalogue, no mapping files. 22,927 series would need more than 450 queries per 20-year window; the flat file is one request |
| CES National (`ce`) | <https://download.bls.gov/pub/time.series/ce/> | A separate dataset with its own sourcing file |

## Update frequency and revisions

| Aspect | Detail |
|---|---|
| Cadence | Monthly |
| Release timing | The State Employment and Unemployment release, 10:00 ET, about 5 weeks after the reference week; the Metropolitan Area release follows about a week later ([state schedule](https://www.bls.gov/schedule/news_release/laus.htm), [metro schedule](https://www.bls.gov/schedule/news_release/metro.htm)) |
| When the files change | Observed once: the files were restamped at the state release (2026-10-20 14:00 GMT = 10:00 EDT) and already held September data for every metro series, eight days before the metro release. BLS does not document this timing |
| What a publish touches | All 86 data files, `sm.series` and six mapping files get a new `Last-Modified`, whether or not their content changed |
| What gets revised | The latest month once, adjusted series every month, about 21 months (unadjusted) or 5 years (adjusted) at the annual benchmark with January data; ad hoc corrections and deletions of whole series: [knowledge base](../../knowledge-base/bls/sae/methodology_and_comparability.md#revisions). The next benchmark is scheduled for March 2027 ([preliminary benchmark release](https://www.bls.gov/news.release/presae.nr0.htm)). Whether a correction reaches the flat files on its announcement date or at the next monthly publish is unverified |
| How revisions are shipped | In place. Each publish replaces every file in full with the latest values; there is no delta file, no vintage column and no archive of earlier uploads |
| How our fetch picks them up | A fetch after a publish sees a `Last-Modified` the table holds no upload of, downloads the file and lands it beside the uploads held as the current one, with the new `dd_as_at_date` and that run's `dd_sourced_at`; `dd_effective_date` of a data row is the same before and after. Files not restamped are skipped after one `HEAD` |
| History kept in the lake | Every upload fetched, each identified by `dd_as_at_date`; readers take the current one, the last `dd_sourced_at` holding the latest `dd_as_at_date` ([query](README.md#which-upload-is-current)). The gzipped downloads under `.cache/raw/bls/sae/` keep them too. A publish that is never fetched is not recoverable from BLS |
