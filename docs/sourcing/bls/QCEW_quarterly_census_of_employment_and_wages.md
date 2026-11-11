# QCEW: Quarterly Census of Employment and Wages

Index: <https://www.bls.gov/cew/downloadable-data-files.htm> (HTML page linking every yearly zip; program home <https://www.bls.gov/cew/>, title files under <https://www.bls.gov/cew/classifications/>).

Raw lake tables: schema `lake.raw.bls.qcew`, seven tables declared by `incubator/V5__raw_bls_qcew.sql`:
`qtrly_singlefile`, `annual_singlefile`, `area_titles`, `industry_titles`, `ownership_titles`, `size_titles`, `agglevel_titles`.

QCEW is the BLS quarterly tabulation of establishments, monthly employment and wages from state unemployment-insurance records, by area, ownership and industry. We extract the NAICS-based yearly "singlefile" CSV zips from `data.bls.gov` (one quarterly and one annual file per year, 1990 onward: 37 + 36 files as of 2026-11-09) plus five code-title CSVs from `www.bls.gov`. No account or key is needed. The whole set is about 11.0 GB zipped, 76.4 GB of CSV and roughly 509 million rows, so it is opt-in (`dd-scrape bls fetch --db qcew`). All yearly files of a kind share one lake table partitioned by `filename`; a fetch replaces only that file's partition. QCEW is not available as a `time.series` flat-file database. Meaning of the measures, codes, disclosure flags and comparability breaks: [knowledge base](../../knowledge-base/bls/qcew/README.md). Producer overview: [BLS](README.md).

## Source location and discovery

| Item | Value |
|---|---|
| Data host | `data.bls.gov` (HTTPS, Akamai-fronted) |
| Data URL | `https://data.bls.gov/cew/data/files/<YYYY>/csv/<YYYY>_<qtrly\|annual>_singlefile.zip` |
| Index page | `https://www.bls.gov/cew/downloadable-data-files.htm` (HTML, not a directory listing) |
| Title host | `www.bls.gov` (HTTPS, Akamai-fronted, IIS origin) |
| Title URL base | `https://www.bls.gov/cew/classifications/` |
| BLS file guide | [QCEW data files guide](https://www.bls.gov/cew/about-data/data-files-guide.htm) |

There is no `https://download.bls.gov/pub/time.series/en/` directory (404; absent from the [`time.series` listing](https://download.bls.gov/pub/time.series/)). The [last archived listing](https://web.archive.org/web/20221001013840/https://download.bls.gov/pub/time.series/en/) shows three zips frozen at 2019-10-15 (`en_meta.zip` 87,847 B, `en_series.zip` 418,933,239 B, `en_data.zip` 1,519,911,389 B; data through 2019 `M03`). Wayback holds 19 listing snapshots, 2019-11-15 to 2022-10-01, and none later. `EN` is not in [`overview.txt`](https://download.bls.gov/pub/time.series/overview.txt) either, but the Public Data API still serves `EN` series (`ENU0400010010` returned data through 2026 `M03` on 2026-11-07). The yearly zips are the only bulk source.

Files fetched by a bare `dd-scrape bls fetch --db qcew`, in this order (`_qcew.defaults` in `packages/dd_scrape/src/dd_scrape/bls/_qcew.py`):

| Our name | URL | Lake table |
|---|---|---|
| `qcew.area_titles` | `.../classifications/areas/area-titles-csv.csv` | `area_titles` |
| `qcew.industry_titles` | `.../classifications/industry/industry-titles.csv` | `industry_titles` |
| `qcew.ownership_titles` | `.../classifications/ownerships/ownership-titles-csv.csv` | `ownership_titles` |
| `qcew.size_titles` | `.../classifications/size/size-titles-csv.csv` | `size_titles` |
| `qcew.agglevel_titles` | `.../classifications/aggregation/agg-level-titles-csv.csv` | `agglevel_titles` |
| `qcew.<YYYY>_annual_singlefile` | `https://data.bls.gov/cew/data/files/<YYYY>/csv/<YYYY>_annual_singlefile.zip` | `annual_singlefile` |
| `qcew.<YYYY>_qtrly_singlefile` | `https://data.bls.gov/cew/data/files/<YYYY>/csv/<YYYY>_qtrly_singlefile.zip` | `qtrly_singlefile` |

The five titles are hard-coded. The data files are discovered: one GET of the index page, every `href="..."` is named `qcew.<last path segment without .zip>`, and a name is kept only if it has the shape `qcew.<4 ASCII digits>_<qtrly|annual>_singlefile` and the URL rebuilt from it equals the href exactly. By-area, by-industry, by-size, SIC and redesigned links therefore never match. Data files are fetched in name order: years ascending, each year's annual before its quarterly. Verified 2026-11-09: the page links quarterly files for 1990-2026 and annual files for 1990-2025. The directories under `/cew/data/files/` return 403, so the index page is the only discovery route.

`dd-scrape bls discover --db qcew` lists the same names with size and `Last-Modified` from one `HEAD` each (`Accept-Encoding: identity`); the five titles are kind `table`, the yearly files `data`. If a `HEAD` carries no `Content-Length`, the body is fetched once and counted.

Narrower fetches:

| Invocation | Files |
|---|---|
| `bls fetch qcew.2024_qtrly_singlefile ...` | The named files. Names are validated before any request |
| `bls fetch --year 2025` | That year's data files linked on the index (annual, then quarterly); no titles. Error if the page links none |
| `bls fetch --quarter 2026-Q1` | The year's whole quarterly zip is downloaded (BLS publishes nothing smaller), but only rows with that `qtr` are compared, deleted and replaced; quarters of the file the partition holds no row of are inserted with it. Error if the file holds no rows of the quarter |

`--year` and `--quarter` cannot be combined with names.

Fetch logic per file (`_qcew.fetch`):

1. Unless `--force`: read `min` and `max` of `dd_as_at_date` over the file's `filename` partition (or its quarter). If they are one value, send one `HEAD` and compare `Last-Modified` for equality. Equal -> `unchanged`, no download. A partition never sunk, or holding rows from two uploads (after a `--quarter` fetch), is always downloaded. One value means the partition is that upload whole: every sink leaves the partition holding every quarter of the file it read. Equality rather than "newer" means a rolled-back file is fetched again.
2. Otherwise `GET` the file. A zip is buffered whole in memory (largest: 323,674,437 B), must contain exactly one member (else `ValueError`), and the member is streamed out CRC-checked in 1 MiB chunks. Title CSVs are streamed directly.
3. A trailing column is appended to every line: `,"filename"` on the header, `,"<our name>"` on every other line, before the line terminator. Blank lines are dropped. The result is written to `.cache/raw/bls/qcew/<run start, YYYYmmddTHHMMSSZ>/<name>_<Last-Modified stamp>.gz` (gzip level 1), for example `.cache/raw/bls/qcew/20261111T180010Z/qcew.2026_qtrly_singlefile_20260821T153622Z.gz`. The cache mirrors the lake path it feeds; the directory stamp is `dd_sourced_at` and the file stamp `dd_as_at_date`. The run directory is lineage only: nothing reads an earlier run.
4. In one DuckLake transaction: `delete from <table> where filename = ? [and qtr = ?]`, then `insert ... by name` (with `--quarter`: that quarter's rows, plus the rows of every quarter of the file the partition held none of, so a quarter fetched into an empty partition sinks the whole file). The file's row count is taken independently and must equal the count the lake reports written, else the transaction rolls back.

Every row ends with the three lineage columns, in this order, none ever null:

| Column | Type | Value |
|---|---|---|
| `dd_effective_date` | `date` | When, according to BLS, the datapoint was meant to be available: the first day of the month its first release is scheduled in (the reference period plus the lag in [Update frequency and revisions](#update-frequency-and-revisions)). Per row from (`year`, `qtr`) in the data tables. Nominal: a late release or a revision never moves it. A title row has no period, so it is the UTC calendar date of its own `dd_as_at_date` |
| `dd_as_at_date` | `timestamptz` | When, according to BLS, the file was last modified: the `Last-Modified` of the `GET` that delivered it (for a yearly file, of the zip). One value per file, or per quarter after a `--quarter` fetch. An upper bound on when a row last changed, not a per-row revision date: BLS re-stamps a whole file whatever changed in it |
| `dd_sourced_at` | `timestamptz` | When we started to fetch the batch: the start of the `dd-scrape` run that downloaded the row, whole UTC seconds (the run directory's stamp). A file skipped as `unchanged` keeps the value of the run that downloaded it |

| Table | `dd_effective_date` | Example | Example `dd_as_at_date` |
|---|---|---|---|
| `qtrly_singlefile` | Per row: Q1 -> August of `year`, Q2 -> December of `year`, Q3 -> March of `year + 1`, Q4 -> June of `year + 1` | (2026, `1`) -> `2026-08-01`; (2025, `4`) -> `2026-06-01` | `2026-08-21 15:36:22+00` (2026 file) |
| `annual_singlefile` | Per row: June of `year + 1` (the annual file first appears with the Q4 release) | 2025 -> `2026-06-01` | `2026-08-21 13:12:50+00` (2025 file) |
| `area_titles`, `industry_titles` | UTC date of `dd_as_at_date` | `2026-09-01` | `2026-09-01 16:54:14+00` |
| `ownership_titles`, `size_titles`, `agglevel_titles` | UTC date of `dd_as_at_date` | `2021-08-13` | `2021-08-13 18:01+00` |

The period mapping is strict: a `qtr` other than `1`-`4` in a quarterly file or `A` in an annual file raises, and a null `year` or `qtr` gives a null date that the `not null` constraint rejects, rolling the file back. Nothing relates a data row's effective date to its as-at date: the zips are stamped a week before their release, and the files of closed years carry the stamp of their final release. On every row `dd_as_at_date <= dd_sourced_at`.

The lake must be migrated through V5 (`incubator/V5__raw_bls_qcew.sql`) first; the sink never creates tables. A file that fails (HTTP error, bad header, corrupt zip, cast failure) is logged and skipped; the exit status is 1 if any failed.

## Format

### Yearly data zips

| Property | Value |
|---|---|
| Container | Zip, deflate, one member, no zip64, no data descriptor. Member names: `2025.q1-q4.singlefile.csv`, `2026.q1-q1.singlefile.csv`, `2025.annual.singlefile.csv` |
| Delimiter | Comma |
| Header | One header line. Identical across years (checked 1990, 2001, 2010, 2026 quarterly; 1990, 2025 annual) |
| Line ending | CRLF |
| Encoding | ASCII, no BOM |
| Quoting | The 10 code columns (`area_fips`, `own_code`, `industry_code`, `agglvl_code`, `size_code`, `year`, `qtr` and the three `*disclosure_code`) are always double-quoted, even when numeric (`"01000"`, `"2026"`, `"1"`). Measures are bare numbers |
| Padding | None |
| Decimals | `lq_*` two decimals, `oty_*_pct_chg` one decimal (may be negative); everything else integer |
| Empty cells | Only the three `*disclosure_code` columns (`""` = disclosed). No measure is ever blank |
| Row order | Sorted by `area_fips`; no duplicate key within a file |

BLS does not document delimiter, quoting or encoding; the table is observed. Column definitions: [quarterly layout](https://www.bls.gov/cew/about-data/downloadable-file-layouts/quarterly/naics-based-quarterly-layout.htm), [annual layout](https://www.bls.gov/cew/about-data/downloadable-file-layouts/annual/naics-based-annual-layout.htm). The singlefiles omit the layouts' five `*_title` fields.

Columns and types as landed (`QCEW_QTRLY_SCHEMA`, `QCEW_ANNUAL_SCHEMA`; the V5 migration declares the same):

| Block | Quarterly (42 BLS columns) | Annual (38 BLS columns) | Lake type |
|---|---|---|---|
| Key | `area_fips`, `own_code`, `industry_code`, `agglvl_code`, `size_code`, `qtr` | same; `qtr` is always `A` | `varchar not null` |
| Key | `year` | same | `smallint not null` |
| Flag | `disclosure_code` | same | `varchar`, nullable |
| Measures | `qtrly_estabs`, `month1_emplvl`, `month2_emplvl`, `month3_emplvl`, `total_qtrly_wages`, `taxable_qtrly_wages`, `qtrly_contributions`, `avg_wkly_wage` | `annual_avg_estabs`, `annual_avg_emplvl`, `total_annual_wages`, `taxable_annual_wages`, `annual_contributions`, `annual_avg_wkly_wage`, `avg_annual_pay` | `bigint not null` |
| Flag | `lq_disclosure_code` | same | `varchar`, nullable |
| Location quotients | `lq_<measure>` for each measure (8) | `lq_<measure>` (7) | `double not null` |
| Flag | `oty_disclosure_code` | same | `varchar`, nullable |
| Over-the-year | `oty_<measure>_chg`, `oty_<measure>_pct_chg`, interleaved per measure (16) | same (14) | `bigint not null`, `double not null` |
| Added by us | `filename` | same | `varchar not null` |
| Added by us | `dd_effective_date` | same | `date not null` |
| Added by us | `dd_as_at_date`, `dd_sourced_at` | same | `timestamptz not null` |

Row key: (`area_fips`, `own_code`, `industry_code`, `agglvl_code`, `size_code`, `year`, `qtr`). There is no series id. Codes stay text because of leading zeros (`01000`), letters (`C1018`, `US000`) and hyphenated sectors (`31-33`). `size_code` is always `0` in the singlefiles. DuckLake supports no primary-key, unique or check constraints, so none is declared.

How we read it: `polars.scan_csv(separator=",", infer_schema=False, empty_string_is_null=False)` with the default `"` quote character, header names stripped, every value stripped, then a strict cast. The header must equal the expected column list exactly. An empty string in one of the three `*disclosure_code` columns becomes `NULL`; `N` and `-` stay text. Nothing else is nulled: a blank or non-numeric measure fails the cast and rolls the file back. Suppressed cells arrive as `0` and stay `0`.

### Title CSVs

| File | Columns | Size (B) | Rows |
|---|---|---:|---:|
| `area-titles-csv.csv` | `area_fips`, `area_title` | 159,000 | 4,649 |
| `industry-titles.csv` | `industry_code`, `industry_title` | 164,248 | 2,677 |
| `ownership-titles-csv.csv` | `own_code`, `own_title` | 230 | 8 |
| `size-titles-csv.csv` | `size_code`, `size_title` | 421 | 10 |
| `agg-level-titles-csv.csv` | `agglvl_code`, `agglvl_title` | 2,750 | 56 |

Plain CSV, comma-delimited, header line, CRLF, RFC 4180 quoting where needed (`01001,"Autauga County, Alabama"`; `industry-titles.csv` quotes every field). Read the same way as the data files; all columns land as `varchar not null`, plus `filename` and the three lineage columns. At least one industry title carries a trailing space, removed by the strip. All five files were pure ASCII with CRLF line endings, and sizes and row counts were as above, when re-fetched on 2026-11-09.

## Quirks

- **Suppressed cells are zeros, not blanks.** A row with `disclosure_code = N` has every employment, wage and contribution measure written as `0`; from 2004 the establishment count is still published ([Q&A](https://www.bls.gov/cew/questions-and-answers.htm)). In the 2026 Q1 file 1,733,950 of 3,050,251 rows (57%) are `N`. The `lq_` and `oty_` blocks have their own flags and are likewise `0` when `N`.
- **`-` is a second disclosure value.** `disclosure_code = "-"` marks a cell that does not exist for the period; all measures are `0`. Profiled 2026-11-09 in `2025_qtrly_singlefile`: 1,316,380 of 14,639,988 rows are `-`, 7,743,705 `N`, 5,579,903 blank. None were found in the 2025 annual or 2026 Q1 files. Other years were not profiled (unverified).
- **Rows exist for all quarters of a key.** The 2025 quarterly file has exactly 3,659,997 rows in each quarter; a key absent in a quarter is carried as a `-` row.
- **MSA industry detail ends in 2025.** Rows at `agglvl_code` 41-48 are all `-` for 2025 Q3 and Q4 and absent from the 2026 file ([notice](https://www.bls.gov/cew/notices/2025/change-in-the-presentation-of-metropolitan-statistical-area-data-in-qcew.htm)), so row counts per quarter drop from 2026.
- **Earlier years suppress differently.** In 1990-2000 most suppressed cells are absent rather than flagged ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)); the parse is unaffected. Details by era are in the knowledge base.
- **1990-2000 NAICS data are reconstructed from SIC**, and those files are much smaller than later ones ([data availability](https://www.bls.gov/cew/about-data/data-availability.htm)). The reason for the further size jump between 2001 and 2002 is unverified.
- **Layout page name mismatch.** The BLS annual layout lists `annual_avg_estabs_count`; the real singlefile header is `annual_avg_estabs`. The by-area and by-industry files do use `*_estabs_count`.
- **The current year's quarterly zip grows in place.** Same URL; the member is renamed (`2026.q1-q1...` becomes `2026.q1-q2...`). We never depend on the member name.
- **The current year has no annual file** until its Q4 is published: `2026_annual_singlefile.zip` is 404 and is not linked on the index.
- **`Last-Modified` precedes the release date.** The 2025 and 2026 zips are stamped 2026-08-21 for the 2026-08-28 release, so `dd_as_at_date` is a week earlier than the release it belongs to.
- **Title files are current vintage only.** Codes used in older years (pre-2024 Connecticut counties, earlier MSA delineations, retired NAICS codes) may have no row in the title tables. See the [knowledge base](../../knowledge-base/bls/qcew/README.md).
- **Stale title copies exist** at `https://data.bls.gov/cew/doc/titles/<kind>/<kind>_titles.csv` (area dated 2024-09-06 with every row duplicated, industry 2022, the rest 2010). We do not use them.
- **Two hosts, two behaviours.** See Access.

## Access

No account, API key or cookie. Plain HTTPS GET.

| | `data.bls.gov/cew/data/` (zips) | `www.bls.gov/cew/` (index page, titles) |
|---|---|---|
| Generic User-Agent | 200 | 403 |
| User-Agent with contact | 200 | 200 |
| `Content-Length` | Yes | On `HEAD` (verified for `agg-level-titles-csv.csv` 2026-11-09, though the code tolerates its absence); `GET` is chunked |
| `Last-Modified` | Yes | Yes |
| `ETag` | Per file | IIS style |
| `Range` | Honoured (206) | Not tested |
| `If-Modified-Since` | 304 on exact match | Not tested |
| Compression | None applied to zips | gzip honoured |
| Caching | `Cache-Control: max-age=604800` | - |
| Missing file | 404 | 404 |

What our client sends (`_common.SESSION`): `User-Agent: dd-scrape/<version> (<DD_SCRAPE_CONTACT>)`, one keep-alive session, files fetched sequentially, a 1 s pause before every request, 120 s timeout. urllib3 retries up to 5 times with exponential back-off (factor 2, cap 120 s, honouring `Retry-After`) on connection failures and 408/429/500/502/503/504. A body that breaks mid-stream is retried up to 4 times with jittered back-off. A 403 is never retried, and a 429 or 5xx that outlasts the urllib3 retries is not retried again. We send no conditional requests; change detection is the `HEAD` comparison above.

Policy:

- [BLS robot policy](https://www.bls.gov/bls/pss.htm): excessive automated retrieval is prohibited, robots making multiple requests per second or lacking owner contact information may be blocked. No numeric limit is published. Set `DD_SCRAPE_CONTACT` to the operator's address.
- [`data.bls.gov/robots.txt`](https://data.bls.gov/robots.txt) is `User-agent: *` / `Disallow: /`, although BLS itself links and documents these download URLs. [`www.bls.gov/robots.txt`](https://www.bls.gov/robots.txt) has no rule for `/cew` and no crawl delay.
- No terms of use or rate limits are stated on the download or Open Data pages.

## Sizes

Verified by `HEAD` and zip directory; row counts marked ~ are estimates from bytes per row (about 152 B quarterly, 142 B annual).

| Year | Quarterly zip (B) | Quarterly CSV (B) | Quarterly rows | Annual zip (B) | Annual CSV (B) | Annual rows |
|---|---:|---:|---:|---:|---:|---:|
| 1990 | 72,252,163 | 560,106,766 | ~3.69 M | 18,206,895 | 132,889,716 | 930,835 |
| 1991-2000 | 121.6-133.8 M | 665.9-720.0 M | ~4.4-4.7 M | 30.2-32.1 M | 158.6-169.3 M | ~1.11-1.19 M |
| 2001 | 167,784,527 | 1,920,170,128 | ~12.6 M | 42,602,901 | 451,688,144 | ~3.17 M |
| 2002-2024 | 271.8-323.7 M | 2.138-2.244 G | ~14.1-14.8 M | 68.5-82.9 M | 504.5-531.7 M | ~3.5-3.7 M |
| 2025 | 286,989,289 | 2,199,294,955 | 14,639,988 | 62,799,396 | 439,538,562 | 3,089,813 |
| 2026 (Q1 only) | 68,947,328 | 469,045,366 | 3,050,251 | - | - | - |
| Total | 8,798,082,105 | 61,965,695,115 | ~408 M | 2,205,878,693 | 14,454,764,140 | ~101 M |

Largest file: 2023 quarterly, 323,674,437 B zipped, 2,244,163,685 B of CSV. `Last-Modified` as of 2026-11-09: 1990-2012 April-May 2015; 2013-2016 2018-06-01; 2017 2018-08-28; 2018 2019-09-06; 2019 2020-08-25; 2020 2021-08-19; 2021 2022-09-01; 2022 2023-08-31; 2023 2024-08-29; 2024 2025-09-02; 2025 and 2026 2026-08-21.

## Not collected

| Product | Where | Why not |
|---|---|---|
| `<YYYY>_<qtrly\|annual>_by_area.zip`, `..._by_industry.zip` | Same directory as the singlefiles | Same rows as the singlefile, split into thousands of CSVs, with five title columns and `*_estabs_count` names |
| `<YYYY>_q1_by_size.zip` (establishment size classes; Q1, private only) | Same directory | Not in the singlefile (`size_code` 1-9). 37 zips, about 62 MB. Out of scope |
| `<YYYY>_<qtrly\|annual>_naics10_totals.zip`, 1975-1989 | Same directory | All-industry totals only |
| SIC-based files, 1975-2000 | `.../files/<YYYY>/sic/csv/`, `.../sic/ewb/` | Discontinued classification |
| `<YYYY>_all_enb.zip` (fixed-width), `<YYYY>_all_county_high_level.zip` (XLSX) | `.../files/<YYYY>/enb/`, `.../xls/` | Other renderings of the same data |
| [Open Data CSV slices](https://www.bls.gov/cew/additional-resources/open-data/csv-data-slices.htm) | `https://data.bls.gov/cew/data/api/<year>/<1-4\|a>/<area\|industry\|size>/<code>.csv` | Subsets of the singlefile; documented for the most recent five years only |
| Release-day `curr_yr_*` / `prior_yr_*` zips and summary CSVs | [Supplemental files](https://www.bls.gov/web/cewqtr.supp.toc.htm), `https://www.bls.gov/web/cewqtr/` | Same bytes as the two newest yearly zips (sizes match) |
| [Revisions CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv) (national and state vintages, 2017 on) | `www.bls.gov/cew/revisions/` | Not yet collected; the only public record of superseded values |
| Datatype titles, county-MSA-CSA crosswalk, NAICS hierarchy crosswalk, old area titles | [Classifications](https://www.bls.gov/cew/classifications/) | Not yet collected |
| LABSTAT `EN` series | [BLS API](https://www.bls.gov/developers/) only | A small subset of QCEW (2001 on); API quotas (500 queries/day, 50 series/query with a key) rule out bulk use |

## Update frequency and revisions

| Aspect | Detail |
|---|---|
| Cadence | Quarterly. Four releases a year, each adding one quarter ([release calendar](https://www.bls.gov/cew/release-calendar.htm)) |
| Lag | About 5-6 months after the reference quarter |
| Recent and next releases | 2025 Q3: 2026-03-10. 2025 Q4: 2026-06-02. 2026 Q1: 2026-08-28. 2026 Q2: scheduled 2026-12-02. 2026 Q3 and Q4: 2027, dates not set |
| Typical months | Q1 in late August or September, Q2 in December, Q3 in March, Q4 in June; 10:00 ET. Shifts happen (2025 Q2 slipped to 2025-12-19) |
| Annual averages | The annual file for year Y first appears with the Y Q4 release (about June of Y+1) and is finalised with the Y+1 Q1 release |
| `dd_effective_date` rule | The two rows above, at month precision, as one constant rule: Q1 -> August 1 of year Y, Q2 -> December 1 of Y, Q3 -> March 1 of Y+1, Q4 and the annual file -> June 1 of Y+1. No release calendar is scraped or hand-kept, so slips (2025 Q2 on 2025-12-19 still reads `2025-12-01`; a Q1 released in September still reads August) and earlier schedules are deliberately ignored: the value is nominal, not historical |
| Revision policy | Every quarter is revised at each later release until the next year's Q1 release: Q1 is published 5 times, Q2 4, Q3 3, Q4 2. After that the year is final and changes only for announced corrections ([revisions](https://www.bls.gov/cew/revisions/)) |
| Revision size | Establishment counts rarely move more than 1%, employment and wages more than 0.1%, national level ([revisions](https://www.bls.gov/cew/revisions/)) |
| How revisions ship | In place: the same zip URL is overwritten with a full new file and a new `Last-Modified`. No vintages are kept and no per-row revision marker exists |
| Files that change per release | The current year's quarterly zip always; the prior year's quarterly and annual zips at least until the Q1 release (all `2025_*` files were re-stamped 2026-08-21). Older years keep the stamp of their final release (see Sizes) |
| Title files | No published schedule. Area and industry titles are dated 2026-09-01, aggregation-level titles 2021-08-13. Picked up by the same `Last-Modified` comparison |
| How our fetch picks them up | Rerun `dd-scrape bls fetch --db qcew` after each release. One `HEAD` per file (78 today) finds the files whose `Last-Modified` differs from the lake's `dd_as_at_date`; only those are downloaded and their `filename` partitions replaced whole, so revised values overwrite the earlier ones and take the new `dd_as_at_date` and `dd_sourced_at`, while `dd_effective_date` stays put. The index page is re-read every run, so a new year's files are picked up without a code change |
| History of revisions in the lake | None. `dd_as_at_date` identifies the upload a row came from; superseded values are not retained |
