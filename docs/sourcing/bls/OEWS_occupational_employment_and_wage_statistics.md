# OEWS: Occupational Employment and Wage Statistics

Index: <https://download.bls.gov/pub/time.series/oe/> (directory listing of the BLS `time.series` database `oe`, current release only) and <https://www.bls.gov/oes/tables.htm> (links to the yearly spreadsheet zips, the only source of history; program home <https://www.bls.gov/oes/>).

Raw lake tables: schema `duckdata.raw.bls.oews`, one table per source file. From `time.series`: `area`, `areatype`, `datatype`, `footnote`, `industry`, `occupation`, `release`, `seasonal`, `sector`, `series`, `data_1_alldata`. From the workbooks: `oesm11all` to `oesm25all`, every column text. Field by field: [raw data dictionary](../../knowledge-base/bls/oews/oews_data_dictionary.md).

OEWS is the annual BLS estimate of employment and wages by occupation, for the nation (with industry detail), states and metropolitan/nonmetropolitan areas. Two sources, both plain HTTPS with no account:

- **`time.series` flat files** (`download.bls.gov`): 11 files, 1.59 GB uncompressed, the current release only (May 2025): 6,023,970 series with one observation each. `oe.data.1.AllData` is "all data" in name only: unlike the CES file of the same name it has no history.
- **All-data workbooks** (`www.bls.gov`): one zip per year, May 2011 to May 2025, 1.13 GB in all, 6,196,391 rows. The only source of history.

Each file lands in its own raw table, which keeps every upload fetched; readers take the current one ([BLS](README.md#which-upload-is-current)). What the clean build makes of them: [clean tables](../../knowledge-base/bls/oews/clean_tables.md). Meaning of the measures, codes and markers: [knowledge base](../../knowledge-base/bls/oews/README.md). Access rules, the `time.series` format and the lineage columns shared by every BLS dataset: [BLS](README.md). Reuse: BLS material is in the public domain; credit is requested ([copyright information](https://www.bls.gov/opub/copyright-information.htm)).

## Source location and discovery

| Item | Value |
|---|---|
| Directory | `https://download.bls.gov/pub/time.series/oe/` |
| File URL | `https://download.bls.gov/pub/time.series/oe/<name>` |
| BLS layout note | [`oe.txt`](https://download.bls.gov/pub/time.series/oe/oe.txt) (partly wrong, see Quirks) |

Files fetched by a bare `dd-scrape bls fetch --db oe`, in this order (the descriptor `OE` in `packages/dd_scrape/src/dd_scrape/bls/_oews.py`):

1. `oe.area`, `oe.areatype`, `oe.datatype`, `oe.footnote`, `oe.industry`, `oe.occupation`, `oe.release`, `oe.seasonal`, `oe.sector`, `oe.series` (fixed tables, hard-coded with their schemas)
2. `oe.data.1.AllData` (observations)
3. `oe.oesm11all` to `oe.oesm25all` (the workbooks, listed by one GET of `tables.htm` in `_oews.defaults`; section [History](#history-the-all-data-workbooks-may-2011-to-may-2025))

Other files in the directory:

| File | Handling |
|---|---|
| `oe.data.0.Current` | Byte-identical to `oe.data.1.AllData` (observed 2026-11-03; whether they can differ is unverified). Fetched only when named: `dd-scrape bls fetch oe.data.0.Current` -> `duckdata.raw.bls.oews.data_0_current` |
| `oe.txt`, `oe.contacts` | Prose. Listed by `discover` as `doc`, never fetched |

`dd-scrape bls discover --db oe` classifies each directory entry as `table` (a hard-coded fixed table), `data` (name of the shape `oe.data.<ASCII letters, digits, dots>`), `doc` or `unknown`. It is informational: `fetch` does not call it. A data file BLS adds can be fetched by name without a code change; a new mapping file cannot. A name of the right shape that BLS does not serve is an HTTP 404.

Fetch per file (`_oews.fetch`; change detection, pacing and the cache layout are in [BLS](README.md)):

1. Unless `--force`, one `HEAD`: a `Last-Modified` equal to the `dd_as_at_date` of any upload the table holds, the latest or an older one, means `unchanged`, no download, so a rollback to a held upload lands nothing. `--force` lands a second copy of a held upload, which readers then take.
2. Otherwise `GET` the whole file into the run's cache directory, parse it with polars and, in one DuckLake transaction that checks the row count and stamps the lineage columns, `create table ... as` on the first landing or `insert into ... by name` beside the uploads held after it; nothing is deleted. A table already holding rows of this run is refused, so a run lands a file at most once.
3. A file that fails is logged and skipped; the exit status is 1 if any failed.

`incubator/V2__raw_bls_oews.sql` creates the schema and declares no table: raw tables get their types from the sink, and only the three lineage columns are `NOT NULL`.

## Format

The 11 `time.series` files follow the [shared `time.series` format](README.md#timeseries-flat-file-conventions) (tab-separated, one header line, `series_id` and `value` padded, `-` and empty `footnote_codes` as the only null tokens). Specific to `oe`, verified on release `2025A01`:

| Property | Value |
|---|---|
| Line ending | CRLF |
| Encoding | UTF-8. Only `oe.occupation` contains non-ASCII bytes (curly quotes, apostrophes, `‐`) |
| Quoting | None, except `oe.occupation`: RFC 4180 quoting on 6 `occupation_description` values that contain commas and quotes. Everywhere else a `"` is data |
| Booleans | `selectable` is `T` / `F` |
| Empty strings | Kept as `""`, not null: 274 aggregate rows of `oe.occupation` have an empty `occupation_description` |

How we read it: `polars.scan_csv(separator="\t", infer_schema=False, quote_char=None` (`'"'` for `oe.occupation`)`, empty_string_is_null=False)`, header names and values stripped, then a strict cast. The header must equal the expected column list exactly, and a token that does not cast raises instead of becoming null.

Types as landed in `duckdata.raw.bls.oews` (everything not listed is `String`; codes stay strings because of leading zeros and values such as industry code `11--12`):

| Table | Columns, in file order |
|---|---|
| `data_1_alldata` | `series_id`, `year` Int16, `period`, `value` Float64 (nullable), `footnote_codes` (nullable) |
| `series` | `series_id`, `seasonal`, `areatype_code`, `industry_code`, `occupation_code`, `datatype_code`, `state_code`, `area_code`, `sector_code`, `series_title`, `footnote_codes` (nullable), `begin_year` Int16, `begin_period`, `end_year` Int16, `end_period` |
| `area` | `state_code`, `area_code`, `areatype_code`, `area_name` |
| `areatype` | `areatype_code`, `areatype_name` |
| `datatype` | `datatype_code`, `datatype_name` |
| `footnote` | `footnote_code`, `footnote_text` |
| `industry` | `industry_code`, `industry_name`, `display_level` Int8, `selectable` Boolean, `sort_sequence` Int16 |
| `occupation` | `occupation_code`, `occupation_name`, `occupation_description`, `display_level` Int8, `selectable` Boolean, `sort_sequence` Int16 |
| `release` | `release_date`, `description` |
| `seasonal` | `seasonal_code`, `seasonal_text` |
| `sector` | `sector_code`, `sector_name` |

`oe.data.*` and `oe.series` hold the same set of ids, so the observation file joins 1:1 to the series file. The `series_id` layout is in [identifiers](../../knowledge-base/bls/oews/identifiers_and_crosswalks.md#series_id).

Every raw table ends with the three lineage columns `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` ([model](../../dev/ARCHITECTURE.md#lineage)). How `dd_effective_date` is derived for each raw table (`dd_scrape.bls.effective_date`):

| Table | `dd_effective_date` | Example effective | Example as-at |
|---|---|---|---|
| `area`, `areatype`, `datatype`, `footnote`, `industry`, `occupation`, `release`, `sector`, `series` | No period: the UTC date of `dd_as_at_date` | `2026-05-15` | `2026-05-15 14:00:00+00` |
| `seasonal` | The same; BLS last re-posted the file in 2018 | `2018-10-12` | `2018-10-12 17:21:55+00` |
| `data_1_alldata` (and `data_0_current` if fetched by name) | Per row, from (`year`, `period`): `A01` (May) -> April 1 of `year + 1` | (`2025`, `A01`) -> `2026-04-01` | `2026-05-15 14:00:00+00` |
| `oesm11all` .. `oesm25all` | Constant from the file name (the sheet has no year column): April 1 of 20YY + 1 | `oesm24all` -> `2025-04-01` | `2026-05-15 13:22:15+00` |

An unknown period code fails the sink, and so does a null `year` or `period`. That `A01` is May is guarded: a fetch of `oe.release` fails before its sink unless every `description` starts with `May ` (today `May 2025`).

## Quirks

- **One year only.** Every series has `begin_year = end_year = 2025` and `begin_period = end_period = A01`; every observation is `year = 2025`, `period = A01`. `oe.release` is the one-row vintage marker (`2025A01`, `May 2025`). BLS overwrites the directory at each release, so the previous year is gone from this source once the next is posted.
- **`-` always has a reason.** `value` is `-` in 191,336 rows, each with `footnote_codes` 4, 5 or 8; no row with a numeric value has a data-level footnote. So in `data_1_alldata`, `value is null` iff `footnote_codes is not null`. Each row carries at most one footnote code.
- **`oe.txt` is stale** (dated 2021-03-31). It describes series and data files as space-separated (they are tab-separated), gives the series id length as 30 (that is the padded width; the id is 25), omits `occupation_description` and `oe.contacts`, omits areatype from its id breakdown, and says annual wages are rounded to the dollar (May 2025 values are multiples of $10).
- **Compression.** With `Accept-Encoding: gzip`, a GET of `oe.txt` and of `oe.occupation` (263,424 -> 77,175 B) is served gzip-encoded (checked 2026-11-09); a HEAD still reports the uncompressed `content-length`. Whether `oe.series` and `oe.data.*` are compressed is unverified. The session decodes transparently.

## Sizes and row counts

Release `2025A01`, uncompressed, rows excluding the header (directory listing read 2026-11-09). All files are stamped 2026-05-15 14:00 UTC except `oe.seasonal`.

| File | Size | Rows |
|---|---:|---:|
| `oe.series` | 1.26 GB | 6,023,970 |
| `oe.data.1.AllData` | 332 MB | 6,023,970 |
| `oe.occupation` | 263 kB | 1,104 |
| `oe.industry` | 25 kB | 444 |
| `oe.area` | 22 kB | 583 |
| `oe.sector`, `oe.footnote`, `oe.datatype`, `oe.areatype`, `oe.seasonal`, `oe.release` | under 2 kB each | 21, 6, 17, 3, 2, 1 |

Series by areatype: `N` 2,017,155; `S` 635,936; `M` 3,370,879. Workbook sizes are in the next section.

## History: the all-data workbooks (May 2011 to May 2025)

Fetched by a bare `dd-scrape bls fetch`, `--db oe`, or by name (`oe.oesm19all`), one all-text raw table per workbook. As probed on 2026-11-10: a `HEAD` of every zip, and all 15 zips downloaded and every data sheet read whole.

| Item | Value |
|---|---|
| Host | `www.bls.gov` (same User-Agent rule as `download.bls.gov`) |
| Index | <https://www.bls.gov/oes/tables.htm>: the regex `special-requests/(oesm\d\dall)\.zip` finds exactly the 15 files. The fetch refuses the page (an error, nothing pulled) unless the links run from `oesm11all` with no missing year |
| File URL | `https://www.bls.gov/oes/special-requests/oesm{YY}all.zip`, `YY` = `11` to `25` |
| Container | A zip with one `.xlsx` data workbook (the 2024 and 2025 zips also have a directory entry). All are `.xlsx`, including 2011 to 2013, which tables.htm labels "XLS". Inner paths and sheet names vary by year (`oes_data_2011.xlsx`, `oesm25all/all_data_M_2025.xlsx`): take the zip's only `.xlsx` member and its first sheet |
| Content | The first sheet is the data: one header row, then one row per area x industry x ownership x occupation. No preamble, no footer. The year is not a column: it is only in the file and sheet names |
| Other sheets | `Field Descriptions` (`Field_descriptions` in 2011), and from 2020 `UpdateTime` (one stale cell, `16MAR2021:09:38:18` in the 2022, 2024 and 2025 workbooks: it does not date the data) and an empty `Filler` |

| Year | Zip MB | Rows | | Year | Zip MB | Rows | | Year | Zip MB | Rows |
|---|---:|---:|---|---|---:|---:|---|---|---:|---:|
| 2011 | 63.9 | 338,570 | | 2016 | 74.8 | 440,879 | | 2021 | 78.0 | 406,359 |
| 2012 | 75.2 | 432,500 | | 2017 | 74.6 | 427,266 | | 2022 | 78.5 | 409,859 |
| 2013 | 78.6 | 434,473 | | 2018 | 70.3 | 403,895 | | 2023 | 80.1 | 413,327 |
| 2014 | 71.1 | 435,005 | | 2019 | 72.7 | 395,647 | | 2024 | 79.8 | 414,437 |
| 2015 | 80.4 | 439,942 | | 2020 | 73.6 | 390,705 | | 2025 | 78.8 | 413,527 |

Reader choice and its cost (calamine through `fastexcel`, every cell text): [extraction-patterns.md](../../dev/extraction-patterns.md).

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

Every cell has to be read as text: measure columns mix numbers with marker strings. This table covers how cells are written; what the codes and markers mean, and which values each column takes by year, is in the [raw data dictionary](../../knowledge-base/bls/oews/oews_data_dictionary.md), [identifiers](../../knowledge-base/bls/oews/identifiers_and_crosswalks.md) and [markers and top-coding](../../knowledge-base/bls/oews/methodology_and_comparability.md#markers-and-top-coding).

| Column(s) | What varies |
|---|---|
| Measures (`tot_emp` to `a_pct90`) | Numbers, or one of the markers `**`, `*`, `#`, `~`. No thousands separators, no other tokens in any year |
| Numbers as stored | The sheet XML holds binary float noise and exponents (`8.6999999999999993`, `6.4000000000000001E-2`). A reader that converts cells through a float (calamine) yields `8.7` and `0.064`; one that returns the stored text (DuckDB `read_xlsx(all_varchar = true)`) yields the noise. Both cast to the same double. `tot_emp` and the `a_*` columns are whole numbers in every year checked (2011, 2014, 2019, 2025) |
| "Not applicable" | `jobs_1000` and `loc_quotient` exist only for states and areas, `pct_total` and `pct_rpt` only for national industry rows. Elsewhere the cell is missing, except in 2019, where it is an empty string (170,471 rows of `jobs_1000_orig`), and 2019 `loc_quotient` is missing where other years have `**` |
| Padding | 2014: `jobs_1000`, `loc_quotient` and `pct_total` are text cells padded with spaces. 2015: `group` is `detail ` with a trailing space. 2017: 6 `occ_title` values are padded |
| `annual`, `hourly` | Set: `1` (2011 to 2017), `TRUE` (2018 on). Unset: a single space (2011 to 2014), missing (2015 to 2019), empty string (2020 on). `hourly` is never set in 2011 |
| Row order | 2014 starts with Alabama; every other year starts with the U.S. rows |
| Row grain | `(area, naics, own_code, occ_code)` is unique through 2016 and repeats from 2017: see the [raw data dictionary](../../knowledge-base/bls/oews/oews_data_dictionary.md) |

### HTTP behaviour of `www.bls.gov/oes/special-requests/`

- **A missing file is a 301, not a 404.** `oesm09all.zip`, `oesm10all.zip`, `oesm26all.zip` and `oesm27all.zip` answer `301` with `Location: /oes/home.htm`, which ends in a `200` HTML page. Requests must not follow redirects, and anything but `200` is a failure.
- **`Last-Modified` is the release, not the vintage.** All 15 zips were re-posted with the May 2025 release (between 13:07:45 and 13:23:38 GMT on 2026-05-15), although the workbooks inside were saved between 2014 and 2026. Every release therefore makes every zip look changed, so each release fetched lands a new copy of every workbook, and `dd_as_at_date` reads 2026-05-15 on 2011 data. `dd_effective_date` is what orders the years.
- **Corrections do reach old years.** The 2024 workbook was saved on 2026-02-24, a year after its release, days before BLS announced a [withdrawn May 2024 estimate](https://www.bls.gov/oes/notices/2026/wage-data-for-mechanical-engineers-in-columbus-ga-al-msa.htm). The 2014 workbook was re-saved in 2021.
- **`ETag` is per file here** (unlike `download.bls.gov`), but `If-None-Match` is ignored (200). `If-Modified-Since` returns 304. **Range is honoured** (206), so a zip's central directory can be listed without downloading it.
- Other zips in the directory can contain Office lock files (`~$...xlsx`) and `field_descriptions` workbooks next to the data; none of the 15 all-data zips does.

### Overlap with `time.series`

May 2025 is in both sources with the same employment and wage values; what each holds that the other lacks is in [clean tables, `series`](../../knowledge-base/bls/oews/clean_tables.md#series-timeseries-current-release). Workbook fields with no `time.series` datatype: `pct_total`, `pct_rpt`, the `annual` / `hourly` flags, `o_group`, `i_group`, `own_code`, `prim_state`. The workbook has no `series_id` and no footnote codes: the markers play that role.

## Not collected

| What | Where | Note |
|---|---|---|
| 1997 to 2010, per-level workbooks | `https://www.bls.gov/oes/special-requests/`: `oes{97..02}{nat,st,ma}.zip` with `in3` (1997 to 2001) or `in4` (2002); `oesm{03..10}{nat,st,ma,in4}.zip`; `oesn{03,04}{nat,st,ma,in4}.zip` (November 2003 and 2004 panels) | 64 zips, 394 MB, 190 legacy `.xls` members (probed 2026-11-10). No all-data file exists before 2011 (`oesm{09,10}all.zip` answer 301): each year is 4 zips of 1 to 7 workbooks, about 140 raw tables. Layouts differ by level and year (title rows before the header in 1997 to 1999, `h_wpct10` for `h_pct10`), and so do classifications (SIC before 2002, 5-digit OES occupation codes in 1997 and 1998). `oes97st.zip` and `oes98in3.zip` fail their CRC-32 check as served |
| 2011 to 2025 per-level workbooks | Same directory: `oesm{YY}{nat,st,ma,in4}.zip` and others linked from [tables.htm](https://www.bls.gov/oes/tables.htm) | Slices of the all-data workbook of the same year (unverified cell by cell) |
| State-by-industry and state-by-ownership research estimates | <https://www.bls.gov/oes/oessrcres.htm> | Separate product, XLSX, not in `time.series` |
| May 2015 to 2020 estimates recomputed under the current method | <https://www.bls.gov/oes/oes-mb3-methods.htm> | Research files |
| Area, occupation and industry definition workbooks; methods PDFs; technical notes | <https://www.bls.gov/oes/oes_doc.htm>, archive <https://www.bls.gov/oes/oes_doc_arch.htm> | `oe.area` has no county composition; it is in `area_definitions_m2025.xlsx` |
| BLS Public Data API | `https://api.bls.gov/publicAPI/v2/timeseries/data/` | The same single year, no bulk ([why not](README.md#public-data-api-alternative-channel-not-used)) |
| Interactive tools | <https://data.bls.gov/oes/>, <https://data.bls.gov/oesprofile/> | Same estimates, no bulk export |

## Update frequency and revisions

| Aspect | Detail |
|---|---|
| Cadence | Annual. One reference period per year, May (`A01`) |
| Typical release timing | "Generally released in late March or early April" of the following year ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). Recent news-release dates from the [release archive](https://www.bls.gov/oes/release_archive.htm): May 2021 on 2022-03-31, May 2022 on 2023-04-25, May 2023 on 2024-04-03, May 2024 on 2025-04-02 |
| Effective date (`dd_effective_date`) | May of year Y -> April 1 of Y+1. A constant, not a calendar: no release date is scraped and slips are ignored on purpose, so May 2025 reads `2026-04-01` although it came out on 2026-05-15 |
| Latest release | May 2025, released 2026-05-15 10:00 ET ([news release](https://www.bls.gov/news.release/ocwage.nr0.htm)). Later than usual after the lapse in appropriations of 2025-10-01 to 2025-11-12 ([technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)) |
| Next release | May 2026 estimates. No date published as of 2026-11-09; spring 2027 expected (unverified). Watch the [BLS release calendar](https://www.bls.gov/schedule/news_release/) |
| Scheduled revisions | None documented. Each release is a new estimate for a new reference year; neither a revision schedule nor a statement that published years are final appears in the [FAQ](https://www.bls.gov/oes/oes_ques.htm) or the [Handbook of Methods](https://www.bls.gov/opub/hom/oews/home.htm), so "not restated" is inferred (unverified) |
| Unscheduled corrections | Ad hoc, logged on the [BLS errata page](https://www.bls.gov/errata/) and in [OEWS notices](https://www.bls.gov/oes/notices/). They can remove published values: May 2024 wage estimates for one occupation in one metro area were withdrawn on 2026-03-02 ([notice](https://www.bls.gov/oes/notices/2026/wage-data-for-mechanical-engineers-in-columbus-ga-al-msa.htm)). Estimates can also arrive late: Colorado's May 2024 estimates were published on 2025-07-23, after the national release ([notice](https://www.bls.gov/oes/notices/2025/colorado-may-2024-oews-estimates.htm)) |
| How changes are shipped | Files are overwritten in place under the same names, with a new `Last-Modified`. A new release replaces the previous year entirely in `time.series`, adds one `oesm{YY}all.zip`, and re-posts every older zip |
| How our fetch picks them up | A file whose `Last-Modified` is none of its table's uploads' `dd_as_at_date` is downloaded again and lands beside them as the current upload. A correction moves the current `dd_as_at_date` and `dd_sourced_at` and leaves a period row's `dd_effective_date` where it was; the superseded rows stay in the table as an older upload, and in the cached download |
| What a fetch cannot recover | From `time.series`: a year that was overwritten before we fetched it, and corrections BLS makes to a past year. Both are in the workbook zips back to May 2011 |
