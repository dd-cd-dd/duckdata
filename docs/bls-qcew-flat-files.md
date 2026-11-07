# BLS QCEW flat files (there is no `/pub/time.series/en/`)

Observed 2026-11-07. Sources: <https://www.bls.gov/cew/downloadable-data-files.htm> (file index),
<https://www.bls.gov/cew/about-data/data-files-guide.htm>, <https://www.bls.gov/cew/classifications/> (titles),
<https://www.bls.gov/cew/release-calendar.htm>.

## Headline: the EN time.series database does not exist

| Probe | Result |
|---|---|
| `https://download.bls.gov/pub/time.series/en/` (also `/en`, `/EN/`, `/en/en.txt`, `/en/en.series`) | **404** (IIS "File or directory not found"), with the contact UA; `/ce/` returns 200 in the same run |
| `https://download.bls.gov/pub/time.series/` listing | 71 entries, `ap/` .. `ws/`, plus `compressed/`, `sdmx/`, `overview.txt`. **No `en/`** |
| `/pub/time.series/overview.txt` (LABSTAT database list) | Lists AP..WS (incl. CE, OE, SM). **EN is not listed** |
| `https://api.bls.gov/publicAPI/v2/surveys/EN` | Still known: "Quarterly Census of Employment and Wages", `hasAnnualAverages: true` |

So the `BlsDatabase` / `_common.py` pattern (IIS listing, `<prefix>.series`, `<prefix>.data.*` TSV, `-` token) **cannot
be reused for QCEW**. QCEW's only bulk distribution is the QCEW program's own **zipped CSVs** on `data.bls.gov`,
indexed by the HTML page above. Everything below describes that product.

## Access rules (verified on data.bls.gov/cew and www.bls.gov/cew)

| Behaviour | `data.bls.gov/cew/data/...` (zips, slice API) | `www.bls.gov/cew/...` (pages, titles CSVs) |
|---|---|---|
| User-Agent | Default curl UA and `python-requests/2.32` both get 200/206. No UA rule seen | Default UA **403** (GET and HEAD); contact UA 200 |
| Directory listing | `/cew/data/files/`, `/files/2025/`, `/files/2025/csv/` all **403**: no listing, so discover from the HTML index | n/a |
| HEAD | `Content-Length`, `Last-Modified`, `Accept-Ranges: bytes`, `Content-Type: application/zip` | `Content-Length`, `Last-Modified` |
| GET identity | Has `Content-Length` (checked on 1.4 MB `2026_q1_by_size.zip`) | No Content-Length (chunked), like download.bls.gov |
| `Accept-Encoding: gzip` | Not applied to zips (no `Content-Encoding`); pointless anyway | **Honoured** with Content-Length (`industry-titles.csv` 164,248 B -> 31,066 gzip) |
| Range | **Honoured: `206`, `Content-Range: bytes 0-1023/68947328`** | not tested |
| ETag | Per-file Apache style (`"41c0d80-659906609a537"`) | IIS shared style (`"0bfb184323add1:0"`) |
| If-Modified-Since | Exact `Last-Modified` -> **304**; earlier -> 200 | not tested |
| Cache | `cache-control: max-age=604800` (Akamai) | |

## Zip structure (central directories read with tail Range requests)

- Every zip: PK version 20, **deflate (method 8), GP flag 0** (sizes in the local header, no data descriptor), no
  extra field, no zip64. The body can be inflated on the fly: skip 30 B plus the name, then raw-deflate (`wbits=-15`).
- `*_singlefile.zip`, `*_q1_by_size.zip`, `*_naics10_totals.zip`: **exactly one entry** each, e.g.
  `2025.q1-q4.singlefile.csv`, `2026.q1-q1.singlefile.csv`, `2025.annual.singlefile.csv`, `2026.q1.by_size.csv`,
  `1975.q1-q4 10 Total, all industries.csv`.
- `*_by_area.zip`: 4,452 entries (1 dir plus 4,451 CSVs named `2025.q1-q4 01001 Autauga County, Alabama.csv`).
  `*_by_industry.zip`: 2,160 entries. `enb/*_all_enb.zip`: 171 entries (`county/cn01al25.enb`, fixed-width).

## File inventory (523 links on the index; 359 NAICS-based, all HEAD 200)

URL pattern: `https://data.bls.gov/cew/data/files/{YYYY}/{csv|enb|xls}/{name}.zip`.

| Family (NAICS) | Years | n | Zip bytes total | Min .. max zip |
|---|---|---:|---:|---|
| `csv/YYYY_qtrly_singlefile.zip` | 1990-2026 | 37 | 8,798,082,105 (**61,965,695,115 uncompressed**) | 68.9 MB .. 323.7 MB |
| `csv/YYYY_annual_singlefile.zip` | 1990-2025 | 36 | 2,205,878,693 (**14,454,764,140 uncompressed**) | 18.2 MB .. 82.9 MB |
| `csv/YYYY_q1_by_size.zip` | 1990-2026 | 37 | 61,755,541 (403,032,593 uncompressed) | 0.7 MB .. 2.0 MB |
| `csv/YYYY_qtrly_by_area.zip` | 1990-2026 | 37 | 11,713,953,754 | 101.5 MB .. 436.6 MB |
| `csv/YYYY_qtrly_by_industry.zip` | 1990-2026 | 37 | 13,887,658,906 | 115.9 MB .. 520.1 MB |
| `csv/YYYY_annual_by_area.zip` | 1990-2025 | 36 | 3,757,490,330 | 35.0 MB .. 146.2 MB |
| `csv/YYYY_annual_by_industry.zip` | 1990-2025 | 36 | 4,225,501,001 | 37.0 MB .. 160.4 MB |
| `enb/YYYY_all_enb.zip` (fixed-width per state) | 1990-2026 | 37 | 4,811,857,936 | 31.9 MB .. 209.9 MB |
| `xls/YYYY_all_county_high_level.zip` | 1990-2026 | 37 | 1,118,358,522 | 6.1 MB .. 33.9 MB |
| `csv/YYYY_qtrly_naics10_totals.zip` | 1975-1989 | 14 (+1986, see below) | 46,369,789 (285,672,556 uncompressed) | 1.3 MB .. 4.1 MB |
| `csv/YYYY_annual_naics10_totals.zip` | 1975-1989 | 15 | 13,276,754 (73,499,451 uncompressed) | 0.4 MB .. 1.1 MB |
| **All 359 NAICS files** | | 359 | **50,640,183,331** | |

- 1986 quarterly totals is linked relatively (`/cew/data/files/1986/csv/1986_qtrly_naics10_totals.zip` on www) but
  exists on data.bls.gov too: 200, 4,072,399 B.
- SIC-based (164 files, `YYYY/sic/csv/sic_YYYY_{qtrly,annual}_{singlefile,by_area,by_industry}.zip` for 1975-2000, plus
  4 `q1_by_size` and 4 `ewb/sic_YYYY_all_ewb.zip`): not HEADed. These are a different, discontinued classification.
- `2026_annual_*` is **404**: the annual file appears with Q4 data.
- **No directory rows**: the index is an HTML page, not an IIS listing.

### Per-year singlefile sizes (zip / uncompressed bytes; Last-Modified quarterly / annual)

| Year | qtrly zip | qtrly CSV | annual zip | annual CSV | q1_by_size zip | Modified |
|---|---:|---:|---:|---:|---:|---|
| 1990 | 72,252,163 | 560,106,766 | 18,206,895 | 132,889,716 | 731,390 | 06 May 2015 |
| 1991-2000 | 121.6-133.8 M | 665.9-720.0 M | 30.2-32.1 M | 158.6-169.3 M | 1.28-1.33 M | 06-09 May 2015 |
| 2001 | 167,784,527 | 1,920,170,128 | 42,602,901 | 451,688,144 | 1,090,993 | 08 May 2015 |
| 2002-2012 | 271.8-306.7 M | 2.138-2.184 G | 68.5-78.6 M | 504.5-516.2 M | 1.87-1.97 M | 30 Apr-08 May 2015 |
| 2013-2016 | 298.4-302.9 M | 2.147-2.158 G | 76.9-77.8 M | 507.9-510.2 M | 1.88-1.91 M | 01 Jun 2018 |
| 2017 | 295,945,322 | 2,149,121,683 | 75,553,754 | 507,916,122 | 1,851,523 | 28 Aug 2018 |
| 2018 | 303,767,930 | 2,157,886,993 | 78,126,356 | 510,600,022 | 1,914,508 | 06 Sep 2019 |
| 2019 | 304,975,812 | 2,165,135,248 | 78,411,719 | 512,318,249 | 1,909,346 | 25 Aug 2020 |
| 2020 | 304,160,079 | 2,184,094,709 | 77,441,967 | 516,785,015 | 1,870,712 | 19 Aug 2021 |
| 2021 | 312,925,144 | 2,196,483,944 | 79,217,997 | 518,061,064 | 1,931,041 | 01 Sep 2022 |
| 2022 | 301,667,725 | 2,187,945,780 | 77,024,919 | 517,784,507 | 1,827,454 | 31 Aug 2023 |
| 2023 | 323,674,437 | 2,244,163,685 | 82,932,544 | 531,724,254 | 1,919,805 | 29 Aug 2024 |
| 2024 | 304,826,526 | 2,228,041,408 | 74,697,761 | 520,327,616 | 1,830,454 | 02 Sep 2025 |
| 2025 | 286,989,289 | 2,199,294,955 | 62,799,396 | 439,538,562 | 1,455,264 | 21 Aug 2026 |
| 2026 (Q1 only) | 68,947,328 | 469,045,366 | - | - | 1,468,564 | 21 Aug 2026 |

The year's files are rewritten when the next year's Q1 lands (final revision), so in practice only the last two years change.

## Which file is the superset

| Product | Relation (verified on area 01001, 2026 Q1) |
|---|---|
| `YYYY_qtrly_singlefile` | **Superset for quarterly** data: every area x ownership x industry x agglvl, `size_code` always `0`. Sorted by `area_fips` (digits < `C` < `CS` < `US`), no duplicate `(area, own, industry, size, qtr)` |
| CSV slice API `data.bls.gov/cew/data/api/{YYYY}/{q}/area/{fips}.csv` (also `/industry/{code}`, `/size/{n}`) | Identical columns and the **identical 1,014 rows** for 01001. One request per slice |
| `YYYY_qtrly_by_area` / `_by_industry` | Same 1,014 rows; values equal on every common column. Adds 5 title columns and **renames** `qtrly_estabs` -> `qtrly_estabs_count` (plus the `lq_` and `oty_` versions). About 2x the bytes (2025: 4.59 GB vs 2.20 GB) |
| `YYYY_annual_singlefile` | **Separate superset** for annual averages (`qtr = "A"`, 38 columns). Published separately; do not rebuild it from quarterly rows |
| `YYYY_q1_by_size` | **Not in the singlefile**: Q1 only, private (`own_code 5`), `size_code 1..9`, agglvl 21-28 and 61-64, with titles (47 cols) |
| `naics10_totals` 1975-89 | NAICS-reconstructed history, `industry_code 10` only, title layout (47 cols) |
| `enb`, `xls` high-level | Same data in fixed-width / Excel forms; skip |

## CSV layout (quarterly singlefile, 42 columns; header identical in 1990, 2010 and 2026)

`area_fips, own_code, industry_code, agglvl_code, size_code, year, qtr, disclosure_code, qtrly_estabs,
month1_emplvl, month2_emplvl, month3_emplvl, total_qtrly_wages, taxable_qtrly_wages, qtrly_contributions,
avg_wkly_wage, lq_disclosure_code, lq_qtrly_estabs, lq_month1_emplvl .. lq_avg_wkly_wage (8 lq_ values),
oty_disclosure_code, oty_qtrly_estabs_chg, oty_qtrly_estabs_pct_chg, .. oty_avg_wkly_wage_chg, oty_avg_wkly_wage_pct_chg`

Annual singlefile (38): same 8 keys, then `annual_avg_estabs, annual_avg_emplvl, total_annual_wages,
taxable_annual_wages, annual_contributions, annual_avg_wkly_wage, avg_annual_pay`, plus `lq_` and `oty_` (`_chg`/`_pct_chg`) versions.

| Property | Observed |
|---|---|
| Format | Comma separated, **CRLF**, header row, no BOM (encoding of non-ASCII titles not checked) |
| Quoting | The 10 code columns (`area_fips .. qtr`, 3 `*_disclosure_code`) are **always double-quoted**, even numeric ones (`"01000"`, `"2026"`, `"1"`). Measures are unquoted. Title columns (by_area, by_size) are RFC-4180 quoted and contain commas |
| Padding | None in the singlefile (0 padded fields in 97,402 rows) |
| `year` / `qtr` | `"2026"` / `"1".."4"` quarterly; `"A"` annual. No `Q01`/`Q05`/`M13`: there is **no BLS period column** |
| Key | `(area_fips, own_code, industry_code, agglvl_code, size_code, year, qtr)`; agglvl is functionally implied |
| Codes stay strings | `area_fips` `01000`, `C1018`, `CS102`, `US000`, `USCMS`, `USMSA`, `USNMS`; `industry_code` `10`, `1011`, `31-33`, `44-45`, `48-49` |
| Suppression | **No `-` token.** `disclosure_code = "N"` and every measure is written as **`0`** (e.g. `"N",10,0,0,0,0,...`). Not suppressed: `""` |
| Empty strings | Only the 3 `*_disclosure_code` columns (`""` = disclosed, 40,237 of 97,402 rows in the head sample) |
| `lq_*` | Decimal `1.00` style; `oty_*_pct_chg` one decimal; zero-valued `oty` when the base is 0 or suppressed |
| Size | ~151.6 B/row quarterly, ~141.2 B/row annual: roughly **410M quarterly + 102M annual rows** for 1990-2026 |

## Mapping ("titles") files on www.bls.gov (contact UA required)

| URL (under `https://www.bls.gov/cew/classifications/`) | Bytes | Last-Modified | Rows | Format notes |
|---|---:|---|---:|---|
| `areas/area-titles-csv.csv` | 159,000 | 2026-09-01 | 4,649 | `area_fips,area_title`; unquoted except titles with commas |
| `industry/industry-titles.csv` | 164,248 | 2026-09-01 | 2,677 | All fields quoted; title repeats the code (`"10 Total, all industries"`) |
| `ownerships/ownership-titles-csv.csv` | 230 | 2021-08-13 | 8 | own 0,1,2,3,4,5,8,9 |
| `size/size-titles-csv.csv` | 421 | 2021-08-13 | 10 | size 0..9 |
| `aggregation/agg-level-titles-csv.csv` | 2,750 | 2021-08-13 | 56 | agglvl 10-18 national, 21-28 national size, 30 CSA, 40-48 MSA, 50-58 state, 61-64 state size, 70-78 county, 80 MicroSA, 91-96 US combos |

All are CRLF with a header. Also `.txt` and `.xlsx` twins, `agg-level-matrix-csv.csv`, and `agg-level-special-csv.csv`.
Area code shapes in the titles: 3,367 `SSCCC` (incl. `SS000` statewide, `SS999` unknown), 1,057 `Cnnnn` MSA/MicroSA,
2 `CnnnA`, 219 `CSnnn`, plus `US000 USCMS USMSA USNMS`. In 2026 Q1 by_area, 4,451 area files exist.

## Release cadence

Full data drops with the County Employment and Wages release, about 5 months after quarter end: 2026 Q1 on 2026-08-28,
**2026 Q2 on 2026-12-02**; Q3/Q4 2026 "TBD 2027". The previous year is finalized with the next Q1. The 2025/2026
zips carry `Last-Modified: Fri, 21 Aug 2026`, a week **before** the announced 08-28 release.

## Totals

| Set | Bytes |
|---|---:|
| Every NAICS-era file (359 zips) | 50,640,183,331 zip |
| Quarterly + annual singlefiles 1990-2026 | 11,003,960,798 zip / 76,420,459,255 CSV |
| Plus titles (5 CSVs) + q1_by_size + naics10_totals | +326,649 / +61,755,541 / +59,646,543 zip |
| Latest two years only (2025 + 2026 singlefiles) | 418,736,013 zip / 3,107,878,883 CSV |
| By-state "family" | n/a: no per-state files. Per-area CSVs live inside `by_area` zips (01000 Alabama 2025: 3,973,528 B) |
