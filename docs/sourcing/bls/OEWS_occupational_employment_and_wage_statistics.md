# OEWS: Occupational Employment and Wage Statistics

Index: <https://download.bls.gov/pub/time.series/oe/> (directory listing of the BLS `time.series` database `oe`; program home <https://www.bls.gov/oes/>).

Raw lake tables: schema `lake.bls.raw`, one table per source file, named `oe_<file name after "oe.", lowercased, "." -> "_">`:
`oe_area`, `oe_areatype`, `oe_datatype`, `oe_footnote`, `oe_industry`, `oe_occupation`, `oe_release`, `oe_seasonal`, `oe_sector`, `oe_series`, `oe_data_1_alldata`.

OEWS is the annual BLS estimate of employment and wages by occupation, for the nation (with industry detail), states and metropolitan/nonmetropolitan areas. We extract it from the BLS `time.series` flat files: 10 fixed mapping/series files plus one observation file, about 1.59 GB uncompressed, fetched over plain HTTPS with no account. The directory holds only the current release (May 2025 as of 2026-11-09): 6,023,970 series with exactly one observation each. Each file replaces its lake table whole. `dd-clean bls build` then derives `lake.bls.data.oews_national` and `lake.bls.data.oews_geo` from the raw tables ([clean data dictionary](../../knowledge-base/bls/oews/oews_clean_data_dictionary.md)). Earlier years exist only as spreadsheet zips that we do not collect. Meaning of the measures, codes, footnotes and comparability caveats: [knowledge base](../../knowledge-base/bls/oews/README.md). Producer overview: [BLS](README.md).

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

Other files in the directory:

| File | Handling |
|---|---|
| `oe.data.0.Current` | Byte-identical to `oe.data.1.AllData` (same size, 331,509,758 B). Fetched only when named explicitly: `dd-scrape bls fetch oe.data.0.Current` -> `lake.bls.raw.oe_data_0_current`. |
| `oe.txt`, `oe.contacts` | Prose. Listed by `discover` as `doc`, never fetched or sunk. |

Discovery (`dd-scrape bls discover --db oe`) GETs the directory URL with its trailing slash and parses the IIS `<pre>` index with one regex (date, time, byte count, link text). Each entry is classified `table` (a hard-coded fixed table), `data` (name of the shape `oe.data.<ASCII letters, digits, dots>`), `doc`, or `unknown` (anything new; nothing sinks it). Discovery is informational: `fetch` does not call it. Data files are recognised by name shape, so a data file BLS adds can be fetched by name without a code change; a new mapping file cannot.

Listing timestamps are printed in a fixed UTC-5 all year, without DST: the listing's `5/15/2026 9:00 AM` is `Last-Modified: Fri, 15 May 2026 14:00:00 GMT`.

Fetch logic per file (`_oews.fetch`):

1. Unless `--force`: read `max(dd_src_modified_at)` of the file's lake table, send one `HEAD`, and compare its `Last-Modified` for equality. Equal -> `unchanged`, no download. Equality rather than "newer" means a file BLS rolls back to an earlier upload is fetched again.
2. Otherwise `GET` the whole file, streamed in 1 MiB chunks into `CACHE/bls_<run start, YYYYmmddTHHMMSSZ>/<name>_<Last-Modified stamp>.gz` (gzip level 1; default `CACHE` is `.cache`). The run directory is lineage only; nothing reads an earlier run.
3. Parse with polars and `create or replace table lake.bls.raw.<table>` in one DuckLake transaction. The row count of the file is taken separately and must equal the count the lake reports written, else the transaction rolls back.

The lake must be migrated first: `incubator/V1__bls_raw_schema.sql` creates the schemas `lake.bls` and `lake.bls.raw` and declares no table, so raw tables get their types from the sink and carry no `NOT NULL` constraints. A file that fails is logged and skipped; the exit status is 1 if any failed.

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
| `oe_data_1_alldata` | `series_id`, `year` Int16, `period`, `value` Float64 (nullable), `footnote_codes` (nullable) |
| `oe_series` | `series_id`, `seasonal`, `areatype_code`, `industry_code`, `occupation_code`, `datatype_code`, `state_code`, `area_code`, `sector_code`, `series_title`, `footnote_codes` (nullable), `begin_year` Int16, `begin_period`, `end_year` Int16, `end_period` |
| `oe_area` | `state_code`, `area_code`, `areatype_code`, `area_name` |
| `oe_areatype` | `areatype_code`, `areatype_name` |
| `oe_datatype` | `datatype_code`, `datatype_name` |
| `oe_footnote` | `footnote_code`, `footnote_text` |
| `oe_industry` | `industry_code`, `industry_name`, `display_level` Int8, `selectable` Boolean, `sort_sequence` Int16 |
| `oe_occupation` | `occupation_code`, `occupation_name`, `occupation_description`, `display_level` Int8, `selectable` Boolean, `sort_sequence` Int16 |
| `oe_release` | `release_date`, `description` |
| `oe_seasonal` | `seasonal_code`, `seasonal_text` |
| `oe_sector` | `sector_code`, `sector_name` |

Every raw table also gets two lineage columns, both `timestamptz` (UTC): `dd_extracted_at` (start of the run, whole seconds) and `dd_src_modified_at` (the file's `Last-Modified`). Both are constant across a table, since one sink writes it whole.

`series_id` is 25 characters after stripping: `OE` (2) + seasonal (1, always `U`) + areatype (1: `N`, `S`, `M`) + `area_code` (7) + `industry_code` (6) + `occupation_code` (6) + `datatype_code` (2), e.g. `OEUM001018000000000000001`. `state_code` and `sector_code` are columns of `oe.series` only. `oe.data.*` and `oe.series` hold the same set of ids, so the observation file joins 1:1 to the series file. Code meanings are in the [knowledge base](../../knowledge-base/bls/oews/README.md).

## Quirks

- **One year only.** Every series has `begin_year = end_year = 2025` and `begin_period = end_period = A01`; every observation is `year = 2025`, `period = A01`. `oe.release` is the one-row vintage marker (`2025A01`, `May 2025`). BLS overwrites the directory at each release, so the previous year is gone from this source once the next is posted.
- **`Current` equals `AllData`.** The two data files are byte-identical in this release (observed 2026-11-03; sizes still equal 2026-11-09). Whether they can ever differ is unverified.
- **`-` always has a reason.** `value` is `-` in 191,336 rows, each with `footnote_codes` 4, 5 or 8; no row with a numeric value has a data-level footnote. So in `oe_data_1_alldata`, `value is null` iff `footnote_codes is not null`. Each row carries at most one footnote code.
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

Default fetch: 11 files, 1,593,262,270 B. Series by areatype: `N` 2,017,155; `S` 635,936; `M` 3,370,879.

## Not collected

| What | Where | Note |
|---|---|---|
| Earlier years, all-data workbooks | `https://www.bls.gov/oes/special-requests/oesm{YY}all.zip`, May 2011 to May 2025, linked from [tables.htm](https://www.bls.gov/oes/tables.htm) | One `.xlsx` per zip, 64 to 80 MB zipped (`oesm25all.zip` 78,754,064 B). The only bulk source of history: nothing in the lake predates the first release we fetched. Inner path and column headers drift by year; `oesm10all.zip` does not exist (301) |
| Earlier years, per-level workbooks | Same directory: `oesm{YY}{nat,st,ma,in4}.zip` (May 2003 to 2025), `oesn{03,04}{nat,st,ma,in4}.zip` (November panels), `oes{97..02}{nat,st,ma}.zip` with `in3` (1997 to 2001) or `in4` (2002) | Legacy `.xls` before 2014 per [tables.htm](https://www.bls.gov/oes/tables.htm). `www.bls.gov` honours Range, unlike `download.bls.gov` |
| Workbook-only fields | The zips above | `PCT_TOTAL`, `PCT_RPT`, `ANNUAL` / `HOURLY` flags, `O_GROUP`, `I_GROUP`, `OWN_CODE`, `PRIM_STATE` have no `time.series` datatype |
| State-by-industry and state-by-ownership research estimates | <https://www.bls.gov/oes/oessrcres.htm> | Separate product, XLSX, not in `time.series` |
| May 2015 to 2020 estimates recomputed under the current method | <https://www.bls.gov/oes/oes-mb3-methods.htm> | Research files |
| Area, occupation and industry definition workbooks; methods PDFs; technical notes | <https://www.bls.gov/oes/oes_doc.htm>, archive <https://www.bls.gov/oes/oes_doc_arch.htm> | `oe.area` has no county composition; it is in `area_definitions_m2025.xlsx` |
| `oe.txt`, `oe.contacts` | Source directory | Prose |
| BLS Public Data API | `https://api.bls.gov/publicAPI/v2/timeseries/data/` ([limits](https://www.bls.gov/developers/api_faqs.htm)) | Serves the same single year. At 50 series per query and 500 queries per day (registered), 6,023,970 series need about 120,480 queries, about 241 days. It has no series catalogue, so ids come from `oe.series` anyway |
| Interactive tools | <https://data.bls.gov/oes/>, <https://data.bls.gov/oesprofile/> | Same estimates, no bulk export |

All `special-requests` zips carry the `Last-Modified` of the latest release (2026-05-15) regardless of vintage, so that header cannot date their contents.

### All-data workbook layout (for a future history load)

Probed 2026-11-03 by listing zip central directories over Range requests and opening the 2012, 2019 and 2025 workbooks; other years are as listed and otherwise unverified. The 15 `oesm{YY}all.zip` files (May 2011 to May 2025) total about 1.13 GB; each holds one workbook of roughly 400,000 rows and 29 to 32 columns. All are `.xlsx`, including 2011 to 2013, which [tables.htm](https://www.bls.gov/oes/tables.htm) labels "XLS".

| Year | Inner path | Sheets | Header |
|---|---|---|---|
| 2011, 2013 | `oes_data_YYYY.xlsx` (zip root) | not inspected | not inspected |
| 2012 | `all_oes_data_2012.xlsx` | `OES Data May 2012`, `Field Descriptions` | 29 columns, lowercase: `group` (no `i_group` / `o_group`), `pct_tot`, no `prim_state` |
| 2014 | `all_data_M_2014.xlsx` (zip root) | not inspected | not inspected |
| 2015-2025 | `oesmYYall/all_data_M_YYYY.xlsx` | 2019: `All May 2019 Data`; 2025: `All May 2025 data`, `Field Descriptions`, `UpdateTime`, `Filler` | 2019: 30 columns incl. `i_group`, `o_group`, `jobs_1000_orig`; 2025: 32 columns, uppercase, incl. `PRIM_STATE`, `PCT_RPT` |

- The data sheet is the first sheet; its name changes every year.
- Header names need lowercasing and three renames to line up across years: `group` -> `o_group`, `pct_tot` -> `pct_total`, `jobs_1000_orig` -> `jobs_1000`.
- Numeric cells carry float noise (`8.6999999999999993`) and the sentinel strings `*`, `**`, `#`, `~` ([knowledge base](../../knowledge-base/bls/oews/identifiers_and_classifications.md)), so every column has to be read as text first.
- The pre-2011 per-level zips can hold several legacy `.xls` workbooks each (2010 metro: `MSA_M2010_dl_1.xls`, `_2.xls`, and `aMSA_...` for nonmetropolitan areas); `oesm10{nat,st,ma,in4}.zip` together are about 34 MB and the 1997-2009 zips about 360 MB.

## Update frequency and revisions

| Aspect | Detail |
|---|---|
| Cadence | Annual. One reference period per year, May (`A01`) |
| Typical release timing | "Generally released in late March or early April" of the following year ([FAQ](https://www.bls.gov/oes/oes_ques.htm)); `oe.txt` says "Annual, normally in March". Recent news-release dates from the [release archive](https://www.bls.gov/oes/release_archive.htm): May 2021 on 2022-03-31, May 2022 on 2023-04-25, May 2023 on 2024-04-03, May 2024 on 2025-04-02 |
| Latest release | May 2025, released 2026-05-15 10:00 ET ([news release](https://www.bls.gov/news.release/ocwage.nr0.htm)); files stamped 14:00 GMT the same day. Later than usual after the lapse in appropriations of 2025-10-01 to 2025-11-12 ([technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)) |
| Next release | May 2026 estimates. No date published as of 2026-11-09; spring 2027 expected (unverified). Watch the [BLS release calendar](https://www.bls.gov/schedule/news_release/) |
| Scheduled revisions | None documented. Each release is a new estimate for a new reference year; neither a revision schedule nor a statement that published years are final appears in the [FAQ](https://www.bls.gov/oes/oes_ques.htm) or the [Handbook of Methods](https://www.bls.gov/opub/hom/oews/home.htm), so "not restated" is inferred, unverified) |
| Unscheduled corrections | Ad hoc, logged on the [BLS errata page](https://www.bls.gov/errata/) and in [OEWS notices](https://www.bls.gov/oes/notices/). They can remove published values: May 2024 wage estimates for one occupation in one metro area were withdrawn on 2026-03-02 ([notice](https://www.bls.gov/oes/notices/2026/wage-data-for-mechanical-engineers-in-columbus-ga-al-msa.htm)). Estimates can also arrive late: Colorado's May 2024 estimates were published on 2025-07-23, after the national release ([notice](https://www.bls.gov/oes/notices/2025/colorado-may-2024-oews-estimates.htm)) |
| How changes are shipped | Files are overwritten in place under the same names, with a new `Last-Modified`. No versioned file names, no change log in the directory, no delta files. A new release replaces the previous year entirely |
| How our fetch picks them up | Each `dd-scrape bls fetch` sends one HEAD per file and re-downloads any file whose `Last-Modified` differs from the `dd_src_modified_at` held in its lake table, then replaces that table whole. A correction to the current year is therefore picked up on the next run; the superseded rows remain only in earlier DuckLake snapshots and in the gzipped copy under the run directory |
| What a fetch cannot recover | A year that was overwritten before we fetched it, and corrections BLS makes to a past year (those reach only the `special-requests` zips). Fetch at least once per release, before the next one |
