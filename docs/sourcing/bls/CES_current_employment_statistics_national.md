# CES: Current Employment Statistics, National (BLS `ce`)

Index: <https://download.bls.gov/pub/time.series/ce/> (directory listing of every `ce.*` flat file; program data page: <https://www.bls.gov/ces/data/>).

Raw lake tables: `lake.raw.bls.ces.*`, one table per fetched file (`ce.series` -> `lake.raw.bls.ces.series`, `ce.data.0.AllCESSeries` -> `lake.raw.bls.ces.data_0_allcesseries`). Below, `ces.<table>` is short for `lake.raw.bls.ces.<table>`; a `ce.` name is always BLS's file.

CES National is the national half of the BLS Current Employment Statistics payroll survey: monthly nonfarm employment, hours and earnings estimates by industry, some series back to 1939 ([program home](https://www.bls.gov/ces/)). BLS publishes the whole database as tab-separated text files in the LABSTAT `time.series` directory `ce`. We fetch the series catalogue, the six mapping files and the single all-series data file (8 files, about 357 MB uncompressed) and land each one unchanged, apart from trimming and typing, as its own table. Meaning of the codes, measures and revisions is in the [CES knowledge base](../../knowledge-base/bls/ces/README.md); producer-wide notes are in the [BLS sourcing README](README.md).

Observations below are dated 2026-11-09 unless stated otherwise; the files served then were stamped `Fri, 06 Nov 2026 13:30:00 GMT` (the October 2026 Employment Situation release).

## Where we source from

| Item | Value |
|---|---|
| Host | `download.bls.gov` (HTTPS, Akamai in front of IIS) |
| Directory | `https://download.bls.gov/pub/time.series/ce/` (requested with the trailing slash) |
| File URL | directory + file name, e.g. `https://download.bls.gov/pub/time.series/ce/ce.series` |
| Code | `packages/dd_scrape/src/dd_scrape/bls/_ces.py` (descriptor `CE`), `_common.py` (session, sink), `_schemas.py` |
| CLI | `dd-scrape bls discover --db ce`; `dd-scrape bls fetch --db ce [--force]` (the defaults) or `dd-scrape bls fetch NAME... [--force]` (named files; `--db` is ignored when names are given) |

### Files fetched by default

`dd-scrape bls fetch --db ce` with no names fetches these, in this order (mapping files, then the series file, then the data file):

| File | Lake table | Bytes | Rows | Columns as landed |
|---|---|---:|---:|---|
| `ce.datatype` | `ces.datatype` | 2,509 | 41 | `data_type_code`, `data_type_text` |
| `ce.footnote` | `ces.footnote` | 488 | 7 | `footnote_code`, `footnote_text` |
| `ce.industry` | `ces.industry` | 58,769 | 850 | `industry_code`, `naics_code`, `publishing_status`, `industry_name`, `display_level`, `selectable`, `sort_sequence` |
| `ce.period` | `ces.period` | 419 | 13 | `period`, `mm`, `month` |
| `ce.seasonal` | `ces.seasonal` | 79 | 2 | `seasonal_code`, `seasonal_text` |
| `ce.supersector` | `ces.supersector` | 551 | 22 | `supersector_code`, `supersector_name` |
| `ce.series` | `ces.series` | 3,941,924 | 22,049 | `series_id`, `supersector_code`, `industry_code`, `data_type_code`, `seasonal`, `series_title`, `footnote_codes`, `begin_year`, `begin_period`, `end_year`, `end_period` |
| `ce.data.0.AllCESSeries` | `ces.data_0_allcesseries` | 352,986,134 | 8,403,729 | `series_id`, `year`, `period`, `value`, `footnote_codes` |

Total 356,990,873 bytes uncompressed. Byte sizes are from the directory listing; rows exclude the header. The `ce.data.0.AllCESSeries` and `ce.series` row counts were counted from the 2026-11-06 files; the mapping-file counts were counted on the 2026-10-14 files, whose byte sizes are unchanged.

Any other file in the directory can be fetched by name (`dd-scrape bls fetch ce.data.00a.TotalNonfarm.Employment`, landing in `lake.raw.bls.ces.data_00a_totalnonfarm_employment`). A name is accepted if it is one of the seven fixed tables above or has the shape `ce.data.<ASCII letters, digits, dots>`; anything else is rejected before any request. A well-formed name that BLS does not serve is an HTTP 404. The table name is the file name lowercased with `.` replaced by `_`.

### Discovery

`discover` GETs the directory, which is an IIS `<pre>` index, and parses each file row with

```
(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(\d+)\s+<A HREF="[^"]+">([^<]+)</A>
```

yielding name, size and modified time. Each file is classified as `table` (one of the seven fixed tables), `data` (`ce.data.*`), `doc` (`ce.txt`, `ce.contacts`; listed, never landed) or `unknown`. Data-file names are not hard-coded: the listing is their universe. The default fetch list itself is static and does not depend on the listing.

Listing timestamps are a fixed UTC-5 all year, with no daylight saving: `11/6/2026 8:30 AM` in the listing is `Last-Modified: Fri, 06 Nov 2026 13:30:00 GMT`, and `10/14/2026 7:30 AM` was `Wed, 14 Oct 2026 12:30:00 GMT`.

### Fetch and change detection

Per file, sequentially:

1. Read `max(dd_as_at_date)` from the file's lake table. If the table exists and is non-empty, send one `HEAD` and compare its `Last-Modified` for equality. Equal means `unchanged`: nothing is downloaded or written. `--force` skips both the lookup and the `HEAD`.
2. Otherwise `GET` the file and stream it in 1 MiB chunks into `.cache/raw/bls/ces/<YYYYmmddTHHMMSSZ>/<name>_<Last-Modified stamp>.gz` (gzip level 1): the directory stamp is the run start (`dd_sourced_at`), the file stamp the `Last-Modified` (`dd_as_at_date`). A `GET` without `Last-Modified` is an error.
3. Scan the cached file with polars and `create or replace table` in one DuckLake transaction. The row count written must equal an independent count of the file, otherwise the transaction rolls back.

The comparison is equality rather than "newer", so a file BLS rolls back to an older upload is fetched again. `If-Modified-Since` is not used because the server answers 304 for any date at or after `Last-Modified` (checked 2026-11-08 on `oe.release`), so a 304 only means "not newer". `dd_effective_date` and `dd_sourced_at` take no part in the comparison.

Every table ends with three lineage columns, in this order, never null (the sink sets each `not null` inside its transaction, straight after the `create or replace table`, so a null rolls the sink back):

| Column | Type | Definition | In `lake.raw.bls.ces.*` |
|---|---|---|---|
| `dd_effective_date` | `date` | According to the source, when the datapoint was meant to be available: the first day of the month in which BLS schedules its first release. Nominal: a late release or a revision never moves it | `ce.data.*` rows: per row from (`year`, `period`), the month after the reference month (`(2026, M10)` -> `2026-11-01`, `(1939, M01)` -> `1939-02-01`); the annual average `M13` of year Y is January of Y+1, because it first exists with December's release (`(2025, M13)` -> `2026-01-01`). An unknown period code fails the fetch. `ce.series` and the mapping files carry no period, so they take the UTC calendar date of the file's own `dd_as_at_date` (`ce.period` `2019-11-01`, `ce.seasonal` `2018-10-11`) |
| `dd_as_at_date` | `timestamptz` (UTC, microseconds) | According to the source, when the data was last modified: the `Last-Modified` of the `GET` that delivered the file. A timestamp despite its name, because change detection compares it to the second | One value per table. An upper bound on when a row last changed, not a per-row revision date: BLS restamps every data file, `ce.series` and four mapping files on Real Earnings day as well as on Employment Situation day, whether or not payroll values changed |
| `dd_sourced_at` | `timestamptz` (UTC, microseconds) | When we started to fetch this batch: the start of the `dd-scrape bls fetch` run, in whole UTC seconds (the stamp of the `.cache/raw/bls/ces/` run directory) | One value per table: the run that actually downloaded it. A file skipped as `unchanged` keeps the value of the earlier run |

`dd_as_at_date <= dd_sourced_at` on every row. Nothing relates a data row's `dd_effective_date` to its `dd_as_at_date`: the 1939 rows and the latest month share one `dd_as_at_date`.

The schema `lake.raw.bls.ces` is created by `incubator/V3__raw_bls_ces.sql` (its parents `lake.raw` and `lake.raw.bls` by `V1__lake.sql`); the tables are created by the sink and are not declared in SQL. Fetching into a lake without that schema fails with a `CatalogException` asking for `incubate migrate`. The `.cache/raw/bls/ces/` run directories are lineage only; nothing reads them back.

## The full directory

64 files, no subdirectories, 786,771,217 bytes in total.

| Files | Count | Bytes | Content |
|---|---:|---:|---|
| `ce.data.0.AllCESSeries` | 1 | 352,986,134 | Every observation of every series. **Fetched.** |
| `ce.data.<SS><pkg>.<Name>.<Package>` | 50 | 352,905,011 | One supersector group and one package per file |
| `ce.data.01a.CurrentSeasAE` | 1 | 16,935,434 | All seasonally adjusted series of data type `01` (842 series on 2026-10-14) |
| `ce.data.02b.AllRealEarningsAE` | 1 | 23,663,057 | Data types `12`, `13` (per `ce.txt`; not downloaded) |
| `ce.data.03c.AllRealEarningsPE` | 1 | 34,723,031 | Data types `31`, `32` (per `ce.txt`; not downloaded) |
| `ce.data.Goog` | 1 | 1,494,323 | 78 seasonally adjusted series, data types `01`/`02`/`03`/`11`, one set per supersector except `07` (2026-10-14) |
| `ce.series` | 1 | 3,941,924 | Series catalogue. **Fetched.** |
| 6 mapping files | 6 | 62,815 | Code lists. **Fetched.** |
| `ce.txt`, `ce.contacts` | 2 | 59,488 | Prose README and contacts. Not landed. |

All 55 `ce.data.*` files share the five-column data layout, are sorted by `series_id`, `year`, `period`, and no duplicate of that triple was found in any file checked.

Per-supersector file naming:

- `<SS>` is a supersector code and `<pkg>` a package letter: `a` = `Employment`, `b` = `AllEmployeeHoursAndEarnings`, `c` = `ProductionEmployeeHoursAndEarnings`.
- 18 groups: `00`, `05`, `10`, `20`, `30`, `31`, `32`, `40`, `41`, `42`, `43`, `50`, `55`, `60`, `65`, `70`, `80`, `90`. `00` (TotalNonfarm) and `90` (Government) have only `a`; the other 16 have `a`, `b`, `c`.
- The `05*` files also carry supersectors `06`, `07` and `08`; the `43*` files (`TransportationAndWarehousingAndUtilities`) also carry `44`.
- Each file mixes seasonally adjusted and unadjusted series.
- Sizes range from 194,599 bytes (`40b`) to 22,210,949 bytes (`31c`).

Why `AllCESSeries` alone is sufficient:

- The 50 per-supersector files sum to 81,123 bytes less than `AllCESSeries`. That gap (plus 49 extra header lines) is about 2,000 rows, matching the four series present only in `AllCESSeries`: `CEU00000000C1`, `CEU00000000C2`, `CEU00000000C3` (collection rates, from 1981) and `CEU05000000RR` (response rate, from 2009).
- On the 2026-10-14 files, the first 8 MB of `AllCESSeries` (427 series) was compared row for row with 12 downloaded subset files: 205 overlapping series, 116,869 rows, 0 differences.
- `01a`, `02b`, `03c` and `Goog` are cross-cutting re-slices of the same rows.
- A full row-level anti-join of every subset against `AllCESSeries` has not been run (unverified).

## Source format

| Property | Value |
|---|---|
| Container | Plain text, one file per table; no archive |
| Delimiter | TAB |
| Header | One header row |
| Quoting | None. No `"` occurs; the reader runs with quoting disabled |
| Encoding | Pure ASCII |
| Line endings | CRLF, except `ce.period`, which is LF-only |
| Padding | `series_id` right-padded with spaces to 17 characters in `ce.series` and `ce.data.*` (header included); `value` left-padded to 12 (header is 7 spaces + `value`); `mm` and `month` in `ce.period` right-padded (`JAN  `). Everything else unpadded |
| Empty fields | `footnote_codes` is an empty field when there is no footnote |
| Missing value | `value` is `-` (after trimming) for an unavailable observation |

Sample (`^I` = TAB, `^M$` = CRLF):

```
series_id        ^Iyear^Iperiod^I       value^Ifootnote_codes^M$
CES0000000001    ^I1939^IM01^I       29923^I^M$
```

How the reader lands it (`_common.replace_raw_table`): every column is read as a string with no schema inference, header names are trimmed and must equal the expected column list exactly (a renamed, added or missing column fails the fetch), every value is trimmed of surrounding whitespace, then cast strictly.

| Column(s) | Landed type | Null |
|---|---|---|
| `year`, `begin_year`, `end_year`, `sort_sequence` | `SMALLINT` (polars `Int16`) | never |
| `display_level` | `TINYINT` (`Int8`) | never |
| `selectable` | `BOOLEAN`, from `T`/`F`; any other token fails the fetch | never |
| `value` | `DOUBLE` (`Float64`) | when the trimmed source token is `-` |
| `footnote_codes` (in `ce.series` and `ce.data.*`) | `VARCHAR` | when the source field is empty |
| everything else, including all codes | `VARCHAR` | never; an empty source field stays an empty string |
| `dd_effective_date` | `DATE` (`Date`) | never |
| `dd_as_at_date`, `dd_sourced_at` | `TIMESTAMP WITH TIME ZONE` (`Datetime("us", "UTC")`) | never |

Codes stay strings because they are zero-padded and not all numeric (`industry_code` `00000000`, `supersector_code` `05`, `data_type_code` `C1`, `RR`). `ce.industry.naics_code` is free text (`1133`, `part 238`, `21221,3,9`) and is `-` on 37 aggregate rows; that `-` is landed as the string `-`, not null. A token that does not cast (for example a non-numeric `value` other than `-`) raises and aborts the file rather than becoming null.

`series_id` is 13 characters once trimmed: `CE` + seasonal (1) + industry (8, the first 2 being the supersector) + data type (2), e.g. `CEU0800000003` ([BLS series ID formats](https://www.bls.gov/help/hlpforma.htm)). The component columns of `ce.series` concatenate back to `series_id` on every row, so nothing has to be parsed out of the id at extraction time. Decoding is covered in the [knowledge base](../../knowledge-base/bls/ces/README.md).

The only checks the extraction enforces are the header names, the strict casts and the row-count equality. The facts below are observations of the files, not guarantees of the code.

Values observed in `ce.data.0.AllCESSeries` (2026-11-06 files):

- 22,049 distinct `series_id`, all present in `ce.series`; `year` 1939 to 2026.
- `period`: `M01` to `M12` and `M13` (annual average). `M13` occurs only on unadjusted series and is present through 2025. Quarterly-average data types (`19`, `20`, `25`, `36`, `37`) have rows only at `M03`, `M06`, `M09`, `M12`.
- `footnote_codes`: empty on 8,374,274 rows; `P` 23,593; `A` 3,902; `B` 1,950; `E` 7; `D` 2; `E,F` 1. Multiple codes are comma-separated in one field.
- `value` is `-` on exactly the 3,902 rows with footnote `A` (3,901 at 2025 `M10`, 1 at 2025 `M09`); these land as null `value`.
- Negative values are legitimate (data type `26`, three-month average change), so missing values must be detected by the whole trimmed token `-`, not by a leading minus sign.

## Quirks

- **`ce.txt` is inaccurate.** The [README](https://download.bls.gov/pub/time.series/ce/ce.txt) (stamped 2026-02-12) disagrees with the files it describes:

  | `ce.txt` says | Actual |
  |---|---|
  | `ce.data.0.ALLCESSeries` | `ce.data.0.AllCESSeries` |
  | `31x.ManufacturingDurables`, `32x.ManufacturingNondurables`, `65x.PrivateEducationandHealthCare` | `ManufacturingDurableGoods`, `ManufacturingNondurableGoods`, `EducationAndHealthCare` |
  | File-layout section lists `ce.series` without `footnote_codes` (the section 3 field list has it, but omits `seasonal`) | `seasonal` is the fifth column, `footnote_codes` the seventh |
  | `ce.industry` has 5 columns | 7: `selectable` and `sort_sequence` are also present |
  | `ce.period` columns `period_abbr`, `period_name` | `period`, `mm`, `month` |
  | `series_id` length 17 (13 in the file-layout section), `series_title` length 104 | 13 characters after trimming (17 is the padded width); titles up to 242 characters |
  | `begin_period`/`end_period` can be `M13` | never observed |
  | Preliminary footnote `p` | `P` |

  Take file names and layouts from the directory listing and the files, never from the README.
- **The latest month covers only part of the series.** In the 2026-11-06 files only 1,549 of 22,049 series (777 adjusted, 772 unadjusted; supersector and 2- to 3-digit industry level) have a 2026 `M10` row. `ce.series.end_period` for 2026 is `M09` on 20,498 series, `M10` on 1,549 and `M08` on 2 (`CEU00000000C3`, `CEU05000000RR`). Do not assume one `end_period` for all series. BLS documentation of this staggering was not found (unverified as a rule).
- **`P` marks the latest two months.** In the 2026-11-06 files `P` sits on 2026 `M09` (22,045 rows) and `M10` (1,548 rows); `M08`, preliminary in the previous upload, has no footnote.
- **2025 lapse in appropriations.** Footnotes `A`, `B`, `D`, `E`, `F` and every `-` value stem from it: October 2025 CES data were published with November 2025 data on 2025-12-16, and October 2025 real earnings were never produced ([revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm)).
- **Mixed modification dates.** All 55 data files, `ce.series`, `ce.industry`, `ce.datatype`, `ce.footnote` and `ce.supersector` are restamped at every publish, whether or not their content changed (`ce.series` kept its byte size between the 2026-10-14 and 2026-11-06 uploads but its content changed). `ce.period` (2019-11-01) and `ce.seasonal` (2018-10-11) are not, so they stay `unchanged` across fetches. `ce.contacts` is from 2007-02-07.
- **Series can be added without notice in the files.** The four rate series (`C1`, `C2`, `C3`, `RR`) were added on 2024-12-06 ([BLS notice](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm)); they are why `data_type_code` is not all digits. The published series set is reviewed annually ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)).
- **The CES FAQ misdescribes the files.** It says the flat files contain only seasonally adjusted data ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)); `ce.series` holds 11,027 adjusted and 11,022 unadjusted series.
- **`ce.series.footnote_codes`** is either empty or `I` (8,272 series on 2026-10-14).
- **Mapping text differs from the state and metro database.** The data type file is `ce.datatype` here and `sm.data_type` in `sm`. The two databases are landed in separate tables and never merged at extraction.
- **ETag is useless per file.** All files from one publish share one ETag (`"03c1ecf26ddd1:0"` on the 2026-11-06 files) and `If-None-Match` is ignored.
- **`FetchResult.bytes`** reported by a fetch is the size of the level-1 gzip written to the run directory under `.cache/raw/bls/ces/`, not the source size listed above.

## Access

- **No account, key or registration.** BLS content is in the public domain; BLS asks to be cited as the source ([linking and copyright information](https://www.bls.gov/bls/linksite.htm)).
- **User-Agent with contact details is mandatory in practice.** Generic or missing agents (`curl`, `python-requests`, `Mozilla/5.0`) get HTTP 403 from Akamai. We send `dd-scrape/<version> (<contact>)`, the contact taken from the environment variable `DD_SCRAPE_CONTACT` (a default is built into `_common.py`). The [BLS robot policy](https://www.bls.gov/bls/pss.htm) reserves the right to block robots that lack owner contact information or that request data "multiple times per second", and says blocking can happen in real time. It publishes no numeric rate limit.
- **Robots.** `https://download.bls.gov/robots.txt` is a 404. [`www.bls.gov/robots.txt`](https://www.bls.gov/robots.txt) does not disallow anything under `/pub/`.
- **Our request pattern.** One keep-alive session, one request at a time, a 1.0 s pause before every request, 120 s timeout. Transport-level retries (5, exponential back-off capped at 120 s) cover connection failures and 408/429/500/502/503/504. A body that breaks mid-stream is retried up to 4 attempts with jittered back-off. A final 403 or 429 is not retried, to avoid a ban.
- **Compression.** With `Accept-Encoding: gzip` (sent by the HTTP client by default) the server returns `Content-Encoding: gzip`, `Content-Type: text/plain` and a `Content-Length`: `ce.series` transfers as 205,374 bytes; on 2026-10-14 `ce.data.0.AllCESSeries` transferred as 47,548,217 bytes for 352,073,266 decoded (7.4x). A default fetch is therefore about 48 MB on the wire and about 357 MB decoded. Without it, files of about 58 KB and up arrive as `application/octet-stream` with no `Content-Length` on `GET` (`HEAD` always has one).
- **No resume.** `Range` is ignored (200 with the full body, even though `accept-ranges: bytes` is advertised), so an interrupted download restarts from zero.
- **`Last-Modified`** is present and accurate on `HEAD` and `GET`; it is the only change signal we use.

## Not collected

| What | Where | Why not |
|---|---|---|
| 54 other `ce.data.*` files | same directory | Subsets of `ce.data.0.AllCESSeries`; fetchable by name |
| `ce.txt`, `ce.contacts` | same directory | Prose, not tabular |
| SIC-era national database `ee` | <https://download.bls.gov/pub/time.series/ee/> | Estimates through April 2003, frozen; SIC and NAICS series are not comparable ([data access tips](https://www.bls.gov/web/empsit/cestips.htm)) |
| Vintage (as-first-published) data | [`cesvinall.zip`](https://www.bls.gov/web/empsit/cesvinall.zip) (3,095,848 bytes, 226 CSVs `tri_<industry>_<SA\|NSA>.csv`, last modified 2026-03-06) and per-supersector XLSX on the [vintage data page](https://www.bls.gov/web/empsit/cesvindata.htm) | A separate product: release-by-reference-month matrices from May 2003, 3-digit NAICS and above, updated annually ([description](https://www.bls.gov/web/empsit/cesvininfo.htm)). The only public record of earlier vintages besides archived news releases |
| Monthly revision tables | [First, second and third estimates since 1979](https://www.bls.gov/web/empsit/cesnaicsrev.htm) | HTML tables, no bulk download |
| Benchmark comparison tables, net birth-death history | [Benchmark tables](https://www.bls.gov/ces/methods/benchmark-tables.htm) | XLSX and HTML, separate products |
| Published-series list | [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm) (also XLSX) | Reference list; overlaps `ce.industry` |
| Employment and Earnings B tables | [HTML tables and 2011-2026 archive](https://www.bls.gov/ces/data/employment-and-earnings/) | Presentation tables of the same data |
| BLS Public Data API | `https://api.bls.gov/publicAPI/v2/timeseries/data/` ([docs](https://www.bls.gov/developers/)) | Same data. At most 50 series and 20 years per query and 500 queries per day with a key ([API FAQ](https://www.bls.gov/developers/api_faqs.htm)), no mapping files. 22,049 series would need at least 441 queries per 20-year window, about 2,200 for 1939 onward; the flat file is one request |
| CES State and Metro Area (`sm`) | <https://download.bls.gov/pub/time.series/sm/> | A separate dataset with its own [sourcing file](SAE_state_and_metro_area_employment_hours_and_earnings.md) |

## Update frequency and revisions

| Aspect | Detail |
|---|---|
| Cadence | Monthly, with two uploads per month |
| Release timing | The Employment Situation release, 8:30 ET, usually the third Friday after the week containing the 12th ([schedule](https://www.bls.gov/schedule/news_release/empsit.htm)); the Real Earnings release follows on CPI day, 8:30 ET, a few days to two weeks later ([schedule](https://www.bls.gov/schedule/news_release/realer.htm)). Upcoming: Real Earnings for October 2026 on 2026-11-10; November 2026 data on 2026-12-04 and 2026-12-10; December 2026 data on 2027-01-08 and 2027-01-13; January 2027 data (with the annual benchmark) on 2027-02-05 and 2027-02-11 |
| Scheduled first release (`dd_effective_date`) | Reference month + 1 month: the Employment Situation release comes out the month after the reference month ([schedule](https://www.bls.gov/schedule/news_release/empsit.htm)), so October 2026 (`M10`) is `2026-11-01`. The annual average `M13` of year Y is January of Y+1 (`2026-01-01` for 2025), since it first exists with December's release. Always the first day of the month, derived from (`year`, `period`) and this one rule: no release calendar is read, so slips (October 2025 data, delayed by the lapse in appropriations), holidays and earlier schedules are deliberately ignored, and a revision or the annual benchmark never moves it |
| When the files change | Observed stamps: `2026-10-14 12:30 GMT` (Real Earnings day, 8:30 EDT) and `2026-11-06 13:30 GMT` (Employment Situation day, 8:30 EST). The files are stamped at the release minute. That every release of both kinds restamps the directory is inferred from these two observations |
| What a publish touches | All 55 data files, `ce.series` and four mapping files (`ce.industry`, `ce.datatype`, `ce.footnote`, `ce.supersector`) get a new `Last-Modified`, whether or not their content changed |
| Monthly revision | Each release carries the first preliminary estimate for the reference month, the second for the month before and the third (final sample-based) for two months before ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)). The latest two months carry footnote `P`. Seasonally adjusted series are re-adjusted concurrently ([benchmark technical notes](https://www.bls.gov/web/empsit/cestn.htm)) |
| Annual benchmark | Published with January data in February. Not seasonally adjusted data are revised for 21 months and seasonally adjusted data for 5 years, more where a series is reconstructed. The March 2025 benchmark came out on 2026-02-11 and revised April 2024 to December 2025 unadjusted and January 2021 to December 2025 adjusted ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [technical notes](https://www.bls.gov/web/empsit/cestn.htm)). The next is due 2027-02-05; its preliminary estimate ([announced 2026-08-28](https://www.bls.gov/news.release/prebmk.htm)) does not change the files |
| Corrections and series changes | Ad hoc, announced on the [CES notices page](https://www.bls.gov/ces/notices/) (e.g. response rates corrected in the database on 2025-02-07). Series are added or dropped with a release. Whether a correction reaches the flat files on its announcement date or at the next publish is unverified |
| How revisions are shipped | In place. Each publish replaces every file in full with the latest values; there is no delta file, no vintage column and no archive of earlier uploads (LABSTAT holds only the latest published statistics, per the [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)) |
| How our fetch picks them up | A fetch after a publish sees a `Last-Modified` different from the lake's `dd_as_at_date`, downloads the file and replaces the whole table, which then carries the new `dd_as_at_date` and that run's `dd_sourced_at`; `dd_effective_date` of a data row is the same before and after. Files not restamped (`ce.period`, `ce.seasonal`) are skipped after one `HEAD`. Capturing both monthly uploads requires a fetch after each release |
| History kept in the lake | The raw tables hold only the latest upload; `dd_as_at_date` identifies which. It says when BLS last posted the file, not when a given row last changed (the Real Earnings upload restamps payroll values it did not touch). Earlier uploads survive only as DuckLake snapshots of the replaced table (until those are expired) and as the gzipped downloads under `.cache/raw/bls/ces/`. A publish that is never fetched is not recoverable from BLS, except for the series covered by the vintage data files |
