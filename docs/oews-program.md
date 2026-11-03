# OEWS program: scouting notes

Occupational Employment and Wage Statistics (OEWS, formerly OES) is a BLS + state workforce agency employer survey.
It produces **annual cross-sectional** estimates of wage-and-salary employment and wages for about 830 occupations.
Sources: <https://www.bls.gov/oes/>, <https://www.bls.gov/oes/oes_ques.htm>, <https://www.bls.gov/oes/tables.htm>,
<https://www.bls.gov/oes/current/oes_tec.htm>. Verified 2026-11-03.

## What it measures

| Dimension | Values |
|---|---|
| Occupation | 2018 SOC (about 830 occupations, 22 of 23 major groups; no 55 Military). `o_group`: total / major / minor / broad / detailed. OEWS-specific aggregate codes exist (for example `13-1198`) |
| Geography | National (99), 50 states + DC, territories (GU, PR, VI), about 530 MSAs + OEWS-defined nonmetro areas |
| Industry | Cross-industry everywhere. **National only**: NAICS sector, 3-digit, most 4-digit, selected 5/6-digit (2022 NAICS since May 2022). Gov = OEWS codes 9991/9992/9993 (NAICS 92 is not used) |
| Ownership (`own_code`) | 1 Fed, 2 State, 3 Local, 5 Private, 123, 235, 35, 57, 58, 59, 1235 (all). National only, 2009+ |
| Scope exclusions | Self-employed, most agriculture (except 1133, 1151, 1152), private households (814). Federal = USPS + executive branch only |
| Reference period | May of year Y (Nov reference in 2003/2004; 1997–2001 were Oct–Dec) |

Industry × state estimates are published only as "research estimates" (<https://www.bls.gov/oes/oessrcres.htm>). They are a separate product.

## Data types (time.series `oe.datatype` codes and the xlsx columns)

| Code | Measure | xlsx column | Notes |
|---|---|---|---|
| 01 | Employment | `TOT_EMP` | rounded to 10 |
| 02 | Employment PRSE | `EMP_PRSE` | percent relative standard error |
| 03 / 04 | Hourly / annual mean wage | `H_MEAN` / `A_MEAN` | annual = hourly × 2080 unless the occupation is annual-only |
| 05 | Wage PRSE | `MEAN_PRSE` | |
| 06–10 | Hourly p10, p25, median, p75, p90 | `H_PCT10` … `H_PCT90` | |
| 11–15 | Annual p10, p25, median, p75, p90 | `A_PCT10` … `A_PCT90` | |
| 16 | Employment per 1,000 jobs | `JOBS_1000` | state/metro only |
| 17 | Location quotient | `LOC_QUOTIENT` | (area occ / area total) ÷ (US occ / US total); state/metro only |
| – | % of industry employment, % of establishments reporting | `PCT_TOTAL`, `PCT_RPT` | national-industry only; xlsx only |
| – | Annual-only / hourly-only flags | `ANNUAL`, `HOURLY` | "TRUE" or blank (teachers or pilots / actors or musicians) |

**Sentinels in numeric xlsx cells** (they need cleaning): `*` wage n/a, `**` employment n/a,
`#` wage at or above the top-code ($115.00/hr, $239,200/yr in May 2025), `~` under 0.5% of establishments reporting.
Time.series footnotes: 5 = top-coded, 8 = "Estimate not released". Estimates that are suppressed for both employment and wage are omitted entirely.
Detailed occupations do not sum to the totals.

## Release cadence

- Annual, May reference. The FAQ says it is "generally released in late March or early April" of Y+1.
- Exception: **May 2025 was released 2026-05-15**. It was delayed by the Oct 1–Nov 12, 2025 appropriations lapse.
- Colorado May 2024 was suspended and published later (notices on the OEWS home page).
- Files are re-posted in place. All `/special-requests/` zips have `Last-Modified: 15 May 2026`, so use ETag/Last-Modified, not filename, to detect changes.

## Critical caveat: NOT a time series

The FAQ says "The Bureau of Labor Statistics does not encourage the use of OEWS data for time-series analysis" (oes_ques.htm#qf1).
- **3-year pooled sample**: each May-Y estimate pools 6 semiannual panels (Nov Y-3 to May Y), about 1.1M establishments. Older wages are "aged" to the reference date. Adjacent years share about 2/3 of their data.
- Employment is benchmarked to the average QCEW employment for May Y and Nov Y-1.

| Year (May est.) | Break |
|---|---|
| 1988–1995 | Old survey: industry staffing only, no wages or areas, SIC. 1996 has no data |
| 1997–1998 | OEWS proprietary occupation codes, SIC, Oct–Dec reference |
| 1999 | Switch to SOC 2000 (full SOC 2000 coverage 2004–2009) |
| 2002 | SIC to NAICS 2002; reference month moved to May (Nov panels published 2003/2004) |
| 2005 | Metro areas re-delineated (2000 census); 334 metros before |
| 2006 | Nonmetro areas first available |
| 2008 | NAICS 2007 |
| 2009 | Public/private ownership estimates (2006 method changes over a full 3-year cycle) |
| 2010–2011 | Hybrid SOC 2000/2010; 2010 adds TVA to federal |
| 2012 | SOC 2010 fully; NAICS 2012 |
| 2014 | Local-gov casinos/gambling moved from 9993 to 7132/72112 |
| 2015 | New OMB metro definitions (2010 census): 394 MSAs, 38 divisions, 167 nonmetro |
| 2017 | NAICS 2017; 21 SOC detailed occupations become 10 OEWS aggregations; some 4/5-digit industries dropped; NAICS 624120 scope change; industry-specific forms eliminated (Nov 2017) |
| 2018 | Metro divisions dropped; nonmetro areas 167 to 134 |
| 2019–2020 | Hybrid SOC 2010/2018 (for example `13-1198`); COVID depresses 2020–2021 response |
| 2021 | Full SOC 2018; **MB3 model-based estimation** replaces the old weighting; wage aging by regression, not ECI |
| 2022 | NAICS 2022; exact reported wages replace 12 wage intervals |
| 2025 | OMB Bulletin 23-01 areas; many formerly top-coded (`#`) percentiles now published as values |

## Bulk sources compared

| Source | Coverage | Size | Notes |
|---|---|---|---|
| `download.bls.gov/pub/time.series/oe/` | **Current year only** (every `oe.series` row has begin=end=`2025 A01`) | `oe.series` 1.26 GB, `oe.data.0.Current` = `oe.data.1.AllData` 331 MB | Tab-separated. About 6.5M series (est.). Series ID `OE`+`U`+areatype(1)+area(7)+industry(6)+occ(6)+datatype(2), 25 chars, for example `OEUM001018000000000000001`. The prior year is overwritten on each release |
| `api.bls.gov/publicAPI/v2` | Same database, current year only | – | 50 series/request; daily query caps (no key here). Not practical for millions of series |
| `/oes/special-requests/oesmYYall.zip` | **May 2011–May 2025** (15 files; `oesm10all` returns 301 to the home page) | 64–80 MB each, **about 1.13 GB total** | One xlsx per year (~400k rows, 29–32 cols). All are `.xlsx`, even 2011–2013 which tables.htm labels "XLS" |
| `/oes/special-requests/oesm{YY}{nat,st,ma,in4}.zip` | 1997–2010 (+ `oesn03*`, `oesn04*`; `oes97–01*in3` for SIC 3-digit) | 2010: 34 MB; 1997–2009: about 360 MB | Legacy `.xls`, sometimes several workbooks per zip (for example `MSA_M2010_dl_1.xls`, `_2.xls`, `aMSA_…` = nonmetro). No ownership/industry split in st/ma |

`www.bls.gov` honours HTTP `Range` requests (206), so zip central directories can be listed cheaply. `download.bls.gov` ignored `Range` and streamed the whole file.
Both hosts need a descriptive User-Agent.

### all-data xlsx layout and schema drift

| Year | Inner path | Sheets | Header |
|---|---|---|---|
| 2011, 2013 | `oes_data_YYYY.xlsx` (zip root) | not inspected | not inspected |
| 2012 | `all_oes_data_2012.xlsx` | `OES Data May 2012`, `Field Descriptions` | 29 cols: `group` (no `i_group`/`o_group`), `pct_tot`, no `prim_state` |
| 2014 | `all_data_M_2014.xlsx` (zip root) | not inspected | not inspected |
| 2015–2025 | `oesmYYall/all_data_M_YYYY.xlsx` | 2019: `All May 2019 Data`; 2025: `All May 2025 data`, `Field Descriptions`, `UpdateTime`, `Filler` | 2019: 30 cols incl. `i_group`, `o_group`, `jobs_1000_orig`; 2025: 32 cols UPPERCASE incl. `PRIM_STATE`, `PCT_RPT` |

Pick the data sheet by position (first sheet), not by name. Normalise headers to lowercase and map `group`→`o_group`, `pct_tot`→`pct_total`, `jobs_1000_orig`→`jobs_1000`.
Numeric cells contain float noise (for example `8.6999999999999993`) and the sentinel strings above. Read every column as `String`, then cast with `strict=False` after mapping sentinels to typed flags.

## Conclusion: best source for "all OEWS data as parquet"

**Use the yearly `oesmYYall.zip` files (May 2011–2025) as the primary source.** They are the only bulk source with history.
They hold every variable, including `PCT_TOTAL`/`PCT_RPT`/flags that are missing from time.series, and they are about 1.1 GB for 15 years.
The time.series flat files and the API give only the latest May release, so they cannot provide "all" data.
They remain useful for code lookups (`oe.area`, `oe.occupation`, `oe.industry`) and for current-year series IDs.
1997–2010 can be added as a second phase from the per-level `.xls` zips. Their legacy formats and different classifications make them a separate, lower-value tier.
Caveat for consumers: rows from different years are separate cross-sections. Never treat them as a consistent panel without crosswalks.
