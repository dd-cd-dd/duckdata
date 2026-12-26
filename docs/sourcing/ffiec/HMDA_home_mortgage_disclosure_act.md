# HMDA: Home Mortgage Disclosure Act public LAR and Transmittal Sheet (2018+)

Index: <https://ffiec.cfpb.gov/data-publication/> (the HMDA Data Publication page; a JavaScript app, so the file URLs are not in its HTML, and the file host has no directory listing).

Raw lake tables: `duckdata.raw.ffiec.hmda.lar` (the 99 public LAR columns) and `duckdata.raw.ffiec.hmda.ts` (the 10 transmittal sheet columns), each plus `filename` and the three [lineage columns](#lineage-columns). One `filename` partition per source file (`hmda.<snapshot|dynamic>_<year>_<lar|ts>`), which keeps every landing of it; readers take the current one ([query](#lineage-columns)). The clean tables, built from the snapshot partitions only, are the eight of `duckdata.data.ffiec.hmda` ([how they are derived](../../knowledge-base/ffiec/hmda/clean_tables.md), [every column](../../knowledge-base/ffiec/hmda/hmda_clean_data_dictionary.md)).

HMDA data is the loan-level record of US mortgage applications and purchased loans that covered institutions report each calendar year under Regulation C. Each filer submits a Loan/Application Register (LAR) and a Transmittal Sheet (TS); the CFPB publishes a privacy-modified public LAR and the TS for the FFIEC as national zip files. We extract the 2018+ schema only, from two of the four national products: the frozen yearly **Snapshot** and the weekly rebuilt **Dynamic** dataset, LAR and TS, pipe-delimited. That is 2018-2025: 32 zips, about 15.4 GB, about 275 million LAR rows, all loaded (observed 2026-12-03). Access is anonymous HTTPS with no account. Snapshot and dynamic rows of one year coexist in a table and are told apart by `filename`. Meaning of the columns, codes, sentinels and comparability caveats: [knowledge base](../../knowledge-base/ffiec/hmda/README.md). Producer overview: [FFIEC](README.md).

**Modes:** `--from-scratch` and `--if-changed`, for every file or for the file names, years and products (`snapshot`, `dynamic`) named: `just scrape --if-changed ffiec hmda [2024 snapshot ...]` ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)).

Unless a statement cites a page, facts about the files and the server are our own observations of 2026-11-09 and will drift (sizes, `Last-Modified`).

## Source location and discovery

| Item | Value |
|---|---|
| File host | `https://files.ffiec.cfpb.gov` (`server: AkamaiNetStorage`; HTTPS only, plain `http://` answers 404, not a redirect) |
| Listing | None. `/`, `/static-data/`, `/static-data/snapshot/2024/` and S3-style `?list-type=2&prefix=` all return the HTML 404 page |
| Snapshot URL | `https://files.ffiec.cfpb.gov/static-data/snapshot/<Y>/<Y>_public_<lar\|ts>_pipe.zip` |
| Dynamic URL | `https://files.ffiec.cfpb.gov/dynamic-data/<Y>/<Y>_<lar\|ts>.zip` |
| Published URL list | Only inside the site's JavaScript; readable in the frontend source [`src/data-publication/constants/`](https://github.com/cfpb/hmda-frontend/tree/master/src/data-publication/constants) (`snapshot-dataset.jsx`, `dynamic-dataset.js`). Year lists per product: `dataPublicationYears` in [`prod-config.json`](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/common/constants/prod-config.json) |
| Per-year human pages | `https://ffiec.cfpb.gov/data-publication/snapshot-national-loan-level-dataset/<Y>`, `.../dynamic-national-loan-level-dataset/<Y>` |

File names (`packages/dd_scrape/src/dd_scrape/ffiec/hmda/_files.py`) follow the grammar `hmda\.(snapshot|dynamic)_(20[0-9]{2})_(lar|ts)` with year >= 2018; the name is the only input to the URL, the cache path and the lake partition. Example: `hmda.snapshot_2025_lar` -> `https://files.ffiec.cfpb.gov/static-data/snapshot/2025/2025_public_lar_pipe.zip` -> `duckdata.raw.ffiec.hmda.lar`, `filename = 'hmda.snapshot_2025_lar'`.

- Discovery (`uv run dd-scrape ffiec hmda discover`): per product, from 2018, `HEAD` the year's TS then LAR URL and stop at the first year where both are 404. `scrape` works through the same list, unless only file names are given.
- Subset: years and products intersect, so `2024 snapshot` is that year's two snapshot files; a file name adds that file. A year without a file is an error. `snapshot` leaves out the weekly dynamic files, about 2 GB for the three years still changing, which no clean table reads.
- Change check, with `--if-changed`: a file the lake holds is downloaded only if a `HEAD` shows an upload that has not landed ([the rule](../../dev/ARCHITECTURE.md#change-detection)). A held file that answers 404 is a failure.
- Download: the zip's single data member is rewrapped, without inflating, as `<cache>/raw/ffiec/hmda/<run start>/<name>_<Last-Modified stamp>.gz`.
- Landing: after validation (see [Text format](#text-format)), the whole file lands in its `filename` partition in one transaction, which commits only if the inserted row count equals the physical line count. A failure leaves the lake as it was.
- The tables are created by the migration `incubator/V6__raw_ffiec_hmda.sql`, never by the sink.

## Format

### Zip container

| Property | Value |
|---|---|
| Container | One `.zip` per product, year and kind, holding exactly one real data member (deflate). Some zips also carry `__MACOSX/` junk entries, which are ignored |
| Member names | Irregular, never derive them (snapshot LAR is `<Y>_public_lar_pipe.txt` except 2020 `2020_lar_pipe.txt` and 2021 `2021_public_lar_psv.txt`). The single non-junk entry is selected |
| ZIP64 | Every LAR member exceeds 4 GiB uncompressed and local headers vary by year, so sizes and CRC are read from the central directory |
| Compression ratio | About 7x: 0.6-1.5 GB zips inflate to 4.3-10.2 GB |

### Text format

| Property | LAR | TS |
|---|---|---|
| Delimiter | `\|` | `\|` |
| Header row | Yes, 99 names | Yes, 10 names |
| Encoding | UTF-8, no BOM | UTF-8, no BOM; contains U+FFFD and literal backslashes in respondent names (valid UTF-8; read strictly) |
| Line endings | LF only, trailing newline | LF only |
| Row width | Exactly 99 fields on every row (enforced by the sink) | 10 fields |
| Quoting | None, except the 2018 and 2019 snapshot LAR, which write `""` as the whole value of an empty `discount_points` or `lender_credits` | None, except one RFC 4180-quoted name in the 2021 snapshot TS (`"Home Financing Center, Inc."`) |
| Embedded delimiters | None seen | None seen |
| Whitespace padding | None observed; values are not trimmed by the sink | None observed |
| Missing values | Never an empty row; empty string, `NA`, `Exempt`, `1111` and others are distinct in-band tokens ([knowledge base](../../knowledge-base/ffiec/hmda/public_file_modifications_and_sentinels.md#non-value-tokens)) | n/a |

The header names in the files use underscores. The CFPB documentation anchors and the Data Browser CSV use hyphens for some (`derived_msa-md`, `open-end_line_of_credit`); the files are authoritative. Column list, documented types and lengths: [Public LAR schema](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/public-lar-schema) and [Public TS schema](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/public-ts-schema). The documented maximum lengths are not enforced by the data (`purchaser_type` is Numeric(1) and holds `71`, `72`).

Checks before the lake is opened, each fatal for the file:

- The header must equal the expected names exactly (with the one 2018 snapshot rename below).
- Every physical line, read with quoting off, must contain exactly N-1 pipes (98 LAR, 9 TS) and start with `<year>|`. This refuses short rows (which polars would pad with invented empty strings), long rows, a pipe inside a quoted field, and rows of another year, and gives the row count the insert must match.
- A corrupt deflate stream or CRC fails here too, because this is the first inflate.

### Types as landed

`activity_year` is `smallint` and the TS `lar_count` `bigint` (strict casts); every other source column and `filename` is `varchar`, verbatim, because the source does not format numbers consistently (see [Quirks](#quirks)). Every column is `NOT NULL`, so an empty source field stays `''`; there are no keys. Authoritative: `incubator/V6__raw_ffiec_hmda.sql`.

### Lineage columns

The last three columns of both tables, constant within one landing of a file (its rows of one `dd_sourced_at`). Project-wide definitions: [ARCHITECTURE.md](../../dev/ARCHITECTURE.md#lineage). A partition can hold several landings; to read only the current one, as every clean build does:

```sql
from duckdata.raw.ffiec.hmda.lar
where (filename, dd_sourced_at) in (
    select filename, arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
    from (select filename, dd_sourced_at, max(dd_as_at_date) as dd_as_at_date
          from duckdata.raw.ffiec.hmda.lar group by all)
    group by all)
```

| Column | Definition | HMDA value | Example |
|---|---|---|---|
| `dd_effective_date` | When the row was meant to be available. Nominal: a late release or a revision never moves it | March 1 of the year after the file's activity year, the annual filing deadline ([12 CFR 1003.5(a)](https://www.consumerfinance.gov/rules-policy/regulations/1003/5/)), derived from the year in the file name. The snapshot and the dynamic file of one year share it | `hmda.snapshot_2025_lar` and `hmda.dynamic_2025_lar`: `2026-03-01` |
| `dd_as_at_date` | When, according to the source, the data was last modified. A `timestamptz`: change detection compares it to the second | The zip's HTTP `Last-Modified`. An upload time, so an upper bound on when a row last changed, not a revision or publication date: the source restamps files without changing them (see [Quirks](#quirks)) | `hmda.snapshot_2025_lar`: `2026-06-23 13:29:40+00`; `hmda.dynamic_2025_lar`: `2026-11-08 12:00:30+00` |
| `dd_sourced_at` | When we started to scrape this batch of data | Start of the run that downloaded the file, whole UTC seconds | `2026-11-11 18:00:00+00` |

`dd_as_at_date <= dd_sourced_at` on every row. Nothing relates `dd_effective_date` to `dd_as_at_date`: the files are first posted months after March 1 and are re-uploaded for years.

## Quirks

| Quirk | Detail | Handling |
|---|---|---|
| 2018 snapshot header | Column 23 is named `loan_to_value_ratio`; every other file (including the 2018 dynamic) says `combined_loan_to_value_ratio` | Renamed to `combined_loan_to_value_ratio` at the sink; any other header difference is refused. The md5 of its header line, newline included, is `7d4d025e977167916d2ae6b59b2043fb`, of every other 2018-2025 LAR's `9ff21ad929e77eff917d560c7becce88` |
| `""` for empty | 2018 and 2019 snapshot LAR, `discount_points` and `lender_credits` only | Read as empty string by the quote-aware parser |
| Number formatting | Not canonical across products and years: 2020 snapshot writes `loan_amount` as `275000.0`; 2020/2021 snapshot write some values as `90.0`; dynamic files carry trailing zeros (`10.50000`) and long decimals; 2018 has float noise (`36.2800000000000011`, `9.9999999999989E-4`) and a CLTV of `1.4E8` | Kept as text; cast before comparing |
| Case drift in sentinels | 4 `census_tract` values in the 2025 snapshot are `na` / `Na`, not `NA` | Kept verbatim |
| TS `calendar_quarter` | `4` everywhere except the 2022 files ([TS dictionary](../../knowledge-base/ffiec/hmda/hmda_ts_data_dictionary.md)) | Kept verbatim |
| `Last-Modified` is upload time | A bulk re-upload set every 2018-2024 snapshot file to 2025-11-21 18:27 GMT while the zip members kept their original timestamps. Whether any rows changed is unverified | A restamp costs one redundant download and moves `dd_as_at_date` (never `dd_effective_date`); accepted. A content change that kept `Last-Modified` would be missed; none known |
| Other validators unusable | LAR ETags are S3 multipart ETags, not content hashes; `If-None-Match` is ignored (full 200) | Change detection is `HEAD` plus `Last-Modified` equal to a held landing's `dd_as_at_date` |
| Snapshot vs dynamic rows | Different captures of the same filings with different filer sets and row counts ([Sizes](#sizes-and-row-counts)) | Both kept, separate partitions; never union them without filtering on `filename` |
| TS vs LAR row count | TS `sum(lar_count)` equals the LAR partition's row count for 2020-2025 in both products and for the 2019 snapshot. Exceptions: 2018 snapshot LAR 15,119,651 rows (562 fewer than its TS sum), 2018 dynamic LAR 15,140,471 (1,412 more), 2019 dynamic LAR 17,573,984 (21 more) (observed 2026-12-03; cause not checked) | Not checked in code |

Corrections CFPB has announced for these files, from the site's [change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md) (rendered at <https://ffiec.cfpb.gov/updates-notes>):

- 2025-08-14: `conforming_loan_limit` was incorrectly assigned in the 2024 Snapshot and Dynamic datasets; corrected and republished in place.
- 2021-07-01: unescaped commas in the city field of the 2020 Snapshot TS CSV fixed (the CSV variant, which we do not scrape).
- 2021-06-17: dynamic 2018+ links switched from raw text to `.zip`.

## Access

| Item | Value |
|---|---|
| Authentication | None. Anonymous `GET`/`HEAD`; no account, API key or token |
| Rate limiting | None documented. About 130 sequential HEADs produced no 429 and no rate-limit headers |
| User-Agent | No requirement documented or observed. We send `dd-scrape/<version>` plus the contact set in the environment variable `DD_SCRAPE_CONTACT` |
| Politeness | 0.25 s sleep before every request, one connection, sequential |
| Timeout and retries | 120 s timeout. Up to 5 retries with backoff on connection errors and 408/429/5xx, honouring `Retry-After`; the whole request is attempted up to 4 times when the body breaks mid-stream. No Range resume; 404 is never retried. A 401, a 403 or a 429 that outlasts its retries ends the run |
| robots.txt | `https://ffiec.cfpb.gov/robots.txt` allows everything; the file host has none (HTML 404) |
| Licence / terms | Unverified. No licence or terms-of-use statement for the data was found on the publication, FAQ or [CFPB HMDA](https://www.consumerfinance.gov/data-research/hmda/) pages. The frontend's [TERMS.md](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/TERMS.md) (public domain / CC0) covers the software only |

## Sizes and row counts

Zip bytes are HEAD `Content-Length`, member bytes come from the zip central directory, both observed 2026-11-09. Rows are TS `sum(lar_count)` of the same product and year; where the LAR row count differs, see [Quirks](#quirks). "Snapshot TS rows" is the number of snapshot filers.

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

- Dynamic TS filers in the lake: 5,735 (2018), 5,569, 4,527, 4,377, 4,484, 5,136, 4,928, 4,795 (2025) (observed 2026-12-03). Dynamic figures for 2023-2025 change weekly.
- Disk needed per file during a scrape: the spooled zip (up to 1.52 GB, 2021 snapshot) plus its `.gz` of the same size.

## Not collected

| What | Where it lives | Note |
|---|---|---|
| One Year dataset (LAR, TS) | `https://files.ffiec.cfpb.gov/static-data/one-year/<Y>/<Y>_public_<kind>_one_year_<pipe\|csv>.zip`, 2019-2024 | Same 99 columns, captured at least 12 months after the deadline ([static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq)) |
| Three Year dataset (LAR, TS) | `.../static-data/three-year/<Y>/<Y>_public_<kind>_three_year_<pipe\|csv>.zip`, 2017-2022 | The final dataset for a collection year (same FAQ) |
| CSV variants of the static products | Same paths with `_csv.zip` | Same columns and values as the pipe files; dynamic has no CSV variant |
| 2017 data | Snapshot `.../static-data/snapshot/2017/2017_public_lar_<txt\|csv>.zip`; dynamic `.../dynamic-data/2017/dynamic_lar_ultimate_2017.txt` | Different schema (45 fields, [2017 LAR fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields-v1)); names before 2018 are refused by our code |
| 2007-2017 historic LAR | `https://files.consumerfinance.gov/hmda-historic-loan-data/hmda_YYYY_nationwide_all-records_<codes\|labels>.zip`; index at <https://www.consumerfinance.gov/data-research/hmda/historic-data/> | Different host and schema |
| ARID2017-to-LEI crosswalk | `.../static-data/snapshot/2017/arid2017tolei/arid2017_to_lei_xref_<csv\|psv>.zip` | Bridges 2017 respondent ids to the LEI ([identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq)) |
| Reporter Panel | `.../static-data/snapshot/<Y>/<Y>_public_panel_pipe.zip`, 2018-2023 only (2024+ are 404) | Filer attributes (RSSD, parent, assets). Discontinued; the site points to the [Philadelphia Fed HMDA Lender File](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/home-mortgage-disclosure-act-lender-file) |
| MSA/MD description file | `.../static-data/snapshot/<Y>/<Y>_public_msamd_pipe.zip` | Code-to-name list, 5-10 KB |
| Modified LAR | Per institution: `https://ffiec.cfpb.gov/file/modifiedLar/year/<Y>/institution/<LEI>/<txt\|csv>[/header]` ([File Serving API](https://ffiec.cfpb.gov/documentation/api/file-serving/)); combined: `.../modified-lar/combined-mlar/<Y>/<Y>_combined_mlar[_header].zip` | Its own layout ([schema](https://ffiec.cfpb.gov/documentation/publications/modified-lar/modified-lar-schema)), no derived or tract columns; first released each year around the end of March |
| Disclosure and aggregate reports | `.../reports/disclosure/<Y>/<LEI>/<msaMd>/<report>.json`, `.../reports/aggregate/<Y>/<msaMd>/<report>.json`, `.../reports/national/<Y>/<report>.json` | Precomputed tables, not loan-level |
| Data Browser API | `https://ffiec.cfpb.gov/v2/data-browser-api/view/` ([docs](https://ffiec.cfpb.gov/documentation/api/data-browser/)) | No auth. Filtered CSVs are served uncompressed with hyphenated header names; unsuitable for bulk |
| APOR rate tables | `https://files.ffiec.cfpb.gov/apor/YieldTableFixed.txt`, `YieldTableAdjustable.txt`, `SurveyTable.csv` | Inputs to `rate_spread`, not part of the LAR |
| Quarterly filings of large institutions | Not published | The annual LAR covers the full year |
| Non-public LAR fields | Not published | Removed or coarsened under the CFPB disclosure policy ([knowledge base](../../knowledge-base/ffiec/hmda/public_file_modifications_and_sentinels.md)) |

Member names of these products are as irregular as the snapshot's. Every 2018+ LAR and TS file of all four national products has the same header row as the snapshot (md5 checked on Three Year 2018 and 2022 and One Year 2019 and 2024).

## Update frequency and revisions

| Aspect | Snapshot | Dynamic |
|---|---|---|
| Cadence | Annual, one new year per release | Weekly rebuild of the years still open for resubmission; a new year appears with the annual release |
| Reference period | Calendar year `activity_year`; filing is due March 1 of the following year ([12 CFR 1003.5(a)](https://www.consumerfinance.gov/rules-policy/regulations/1003/5/)), or the next Monday when that is a weekend ([filing FAQ](https://ffiec.cfpb.gov/documentation/faq/filing-faq)). `dd_effective_date` is that March 1 | Same |
| Data cut | "Typically one month after" the deadline ([static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq)). Actual cuts ([`snapshot-dataset.jsx`](https://github.com/cfpb/hmda-frontend/blob/master/src/data-publication/constants/snapshot-dataset.jsx)): 2018 Aug 7 2019; 2019 Apr 27 2020; 2020 May 3 2021; 2021 Apr 30 2022; 2022 May 1 2023; 2023 May 1 2024; 2024 May 19 2025; 2025 Jun 2 2026 | "Updated on Mondays with HMDA submissions received through the previous Sunday night" ([`DynamicDataset.jsx`](https://github.com/cfpb/hmda-frontend/blob/master/src/data-publication/reports/DynamicDataset.jsx)) |
| Release timing | Late June to mid July of the following year ([change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md)): 2019 data 2020-06-24; 2020 2021-06-17; 2021 2022-06-16; 2022 2023-06-29; 2023 2024-07-11; 2024 2025-06-24; 2025 2026-06-23. 2026 data is expected around late June 2027 (inference, unverified) | Observed `Last-Modified` of the 2023-2025 files: Sunday 2026-11-08, 10:00-12:00 GMT. Only one rebuild was observed; the weekly cadence is the publisher's statement |
| Are entries revised? | Not by design: a snapshot excludes later resubmissions and late filings. It can be regenerated in place to correct an error (FAQ), as on 2025-08-14 for 2024. The whole zip is replaced at the same URL, announced only in the change log | Yes. Resubmissions overwrite the filer's LAR ([filing FAQ](https://ffiec.cfpb.gov/documentation/faq/filing-faq)) and late filings are added until December 31 of year + 3 (`timedGuards` in [`prod-config.json`](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/common/constants/prod-config.json)). The whole zip is replaced each week; the lake keeps each weekly state scraped beside the current one, and none that was not |
| Years currently changing | None on a schedule | 2023, 2024, 2025. Frozen: 2018-2021 (`Last-Modified` 2025-10-29) and 2022 (2026-04-30) |
