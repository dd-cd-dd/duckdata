# QCEW program: scouting notes

Quarterly Census of Employment and Wages (QCEW, formerly ES-202) tabulates establishments, monthly employment and
quarterly wages from state unemployment-insurance (UI) tax records (QCR) plus federal RFEW/UCFE reports.
Sources: <https://www.bls.gov/cew/>, <https://www.bls.gov/cew/overview.htm>, <https://www.bls.gov/help/hlpforma.htm#EN>,
<https://www.bls.gov/cew/downloadable-data-files.htm>, <https://www.bls.gov/cew/additional-resources/open-data/csv-data-slices.htm>,
<https://www.bls.gov/cew/about-data/data-availability.htm>, <https://www.bls.gov/cew/questions-and-answers.htm>,
<https://www.bls.gov/cew/release-calendar.htm>. Observed **2026-11-07**.

> **Headline: there is no `time.series/en/` directory.** `https://download.bls.gov/pub/time.series/en/` and `en/en.txt`
> return **404**; `time.series/` lists 69 databases and no `en`; `overview.txt` does not list EN. (`about-data/data-files.htm`
> is also 404; the live page is `downloadable-data-files.htm`.) The `EN` series still exists in LABSTAT, but only behind the
> API / DataFinder, 2001 forward, and is a high-level subset (see below). **All QCEW raw data = the CSV zips on data.bls.gov.**

## What it measures

| Item | Detail |
|---|---|
| Coverage | > 95% of US jobs: UI-covered private + state/local gov + UCFE federal. 50 states, DC, PR, VI (53 entities). Not estimates (a census; some imputation/proration) |
| Excluded | Proprietors, unincorporated self-employed, unpaid family, some farm/domestic, railroad (RRUI), armed forces, elected officials, some national-security agencies |
| Measures | Establishments (quarterly), employment (monthly: pay period incl. the 12th), total wages (quarterly, paid in quarter, incl. bonuses/stock options/tips), taxable wages, UI contributions, avg weekly wage; annual: avg estabs, avg employment, total wages, avg weekly wage, avg annual pay |
| Derived columns | Location quotients (`lq_*`, vs US) and over-the-year changes (`oty_*_chg`, `oty_*_pct_chg`) ship on every row |
| Industry | NAICS (1990+; 1990-2000 reconstructed from SIC; 1975-1989 totals only). Codes: `10` total, `101`/`102` domains, `10xx` supersectors, sectors (`31-33`, `44-45`, `48-49` with hyphens), 3-6 digit NAICS. SIC files 1975-2000 separately |
| Cadence / lag | Quarterly, ~5-6 months after quarter end. Q1 2026 released Fri 2026-08-28 (files `Last-Modified` 2026-08-21); Q2 2026 due Wed 2026-12-02. Since Q4 2024 the news release and full data update are the same day |
| Revisions | Each year's quarters (and Q4's preliminary annual averages) are **preliminary** until the next year's Q1 release, which finalises the whole prior year (observed: `2025_*` files all re-stamped 2026-08-21). News-release tables are never revised. No separate benchmark; QCEW *is* the benchmark for CES and OEWS |
| Annual bulletin | Employment and Wages, Annual Averages, ~8 months after year end |

## Dimensions (code lists: HTML pages plus title CSVs, see engine-fit table)

| Dimension | Codes | Source |
|---|---|---|
| `area_fips` (5 chars) | `US000`, state `SS000`, county `SSCCC`, MSA `Cxxxx`, CSA `CSxxx`, MicroSA, `USCMS`/`USMSA`/`USNMS`; 4,451 areas in 2026 Q1 (4,343 in 1990) | <https://www.bls.gov/cew/classifications/areas/qcew-area-titles.htm> |
| `own_code` | 0 total, 1 federal, 2 state, 3 local, 4 international gov, 5 private, 8 total gov, 9 total UI (excl. federal) | <https://www.bls.gov/cew/classifications/ownerships/ownership-titles.htm> |
| `size_code` | 0 all; 1 <5, 2 5-9, 3 10-19, 4 20-49, 5 50-99, 6 100-249, 7 250-499, 8 500-999, 9 1000+. **Q1 only, private only, national + state only** | <https://www.bls.gov/cew/classifications/size/size-titles.htm> |
| `agglvl_code` (2 chars) | 10-18 national total..NAICS6 by own; 21-28 national by size; 30 CSA; 40-48 MSA (41+ private only); 50-58 state; 61-64 state by size; 70-78 county; 80 MicroSA; 91-96 special totals. 36 levels in 2026 Q1 singlefile, 44 in 1990, 12 in the by_size file | <https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm> |
| MSA change | From Q2 2025 MSA data are **totals only** (no MSA industry detail) | overview.htm |
| `industry_code` (<= 6 chars) | 2,159 distinct in 2026 Q1 | <https://www.bls.gov/cew/classifications/industry/industry-titles.htm> |

## Disclosure suppression (as it appears in the CSVs)

| Era | Representation (from Q&A #13 and verified on files) |
|---|---|
| 2004+ (verified 2025 annual, 2026 Q1) | Row present, `disclosure_code = "N"`, every employment/wage field **zero-filled** (`0`), **establishment count still published**. 2026 Q1: 1,733,950 of 3,050,251 rows (57%) are `N`; all have nonzero estabs, zero emp |
| 2001-2003 | `N` row, all items zero-filled |
| 1990-2000 | Most suppressed cells simply absent; 1990 annual has no `N` at all |
| LQ / OTY | Separate `lq_disclosure_code` / `oty_disclosure_code` = `N`, values set to 0 |
| Dash `-` | Q&A says "-" marks a non-existent cell in some products; **0 dash cells** in 1990/2025 annual or 2026 Q1 CSVs |

So the engine's `NULL_TOKENS` (`value: '-'`) does not apply; a suppressed cell is a real `0`. Unsuppressed disclosure_code is the
quoted empty string `""` (polars reads it as `""`, not null). No null cells anywhere in the three profiled files.

## EN series_id (hlpforma) and what LABSTAT EN actually holds

`ENU04013105111150`: 1-2 `EN` prefix, 3 seasonal (`U`), 4-8 area (`04013`), 9 datatype, 10 size, 11 ownership, 12-17 industry.
Datatypes: 0 filler, 1 all employees, 2 establishments, 3 total wages (thousands), 4 avg weekly wage, 5 avg annual pay, 6 archaic.
The industry part is **variable length** (`ENU0401310510` is industry `10`), so the id is not fixed-width.

LABSTAT EN probes (BLS API v2, 2025-2026, 4 requests; data-availability page says LABSTAT starts 2001):

| Series | Level | Result |
|---|---|---|
| `ENUUS000105722511` | national, private, NAICS 722511 | data (2026 M03 = 5,242,690) |
| `ENU04000105722` / `ENU0400010572` | Arizona, private, NAICS 722 / sector 72 | data |
| `ENU04000105722511` | Arizona, private, NAICS 722511 | **no data** |
| `ENU040131051026` / `ENU04013105102` | Maricopa county, private, supersector 1026 / domain 102 | data |
| `ENU0401310572`, `...5722`, `...57225`, `ENU04013105722511` | Maricopa, sector 72 / 722 / 7225 / 722511 | **no data** (the CSV has 04013/5/722511, agglvl 78, 77,438 jobs) |
| `ENU04013105111150` (hlpforma example) | Maricopa NAICS 111150 | no data |

So EN is a **subset** (national detail, state to ~NAICS 3, county to supersector, 2001+), unreachable in bulk, and
monthly/quarterly values as separate series rather than rows. It does not carry every county x NAICS-6 x ownership cell.

## The three bulk routes

| Route | Coverage | Format | Size | Fit with the engine |
|---|---|---|---|---|
| time.series `en` flat files | none | - | - | **Gone (404).** |
| LABSTAT EN via API v2 | 2001+, subset (above) | JSON, 50 series x 20 yrs per call, 500 calls/day with key | n/a | No: no series list, per-series calls, subset. |
| **Downloadable CSV zips** `https://data.bls.gov/cew/data/files/<y>/csv/<y>_<kind>.zip` | Everything published: 1990-2026 Q1 NAICS (1975-1989 totals), all areas x NAICS x own x agglvl | One CSV per zip, header, CRLF, strings quoted, numbers bare, no padding | see next table | Best fit: one table per file kind, unioned over years (see below). |
| Open-data API slices `https://data.bls.gov/cew/data/api/<y>/<q\|a>/<area\|industry\|size>/<code>.csv` | **2021+ documented** (2014 observed live, 2013 404) | Same 42/38-col CSV per slice | US000 2026 Q1 = 915 KB, 4,485 rows | No: thousands of slices per quarter, duplicates the zips. |
| ENB/END legacy flat files `<y>/enb/<y>_all_enb.zip` | 1990-2026 | fixed-width | 2025: 134 MB | No: same content as CSVs, harder to parse. |
| `by_area` / `by_industry` zips | 1990-2026 | zip of thousands of CSVs (names with spaces), plus title columns | 2025 qtrly: 395 / 461 MB | No: same rows as singlefile, split. |

### CSV zips on data.bls.gov (HEAD 2026-11-07)

| Kind | Years | Zips | Total zipped | Example | Columns |
|---|---|---:|---:|---|---|
| `<y>_qtrly_singlefile.zip` | 1990-2026 | 37 | **8.80 GB** | 2026: 68.9 MB zip -> `2026.q1-q1.singlefile.csv` 469 MB, 3,050,251 rows; 2025: 287 MB zip | 42 |
| `<y>_annual_singlefile.zip` | 1990-2025 | 36 | **2.21 GB** | 2025: 62.8 MB -> 440 MB, 3,089,813 rows; 1990: 18.2 MB -> 133 MB, 930,835 rows | 38 (identical header 1990 vs 2025) |
| `<y>_q1_by_size.zip` | 1990-2026 | 37 | 61.8 MB | 2026: 1.47 MB -> 11.3 MB, 31,622 rows, agglvl 21-28/61-64 | 47 (adds 5 `*_title` cols) |
| `<y>_{qtrly,annual}_naics10_totals.zip` | 1975-1989 | 15+15 | ~1 MB each | 1975 qtrly 1.26 MB | totals by ownership only |
| `sic/csv/sic_<y>_*` | 1975-2000 | 26 per kind | not measured | | SIC-based, separate history |

Rough volume: ~6.8x zip ratio, so ~60 GB of CSV and on the order of 350-400 M quarterly rows + ~100 M annual rows.
The current-year quarterly zip grows in place (inner file `2026.q1-q1...` becomes `q1-q2...`).

Quarterly columns: `area_fips, own_code, industry_code, agglvl_code, size_code, year, qtr, disclosure_code, qtrly_estabs,
month{1,2,3}_emplvl, total_qtrly_wages, taxable_qtrly_wages, qtrly_contributions, avg_wkly_wage`, then `lq_` versions of
disclosure + the 8 measures, then `oty_disclosure_code` and `_chg`/`_pct_chg` pairs for the 8 measures.
Annual: `annual_avg_estabs, annual_avg_emplvl, total_annual_wages, taxable_annual_wages, annual_contributions,
annual_avg_wkly_wage, avg_annual_pay` with the same `lq_`/`oty_` blocks; `qtr = "A"`. Layouts:
<https://www.bls.gov/cew/about-data/downloadable-file-layouts/quarterly/naics-based-quarterly-layout.htm>,
<https://www.bls.gov/cew/about-data/downloadable-file-layouts/annual/naics-based-annual-layout.htm>.

### data.bls.gov access rules (verified)

| Behaviour | Detail |
|---|---|
| User-Agent | Default curl UA works (200); keep the contact UA anyway |
| Directory listing | `.../files/2026/csv/` is **403**: no IIS listing to `discover`; file names must be generated from year x kind |
| HEAD | `Content-Length`, per-file `Last-Modified` and **per-file ETag** (`"41c0d80-659906609a537"`) |
| Range | **Honoured** (`206`), unlike download.bls.gov |
| If-Modified-Since | Exact `Last-Modified` gives **304** |
| Missing year/kind | 404 (e.g. `2026_annual_singlefile.zip` until Q4 2026 ships, 1975-1989 singlefiles) |
| Compression | Payload is a **zip** (one member), not gzip: polars `scan_csv` cannot read it directly |

## Fit with the one-table-per-BLS-file engine

| Engine assumption (`_common.py`, `_schemas.py`) | QCEW reality |
|---|---|
| IIS listing under `time.series/<prefix>/` is the file universe | No `en` dir; data.bls.gov listing is 403; universe = `range(1990, current+1)` x kinds, 404 = absent |
| `<prefix>.data.*` TSV, `series_id/year/period/value/footnote_codes` (`DATA_SCHEMA`) | Wide CSV (38/42/47 cols), no series_id, quoted strings |
| Fixed code tables (`oe.area`, ...) | Title CSVs at `https://data.bls.gov/cew/doc/titles/<k>/<k>_titles.csv` for `area` (344 KB, 2024-09-06), `industry` (164 KB, 2022-08-31), `ownership`, `size`, `agglevel` (<3 KB, 2010): quoted 2-col `code,title` CSVs -> natural fixed tables |
| gzip copy in `.cache`, scanned by polars | Must unzip the single member (stream `zipfile` -> gzip, or extract) before `scan_csv` |
| `NULL_TOKENS` `-` | Not needed; suppression = `N` + zeros |
| One table per file | 110 yearly files; natural raw tables are one per kind (`qtrly_singlefile`, `annual_singlefile`, `q1_by_size`) with years appended, or one table per year-file |

## Recommendation

Treat QCEW as a new **non-time.series** source in `dd_scrape.bls`: the raw layer is the NAICS-based
`<y>_qtrly_singlefile.zip` (1990-latest), `<y>_annual_singlefile.zip` (1990-latest complete year) and `<y>_q1_by_size.zip`
files from data.bls.gov plus the five `cew/doc/titles/*_titles.csv` code tables, kept as all-String (codes have leading zeros/hyphens) or typed Int64/Float64 measures, stamped with
`dd_extracted_at`/`dd_src_modified_at` per source file. Do not build an `EN` `BlsDatabase` against `time.series/en`: it does not exist.
