# CES program (Current Employment Statistics)

Checked 2026-11-03. Sources: [CES](https://www.bls.gov/ces/), [SAE](https://www.bls.gov/sae/),
[notices](https://www.bls.gov/ces/notices/), [series id formats](https://www.bls.gov/help/hlpforma.htm#CE),
[ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt), [sm.txt](https://download.bls.gov/pub/time.series/sm/sm.txt),
[national benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm),
[state benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm),
[release schedule](https://www.bls.gov/ces/publications/news-release-schedule.htm).
Counts below come from the flat files as served on 2026-11-03 (`ce` 2026-10-14, `sm` 2026-10-20).

## What it measures

- A monthly **establishment (payroll) survey** of nonfarm employment, hours, and earnings. It is not the household survey (CPS), and it excludes farm workers and the self-employed.
- The sample is about 119,000 businesses and government agencies, which is about 622,000 worksites.
- The reference period is the pay period that includes the **12th of the month**.
- Industries are classified by **NAICS 2022** (`ce.txt`). The `sm.txt` README still says 2012, but it is stale (dated 2015).
- Units: employment is in **thousands** (supersectors are integers, other industries have 1 dp; SM uses 1 dp). Earnings are dollars with 2 dp. Hours have 1 dp.

| Database | Dir | Geography | Series | Earliest |
|---|---|---|---:|---|
| CES National | [`ce`](https://download.bls.gov/pub/time.series/ce/) | U.S. | 22,049 (S 11,027 / U 11,022) | 1939-01 (108 series). Most series start 1990 |
| CES State & Metro (SAE) | [`sm`](https://download.bls.gov/pub/time.series/sm/) | 50 states, DC, PR, VI; ~430-450 metros/divisions | 22,927 (S 2,720 / U 20,207); 8,396 statewide, 14,531 metro | 1939-01 (46 total-nonfarm series). Most series start 1990 |

## Data types

Codes come from `ce.datatype` (42 codes) and `sm.data_type` (13 codes).

| Group | CE codes | SM codes | Notes |
|---|---|---|---|
| Employment | 01 AE, 06 production/nonsupervisory (PE), 10 women | 01, 06 | Women start 1964 |
| AE hours/earnings | 02 AWH, 03 AHE, 04 overtime AWH, 11 AWE, 15 AHE excl. OT | 02, 03, 11 | National AE hours/earnings start **2006-03**. Overtime is manufacturing only |
| PE hours/earnings | 07, 08, 09, 30, 33 | 07, 08, 30 | PE series go back to 1964 or earlier |
| Real (1982-84 $) | 12, 13 (AE); 31, 32 (PE) | - | Deflated by CPI. Updated on the Real Earnings release day |
| Indexes | 16, 17 (AE, **2007=100**); 34, 35 (PE, **2002=100**) | - | Aggregate weekly hours and payrolls |
| Aggregates | 56, 57, 58 (AE); 81, 82, 83 (PE), in thousands | - | |
| Diffusion indexes | 21, 22, 23, 24 (1-, 3-, 6-, 12-month span) | 21-24 (SA, total nonfarm) | |
| Derived | 25 AE quarterly avg; 26 AE 3-month avg change; 19, 20, 36, 37 quarterly hours | 26 | |
| Survey quality | C1, C2, C3 collection rates; RR response rate | - | Added 2024-12-06 (`CEU00000000C1`..`CEU05000000RR`) |

## Seasonal adjustment and periods

- The seasonal code is `S` (seasonally adjusted) or `U` (not seasonally adjusted). It is the 3rd character of `series_id` (`ce.seasonal`, `sm.seasonal`).
- Periods are `M01`-`M12` plus **`M13` = annual average** (`ce.period`). M13 exists only for NSA series, and not for the 12-month diffusion index.
- Quarterly data types (19, 20, 25, 36, 37) are stored on the quarter-end month (e.g. `CES0000000025` begins 1939 `M03`).
- National: concurrent X-13ARIMA-SEATS. Footnote `I` marks a series that is "seasonally adjusted independently", which means it is not summed into its aggregates.
- States: a two-step adjustment. The benchmark segment and the sample segment are adjusted separately and spliced at the benchmark month. Statewide aggregates are sums of their components. Metro totals are adjusted directly.

## Industry hierarchy

- The `industry_code` is 8 digits: **2-digit CES supersector + 6-digit NAICS-based code**. `00000000` = total nonfarm, `05000000` = total private.
- CE supersectors (`ce.supersector`, 22 codes): 00 total nonfarm, 05 total private, 06 goods-producing, 07 service-providing, 08 private service-providing, 10 mining & logging, 20 construction, 30 manufacturing (31 durable, 32 nondurable), 40 TTU (41 wholesale, 42 retail, 43 transportation & warehousing, 44 utilities), 50 information, 55 financial, 60 professional & business, 65 private education & health, 70 leisure & hospitality, 80 other services, 90 government.
- SM has the same codes except: it adds **15** (mining, logging & construction), drops **44**, and 43 means transportation **and utilities**.
- `ce.industry` has 850 codes. `sm.industry` has 310. `sm.area` has 433 areas, where `00000` = statewide. `sm.state` has 55 codes: `00` = all states, `99` = all MSAs, `72` PR, `78` VI.
- Aggregation: national all-employee totals are summed up from the 3-digit NAICS level.

## Series IDs

| DB | Len | Layout | Example |
|---|---:|---|---|
| CE | 13 | `CE` + seasonal(1) + supersector+industry(8) + datatype(2) | `CEU0800000003` |
| SM | 20 | `SM` + seasonal(1) + state(2) + area(5) + supersector+industry(8) + datatype(2) | `SMU19197802023800001` |

- Datatype codes can be alphanumeric (`C1`, `RR`), so `data_type_code` must be read as a string.
- `sm.series` has an extra `benchmark_year` column. All rows currently say 2025.
- `ce.series` columns: `series_id, supersector_code, industry_code, data_type_code, seasonal, series_title, footnote_codes, begin_year, begin_period, end_year, end_period`.
- `sm.series` columns: `series_id, state_code, area_code, supersector_code, industry_code, data_type_code, seasonal, benchmark_year, footnote_codes, begin_year, begin_period, end_year, end_period`.
- `series_id` is space-padded in both, as in OEWS.

## Release cadence and revisions

| Event | Timing | Observed (2026) |
|---|---|---|
| National: Employment Situation | Usually the 3rd Friday after the reference week (often the first Friday of the month), 8:30 ET | Sep data on 2026-10-02. Oct data due 2026-11-06. Irregular dates: Jan data on Wed 2026-02-11, Jun data on Thu 2026-07-02 |
| National: Real Earnings (CPI day) | About 1-2 weeks after the Employment Situation | 2026-10-14. The `ce` flat files were re-stamped that day |
| State release | About 2.5 weeks after national, 10:00 ET | Sep data on 2026-10-20 (the `sm` files stamped then already contain metro M09). Oct data due 2026-11-20 |
| Metro release | About 1 week after state | Sep data on 2026-10-28. Oct data due 2026-12-02 |
| Monthly revisions | Each national release has 1st preliminary (month t), 2nd (t-1), 3rd/final (t-2) estimates. Footnote `P` = preliminary | - |
| National annual benchmark | Re-anchored to the **March** QCEW-based universe with the January data (Feb release). NSA data revised back **21 months**; SA data revised for **5 years** (more if a series is reconstructed) | March 2025 benchmark on 2026-02-11: **-862k NSA (-0.5%)**, -898k SA |
| Preliminary benchmark | Published in late August or September | March 2026 preliminary on 2026-08-28: **-79k (-0.1%)** |
| State/metro benchmark | Uses QCEW through Q3 of the prior year. NSA revised about 21 months; SA revised 5 years | 2025 benchmark published in **April 2026** (delayed from the usual March) with Jan 2026 data. NSA revised 2024-04..2025-12; SA revised 2021-01..2025-12 |

Recent national benchmark revisions in thousands (from `cesbmart.htm`):
2019: -489, 2020: -121, 2021: -7, 2022: +506, 2023: -187, 2024: -598, 2025: -861/-862.

**Implication:** history changes every month for the latest 2 months, and every Feb (national) and Mar/Apr (state) for up to 5 years of data. A raw snapshot is a vintage. Keep the `Last-Modified` date with each pull.

## Known breaks and caveats

| Break | Effect |
|---|---|
| SIC to NAICS conversion: national June 2003, state March 2005 | Current history is reconstructed on a NAICS basis (most series back to 1990). The old SIC data are frozen in [`ee`](https://download.bls.gov/pub/time.series/ee/) (2003-05-16) and [`sm/arcsm`](https://download.bls.gov/pub/time.series/sm/arcsm/) (2005-03-03) |
| NAICS updates 2007, 2012, 2017, 2022 | NAICS 2022 has been in effect since the 2023-02-03 release. Codes and titles change at each update |
| AE hours/earnings start 2006-03 (national); SM AE hours/earnings start 2007 | Before these dates only PE series exist. This explains the SM `*.Current` files labelled "2007-Present" |
| Index base years | AE indexes use 2007=100; PE indexes use 2002=100 |
| Birth-death model changes: Apr 2020, Oct 2021, Jan 2026 | Jan 2026: the national ARIMA component now uses current sample data, and the state ratio adjustment is now monthly |
| 2025 lapse in appropriations (2025-10-01..11-12) | Oct 2025 CES data were published with Nov 2025 data (2025-12-16). There is no Oct 2025 real earnings data (no CPI). New CE footnotes `A`, `B`, `D`, `E`, `F` cover this. State and metro Oct 2025 releases were not published separately |
| SM series cut with Jan 2026 data | About 900 detailed industry series were **deleted from `sm.series`**, not end-dated: every current series ends 2026 M09. Only a snapshot from before 2026 keeps them |
| COVID-19 (2020) | Large outliers and a modified birth-death model. CES footnotes and notices cover it |

## API vs flat files

The BLS API v2 allows, with a key: 500 queries/day, 50 series/query, 20 years/query (see `docs/bls-public-api.md`).
- `ce`: 22,049 series over 1939-2026 means at least 441 batches times up to 5 year-windows, about 2,200 queries.
- `sm`: 22,927 series means about 460 batches times 2-5 windows, about 1,000 or more queries.
- Together that is about 3,200 queries, or about 7 days of quota, and it would still miss the mapping files.

**Flat files are the bulk route:** each one is a single GET of about 0.35-0.55 GB.

## What "all CES data" is

| DB | Required (complete) | Redundant subsets (skip by default) | Legacy (out of scope unless asked) |
|---|---|---|---|
| `ce` | `ce.series`, **`ce.data.0.AllCESSeries`** (352 MB, the "entire history of all series currently published"), plus mappings `ce.datatype`, `ce.footnote`, `ce.industry`, `ce.period`, `ce.seasonal`, `ce.supersector` | 54 other `ce.data.*` slices: `00a`..`90a`, `01a`, `02b`, `03c`, `Goog` (by supersector x a/b/c package) | `ee/` (SIC, frozen 2003) |
| `sm` | `sm.series`, **`sm.data.1.AllData`** (547 MB), plus mappings `sm.area`, `sm.data_type`, `sm.footnote`, `sm.industry`, `sm.period`, `sm.seasonal`, `sm.state`, `sm.supersector` | `sm.data.0.Current` (333 MB, recent years only), 61 per-state files (`1.Alabama`..`53.Wyoming`, with big states split a/b/c by year range), and 23 cross-state slices `54`..`76` | `sm/arcsm/` (SIC, frozen 2005; 56 files) |

`*.contacts` and `*.txt` are prose and do not become parquet. Naming follows OEWS: `raw/ce.data.0.AllCESSeries.parquet`, `raw/sm.series.parquet`, and so on.
