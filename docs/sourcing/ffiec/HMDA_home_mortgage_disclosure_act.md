# HMDA: Home Mortgage Disclosure Act public LAR and Transmittal Sheet (2018+)

Index: <https://ffiec.cfpb.gov/data-publication/> (the HMDA Data Publication page; a JavaScript app, so the file URLs are not in its HTML. There is no directory listing on the file host `https://files.ffiec.cfpb.gov`, see "Source location and discovery").

Raw lake tables: schema `lake.raw.ffiec.hmda`, two tables: `lake.raw.ffiec.hmda.lar` (the 99 public LAR columns) and `lake.raw.ffiec.hmda.ts` (the 10 transmittal sheet columns), each plus `filename` and the three lineage columns `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` (see "Lineage columns"). One `filename` partition per source file (`hmda.<snapshot|dynamic>_<year>_<lar|ts>`).

HMDA data is the loan-level record of US mortgage applications and purchased loans that covered institutions report each calendar year under Regulation C. Each filer submits a Loan/Application Register (LAR) and a Transmittal Sheet (TS); the CFPB publishes a privacy-modified public LAR and the TS for the FFIEC as national zip files. We extract the 2018+ schema only, from two of the four national products: the frozen yearly **Snapshot** and the weekly rebuilt **Dynamic** dataset, LAR and TS, pipe-delimited. As of 2026-11-09 that is 2018-2025: 32 zips, about 15.4 GB, about 275 million LAR rows. Access is anonymous HTTPS with no account. Each file replaces its own partition, so snapshot and dynamic rows of one year coexist in a table and are told apart by `filename`. Meaning of the columns, codes, sentinels and comparability caveats: [knowledge base](../../knowledge-base/ffiec/hmda/README.md). Producer overview: [FFIEC](README.md).

Unless a statement cites a page, facts about the files and the server are our own observations of 2026-11-09 and will drift (sizes, `Last-Modified`, ETags).

## Source location and discovery

| Item | Value |
|---|---|
| File host | `https://files.ffiec.cfpb.gov` (`server: AkamaiNetStorage`; HTTPS only, plain `http://` answers 404, not a redirect) |
| Listing | None. `/`, `/static-data/`, `/static-data/snapshot/2024/` and S3-style `?list-type=2&prefix=` all return the HTML 404 page |
| Snapshot URL | `https://files.ffiec.cfpb.gov/static-data/snapshot/<Y>/<Y>_public_<lar\|ts>_pipe.zip` |
| Dynamic URL | `https://files.ffiec.cfpb.gov/dynamic-data/<Y>/<Y>_<lar\|ts>.zip` |
| Published URL list | Only inside the site's JavaScript; readable in the frontend source [`src/data-publication/constants/`](https://github.com/cfpb/hmda-frontend/tree/master/src/data-publication/constants) (`snapshot-dataset.jsx`, `dynamic-dataset.js`). Year lists per product: `dataPublicationYears` in [`prod-config.json`](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/common/constants/prod-config.json) |
| Per-year human pages | `https://ffiec.cfpb.gov/data-publication/snapshot-national-loan-level-dataset/<Y>`, `.../dynamic-national-loan-level-dataset/<Y>` |

Files in scope (`packages/dd_scrape/src/dd_scrape/ffiec/hmda/_files.py`): product `snapshot` or `dynamic`, kind `lar` or `ts`, year 2018 or later. Names follow the grammar `hmda\.(snapshot|dynamic)_(20[0-9]{2})_(lar|ts)` with year >= 2018; the name is the only input to the URL, the cache path and the lake partition. Example: `hmda.snapshot_2025_lar` -> `https://files.ffiec.cfpb.gov/static-data/snapshot/2025/2025_public_lar_pipe.zip` -> `lake.raw.ffiec.hmda.lar`, `filename = 'hmda.snapshot_2025_lar'`.

Discovery (`dd-scrape ffiec hmda discover [--product snapshot|dynamic]`): URLs are built from the two patterns and probed with `HEAD`, never `GET`. Per product, starting at 2018, HEAD the year's TS then LAR; stop at the first year where both are 404. A 200 yields name, `Content-Length` and `Last-Modified`. Today each product is 18 HEADs (16 files for 2018-2025 plus the two 404s of 2026); both products took 36 HEADs in 16.9 s.

Fetch (`dd-scrape ffiec hmda fetch [names] [--product] [--year] [--cache DIR] [--force]`):

1. Selection: explicit names (no discovery request; not combinable with `--product`/`--year`), otherwise every discovered file that passes `--product` and `--year`. A bare `fetch` is everything published. An empty selection exits 1.
2. Order: discovered files go product, year ascending, TS before LAR; explicit names go in the order given.
3. Change check per file, unless `--force`: read the single `dd_as_at_date` of the file's lake partition; if the partition exists, send one `HEAD` and compare `Last-Modified` for equality. Equal -> `unchanged`, no download. A partition that is absent (or carries mixed stamps) is downloaded without a HEAD. A 404 for a file the lake already holds is an error.
4. Download: `GET` the zip, spool it to an anonymous temporary file in the run directory `<cache>/raw/ffiec/hmda/<run start, YYYYmmddTHHMMSSZ>/` (default cache `.cache`; the path mirrors the lake's `raw.ffiec.hmda`, and the run start is every downloaded row's `dd_sourced_at`), require the body length to equal `Content-Length`, read the zip central directory, select the data member (see "Zip container"), and copy its raw deflate stream into `<name>_<Last-Modified stamp>.gz` (for example `.cache/raw/ffiec/hmda/20261111T180012Z/hmda.dynamic_2025_lar_20261108T120030Z.gz`) with a gzip header and the central directory's CRC-32 and size. Nothing is inflated or recompressed, and the member never exists uncompressed on disk.
5. Sink: validate (header, field count, year; see "Text format"), then in one DuckLake transaction delete the `filename` partition and insert the file; commit only if the inserted row count equals the physical line count. Any failure leaves the previous partition.

Results print one line per file on stdout; requests and failures go to the log. A file that fails is skipped and the exit status is 1. The tables are created by the migration `incubator/V6__raw_ffiec_hmda.sql`, never by the sink.

## Format

### Zip container

| Property | Value |
|---|---|
| Container | One `.zip` per product, year and kind |
| Data member | Exactly one real member, deflate (method 8). We select the single entry that is not a directory and not under `__MACOSX/`; zero or several is an error, as is a stored or encrypted member |
| Junk entries | `__MACOSX/` and `__MACOSX/._<name>` entries in some zips (e.g. the 2018 snapshot TS). Snapshot and dynamic LAR zips have none |
| Member names | Irregular, never derive them. Snapshot LAR is `<Y>_public_lar_pipe.txt` except 2020 `2020_lar_pipe.txt` and 2021 `2021_public_lar_psv.txt`; snapshot TS `<Y>_public_ts_pipe.txt` except 2020 `2020_ts_pipe.txt`, 2021 `2021_ts.txt`; dynamic `<Y>_lar.txt`, `<Y>_ts.txt` |
| ZIP64 | Every 2018+ LAR member exceeds 4 GiB uncompressed, so real sizes are in the central directory. Local headers vary by year (sizes `0xFFFFFFFF` with a zip64 extra, zeroed sizes, or no extra at all) and general-purpose flags vary (`0x0`, `0x8`, `0x808`: with bit 3 the local header has no CRC or sizes). Read the central directory |
| Compression ratio | About 7x: 0.6-1.5 GB zips inflate to 4.3-10.2 GB |
| Member timestamps | The original build time, not the upload time (2024 snapshot member: 2025-08-11; zip `Last-Modified`: 2025-11-21) |

### Text format

| Property | LAR | TS |
|---|---|---|
| Delimiter | `\|` | `\|` |
| Header row | Yes, 99 names | Yes, 10 names |
| Encoding | UTF-8, no BOM | UTF-8, no BOM; contains U+FFFD and literal backslashes in respondent names (valid UTF-8; read strictly) |
| Line endings | LF only, trailing newline | LF only |
| Row width | Exactly 99 fields on every row (enforced by the sink; all eight 2018-2025 snapshots passed, dynamic files only sampled) | 10 fields |
| Quoting | None, except the 2018 and 2019 snapshot LAR, which write `""` as the whole value of an empty `discount_points` or `lender_credits` | None, except one RFC 4180-quoted name in the 2021 snapshot TS (`"Home Financing Center, Inc."`) |
| Embedded delimiters | None seen | None seen |
| Whitespace padding | None observed; values are not trimmed by the sink | None observed |
| Missing values | Never an empty row; empty string, `NA`, `Exempt`, `1111` and others are distinct in-band tokens ([knowledge base](../../knowledge-base/ffiec/hmda/README.md)) | n/a |

The header names in the files use underscores. The CFPB documentation anchors and the Data Browser CSV use hyphens for some (`derived_msa-md`, `open-end_line_of_credit`); the files are authoritative. Column list, documented types and lengths: [Public LAR schema](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/public-lar-schema) (99 fields) and [Public TS schema](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/public-ts-schema) (10 fields: `activity_year`, `calendar_quarter`, `lei`, `tax_id`, `agency_code`, `respondent_name`, `respondent_state`, `respondent_city`, `respondent_zip_code`, `lar_count`). The documented maximum lengths are not enforced by the data (`purchaser_type` is Numeric(1) and holds `71`, `72`).

How we read it (`_lake.replace_file_partition`): polars `scan_csv` with `separator="|"`, `quote_char='"'` (so the 2018/2019 `""` lands as an empty string), `infer_schema=False`, `encoding="utf8"`, `empty_string_is_null=False`.

Checks before the lake is opened, each fatal for the file:

- The header must equal the expected names exactly (with the one 2018 snapshot rename below).
- A pass over the physical lines, with quoting off: every row must contain exactly N-1 pipes (98 LAR, 9 TS) and start with `<year>|`. This refuses short rows (which polars would pad with invented empty strings), long rows, a pipe inside a quoted field, and rows of another year. The same pass gives the row count the insert must match.
- A corrupt deflate stream or CRC fails here too, because this is the first inflate.

### Types as landed

| Column | Lake type |
|---|---|
| `activity_year` (both tables) | `smallint`, strict cast |
| `lar_count` (TS) | `bigint`, strict cast |
| Every other source column | `varchar`, verbatim |
| `filename` | `varchar`, partition key, e.g. `hmda.dynamic_2024_ts` |
| `dd_effective_date` | `date`, March 1 of the file's year + 1 |
| `dd_as_at_date` | `timestamptz`, the zip's HTTP `Last-Modified` |
| `dd_sourced_at` | `timestamptz`, start of the run that downloaded the file (UTC, whole seconds) |

Every column is `NOT NULL` (103 in `lar`, 14 in `ts`); an empty source field stays `''`. Codes, sentinels, ranges and numbers are left as text because the source does not format numbers consistently (see Quirks). There are no keys or constraints beyond `NOT NULL`.

### Lineage columns

The last three columns of both tables, in this order, never null. All three are constant within a `filename` partition.

| Column | Definition | HMDA value | Example |
|---|---|---|---|
| `dd_effective_date` | According to the source, when the datapoint was meant to be available: the first day of the month in which the source schedules its first release. Nominal: a late release or a revision never moves it | March 1 of the year after the file's activity year, the annual filing deadline ([12 CFR 1003.5(a)](https://www.consumerfinance.gov/rules-policy/regulations/1003/5/)). Derived from the year in the file name (the sink has already checked that every row starts `<year>\|`), not from any release calendar. The snapshot and the dynamic file of one year share it | `hmda.snapshot_2025_lar` and `hmda.dynamic_2025_lar`: `2026-03-01` |
| `dd_as_at_date` | According to the source, when the data was last modified. A `timestamptz` despite its name: change detection compares it to the second | The HTTP `Last-Modified` of the GET that delivered the zip. An upper bound on when a row last changed, not a per-row revision date: the source restamps files without changing them (the 2018-2024 snapshots all read 2025-11-21, see Quirks). The snapshot "published date" and data-cut date that HMDA publishes outside the files are not used | `hmda.snapshot_2025_lar`: `2026-06-23 13:29:40+00`; `hmda.dynamic_2025_lar`: `2026-11-08 12:00:30+00` |
| `dd_sourced_at` | When we started to fetch this batch of data | The start of the `dd-scrape ffiec hmda fetch` run that downloaded the file, whole UTC seconds; the run directory's stamp. A file skipped as `unchanged` keeps the value of the run that downloaded it | `2026-11-11 18:00:00+00` |

`dd_as_at_date <= dd_sourced_at` on every row. Nothing relates `dd_effective_date` to `dd_as_at_date`: the files are first posted months after March 1 (see "Update frequency and revisions") and are re-uploaded for years.

## Quirks

| Quirk | Detail | Handling |
|---|---|---|
| 2018 snapshot header | Column 23 is named `loan_to_value_ratio`; every other file (including the 2018 dynamic) says `combined_loan_to_value_ratio`. Header-line md5: `7d4d025e977167916d2ae6b59b2043fb` (2018 snapshot) vs `9ff21ad929e77eff917d560c7becce88` (all others checked) | Renamed to `combined_loan_to_value_ratio` at the sink; any other header difference is refused |
| `""` for empty | 2018 and 2019 snapshot LAR, `discount_points` and `lender_credits` only | Read as empty string by the quote-aware parser |
| Number formatting | Not canonical across products and years: 2020 snapshot writes `loan_amount` as `275000.0`; 2020/2021 snapshot write some values as `90.0`; dynamic files carry trailing zeros (`10.50000`) and long decimals; 2018 has float noise (`36.2800000000000011`, `9.9999999999989E-4`) and a CLTV of `1.4E8` | Kept as text |
| Case drift in sentinels | 4 `census_tract` values in the 2025 snapshot are `na` / `Na` rather than `NA` | Kept verbatim |
| TS `calendar_quarter` | `4` everywhere except the 2022 files, which also hold `1`, `3`, `12`, `1231`, `2022` (16 rows in the snapshot). The [TS field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/ts-data-fields) documents `4` only | Kept verbatim |
| `Last-Modified` is upload time | A bulk re-upload set every 2018-2024 snapshot file to 2025-11-21 18:27:40-51 GMT while the zip members kept their original timestamps. Whether any rows changed in that re-upload is unverified | A changed `Last-Modified` costs one redundant download and re-sink, and moves `dd_as_at_date` (never `dd_effective_date`); accepted |
| Unpublished year | 404 with `content-type: text/html`, `content-length: 52452` and its own `Last-Modified` and `ETag` | Status is checked first; the 404's headers are never read |
| `Content-Type` | `application/zip` on some zips, `application/octet-stream` on others (every dynamic zip) | Not validated |
| ETag | LAR zips carry S3 multipart ETags (`"<hex>-<parts>"`), not a content hash | Not used |
| `If-None-Match` | Ignored by the server: full 200 body | Never sent |
| Range past the end | 404, not 416 | Range is not used |
| Snapshot vs dynamic rows | Different captures of the same filings: 2018 TS has 5,683 filers in the snapshot and 5,735 in dynamic; LAR row counts differ accordingly | Both kept, separate partitions; never union them without filtering on `filename` |
| TS vs LAR row count | TS `sum(lar_count)` equals the LAR row count in the lake for the 2019-2025 snapshots. The 2018 snapshot LAR has 15,119,651 rows, 562 fewer than its TS sum (15,120,213). Unverified for the dynamic files | Not checked in code |

Corrections CFPB has announced for these files, from the site's [change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md) (rendered at <https://ffiec.cfpb.gov/updates-notes>):

- 2025-08-14: `conforming_loan_limit` was incorrectly assigned in the 2024 Snapshot and Dynamic datasets; corrected and republished in place.
- 2021-07-01: unescaped commas in the city field of the 2020 Snapshot TS CSV fixed (the CSV variant, which we do not fetch).
- 2021-06-17: dynamic 2018+ links switched from raw text to `.zip`.

## Access

| Item | Value |
|---|---|
| Authentication | None. Anonymous `GET`/`HEAD`; no account, API key or token. The only token-gated endpoint on the platform is the per-institution IRS report ([File Serving API](https://ffiec.cfpb.gov/documentation/api/file-serving/)), which is not part of this dataset |
| Rate limiting | None documented. About 130 sequential HEADs produced no 429 and no rate-limit headers |
| User-Agent | No requirement documented or observed. We send `dd-scrape/<version> (<contact>)`; set the contact with the environment variable `DD_SCRAPE_CONTACT` |
| Other request headers | `Accept-Encoding: identity` (the server never applies `Content-Encoding` anyway, so `Content-Length` is the body size) |
| Politeness | 0.25 s sleep before every request, one connection, sequential |
| Timeout and retries | 120 s timeout. urllib3 `Retry`: up to 5 retries, backoff factor 2 (max 120 s), on connection errors and 408/429/500/502/503/504, honouring `Retry-After`. On top, the whole request is attempted up to 4 times with jittered exponential backoff (capped at 120 s) when the body breaks mid-stream or the connection fails. No Range resume; 404 is never retried |
| robots.txt | `https://ffiec.cfpb.gov/robots.txt` allows everything (`User-agent: *`, empty `Disallow`). `https://files.ffiec.cfpb.gov/robots.txt` is the HTML 404 |
| Caching | `cache-control: max-age=0, no-cache, no-store`; every request reaches the origin |
| Conditional requests | `HEAD` returns full headers (about 0.25 s). `If-Modified-Since` yields 304; `Range` and `If-Range` work. We use only HEAD plus equality on `Last-Modified` |
| Redirects | None |
| Throughput | 16-34 MB/s observed; the 737 MB 2025 snapshot LAR zip downloads and rewraps in about 22 s |
| Licence / terms | Unverified. No licence or terms-of-use statement for the data was found on the publication, FAQ or [CFPB HMDA](https://www.consumerfinance.gov/data-research/hmda/) pages. The frontend's [TERMS.md](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/TERMS.md) (public domain / CC0) covers the software only |

## Sizes and row counts

Zip bytes are HEAD `Content-Length`, member bytes come from the zip central directory, both observed 2026-11-09. Rows are TS `sum(lar_count)` of the same product and year. For the snapshots this equals the LAR row count in the lake for 2019-2025; the 2018 snapshot LAR has 15,119,651 rows (562 fewer). The dynamic LAR files have not been counted.

| Year | Snapshot LAR zip (B) | Snapshot LAR member (B) | Snapshot rows (TS sum) | Dynamic LAR zip (B) | Dynamic LAR member (B) | Dynamic rows (TS sum) | Snapshot TS zip (B) | Snapshot TS rows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2018 | 823,082,071 | 5,856,369,323 | 15,120,213 | 827,899,219 | 5,879,041,667 | 15,139,059 | 228,057 | 5,683 |
| 2019 | 980,114,891 | 6,816,270,981 | 17,545,457 | 984,719,992 | 6,836,468,943 | 17,573,963 | 221,008 | 5,508 |
| 2020 | 1,460,438,304 | 10,029,803,062 | 25,551,868 | 1,430,986,169 | 9,713,564,918 | 25,699,043 | 180,684 | 4,475 |
| 2021 | 1,517,953,624 | 10,206,391,218 | 26,124,552 | 1,494,433,967 | 9,958,236,319 | 26,269,980 | 175,129 | 4,333 |
| 2022 | 877,720,977 | 6,058,473,013 | 16,080,210 | 892,151,968 | 6,087,441,305 | 16,125,975 | 180,210 | 4,460 |
| 2023 | 624,508,204 | 4,339,556,230 | 11,483,889 | 632,153,124 | 4,384,409,635 | 11,588,020 | 205,152 | 5,113 |
| 2024 | 664,202,848 | 4,625,405,352 | 12,229,298 | 665,456,275 | 4,637,566,626 | 12,260,661 | 196,516 | 4,908 |
| 2025 | 737,088,066 | 5,114,449,258 | 13,543,606 | 736,805,708 | 5,120,347,687 | 13,558,724 | 191,539 | 4,782 |
| Total | 7,685,108,985 | 53,046,718,437 | 137,679,093 | 7,664,606,422 | 52,617,077,100 | 138,215,425 | 1,578,295 | |

- Dynamic figures for 2023-2025 change weekly.
- A LAR row is 372-398 bytes of text.
- Measured for the 2025 snapshot LAR (16 cores): 1 min 27 s end to end, 4.33 GB peak RSS, 13,543,606 rows, 29 Parquet files totalling 678,090,664 B in the lake. The 2025 snapshot TS takes 1.9 s. A rerun with nothing changed is one HEAD per file. Other years have not been timed.
- Disk needed per file during a fetch: the spooled zip (up to 1.52 GB, 2021 snapshot) plus its `.gz` of the same size.

## Not collected

| What | Where it lives | Note |
|---|---|---|
| One Year dataset (LAR, TS) | `https://files.ffiec.cfpb.gov/static-data/one-year/<Y>/<Y>_public_<kind>_one_year_<pipe\|csv>.zip`, 2019-2024 | Same 99 columns; captured at least 12 months after the deadline ([static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq)). None exist for 2017 or 2018 |
| Three Year dataset (LAR, TS) | `.../static-data/three-year/<Y>/<Y>_public_<kind>_three_year_<pipe\|csv>.zip`, 2017-2022 | The final dataset for a collection year (same FAQ). The 2017 file is the older schema |
| CSV variants of the static products | Same paths with `_csv.zip` | Same columns and values as the pipe files; dynamic has no CSV variant |
| 2017 data | Snapshot `.../static-data/snapshot/2017/2017_public_lar_<txt\|csv>.zip` (45 fields, no header row); dynamic `.../dynamic-data/2017/dynamic_lar_ultimate_2017.txt` (uncompressed, 1.67 GB) | Different schema ([2017 LAR fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields-v1)); names before 2018 are refused by our code |
| 2007-2017 historic LAR | `https://files.consumerfinance.gov/hmda-historic-loan-data/hmda_YYYY_nationwide_all-records_<codes\|labels>.zip`; index at <https://www.consumerfinance.gov/data-research/hmda/historic-data/> | Different host and schema |
| ARID2017-to-LEI crosswalk | `.../static-data/snapshot/2017/arid2017tolei/arid2017_to_lei_xref_<csv\|psv>.zip` | Bridges 2017 respondent ids to the LEI used from 2018 ([identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq)) |
| Reporter Panel | `.../static-data/snapshot/<Y>/<Y>_public_panel_pipe.zip`, 2018-2023 only (2024+ are 404) | Discontinued; the site points to the [Philadelphia Fed HMDA Lender File](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/home-mortgage-disclosure-act-lender-file) for filer attributes (RSSD, parent, assets) |
| MSA/MD description file | `.../static-data/snapshot/<Y>/<Y>_public_msamd_pipe.zip` | Code-to-name list, 5-10 KB |
| Modified LAR | Per institution: `https://ffiec.cfpb.gov/file/modifiedLar/year/<Y>/institution/<LEI>/<txt\|csv>[/header]` ([File Serving API](https://ffiec.cfpb.gov/documentation/api/file-serving/)); combined: `.../modified-lar/combined-mlar/<Y>/<Y>_combined_mlar[_header].zip` | Its own layout ([schema](https://ffiec.cfpb.gov/documentation/publications/modified-lar/modified-lar-schema)), not the 99-column public LAR; first released each year around the end of March |
| Disclosure and aggregate reports | `.../reports/disclosure/<Y>/<LEI>/<msaMd>/<report>.json`, `.../reports/aggregate/<Y>/<msaMd>/<report>.json`, `.../reports/national/<Y>/<report>.json` | Precomputed tables, not loan-level |
| Data Browser API | `https://ffiec.cfpb.gov/v2/data-browser-api/view/` ([docs](https://ffiec.cfpb.gov/documentation/api/data-browser/)) | No auth. Filtered CSVs are served uncompressed (2024 nationwide: 4.6 GB, about 7x the zip) with hyphenated header names; unsuitable for bulk |
| APOR rate tables | `https://files.ffiec.cfpb.gov/apor/YieldTableFixed.txt`, `YieldTableAdjustable.txt`, `SurveyTable.csv` | Inputs to `rate_spread`, not part of the LAR |
| Non-public LAR fields | Not published | Removed or coarsened under the CFPB disclosure policy guidance ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)); see the [knowledge base](../../knowledge-base/ffiec/hmda/README.md) |

Layout notes for the files above, from zip central directories and file heads read on 2026-11-09:

- **Member names of the other static products are as irregular as the snapshot's.** One Year: `<Y>_public_lar_one_year_pipe.txt`, but 2019 and 2020 `<Y>_public_lar_one_year_psv.txt`. Three Year: `<Y>_public_lar_three_year_pipe.txt`, but 2018 `2018_public__lar_three_year_psv.txt` (double underscore) and 2017 `2017_public_lar_three_year.txt`. Snapshot CSV: `<Y>_public_lar_csv.csv`, but 2020 `2020_lar_csv.csv` and 2021 `2021_public_lar.csv`. The 2023 and 2024 One Year LAR zips, the 2022/2023 panel zips and the 2021-2025 MSA/MD zips also carry a `__MACOSX/._...` entry.
- **Header rows.** Every 2018+ LAR and TS file of all four products has one, with the same 99-name LAR header as the snapshot (md5 checked on Three Year 2018 and 2022 and One Year 2019 and 2024). The Three Year 2017 file has a header and 47 columns; the 2017 snapshot LAR has none.
- **Reporter Panel.** 2018-2019, 16 columns: `activity_year`, `lei`, `tax_id`, `agency_code`, `id_2017`, `arid_2017`, `respondent_rssd`, `respondent_name`, `respondent_state`, `respondent_city`, `assets`, `other_lender_code`, `parent_rssd`, `parent_name`, `topholder_rssd`, `topholder_name`. 2020-2023, 15 columns: the same without `arid_2017`. `-1` stands for blank in the RSSD ids, `assets` and `other_lender_code` (2019 also in name fields); 2020-2023 write `""` for empty names and ids. The documentation (`public-panel-schema.md` in [cfpb/hmda-documentation](https://github.com/cfpb/hmda-documentation)) spells the last two `top_holder_*`; the files say `topholder_*`.
- **MSA/MD file.** Three columns, `msa_md`, `msa_md_name`, `state`; the 2018 file has only the first two (411 rows). 2023 has 413 rows, one of them `99999|""|""`; 2025 has 418.

Quarterly filings by large institutions (at least 60,000 applications and covered loans, [filing FAQ](https://ffiec.cfpb.gov/documentation/faq/filing-faq)) are not published: no quarterly product is listed on the publication page, and the annual LAR covers the full year.

## Update frequency and revisions

| Aspect | Snapshot | Dynamic |
|---|---|---|
| Cadence | Annual, one new year per release | Weekly rebuild of the years still open for resubmission; a new year appears with the annual release |
| Reference period | Calendar year `activity_year`; annual filing is due March 1 of the following year ([12 CFR 1003.5(a)](https://www.consumerfinance.gov/rules-policy/regulations/1003/5/)); on a weekend, the next Monday counts as timely ([filing FAQ](https://ffiec.cfpb.gov/documentation/faq/filing-faq)) | Same |
| `dd_effective_date` release rule | Activity year Y -> `Y+1-03-01`: the first day of the month of the filing deadline, the one constant lag for HMDA. Nominal: the actual data cut and release below (April to August) do not move it | The same date as the snapshot of that year; weekly rebuilds move only `dd_as_at_date` |
| Data cut | "Typically one month after" the March 1 deadline ([static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq)). Actual cuts ([`snapshot-dataset.jsx`](https://github.com/cfpb/hmda-frontend/blob/master/src/data-publication/constants/snapshot-dataset.jsx)): 2018 Aug 7 2019; 2019 Apr 27 2020; 2020 May 3 2021; 2021 Apr 30 2022; 2022 May 1 2023; 2023 May 1 2024; 2024 May 19 2025; 2025 Jun 2 2026 | "Updated on Mondays with HMDA submissions received through the previous Sunday night" ([`DynamicDataset.jsx`](https://github.com/cfpb/hmda-frontend/blob/master/src/data-publication/reports/DynamicDataset.jsx)) |
| Typical release timing | Late June to mid July of the following year. Releases per the [change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md): 2019 data 2020-06-24; 2020 2021-06-17; 2021 2022-06-16; 2022 2023-06-29; 2023 2024-07-11; 2024 2025-06-24; 2025 2026-06-23. 2026 data is therefore expected around late June 2027 (inference, unverified) | Observed `Last-Modified` of the 2023, 2024 and 2025 files: Sunday 2026-11-08 at 10:00, 11:00 and 12:00 GMT. Only one rebuild was observed; the weekly cadence is the publisher's statement |
| Are entries revised? | Not by design: a snapshot excludes later resubmissions and late filings. It can be regenerated in place to correct an error, in which case its published date is updated (FAQ); this happened for the 2024 snapshot on 2025-08-14 | Yes. A resubmission overwrites the filer's LAR ([filing FAQ](https://ffiec.cfpb.gov/documentation/faq/filing-faq)) and late filings are added, for as long as the platform accepts them: until December 31 of year + 3 (`timedGuards` in [`prod-config.json`](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/common/constants/prod-config.json): 2024 data until 2027-12-31, 2025 data until 2028-12-31) |
| Years currently changing | None on a schedule | 2023, 2024, 2025. Frozen: 2018-2021 (`Last-Modified` 2025-10-29) and 2022 (2026-04-30) |
| How revisions are shipped | The whole zip is replaced at the same URL. No delta files, no version in the name, no revision flag in the data. Corrections are announced only in the change log | The whole zip is replaced at the same URL each week |
| How our fetch picks them up | `dd-scrape ffiec hmda fetch` HEADs each file the lake holds and re-downloads when `Last-Modified` differs from the partition's `dd_as_at_date`; the partition is replaced whole in one transaction, with the new `dd_as_at_date` and `dd_sourced_at` and the same `dd_effective_date`. A new year is found by discovery as soon as its TS or LAR URL returns 200 | Same; each run after a weekly rebuild re-downloads the changed years (about 2.0 GB for 2023-2025 today) and replaces their partitions. Earlier weekly states are not retained in the lake |
| False positives / negatives | A re-upload without content change triggers a redundant re-download (seen 2025-11-21). A content change that kept `Last-Modified` would be missed; none known | Same |
