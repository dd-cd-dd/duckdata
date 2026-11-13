# OEWS: Occupational Employment and Wage Statistics

Index: <https://download.bls.gov/pub/time.series/oe/> (directory listing of the BLS `time.series` database `oe`, current release only) and <https://www.bls.gov/oes/tables.htm> (links to the yearly spreadsheet zips, the only source of history; program home <https://www.bls.gov/oes/>).

Raw lake tables: schema `lake.raw.bls.oews` (`lake.<layer>.<source>.<dataset>`), one table per source file, named `<file name after "oe.", lowercased, "." -> "_">`:
`area`, `areatype`, `datatype`, `footnote`, `industry`, `occupation`, `release`, `seasonal`, `sector`, `series`, `data_1_alldata`. History is one more table per yearly all-data workbook, `oesm11all` to `oesm25all` (file `oe.oesm{YY}all`), every column text. Below, a table is written `oews.<table>` for short: `oews.series` is `lake.raw.bls.oews.series`, and the clean `oews.state` is `lake.data.bls.oews.state`. The source file names keep BLS's own code (`oe.series`), as does `--db oe`.

OEWS is the annual BLS estimate of employment and wages by occupation, for the nation (with industry detail), states and metropolitan/nonmetropolitan areas. We extract it from the BLS `time.series` flat files: 10 fixed mapping/series files plus one observation file, about 1.59 GB uncompressed, fetched over plain HTTPS with no account. The directory holds only the current release (May 2025 as of 2026-11-09): 6,023,970 series with exactly one observation each. Each file replaces its lake table whole. `dd-clean bls build` derives seven of the eight `lake.data.bls.oews` tables (`national_occupation`, `national_industry`, `national_ownership`, `state`, `metro`, `metro_division`, `nonmetro`) from the yearly all-data workbooks instead (section "History"), one year at a time, May 2011 on, and the eighth, `series`, from the `time.series` tables ([clean data dictionary](../../knowledge-base/bls/oews/oews_clean_data_dictionary.md)). **The `time.series` tables hold May 2025 only, so `oews.series` is that one release.** `oe.data.1.AllData` is "all data" in name only: unlike the CES file of the same name it has no history. Earlier years exist only as spreadsheet zips on `www.bls.gov`: one all-data workbook per year for May 2011 to May 2025 (see [History](#history-the-all-data-workbooks-may-2011-to-may-2025); `dd-scrape bls fetch` lands each as its own raw table, which the clean build reads), and per-level legacy workbooks for 1997 to 2010 (see [Not collected](#not-collected)). Meaning of the measures, codes, footnotes and comparability caveats: [knowledge base](../../knowledge-base/bls/oews/README.md). Producer overview: [BLS](README.md).

## Source location and discovery

| Item | Value |
|---|---|
| Host | `download.bls.gov` (HTTPS, Akamai-fronted, IIS origin) |
| Directory | `https://download.bls.gov/pub/time.series/oe/` |
| File URL | `https://download.bls.gov/pub/time.series/oe/<name>` |
| BLS layout note | [`oe.txt`](https://download.bls.gov/pub/time.series/oe/oe.txt) (partly wrong, see Quirks) |

Files fetched by a bare `dd-scrape bls fetch --db oe`, in this order (the descriptor `OE` in `packages/dd_scrape/src/dd_scrape/bls/_oews.py`):

1. `oe.area`, `oe.areatype`, `oe.datatype`, `oe.footnote`, `oe.industry`, `oe.occupation`, `oe.release`, `oe.seasonal`, `oe.sector`, `oe.series` (fixed tables, hard-coded with their schemas)
2. `oe.data.1.AllData` (observations)
3. `oe.oesm11all` to `oe.oesm25all` (the history workbooks, listed by one GET of `tables.htm` in `_oews.defaults`; section [History](#history-the-all-data-workbooks-may-2011-to-may-2025))

Other files in the directory:

| File | Handling |
|---|---|
| `oe.data.0.Current` | Byte-identical to `oe.data.1.AllData` (same size, 331,509,758 B). Fetched only when named explicitly: `dd-scrape bls fetch oe.data.0.Current` -> `lake.raw.bls.oews.data_0_current`. |
| `oe.txt`, `oe.contacts` | Prose. Listed by `discover` as `doc`, never fetched or sunk. |

Discovery (`dd-scrape bls discover --db oe`) GETs the directory URL with its trailing slash and parses the IIS `<pre>` index with one regex (date, time, byte count, link text). Each entry is classified `table` (a hard-coded fixed table), `data` (name of the shape `oe.data.<ASCII letters, digits, dots>`), `doc`, or `unknown` (anything new; nothing sinks it). Discovery is informational: `fetch` does not call it. Data files are recognised by name shape, so a data file BLS adds can be fetched by name without a code change; a new mapping file cannot.

Listing timestamps are printed in a fixed UTC-5 all year, without DST: the listing's `5/15/2026 9:00 AM` is `Last-Modified: Fri, 15 May 2026 14:00:00 GMT`.

Fetch logic per file (`_oews.fetch`):

1. Unless `--force`: read `max(dd_as_at_date)` of the file's lake table, send one `HEAD`, and compare its `Last-Modified` for equality. Equal -> `unchanged`, no download. Equality rather than "newer" means a file BLS rolls back to an earlier upload is fetched again.
2. Otherwise `GET` the whole file, streamed in 1 MiB chunks into `CACHE/raw/bls/oews/<run start, YYYYmmddTHHMMSSZ>/<name>_<Last-Modified stamp>.gz` (gzip level 1; default `CACHE` is `.cache`), for example `.cache/raw/bls/oews/20261111T180000Z/oe.series_20260515T140000Z.gz`. The cache mirrors the lake path of what it feeds (`raw/<source>/<dataset>`); the directory stamp is the run's `dd_sourced_at` and the file stamp the file's `dd_as_at_date`. A fetch that spans several BLS databases shares one run start across their directories. The run directory is lineage only; nothing reads an earlier run.
3. Parse with polars and `create or replace table lake.raw.bls.oews.<table>` in one DuckLake transaction. The row count of the file is taken separately and must equal the count the lake reports written, else the transaction rolls back. The same transaction stamps the three lineage columns (section [Format](#format)) and sets each `NOT NULL`, so a row without one rolls the sink back too.

The lake must be migrated first: `incubator/V1__lake.sql` creates the layer and source schemas (`lake.raw`, `lake.raw.bls`) and `incubator/V2__raw_bls_oews.sql` the dataset schema `lake.raw.bls.oews`, which declares no table, so raw tables get their types from the sink and carry no `NOT NULL` constraint but the three the sink sets on the lineage columns after every replace (`create or replace` drops them, so they are re-applied each time). A file that fails is logged and skipped; the exit status is 1 if any failed.

## Format

All 11 tabular files share one format (verified on release `2025A01`):

| Property | Value |
|---|---|
| Container | Plain text, one file per table, no archive |
| Delimiter | Tab |
| Header | One header line |
| Line ending | CRLF |
| Encoding | UTF-8. Only `oe.occupation` contains non-ASCII bytes (curly quotes, apostrophes, `‐`) |
| Quoting | None, except `oe.occupation`: RFC 4180 quoting on 6 `occupation_description` values that contain commas and quotes. Everywhere else a `"` is data |
| Padding | `oe.series` and `oe.data.*` only: `series_id` right-padded with spaces to 30 chars, `value` left-padded to 12, in the header and in every row. No other column is padded |
| Null tokens | `value` = `-` (no published number); empty `footnote_codes` (no footnote). Nothing else |
| Booleans | `selectable` is `T` / `F` |

How we read it: `polars.scan_csv(separator="\t", infer_schema=False, quote_char=None` (`'"'` for `oe.occupation`)`, empty_string_is_null=False)`, header names stripped, every value stripped, then a strict cast to the schema below. The header must equal the expected column list exactly, and a token that does not cast raises instead of becoming null. Empty strings stay `""`: 274 aggregate rows of `oe.occupation` have an empty `occupation_description`.

Types as landed (everything not listed is `String`; codes stay strings because of leading zeros and values such as industry code `11--12`):

| Table | Columns, in file order |
|---|---|
| `oews.data_1_alldata` | `series_id`, `year` Int16, `period`, `value` Float64 (nullable), `footnote_codes` (nullable) |
| `oews.series` | `series_id`, `seasonal`, `areatype_code`, `industry_code`, `occupation_code`, `datatype_code`, `state_code`, `area_code`, `sector_code`, `series_title`, `footnote_codes` (nullable), `begin_year` Int16, `begin_period`, `end_year` Int16, `end_period` |
| `oews.area` | `state_code`, `area_code`, `areatype_code`, `area_name` |
| `oews.areatype` | `areatype_code`, `areatype_name` |
| `oews.datatype` | `datatype_code`, `datatype_name` |
| `oews.footnote` | `footnote_code`, `footnote_text` |
| `oews.industry` | `industry_code`, `industry_name`, `display_level` Int8, `selectable` Boolean, `sort_sequence` Int16 |
| `oews.occupation` | `occupation_code`, `occupation_name`, `occupation_description`, `display_level` Int8, `selectable` Boolean, `sort_sequence` Int16 |
| `oews.release` | `release_date`, `description` |
| `oews.seasonal` | `seasonal_code`, `seasonal_text` |
| `oews.sector` | `sector_code`, `sector_name` |

Every raw table, workbook tables included, ends with the same three lineage columns, in this order, none of them ever null (the project-wide model is in [ARCHITECTURE.md](../../dev/ARCHITECTURE.md)):

| Column | Type | Meaning | Grain |
|---|---|---|---|
| `dd_effective_date` | `date` | According to BLS, when the datapoint was meant to be available: the first day of the month its first release is scheduled in (the OEWS rule is in [Update frequency and revisions](#update-frequency-and-revisions)). A row with no period is defined as available when BLS posted its file: the UTC calendar date of its own `dd_as_at_date`. Nominal: a late release or a correction never moves the date of a period row | Per row |
| `dd_as_at_date` | `timestamptz` | According to BLS, when the data was last modified: the `Last-Modified` of the GET that delivered the file (for a workbook, of its zip). A timestamp despite its name, because change detection compares it to the second. It is an upper bound on when a row last changed, not a per-row revision date: BLS restamps files whose content did not change | Per source file, so constant across a table |
| `dd_sourced_at` | `timestamptz` | When we started to fetch the batch: the start of the `dd-scrape bls fetch` run that downloaded the file, whole UTC seconds, the stamp of the run's cache directory. A file skipped as unchanged keeps the value of the run that downloaded it | Per run, so constant across a table |

How `dd_effective_date` is derived for each OEWS table (`dd_scrape.bls.effective_date`; `dd_sourced_at` is the run start on every row):

| Table (`lake.raw.bls.`...) | Source file | `dd_effective_date` | Example effective | Example as-at |
|---|---|---|---|---|
| `oews.area`, `oews.areatype`, `oews.datatype`, `oews.footnote`, `oews.industry`, `oews.occupation`, `oews.release`, `oews.sector`, `oews.series` | `oe.<table>` | No period: the UTC date of `dd_as_at_date` | `2026-05-15` | `2026-05-15 14:00:00+00` |
| `oews.seasonal` | `oe.seasonal` | No period: the UTC date of `dd_as_at_date` | `2018-10-12` | `2018-10-12 17:21:55+00` |
| `oews.data_1_alldata` (and `oews.data_0_current` if fetched by name) | `oe.data.1.AllData` | Per row, from (`year`, `period`): `A01` (May) -> April 1 of `year + 1` | (`2025`, `A01`) -> `2026-04-01` | `2026-05-15 14:00:00+00` |
| `oews.oesm11all` .. `oews.oesm25all` | `oe.oesm<YY>all` | Constant from the file name (the sheet has no year column): April 1 of 20YY + 1 | `oews.oesm24all` -> `2025-04-01` | `2026-05-15 13:22:15+00` |

An unknown period code fails the sink (the map from period to release month is strict), and so does a null `year` or `period`, through the `NOT NULL` constraint. `dd_as_at_date <= dd_sourced_at` on every row. The no-period date moves with every re-upload, so siblings can disagree (`oews.seasonal` against the rest); that is by definition, since BLS labels a code list with nothing better. The constant that `A01` is May is guarded: a fetch of `oe.release` fails before its sink unless every `description` starts with `May ` (today `May 2025`).

`series_id` is 25 characters after stripping: `OE` (2) + seasonal (1, always `U`) + areatype (1: `N`, `S`, `M`) + `area_code` (7) + `industry_code` (6) + `occupation_code` (6) + `datatype_code` (2), e.g. `OEUM001018000000000000001`. `state_code` and `sector_code` are columns of `oe.series` only. `oe.data.*` and `oe.series` hold the same set of ids, so the observation file joins 1:1 to the series file. Code meanings are in the [knowledge base](../../knowledge-base/bls/oews/README.md).

## Quirks

- **One year only.** Every series has `begin_year = end_year = 2025` and `begin_period = end_period = A01`; every observation is `year = 2025`, `period = A01`. `oe.release` is the one-row vintage marker (`2025A01`, `May 2025`). BLS overwrites the directory at each release, so the previous year is gone from this source once the next is posted.
- **`Current` equals `AllData`.** The two data files are byte-identical in this release (observed 2026-11-03; sizes still equal 2026-11-09). Whether they can ever differ is unverified.
- **`-` always has a reason.** `value` is `-` in 191,336 rows, each with `footnote_codes` 4, 5 or 8; no row with a numeric value has a data-level footnote. So in `oews.data_1_alldata`, `value is null` iff `footnote_codes is not null`. Each row carries at most one footnote code.
- **`oe.txt` is stale** (dated 2021-03-31). It describes series and data files as space-separated (they are tab-separated), gives the series id length as 30 (that is the padded width; the id is 25), omits `occupation_description` and `oe.contacts`, omits areatype from its id breakdown, and says annual wages are rounded to the dollar (May 2025 values are multiples of $10).
- **File dates.** `oe.seasonal` is dated 2018-10-12 and `oe.txt` / `oe.contacts` 2021-03-31; BLS re-posts only what it regenerates. All other files carry the release instant.
- **ETag is useless.** Every file returns the same `etag` (`"030991e73e4dc1:0"`), and `If-None-Match` returns 200.
- **Range is ignored.** `accept-ranges: bytes` is advertised, but a ranged GET returns 200 and the full body (re-checked 2026-11-09). A broken download cannot be resumed; the retry fetches the file again from the start.
- **`If-Modified-Since` returns 304** for the current `Last-Modified`, and also for any later date, so it cannot detect a rollback. The code does not use it.
- **Compression.** With `Accept-Encoding: gzip`, a GET of `oe.txt` (`text/plain`) and of `oe.occupation` (`application/octet-stream`, 263,424 -> 77,175 B) is served gzip-encoded (checked 2026-11-09); a HEAD still reports the uncompressed `content-length`. Whether GETs of `oe.series` and `oe.data.*` are compressed is unverified. The session decodes transparently, and the sizes below are uncompressed.
- **Content type** is `application/octet-stream` for the data and mapping files.
- **Typos return 404.** A name of the right shape that BLS does not serve (e.g. `oe.data.2.Foo`) is an HTTP 404; a name of the wrong shape is rejected before any request.

## Access

| Aspect | Detail |
|---|---|
| Account / key | None |
| User-Agent | Required. A request with curl's default agent returns 403 (re-checked 2026-11-09); the same is recorded for no agent, `python-requests`, `httpx` and bare `Mozilla/5.0` (2026-11-03). We send `dd-scrape/<version> (<contact>)`, contact from `$DD_SCRAPE_CONTACT` (default: the maintainer's address) |
| BLS policy | [BLS website policies](https://www.bls.gov/bls/pss.htm): robots that request multiple times per second, or that lack identifying contact information, may be blocked, possibly in real time. No numeric limit is published |
| robots.txt | `https://download.bls.gov/robots.txt` is 404. [`www.bls.gov/robots.txt`](https://www.bls.gov/robots.txt) does not disallow `/oes/` or the download paths |
| Our pacing | Sequential, one keep-alive session, 1.0 s sleep before every request (HEAD included), 120 s timeout |
| Retries before a response | urllib3 `Retry(total=5, backoff_factor=2, backoff_max=120)` on connection failures and statuses 408, 429, 500, 502, 503, 504, honouring `Retry-After` |
| Retries after a response | Up to 4 attempts with jittered exponential back-off (multiplier 5, max 120 s) when the body stream breaks (chunked-encoding, content-decoding or connection error). The file restarts from byte 0 |
| Not retried | A final 403 or 429: repeating it risks a ban |
| Reuse terms | BLS material is in the public domain; credit is requested ([copyright information](https://www.bls.gov/opub/copyright-information.htm)) |

## Sizes and row counts

Release `2025A01`, uncompressed bytes from the directory listing (re-read 2026-11-09), rows excluding the header (counted 2026-11-03).

| File | Bytes | Rows | Last-Modified (UTC) |
|---|---:|---:|---|
| `oe.series` | 1,261,438,980 | 6,023,970 | 2026-05-15 14:00 |
| `oe.data.1.AllData` | 331,509,758 | 6,023,970 | 2026-05-15 14:00 |
| `oe.data.0.Current` (not fetched by default) | 331,509,758 | 6,023,970 | 2026-05-15 14:00 |
| `oe.occupation` | 263,424 | 1,104 | 2026-05-15 14:00 |
| `oe.industry` | 25,417 | 444 | 2026-05-15 14:00 |
| `oe.area` | 21,915 | 583 | 2026-05-15 14:00 |
| `oe.sector` | 1,184 | 21 | 2026-05-15 14:00 |
| `oe.footnote` | 851 | 6 | 2026-05-15 14:00 |
| `oe.datatype` | 528 | 17 | 2026-05-15 14:00 |
| `oe.areatype` | 90 | 3 | 2026-05-15 14:00 |
| `oe.seasonal` | 79 | 2 | 2018-10-12 |
| `oe.release` | 44 | 1 | 2026-05-15 14:00 |
| `oe.txt` (doc) | 12,751 | - | 2021-03-31 |
| `oe.contacts` (doc) | 3,154 | - | 2021-03-31 |

Default fetch from `time.series`: 11 files, 1,593,262,270 B (the 15 history zips are in section History). Series by areatype: `N` 2,017,155; `S` 635,936; `M` 3,370,879.

## History: the all-data workbooks (May 2011 to May 2025)

**Status: fetched by `dd-scrape bls fetch` since 2026-11-10** (a bare fetch, `--db oe`, or by name: `oe.oesm19all`), one all-text raw table per workbook. `dd-clean bls build` reads these tables, and only these, for the seven workbook tables of `lake.data.bls.oews` ([clean tables](../../knowledge-base/bls/oews/clean_tables.md)). This section records the source as probed on 2026-11-10 with the project's session: a `HEAD` of every zip, and all 15 zips downloaded and every data sheet read whole. The patterns the pull uses are in [extraction-patterns.md](../../dev/extraction-patterns.md).

| Item | Value |
|---|---|
| Host | `www.bls.gov` (HTTPS, Akamai-fronted; same User-Agent rule as `download.bls.gov`, see Access) |
| Index | <https://www.bls.gov/oes/tables.htm>: the regex `special-requests/(oesm\d\dall)\.zip` finds exactly the 15 files. The fetch refuses the page (an error, nothing pulled) unless the links run from `oesm11all` with no missing year |
| File URL | `https://www.bls.gov/oes/special-requests/oesm{YY}all.zip`, `YY` = `11` to `25` |
| Container | A zip with one `.xlsx` data workbook (the 2024 and 2025 zips also have a directory entry). All are `.xlsx`, including 2011 to 2013, which tables.htm labels "XLS" |
| Content | The first sheet is the data: one header row, then one row per area x industry x ownership x occupation. No preamble, no footer. The year is not a column: it is only in the file and sheet names |
| Total | 15 zips, 1,130,603,043 B; 6,196,391 rows |

| Year | Zip bytes | Inner path | Workbook saved (zip member date) | First sheet | Rows | Columns |
|---|---:|---|---|---|---:|---:|
| 2011 | 63,854,067 | `oes_data_2011.xlsx` | 2014-09-05 | `oes_data_2011` | 338,570 | 29 |
| 2012 | 75,197,977 | `all_oes_data_2012.xlsx` | 2014-09-05 | `OES Data May 2012` | 432,500 | 29 |
| 2013 | 78,595,954 | `oes_data_2013.xlsx` | 2014-09-05 | `All May 2013 OES Data` | 434,473 | 29 |
| 2014 | 71,120,888 | `all_data_M_2014.xlsx` | 2021-12-08 | `All May 2014 Data` | 435,005 | 29 |
| 2015 | 80,447,559 | `oesm15all/all_data_M_2015.xlsx` | 2016-05-04 | `All May 2015 Data` | 439,942 | 29 |
| 2016 | 74,820,005 | `oesm16all/all_data_M_2016.xlsx` | 2017-10-04 | `All May 2016 Data` | 440,879 | 29 |
| 2017 | 74,636,102 | `oesm17all/all_data_M_2017.xlsx` | 2019-04-02 | `All May 2017 Data` | 427,266 | 30 |
| 2018 | 70,296,948 | `oesm18all/all_data_M_2018.xlsx` | 2019-04-02 | `All May 2018 Data` | 403,895 | 30 |
| 2019 | 72,749,860 | `oesm19all/all_data_M_2019.xlsx` | 2020-04-01 | `All May 2019 Data` | 395,647 | 30 |
| 2020 | 73,577,605 | `oesm20all/all_data_M_2020.xlsx` | 2021-03-25 | `All May 2020 data` | 390,705 | 31 |
| 2021 | 78,047,282 | `oesm21all/all_data_M_2021.xlsx` | 2022-03-25 | `All May 2021 data` | 406,359 | 32 |
| 2022 | 78,529,122 | `oesm22all/all_data_M_2022.xlsx` | 2023-04-24 | `All May 2022 data` | 409,859 | 32 |
| 2023 | 80,129,309 | `oesm23all/all_data_M_2023.xlsx` | 2024-03-14 | `All May 2023 data` | 413,327 | 32 |
| 2024 | 79,846,301 | `oesm24all/all_data_M_2024.xlsx` | 2026-02-24 | `All May 2024 data` | 414,437 | 32 |
| 2025 | 78,754,064 | `oesm25all/all_data_M_2025.xlsx` | 2026-05-12 | `All May 2025 data` | 413,527 | 32 |

Other sheets: `Field Descriptions` (every year; `Field_descriptions` in 2011), and from 2020 `UpdateTime` and `Filler`. `UpdateTime` is one stale cell (`16MAR2021:09:38:18` in the 2022, 2024 and 2025 workbooks), so it does not date the data; `Filler` is empty. Select the data sheet by position, not name, and the workbook as the zip's only `.xlsx` member, not by path.

### Header drift

Header cells as written, by year. Everything not listed is the same name in every year, up to case.

| Years | Case | Differences from the 2021+ header |
|---|---|---|
| 2011 | UPPER | `GROUP` for `O_GROUP`, `LOC_Q` for `LOC_QUOTIENT`, `PCT_TOT` for `PCT_TOTAL`; no `I_GROUP`, `PRIM_STATE`, `PCT_RPT` |
| 2012 | lower | `group`, `pct_tot`; no `i_group`, `prim_state`, `pct_rpt` |
| 2013 | lower | `group`; no `i_group`, `prim_state`, `pct_rpt` |
| 2014 to 2016 | lower | `group`, and `occ code` / `occ title` with a space; no `i_group`, `prim_state`, `pct_rpt` |
| 2017, 2018 | lower | adds `i_group`, renames `group` to `o_group`; no `prim_state`, `pct_rpt` |
| 2019 | lower | `jobs_1000_orig` for `jobs_1000` (its own `Field Descriptions` sheet still calls it `jobs_1000`); no `prim_state`, `pct_rpt` |
| 2020 | UPPER | adds `PRIM_STATE`; no `PCT_RPT` |
| 2021 to 2025 | UPPER | the full 32: `AREA`, `AREA_TITLE`, `AREA_TYPE`, `PRIM_STATE`, `NAICS`, `NAICS_TITLE`, `I_GROUP`, `OWN_CODE`, `OCC_CODE`, `OCC_TITLE`, `O_GROUP`, `TOT_EMP`, `EMP_PRSE`, `JOBS_1000`, `LOC_QUOTIENT`, `PCT_TOTAL`, `PCT_RPT`, `H_MEAN`, `A_MEAN`, `MEAN_PRSE`, `H_PCT10`, `H_PCT25`, `H_MEDIAN`, `H_PCT75`, `H_PCT90`, `A_PCT10`, `A_PCT25`, `A_MEDIAN`, `A_PCT75`, `A_PCT90`, `ANNUAL`, `HOURLY` |

Lowercasing, replacing a space with `_`, and four renames (`group` -> `o_group`, `loc_q` -> `loc_quotient`, `pct_tot` -> `pct_total`, `jobs_1000_orig` -> `jobs_1000`) make every year's header the 32-name list above, in that order, minus the columns the year lacks: `i_group` before 2017, `prim_state` before 2020, `pct_rpt` before 2021.

### Value drift

Every cell has to be read as text: measure columns mix numbers with sentinel strings. Meaning of the codes: [identifiers](../../knowledge-base/bls/oews/identifiers_and_crosswalks.md), [markers and top-coding](../../knowledge-base/bls/oews/methodology_and_comparability.md#markers-and-top-coding).

| Column(s) | What varies |
|---|---|
| Measures (`tot_emp` to `a_pct90`) | Numbers, or a sentinel: `**` (employment not available) in `tot_emp`, `emp_prse`, `jobs_1000`, `loc_quotient`, `pct_total`, `pct_rpt`; `*` (wage not available) and `#` (top-coded) in the wage columns; `~` (below 0.5 percent) in `pct_rpt` only. No thousands separators, no other tokens in any year |
| Numbers as stored | The sheet XML holds binary float noise and exponents (`8.6999999999999993`, `6.4000000000000001E-2`). A reader that converts cells through a float (calamine) yields `8.7` and `0.064`; one that returns the stored text (DuckDB `read_xlsx(all_varchar = true)`) yields the noise. Both cast to the same double. `tot_emp` and the `a_*` columns are whole numbers in every year checked (2011, 2014, 2019, 2025) |
| "Not applicable" | `jobs_1000` and `loc_quotient` exist only for states and areas, `pct_total` and `pct_rpt` only for national industry rows. Elsewhere the cell is missing, except in 2019, where it is an empty string (170,471 rows of `jobs_1000_orig`), and 2019 `loc_quotient` is missing where other years have `**` |
| Padding | 2014: `jobs_1000`, `loc_quotient` and `pct_total` are text cells padded with spaces. 2015: `group` is `detail ` with a trailing space. 2017: 6 `occ_title` values are padded |
| `annual`, `hourly` | Set: `1` (2011 to 2017), `TRUE` (2018 on). Unset: a single space (2011 to 2014), missing (2015 to 2019), empty string (2020 on). `hourly` is entirely missing in 2011 (the column is there, no cell is set) |
| `o_group` | 2011: only `major` and `total`, missing on the other 315,325 rows. 2012 to 2015: `detail`. 2016 on: `detailed`. `broad`, `minor`, `major`, `total` throughout |
| `i_group` | 2017, 2018: `cross-industry`, `cross-industry, ownership`, `sector`, `3-digit` to `6-digit`. 2019 on also `3-digit, ownership` and `4-digit, ownership` |
| `area_type` | `1` U.S., `2` state, `3` territory, `4` metropolitan, `6` nonmetropolitan; `5` (metropolitan division) through 2017 only |
| `own_code` | Never missing except 1,154 rows in 2016 (all NAICS `999000`). 2012 codes every cross-ownership row `5` where the other years use `1235` (2012 has no `1235` at all). `57` appears from 2014, `35` in 2014 only |
| `naics` | 6 digits, or a sector range (`31-33`, `44-45`, `48-49`); from 2017 also 14 OEWS-specific codes containing a letter (e.g. `4590A1` in 2025). `naics_title` is missing on 112 rows in 2011 (`491100`) and 238 in 2012 (`722511`) |
| `area` | 2 characters for the U.S. (`99`) and states, 5 for metropolitan areas and divisions, 7 for nonmetropolitan areas. 641 to 655 distinct areas through 2017, 584 to 587 after |
| Row order | 2014 starts with Alabama; every other year starts with the U.S. rows |
| Row grain | Through 2016 `(area, naics, own_code, occ_code)` is unique (checked 2011, 2014). From 2017 it is not: national rows repeat when an occupation is both a `broad` and its only `detailed` group, or an industry both a `3-digit` and a `4-digit`; `i_group` and `o_group` complete the key (7,050 such rows in 2025, 8,752 in 2019, none identical in every column) |

### HTTP behaviour of `www.bls.gov/oes/special-requests/`

- **A missing file is a 301, not a 404.** `oesm09all.zip`, `oesm10all.zip`, `oesm26all.zip` and `oesm27all.zip` answer `301` with `Location: /oes/home.htm`. Following the redirect ends in a `200` HTML page with its own `Last-Modified`, so these requests must not follow redirects, and anything but `200` is a failure.
- **`Last-Modified` is the release, not the vintage.** All 15 zips were re-posted with the May 2025 release, each at its own instant between 13:07:45 and 13:23:38 GMT on 2026-05-15, although the workbooks inside were saved between 2014 and 2026 (table above). Equality with the lake's `dd_as_at_date` still detects a re-post, but every release will make every zip look changed, whether or not its workbook was. So `dd_as_at_date` reads 2026-05-15 on 2011 data: it bounds when a row last changed and does not date it. `dd_effective_date` is what orders the years (`2012-04-01` for `oews.oesm11all`).
- **Corrections do reach old years.** The 2024 workbook was saved on 2026-02-24, a year after its release, days before BLS announced a [withdrawn May 2024 estimate](https://www.bls.gov/oes/notices/2026/wage-data-for-mechanical-engineers-in-columbus-ga-al-msa.htm). The 2014 workbook was re-saved in 2021.
- **`ETag` is per file here** (unlike `download.bls.gov`), but `If-None-Match` is ignored (200). `If-Modified-Since` returns 304.
- **Range is honoured** (206 with `Content-Range`), so a zip's central directory can be listed without downloading it.
- `Content-Type: application/x-zip-compressed`; `Content-Length` is present on `HEAD`.
- Other zips can contain Office lock files (`~$...xlsx`) and `field_descriptions` workbooks next to the data; none of the 15 all-data zips does.

### Reading cost

One workbook is 65 to 82 MB of `.xlsx`. Measured on the 2025 workbook: calamine through `fastexcel` (`load_sheet(0, dtypes="string")`, which is also what `polars.read_excel(engine="calamine", infer_schema_length=0)` runs) takes about 7.5 s and peaks near 1.1 GB RSS; DuckDB's `read_xlsx(all_varchar = true)` takes about 7.5 s and 0.2 to 0.3 GB. A live `dd-scrape bls fetch oe.oesm11all oe.oesm25all` (2026-11-10, download, parse and sink of both) took 29 s and peaked at 1.3 GB. Offline (unzip, store, parse and sink into a fresh lake, no download), the 2025 workbook takes 8.9 s and peaks at 1.33 GB, the 2015 one (the largest, 439,942 rows) 8.7 s and 1.28 GB; the stored copy is the `.xlsx` at gzip level 0, since level 1 cost 2.3 s per workbook for 3%.

### Overlap with `time.series`

May 2025 is in both sources. The workbook is the wider one: it has 177,407 national rows, 173,866 once the rows it repeats under two groups are merged, where `time.series` has 134,477 industry x occupation keys. The 39,389 extra are broad and minor occupation groups that hold a single detailed occupation, which `time.series` publishes only under the detailed code; the ownership breakdowns are in both (`time.series` folds `own_code` into `industry_code`). On the shared keys every employment and wage value is equal; `jobs_1000` and `loc_quotient` differ in the last digit on about 125 of 236,799 area rows. The clean workbook tables therefore read the workbook for May 2025 too, and `oews.series` keeps `time.series` as BLS's series ([clean tables](../../knowledge-base/bls/oews/clean_tables.md)). The workbook also has fields with no `time.series` datatype: `pct_total`, `pct_rpt`, the `annual` / `hourly` flags, `o_group`, `i_group`, `own_code`, `prim_state`. It has no `series_id` and no footnote codes: the sentinels play that role.

## Not collected

| What | Where | Note |
|---|---|---|
| 1997 to 2010, per-level workbooks | `https://www.bls.gov/oes/special-requests/`: `oes{97..02}{nat,st,ma}.zip` with `in3` (1997 to 2001) or `in4` (2002); `oesm{03..10}{nat,st,ma,in4}.zip`; `oesn{03,04}{nat,st,ma,in4}.zip` (November 2003 and 2004 panels) | 64 zips, 393,500,595 B, 190 legacy `.xls` members. No all-data file exists before 2011. Out of scope for now, see [below](#pre-2011-per-level-workbooks) |
| 2011 to 2025 per-level workbooks | Same directory: `oesm{YY}{nat,st,ma,in4}.zip` and others linked from [tables.htm](https://www.bls.gov/oes/tables.htm) | Slices of the all-data workbook of the same year (unverified cell by cell) |
| State-by-industry and state-by-ownership research estimates | <https://www.bls.gov/oes/oessrcres.htm> | Separate product, XLSX, not in `time.series` |
| May 2015 to 2020 estimates recomputed under the current method | <https://www.bls.gov/oes/oes-mb3-methods.htm> | Research files |
| Area, occupation and industry definition workbooks; methods PDFs; technical notes | <https://www.bls.gov/oes/oes_doc.htm>, archive <https://www.bls.gov/oes/oes_doc_arch.htm> | `oe.area` has no county composition; it is in `area_definitions_m2025.xlsx` |
| `oe.txt`, `oe.contacts` | Source directory | Prose |
| BLS Public Data API | `https://api.bls.gov/publicAPI/v2/timeseries/data/` ([limits](https://www.bls.gov/developers/api_faqs.htm)) | Serves the same single year. At 50 series per query and 500 queries per day (registered), 6,023,970 series need about 120,480 queries, about 241 days. It has no series catalogue, so ids come from `oe.series` anyway |
| Interactive tools | <https://data.bls.gov/oes/>, <https://data.bls.gov/oesprofile/> | Same estimates, no bulk export |

### Pre-2011 per-level workbooks

Probed 2026-11-10 (all 64 zips downloaded, sizes equal to the served `Content-Length`). They are not one more year of the same thing, which is why they are left out of the first history load:

- No all-data file: each year is 4 zips (national, state, metropolitan, national industry-specific) holding 1 to 7 workbooks each, all legacy `.xls` (BIFF), so 14 more years would be about 140 raw tables under one table per file. `oesm09in4.zip` and `oesm10in4.zip` hold 7 workbooks each; metropolitan files are split into parts (2010: `MSA_M2010_dl_1.xls`, `_2.xls`, and `aMSA_...` for nonmetropolitan areas).
- The 1997 to 1999 sheets start with 3 to 5 title rows before the header (the 2010 national sheet does not), and the columns differ by level and by year: a national workbook has 20 columns and no area or industry, and the percentile columns are `h_wpct10` rather than `h_pct10` in the early years.
- Classifications differ: SIC industries before 2002 (`in3`), 5-digit OES occupation codes in 1997 and 1998 (`13002`), SOC codes from 1999 (`11-1011`).
- Two zips are corrupt as served: `oes97st.zip` (`state_1997_dl.xls`) and `oes98in3.zip` (`nat3d_sic_1998_dl.xls`) fail their CRC-32 check in `zipfile`. Whether the inflated bytes are still usable is unverified.
- `oesm{09,10}all.zip` do not exist (301, see History).

## Update frequency and revisions

| Aspect | Detail |
|---|---|
| Cadence | Annual. One reference period per year, May (`A01`) |
| Typical release timing | "Generally released in late March or early April" of the following year ([FAQ](https://www.bls.gov/oes/oes_ques.htm)); `oe.txt` says "Annual, normally in March". Recent news-release dates from the [release archive](https://www.bls.gov/oes/release_archive.htm): May 2021 on 2022-03-31, May 2022 on 2023-04-25, May 2023 on 2024-04-03, May 2024 on 2025-04-02 |
| Effective date (`dd_effective_date`) | May of year Y -> April 1 of Y+1, the first day of the month the first release is scheduled in. The rule is the FAQ's "late March or early April" at month precision; three of the last four releases (above) were in April. It is a constant, not a calendar: no release date is scraped, and slips are ignored on purpose, so May 2025 reads `2026-04-01` although it came out on 2026-05-15, and May 2021 reads `2022-04-01` although it came out on 2022-03-31 |
| Latest release | May 2025, released 2026-05-15 10:00 ET ([news release](https://www.bls.gov/news.release/ocwage.nr0.htm)); files stamped 14:00 GMT the same day. Later than usual after the lapse in appropriations of 2025-10-01 to 2025-11-12 ([technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)) |
| Next release | May 2026 estimates. No date published as of 2026-11-09; spring 2027 expected (unverified). Watch the [BLS release calendar](https://www.bls.gov/schedule/news_release/) |
| Scheduled revisions | None documented. Each release is a new estimate for a new reference year; neither a revision schedule nor a statement that published years are final appears in the [FAQ](https://www.bls.gov/oes/oes_ques.htm) or the [Handbook of Methods](https://www.bls.gov/opub/hom/oews/home.htm), so "not restated" is inferred, unverified) |
| Unscheduled corrections | Ad hoc, logged on the [BLS errata page](https://www.bls.gov/errata/) and in [OEWS notices](https://www.bls.gov/oes/notices/). They can remove published values: May 2024 wage estimates for one occupation in one metro area were withdrawn on 2026-03-02 ([notice](https://www.bls.gov/oes/notices/2026/wage-data-for-mechanical-engineers-in-columbus-ga-al-msa.htm)). Estimates can also arrive late: Colorado's May 2024 estimates were published on 2025-07-23, after the national release ([notice](https://www.bls.gov/oes/notices/2025/colorado-may-2024-oews-estimates.htm)) |
| How changes are shipped | Files are overwritten in place under the same names, with a new `Last-Modified`. No versioned file names, no change log in the directory, no delta files. A new release replaces the previous year entirely in `time.series`, adds one `oesm{YY}all.zip`, and re-posts every older zip |
| How our fetch picks them up | Each `dd-scrape bls fetch` sends one HEAD per file and re-downloads any file whose `Last-Modified` differs from the `dd_as_at_date` held in its lake table, then replaces that table whole. A correction to the current year is therefore picked up on the next run: it moves `dd_as_at_date` and `dd_sourced_at` and leaves `dd_effective_date` where it was (only the no-period tables' date follows the re-upload); the superseded rows remain only in earlier DuckLake snapshots and in the gzipped copy under the run directory |
| What a fetch cannot recover | From `time.series`: a year that was overwritten before we fetched it, and corrections BLS makes to a past year. Both are in the `special-requests` zips back to May 2011, which is why history has to come from them |
