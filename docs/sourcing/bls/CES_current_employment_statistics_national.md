# CES: Current Employment Statistics, National (BLS `ce`)

Index: <https://download.bls.gov/pub/time.series/ce/> (directory listing of every `ce.*` flat file; program data page: <https://www.bls.gov/ces/data/>).

Raw lake tables: `duckdata.raw.bls.ces.*`, one table per fetched file (`ce.series` -> `duckdata.raw.bls.ces.series`, `ce.data.0.AllCESSeries` -> `duckdata.raw.bls.ces.data_0_allcesseries`). A `ce.` name is always BLS's file.

CES National is the national half of the BLS Current Employment Statistics payroll survey: monthly nonfarm employment, hours and earnings estimates by industry, some series back to 1939 ([program home](https://www.bls.gov/ces/)). BLS publishes the whole database as tab-separated text files in the LABSTAT `time.series` directory `ce`. We fetch the series catalogue, the six mapping files and the single all-series data file (8 files, about 357 MB uncompressed) and land each one unchanged, apart from trimming and typing, as its own table. Meaning of the codes, measures and revisions is in the [CES knowledge base](../../knowledge-base/bls/ces/README.md); producer-wide notes are in the [BLS sourcing README](README.md).

Observations below are dated 2026-11-09 unless stated otherwise; the files served then were stamped `Fri, 06 Nov 2026 13:30:00 GMT` (the October 2026 Employment Situation release). Counts in the knowledge base are from the next upload (2026-11-10, Real Earnings), which added 296 rows.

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

| File | Table in `duckdata.raw.bls.ces` | Bytes | Rows | Columns as landed |
|---|---|---:|---:|---|
| `ce.datatype` | `datatype` | 2,509 | 41 | `data_type_code`, `data_type_text` |
| `ce.footnote` | `footnote` | 488 | 7 | `footnote_code`, `footnote_text` |
| `ce.industry` | `industry` | 58,769 | 850 | `industry_code`, `naics_code`, `publishing_status`, `industry_name`, `display_level`, `selectable`, `sort_sequence` |
| `ce.period` | `period` | 419 | 13 | `period`, `mm`, `month` |
| `ce.seasonal` | `seasonal` | 79 | 2 | `seasonal_code`, `seasonal_text` |
| `ce.supersector` | `supersector` | 551 | 22 | `supersector_code`, `supersector_name` |
| `ce.series` | `series` | 3,941,924 | 22,049 | `series_id`, `supersector_code`, `industry_code`, `data_type_code`, `seasonal`, `series_title`, `footnote_codes`, `begin_year`, `begin_period`, `end_year`, `end_period` |
| `ce.data.0.AllCESSeries` | `data_0_allcesseries` | 352,986,134 | 8,403,729 | `series_id`, `year`, `period`, `value`, `footnote_codes` |

Total 356,990,873 bytes uncompressed. Byte sizes are from the directory listing; rows exclude the header. The `ce.data.0.AllCESSeries` and `ce.series` row counts were counted from the 2026-11-06 files; the mapping-file counts were counted on the 2026-10-14 files, whose byte sizes are unchanged.

Any other file in the directory can be fetched by name (`dd-scrape bls fetch ce.data.00a.TotalNonfarm.Employment`, landing in `duckdata.raw.bls.ces.data_00a_totalnonfarm_employment`). A name is accepted if it is one of the seven fixed tables above or has the shape `ce.data.<ASCII letters, digits, dots>`; anything else is rejected before any request. A well-formed name that BLS does not serve is an HTTP 404. The table name is the file name lowercased with `.` replaced by `_`.

### Discovery

`discover` GETs the directory, which is an IIS `<pre>` index, and parses each file row with

```
(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(\d+)\s+<A HREF="[^"]+">([^<]+)</A>
```

yielding name, size and modified time. Each file is classified as `table` (one of the seven fixed tables), `data` (`ce.data.*`), `doc` (`ce.txt`, `ce.contacts`; listed, never landed) or `unknown`. Data-file names are not hard-coded: the listing is their universe. The default fetch list itself is static and does not depend on the listing.

Listing timestamps are a fixed UTC-5 all year, with no daylight saving: `11/6/2026 8:30 AM` in the listing is `Last-Modified: Fri, 06 Nov 2026 13:30:00 GMT`, and `10/14/2026 7:30 AM` was `Wed, 14 Oct 2026 12:30:00 GMT`.

### Fetch and change detection

Per file, sequentially:

1. Read the `dd_as_at_date` of every upload the file's lake table holds. If there is one, send one `HEAD`; a `Last-Modified` equal to any of them means `unchanged`: nothing is downloaded or written. `--force` skips both the lookup and the `HEAD`, and lands a second copy of a held upload (same `dd_as_at_date`, newer `dd_sourced_at`) that readers then take.
2. Otherwise `GET` the file and stream it in 1 MiB chunks into `.cache/raw/bls/ces/<YYYYmmddTHHMMSSZ>/<name>_<Last-Modified stamp>.gz` (gzip level 1): the directory stamp is the run start (`dd_sourced_at`), the file stamp the `Last-Modified` (`dd_as_at_date`). A `GET` without `Last-Modified` is an error.
3. Scan the cached file with polars and, in one DuckLake transaction, `create table ... as` on the first landing or `insert into ... by name` beside the uploads held on every later one; nothing is deleted. The row count written must equal an independent count of the file, otherwise the transaction rolls back. A table already holding rows of this run's `dd_sourced_at` is refused, so a run lands a file at most once (a name given twice is fetched once).

The comparison is membership rather than "newer": a file BLS rolls back to an older upload the lake holds lands nothing, and the newer upload stays current; one it does not hold is fetched. `If-Modified-Since` is not used because the server answers 304 for any date at or after `Last-Modified` (checked 2026-11-08 on `oe.release`), so a 304 only means "not newer". `dd_effective_date` and `dd_sourced_at` take no part in the comparison.

Every table ends with the three lineage columns, never null ([model](../../dev/ARCHITECTURE.md#lineage), [BLS rules](README.md)):

| Column | In `duckdata.raw.bls.ces.*` |
|---|---|
| `dd_effective_date` | `ce.data.*` rows: per row from (`year`, `period`), the month after the reference month (`(2026, M10)` -> `2026-11-01`); the annual average `M13` of year Y is January of Y+1, because it first exists with December's release (`(2025, M13)` -> `2026-01-01`). An unknown period code fails the fetch. `ce.series` and the mapping files carry no period, so they take the UTC calendar date of the file's own `dd_as_at_date` |
| `dd_as_at_date` | The file's `Last-Modified`; one value per landing |
| `dd_sourced_at` | Start of the run that downloaded the file; one value per landing. A file skipped as `unchanged` gains no rows, so its current upload keeps the value of the earlier run |

The schema `duckdata.raw.bls.ces` is created by `incubator/V3__raw_bls_ces.sql` (its parents `duckdata.raw` and `duckdata.raw.bls` by `V1__lake.sql`); the tables are created by the sink and are not declared in SQL. Fetching into a lake without that schema fails with a `CatalogException` asking for `incubate migrate`. The `.cache/raw/bls/ces/` run directories are lineage only; nothing reads them back.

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

The 54 other data files are re-slices of `ce.data.0.AllCESSeries`: 50 by supersector group and package (`a` = `Employment`, `b` = `AllEmployeeHoursAndEarnings`, `c` = `ProductionEmployeeHoursAndEarnings`) and 4 cross-cutting (`01a`, `02b`, `03c`, `Goog`). Only `AllCESSeries` holds the four rate series (`CEU00000000C1`-`C3`, `CEU05000000RR`). On the 2026-10-14 files, 12 subset files were compared row for row with it: 205 overlapping series, 116,869 rows, 0 differences. A full anti-join of every subset has not been run (unverified).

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

How the reader lands it (`_common.sink_raw_table`): every column is read as a string with no schema inference, header names are trimmed and must equal the expected column list exactly (a renamed, added or missing column fails the fetch), every value is trimmed of surrounding whitespace, then cast strictly.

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

`series_id` is 13 characters once trimmed; its anatomy is in the [knowledge base](../../knowledge-base/bls/ces/identifiers_and_crosswalks.md#series_id-anatomy). Nothing is parsed out of it at extraction time.

The only checks the extraction enforces are the header names, the strict casts and the row-count equality.

`value` is `-` on exactly the rows with footnote `A` (3,902), which land as null `value`. Negative values are legitimate (data type `26`), so a missing value is detected by the whole trimmed token `-`, not by a leading minus sign. What the values and footnotes mean is in the [knowledge base](../../knowledge-base/bls/ces/README.md).

## Quirks

Extraction quirks only; what the data means (latest-month coverage, footnotes, the 2025 lapse) is in the [knowledge base](../../knowledge-base/bls/ces/README.md#quirks-that-are-not-apparent-from-the-data).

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

  Take file names and layouts from the directory listing and the files, never from the README. The [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm) is also wrong that the flat files hold only seasonally adjusted data.
- **Mixed modification dates.** All 55 data files, `ce.series`, `ce.industry`, `ce.datatype`, `ce.footnote` and `ce.supersector` are restamped at every publish, whether or not their content changed (`ce.series` kept its byte size between the 2026-10-14 and 2026-11-06 uploads but its content changed). `ce.period` (2019-11-01) and `ce.seasonal` (2018-10-11) are not, so they stay `unchanged` across fetches. `ce.contacts` is from 2007-02-07.
- **Series can be added without notice in the files.** The four rate series (`C1`, `C2`, `C3`, `RR`) were added on 2024-12-06 ([BLS notice](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm)); they are why `data_type_code` is not all digits. The published series set is reviewed annually ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)).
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

What the revisions mean for analysis is in the [knowledge base](../../knowledge-base/bls/ces/methodology_and_comparability.md#revisions).

| Aspect | Detail |
|---|---|
| Cadence | Monthly, with two uploads per month |
| Release timing | The Employment Situation release, 8:30 ET, usually the third Friday after the week containing the 12th ([schedule](https://www.bls.gov/schedule/news_release/empsit.htm)); the Real Earnings release follows on CPI day, 8:30 ET, a few days to two weeks later ([schedule](https://www.bls.gov/schedule/news_release/realer.htm)) |
| Scheduled first release (`dd_effective_date`) | Reference month + 1 month; the annual average `M13` of year Y is January of Y+1. Derived from (`year`, `period`) alone: no release calendar is read, so slips, revisions and the benchmark never move it |
| When the files change | At the release minute. Observed stamps: `2026-10-14 12:30 GMT` (Real Earnings day), `2026-11-06 13:30 GMT` (Employment Situation day) and `2026-11-10 13:30 GMT` (Real Earnings day). That every release of both kinds restamps the directory is inferred from these observations |
| What a publish touches | All 55 data files, `ce.series` and four mapping files (`ce.industry`, `ce.datatype`, `ce.footnote`, `ce.supersector`) get a new `Last-Modified`, whether or not their content changed |
| Monthly revision | Each release revises the two previous months (footnote `P` on the latest two) and re-adjusts seasonally adjusted series ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)) |
| Annual benchmark | With January data in February: 21 months of unadjusted and 5 years of adjusted data are revised ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm)) |
| Corrections and series changes | Ad hoc, announced on the [CES notices page](https://www.bls.gov/ces/notices/). Series are added or dropped with a release. Whether a correction reaches the flat files on its announcement date or at the next publish is unverified |
| How revisions are shipped | In place. Each publish replaces every file in full; there is no delta file, no vintage column and no archive of earlier uploads ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)) |
| How our fetch picks them up | A fetch after a publish sees a `Last-Modified` the table holds no upload of, downloads the file and lands it beside the uploads held, as the current one. Files not restamped (`ce.period`, `ce.seasonal`) are skipped after one `HEAD`. Capturing both monthly uploads requires a fetch after each release |
| History kept in the lake | Every upload fetched: a table keeps each landing, and readers take the current one, the last `dd_sourced_at` holding the latest `dd_as_at_date` ([query](README.md#which-upload-is-current)). The gzipped downloads under `.cache/raw/bls/ces/` keep them too. A publish that is never fetched is not recoverable from BLS, except for the series covered by the vintage data files |
