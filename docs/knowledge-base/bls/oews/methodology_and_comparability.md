# OEWS methodology and comparability

How OEWS estimates are made, what the numbers mean and what changes between years. [Name] cites the
[References](#references); "lake" figures are measured on `duckdata.raw.bls.oews.oesm11all`..`oesm25all`.

**Scope.** Wage-and-salary jobs; no self-employed [footnote 1], military (SOC 55 never appears), NAICS 111,
112 or 814 (no row in any year; NAICS 11 is only 113 and 115). Federal and state government are an annual
census [calculation]; U.S. federal executive branch (`999100`) and USPS (`491100`) rows with released employment have `emp_prse` 0.

## Estimation

Each May estimate pools six semiannual panels over three years; consecutive years share four [FAQ]. QCEW
employment benchmarks the sample and, under MB3, fits the wage models [methods].

| | Pre-MB3 (May 2020 and earlier) | MB3 (May 2021 on) [calculation] |
|---|---|---|
| Older panels' wages | Aged by the Employment Cost Index | Aged by a model fitted on OEWS data |
| Units lacking data | | Predicted from about 10 nearest-neighbour respondents (at least 5) |
| RSE | Not from MB3; not comparable | 300 bootstrap replicates; model error only; nonmodel error unmeasured [methods] |
| `tot_emp = '**'` rows | 27,263 (2020) | 15,059 (2021) |
| Metro rows with an LQ | 128,393 of 140,051 (2020) | 144,757 of 147,188 (2021); `pct_rpt` column from 2021 |

MB3 reruns of 2015-2020 [MB3 research] are not in the lake.

## Measures

| Measure | Definition and precision |
|---|---|
| Employment | Jobs, rounded to 10. `99999` is a placeholder on 31 rows of 2011-2013 ([where](oews_clean_data_dictionary.md#columns-shared-by-the-seven-workbook-tables)) |
| Hourly wage | Straight-time gross pay incl. tips, commissions; excl. overtime, shift pay [concepts]. Cents |
| Annual wage | Hourly x 2,080 rounded to $10 (within $15.60). Not earnings: hours are not collected |
| One unit only | Teachers, pilots: annual only; actors, musicians: hourly only; other unit `*` (footnote 4) |
| `emp_prse`, `mean_prse` | `100 x SE / estimate`, 0.1 point; wage RSE is the mean's, none for percentiles |
| `jobs_1000`, `loc_quotient` | 3 / 2 decimals; never national; from unrounded employment (recompute <= 42% off) |

## Markers and top-coding

| Marker | Columns | Footnote | Meaning |
|---|---|---|---|
| `**` | `tot_emp`, `emp_prse`, `jobs_1000`, `loc_quotient`, `pct_total`, `pct_rpt` | 8 | Employment not released |
| `*` | 12 wage columns, `mean_prse` | 8 or 4 | Wage not released (8), or paid in the other unit (4) |
| `#` | 12 wage columns, never `mean_prse` | 5 | At or above the percentile ceiling: right-censored |
| `~` | `pct_rpt` (national, 2021+) | none | Under 0.5% of establishments report it (per BLS field notes; unverified) |

- `mean_prse` `-100` (1,332 rows in the 2011, 2012 and 2014 workbooks) means no RSE published; the next
  workbook prints `*` in the same cells, and the clean tables null it like `*`.
- time.series `value` is null exactly when `footnote_codes` is 4, 5 or 8 (counts in the
  [data dictionary](oews_data_dictionary.md)). A workbook `*` alone does not say which of 4 or 8 applies.
- A cell with neither employment nor wages is omitted. Withheld occupations stay inside the group and
  all-occupation totals, so detailed rows do not sum to them [FAQ]. A null or missing row is never 0.
- Percentiles are top-coded from the top down (a `#` median implies `#` p75 and p90); the mean is coded on its
  own. Each year has 41-183 rows with `tot_emp = '**'` and all 12 wage cells `#`. `mean_prse` beside a `#` mean
  is a number, except `*` in 2015-2018. Annual-only occupations are top-coded in annual cells only: flag each unit.
- From May 2025 BLS publishes "specific wage estimates for many percentiles" above the ceiling [FAQ]:
  `h_pct90 = '#'` falls from 13,380 rows (2024) to 376 and `h_pct90` reaches 467.53, while footnote 5 still
  reads "$115.00 per hour or $239,200 per year".
- Clean rows with a top-code flag (`hourly_wages_top_coded` or `annual_wages_top_coded`), per year through
  2024 / in 2025: `national_occupation` 35-83 / 0; `national_industry` 2,920-8,554 / 26; `national_ownership`
  262-831 / 4; `state` 1,046-1,774 / 98; `metro` 3,324-5,104 / 212; `metro_division` 777-1,149 (to 2017);
  `nonmetro` 652-1,010 / 40.

## methodology_code

One code per year, the last start year <= `year` (time.series rows: `M25`). Letter = estimator (`D` pre-MB3,
`M` MB3), digits = first May the bundle applied; every attribute is constant within a code. Ceiling = highest
publishable percentile; SOC = distinct national `occ_code` (all / detailed); NAICS = national `naics` x
`own_code`. Verified through 2025: a later year must fail until a person reads its release notes.

| Code | May | Estimator; ageing | Wages collected; ceiling | SOC | NAICS |
|---|---|---|---|---|---|
| `D11` | 2011 | Pre-MB3; ECI | 12 intervals; < $90/h | Hybrid 2000/2010; 819 / 796, no minor, broad | 2007; 491 |
| `D12` | 2012-2015 | same | same | 2010; 1,394-1,396 / 820-821 | 2012; 490 (500 in 2015) |
| `D16` | 2016 | same | 12 intervals; < $100/h | 2010; 1,394 / 820 | 2012; 499 |
| `D17` | 2017-2018 | same | same | 2010, 21 detailed -> 10 [2017]; 1,373-1,376 / 808-809 | 2017; 450 |
| `D19` | 2019-2020 | same | same | Hybrid 2010/2018 [2018 SOC]; 1,316 / 789 | 2017; 450 |
| `M21` | 2021 | MB3; model | same | 2018; 1,396 / 831 | 2017; 450 |
| `M22` | 2022-2024 | same | Reported rates if available; < $115/h | 2018; 1,395-1,396 / 830-831 | 2022; 444 |
| `M25` | 2025- | same | same; percentiles above $115/h published | 2018; 1,394 / 830 | 2022; 444 |

Dates: [FAQ], [history]. Ceilings: lake maxima of `h_pct90` / `a_pct90` are 89.99 / 187,180-187,190
(2011-2015), 99.99 / 207,970-207,980 (2016-2021), 114.97-114.99 / 239,140-239,180 (2022-2024), 467.53 / 972,450
(2025); BLS states only $115 (footnote 5).

Area definitions are not in the code: area tables carry `area_vintage`, a function of `year` (states have
none; metros do not change at 2018). Distinct `area` per year (shared with the prior year / same title):

| `area_vintage` | May | Metros (`area_type` 4) | Divisions (5) | Nonmetro (6) |
|---|---|---|---|---|
| 2011 | 2011-2014 | 380 | 34 | 172 |
| 2015 | 2015-2017 | 394-395 (363 / 294) | 38 | 167 (164 / 86) |
| 2018 | 2018-2023 | 395-396 (395 / 395) | none | 134-136 (104 / 104) |
| 2024 | 2024- | 393 (360 / 294) | none | 137 (125 / 111) |

## Other breaks

- **Occupations.** New codes have no history (15-2051 Data Scientists from 2021); kept codes can change
  meaning (29-1128: Therapists, All Other in 2011, Exercise Physiologists from 2012). 2019-2020 hold 22
  aggregate codes found in neither 2018 nor 2021. Crosswalks: [SOC crosswalks].
- **Industries.** NAICS vintage changes in 2012, 2017 and 2022 (table above); `own_code` scope drifts in 2014
  ([identifiers](identifiers_and_crosswalks.md#industries-and-ownership)).
- **Areas.** A surviving code "may not be directly comparable before and after the revision" [FAQ]. New
  England metros use 21 NECTA codes (`71650` Boston) to 2023 and 17 CBSA codes (`14460`) from 2024, none
  shared [2024 MSA]; 9 of the 17 titles match by name. Guam and Virgin Islands nonmetro areas from 2021. Codes and joins:
  [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md).

## References

| Name | Link | Name | Link |
|---|---|---|---|
| FAQ | https://www.bls.gov/oes/oes_ques.htm | footnote N | https://download.bls.gov/pub/time.series/oe/oe.footnote |
| calculation | https://www.bls.gov/opub/hom/oews/calculation.htm | MB3 research | https://www.bls.gov/oes/oes-mb3-methods.htm |
| concepts | https://www.bls.gov/opub/hom/oews/concepts.htm | 2017 | https://www.bls.gov/oes/notices/2017/changes_2017.htm |
| history | https://www.bls.gov/opub/hom/oews/history.htm | 2018 SOC | https://www.bls.gov/oes/soc_2018.htm |
| tech notes | https://www.bls.gov/oes/2025/may/oes_tec.htm | SOC crosswalks | https://www.bls.gov/soc/2018/crosswalks.htm |
| methods | https://www.bls.gov/oes/methods_25.pdf | 2024 MSA | https://www.bls.gov/oes/notices/2024/msa-changes.htm |
