# QCEW: Quarterly Census of Employment and Wages

Index: <https://www.bls.gov/cew/downloadable-data-files.htm> (HTML page linking every yearly zip; program home <https://www.bls.gov/cew/>, title files under <https://www.bls.gov/cew/classifications/>).

Raw lake tables: schema `duckdata.raw.bls.qcew`, seven tables declared by `incubator/V5__raw_bls_qcew.sql`:
`qtrly_singlefile`, `annual_singlefile`, `area_titles`, `industry_titles`, `ownership_titles`, `size_titles`, `agglevel_titles`.

QCEW is the BLS quarterly tabulation of establishments, monthly employment and wages from state unemployment-insurance records, by area, ownership and industry. We extract the NAICS-based yearly "singlefile" CSV zips from `data.bls.gov` (one quarterly and one annual file per year, 1990 onward: 37 + 36 files as of the 2026-08-28 release) plus five code-title CSVs from `www.bls.gov`. No account or key is needed. The whole set is about 11.0 GB zipped, 76.4 GB of CSV and 505 million rows, so it is opt-in (`dd-scrape bls fetch --db qcew`). All yearly files of a kind share one lake table partitioned by `filename`; a fetch replaces only that file's partition. QCEW is not available as a `time.series` flat-file database. Meaning of the measures, codes, disclosure flags and comparability breaks: [knowledge base](../../knowledge-base/bls/qcew/README.md). Producer overview: [BLS](README.md).

## Source location and discovery

| Item | Value |
|---|---|
| Data host | `data.bls.gov` (HTTPS, Akamai-fronted) |
| Data URL | `https://data.bls.gov/cew/data/files/<YYYY>/csv/<YYYY>_<qtrly\|annual>_singlefile.zip` |
| Index page | `https://www.bls.gov/cew/downloadable-data-files.htm` (HTML, not a directory listing) |
| Title host | `www.bls.gov` (HTTPS, Akamai-fronted, IIS origin) |
| Title URL base | `https://www.bls.gov/cew/classifications/` |
| BLS file guide | [QCEW data files guide](https://www.bls.gov/cew/about-data/data-files-guide.htm) |

There is no `https://download.bls.gov/pub/time.series/en/` directory (404; absent from the [`time.series` listing](https://download.bls.gov/pub/time.series/)), so the yearly zips are the only bulk source.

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

The five titles are hard-coded. The data files are discovered from one GET of the index page: only links of the exact shape `<YYYY>_<qtrly|annual>_singlefile.zip` are kept, so by-area, by-industry, by-size and SIC links never match. The page links quarterly files for 1990-2026 and annual files for 1990-2025. The directories under `/cew/data/files/` return 403, so the index page is the only discovery route. `dd-scrape bls discover --db qcew` lists the same names with size and `Last-Modified`.

Narrower fetches: name the files (`bls fetch qcew.2024_qtrly_singlefile`), or `--year 2025` (that year's data files, no titles), or `--quarter 2026-Q1` (the year's whole quarterly zip is downloaded, as BLS publishes nothing smaller, but only that quarter's rows are compared and landed, plus any quarter of the file the lake holds no row of at all).

Fetch logic per file (`_qcew.fetch` in `packages/dd_scrape/src/dd_scrape/bls/_qcew.py`):

1. Unless `--force`, one `HEAD`: if every quarter the partition holds (with `--quarter`, that quarter) holds rows of an upload stamped with the served `Last-Modified`, the latest upload or an older one, the file is `unchanged` and not downloaded. A file BLS rolls back to an upload the lake holds therefore lands nothing, and the newer upload stays current. A title or an annual file counts as one quarter.
2. Otherwise the file is downloaded and cached as `.cache/raw/bls/qcew/<run start>/<name>_<Last-Modified>.gz`, with a `filename` column appended.
3. In one DuckLake transaction the quarters of the upload the partition holds no rows of that upload for are inserted beside the uploads held (`--force`: every quarter of the upload, a second copy that readers then take; `--quarter`: that quarter and any quarter the partition holds no row of at all). Nothing is deleted, so a quarter BLS dropped from a newer upload stays readable from the older one. A quarter this run already landed from the same upload is left out, so `--year` and `--quarter` naming one file in one run land it once.
4. The file's row count must equal the count the lake reports written, else the transaction rolls back.

The lake must be migrated through V5 first; the sink never creates tables. A file that fails is logged and skipped, and the exit status is 1 if any failed.

## Lineage columns

Every row ends with the three lineage columns, in this order, none ever null:

| Column | Type | Value |
|---|---|---|
| `dd_effective_date` | `date` | When, according to BLS, the datapoint was meant to be available: the first day of the month its first release is scheduled in. Per row from (`year`, `qtr`): Q1 -> August 1 of `year`, Q2 -> December 1 of `year`, Q3 -> March 1 of `year + 1`, Q4 and the annual `A` -> June 1 of `year + 1` (2026 Q1 -> `2026-08-01`; 2025 Q4 and annual 2025 -> `2026-06-01`). Any other `qtr` fails the file. Nominal: no release calendar is kept, so a late release (2025 Q2 on 2025-12-19 still reads `2025-12-01`) or a revision never moves it. A title row has no period, so it is the UTC calendar date of its own `dd_as_at_date` |
| `dd_as_at_date` | `timestamptz` | When, according to BLS, the file was last modified: the `Last-Modified` of the `GET` that delivered it (for a yearly file, of the zip). One value per landing of a quarter; a partition can hold several uploads of each quarter, and readers take per (`filename`, `year`, `qtr`) the last `dd_sourced_at` holding the latest `dd_as_at_date` ([query](README.md#which-upload-is-current)). An upper bound on when a row last changed, not a per-row revision date: BLS re-stamps a whole file whatever changed in it |
| `dd_sourced_at` | `timestamptz` | When we started to fetch the batch: the start of the `dd-scrape` run that downloaded the row, whole UTC seconds (the run directory's stamp). A file skipped as `unchanged` gains no rows, so its current upload keeps the value of the run that downloaded it |

Nothing relates a data row's effective date to its as-at date: the zips are stamped a week before their release, and the files of closed years carry the stamp of their final release. The model shared by every dataset is in [ARCHITECTURE.md](../../dev/ARCHITECTURE.md).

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

How we read it: every column as text, stripped, then a strict cast; the header must equal the expected column list exactly. An empty `*disclosure_code` becomes `NULL`; `N` and `-` stay text. Nothing else is nulled: a blank or non-numeric measure fails the cast and rolls the file back. Suppressed cells arrive as `0` and stay `0`.

### Title CSVs

| File | Columns | Size (B) | Rows |
|---|---|---:|---:|
| `area-titles-csv.csv` | `area_fips`, `area_title` | 159,000 | 4,649 |
| `industry-titles.csv` | `industry_code`, `industry_title` | 164,248 | 2,678 |
| `ownership-titles-csv.csv` | `own_code`, `own_title` | 230 | 8 |
| `size-titles-csv.csv` | `size_code`, `size_title` | 421 | 10 |
| `agg-level-titles-csv.csv` | `agglvl_code`, `agglvl_title` | 2,750 | 56 |

Plain CSV, comma-delimited, header line, CRLF, RFC 4180 quoting where needed (`01001,"Autauga County, Alabama"`; `industry-titles.csv` quotes every field). Read the same way as the data files; all columns land as `varchar not null`, plus `filename` and the three lineage columns. At least one industry title carries a trailing space, removed by the strip.

## Quirks

Extraction quirks only. What a `0`, an `N` or a `-` means, by era, is in the knowledge base: [disclosure and suppression](../../knowledge-base/bls/qcew/methodology_and_comparability.md#disclosure-and-suppression).

- **Layout page name mismatch.** The BLS annual layout lists `annual_avg_estabs_count`; the real singlefile header is `annual_avg_estabs`. The by-area and by-industry files do use `*_estabs_count`.
- **The current year's quarterly zip grows in place.** Same URL; the member is renamed (`2026.q1-q1...` becomes `2026.q1-q2...`). We never depend on the member name.
- **The current year has no annual file** until its Q4 is published: `2026_annual_singlefile.zip` is 404 and is not linked on the index.
- **`Last-Modified` precedes the release date.** The 2025 and 2026 zips are stamped 2026-08-21 for the 2026-08-28 release.
- **A quarterly file is a rectangle.** Every key has a row in each quarter of the file (the 2025 file has 3,659,997 rows in each); a cell absent in a quarter is a `-` row.
- **The 1990-2000 files are about a quarter the size of later ones**: NAICS data reconstructed from SIC, with most suppressed cells absent ([data availability](https://www.bls.gov/cew/about-data/data-availability.htm)). The parse is unaffected.
- **The title files are one current list**, but they title every area and industry code of the 1990-2026 data (measured in the lake): a retired code keeps its last title.
- **Stale title copies exist** at `https://data.bls.gov/cew/doc/titles/<kind>/<kind>_titles.csv` (area dated 2024-09-06 with every row duplicated, industry 2022, the rest 2010). We do not use them.

## Access

No account, API key or cookie. Plain HTTPS GET.

| | `data.bls.gov/cew/data/` (zips) | `www.bls.gov/cew/` (index page, titles) |
|---|---|---|
| Generic User-Agent | 200 | 403 |
| User-Agent with contact | 200 | 200 |
| `Content-Length` | Yes | On `HEAD`; `GET` is chunked |
| `Last-Modified` | Yes | Yes |
| `ETag` | Per file | IIS style |
| `Range` | Honoured (206) | Not tested |
| `If-Modified-Since` | 304 on exact match | Not tested |
| Compression | None applied to zips | gzip honoured |
| Caching | `Cache-Control: max-age=604800` | - |
| Missing file | 404 | 404 |

Our client (`_common.SESSION`) sends `User-Agent: dd-scrape/<version> (<DD_SCRAPE_CONTACT>)`: `www.bls.gov` returns 403 without the contact. Files are fetched sequentially with a 1 s pause before every request; a 403 is never retried.

Policy:

- [BLS robot policy](https://www.bls.gov/bls/pss.htm): excessive automated retrieval is prohibited, robots making multiple requests per second or lacking owner contact information may be blocked. No numeric limit is published. Set `DD_SCRAPE_CONTACT` to the operator's address.
- [`data.bls.gov/robots.txt`](https://data.bls.gov/robots.txt) is `User-agent: *` / `Disallow: /`, although BLS itself links and documents these download URLs. [`www.bls.gov/robots.txt`](https://www.bls.gov/robots.txt) has no rule for `/cew` and no crawl delay.
- No terms of use or rate limits are stated on the download or Open Data pages.

## Sizes

- Total: 11.0 GB zipped (8.80 GB quarterly, 2.21 GB annual), 76.4 GB of CSV, 405,363,915 quarterly and 100,008,232 annual rows.
- Largest file: 2023 quarterly, 323,674,437 B zipped, 2,244,163,685 B of CSV. A zip is buffered whole in memory.
- Rows per yearly file: quarterly 3.7-4.0 million in 1990-2000 and 14.2-14.7 million in 2001-2025; annual 0.9-1.0 million and 3.1-3.7 million.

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
| LABSTAT `EN` series | [BLS API](https://www.bls.gov/developers/) only; the bulk `time.series/en/` files were frozen in 2019 and later removed | A small subset of QCEW (2001 on); API quotas (500 queries/day, 50 series/query with a key) rule out bulk use |

## Update frequency and revisions

| Aspect | Detail |
|---|---|
| Cadence | Quarterly. Four releases a year, each adding one quarter ([release calendar](https://www.bls.gov/cew/release-calendar.htm)) |
| Lag | About 5-6 months after the reference quarter |
| Recent releases | 2025 Q3: 2026-03-10. 2025 Q4: 2026-06-02. 2026 Q1: 2026-08-28. 2026 Q2 was scheduled for 2026-12-02 |
| Typical months | Q1 in late August or September, Q2 in December, Q3 in March, Q4 in June; 10:00 ET. Shifts happen (2025 Q2 slipped to 2025-12-19) |
| Annual averages | The annual file for year Y first appears with the Y Q4 release (about June of Y+1) and is finalised with the Y+1 Q1 release |
| Revision policy | Every quarter is revised at each later release until the next year's Q1 release: Q1 is published 5 times, Q2 4, Q3 3, Q4 2. After that the year is final and changes only for announced corrections ([revisions](https://www.bls.gov/cew/revisions/)) |
| Revision size | Establishment counts rarely move more than 1%, employment and wages more than 0.1%, national level ([revisions](https://www.bls.gov/cew/revisions/)) |
| How revisions ship | In place: the same zip URL is overwritten with a full new file and a new `Last-Modified`. No vintages are kept and no per-row revision marker exists |
| Files that change per release | The current year's quarterly zip always; the prior year's quarterly and annual zips at least until the Q1 release (all `2025_*` files were re-stamped 2026-08-21). Older years keep the stamp of their final release |
| Title files | No published schedule (area and industry titles last changed 2026-09-01, the other three 2021-08-13). Picked up by the same `Last-Modified` comparison |
| How our fetch picks them up | Rerun `dd-scrape bls fetch --db qcew` after each release. One `HEAD` per file finds those whose `Last-Modified` some held quarter holds no upload of; only those are downloaded and land beside the uploads held, so the revised values, with the new `dd_as_at_date` and `dd_sourced_at`, are current while `dd_effective_date` stays put. The index page is re-read every run, so a new year's files are picked up without a code change |
| History of revisions in the lake | Every upload fetched: `dd_as_at_date` identifies the upload a row came from, and a superseded quarter stays beside the current one. A release never fetched is not retained |
