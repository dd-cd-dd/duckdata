# OEWS: Occupational Employment and Wage Statistics

Employment and wages by occupation, from BLS with the state workforce agencies. How the files are fetched is in the
[sourcing file](../../../sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md). Every figure in this
directory is backed by a query or a link in [wip/verified_claims.jsonl](wip/verified_claims.jsonl).

| Aspect | Value |
|---|---|
| Unit | One estimate per occupation x area (cross-industry) or occupation x industry x ownership (U.S. only) |
| Measures | Employment (jobs, rounded to 10) and its RSE; hourly and annual mean and p10/p25/median/p75/p90 wage; RSE of the mean wage; for states and areas also jobs per 1,000 and location quotient |
| Universe | Wage-and-salary jobs; no self-employed, military, private households or farms (NAICS 111, 112, 814) |
| Reference | May of each year, pooling six semiannual panels over three years ([technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)) |
| Raw tables | `lake.raw.bls.oews.oesm11all`..`oesm25all`: one all-data workbook per May 2011-2025, all text. `series`, `data_1_alldata` and code tables: the `time.series` files, May 2025 only |
| Geography | U.S.; 50 states, DC, Guam, Puerto Rico, Virgin Islands; 393 metros and 137 nonmetro areas (May 2025); metropolitan divisions to May 2017. No county |

The clean tables are one per analyst question: `lake.data.bls.oews.national_occupation`, `national_industry`,
`national_ownership`, `state`, `metro`, `metro_division`, `nonmetro` (May 2011 on, from the workbooks) and `series`
(the current `time.series` release): [clean_tables.md](clean_tables.md).

## Quirks

1. **Not a time series.** BLS "does not encourage the use of OEWS data for time-series analysis"
   ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). Method (MB3 from May 2021), SOC, NAICS and area definitions
   change between years; codes are not crosswalked and can be reused. One `methodology_code` per year names
   each bundle: [methodology_and_comparability.md](methodology_and_comparability.md#methodology_code).
2. **Two sources per release.** The workbooks hold every year; `time.series` holds the current release under
   other codes (`151252` vs `15-1252`, `31--34` vs `31-33`, ownership folded into `611002`). For May 2025 they
   agree on employment and wages; the workbook adds 290 single-child occupation groups and the Guam and Virgin
   Islands nonmetro areas. Decoding: [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md).
3. **A missing number is a BLS marker.** `*` wage not released or paid in the other unit, `**` employment not
   released, `#` at or above a top-code ceiling that changes by release; May 2025 publishes percentiles above
   it. A cell with nothing releasable is absent, never 0:
   [markers](methodology_and_comparability.md#markers-and-top-coding).
4. **Nothing sums.** Detailed occupations do not sum to their group or to all occupations; industry and
   occupation levels overlap; government is both inside its NAICS sectors and in the `999x01` ownership
   codes; divisions overlap their metros; metros plus nonmetro areas fall short of the nation; a metro has one
   `prim_state` although 43 of 393 cross state lines.
5. **Industry detail is national only.** Every state, metro and nonmetro row is all industries, all owners.
6. **The workbook key repeats from May 2017.** An occupation listed as both broad and detailed, or an
   industry at two levels, gives the same (`area`, `naics`, `own_code`, `occ_code`) two or four rows:
   [data dictionary](oews_data_dictionary.md).
7. **Annual wages are hourly x 2,080**, rounded to $10, not observed earnings. Some occupations (teachers,
   actors) are published in one unit only.

## Files

| File | Content |
|---|---|
| [oews_data_dictionary.md](oews_data_dictionary.md) | Raw tables `lake.raw.bls.oews.*`, field by field |
| [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md) | Area, industry, ownership, occupation and `series_id` codes; joins to QCEW, CES, Census, SOC, O*NET |
| [methodology_and_comparability.md](methodology_and_comparability.md) | Scope, estimation, measures and precision, markers and top-codes, `methodology_code`, `area_vintage`, breaks between years |
| [clean_tables.md](clean_tables.md), [oews_clean_data_dictionary.md](oews_clean_data_dictionary.md) | The eight `lake.data.bls.oews` tables: how they are derived and queried safely; field by field |
| [wip/verified_claims.jsonl](wip/verified_claims.jsonl) | Verified claims: one query or link each |

## References

| Document | What it covers |
|---|---|
| [OEWS home](https://www.bls.gov/oes/) and [notices](https://www.bls.gov/oes/notices/) | Releases, delays, withdrawals, classification and area changes |
| [FAQ](https://www.bls.gov/oes/oes_ques.htm) | Scope, wage definition, location quotient, time-series caveat, method changes |
| [Technical notes, May 2025](https://www.bls.gov/oes/2025/may/oes_tec.htm) | Panels, response rates, classifications of the current release |
| [Survey methods, May 2025 (PDF)](https://www.bls.gov/oes/methods_25.pdf) | Wage intervals, MB3, variance, confidentiality |
| [Handbook: concepts](https://www.bls.gov/opub/hom/oews/concepts.htm), [calculation](https://www.bls.gov/opub/hom/oews/calculation.htm), [history](https://www.bls.gov/opub/hom/oews/history.htm) | Definitions, MB3 and bootstrap, dated changes |
| [Data tables](https://www.bls.gov/oes/tables.htm) | Yearly workbooks and their field descriptions |
| [Area definitions](https://www.bls.gov/oes/current/msa_def.htm) | Counties of each metro and nonmetro area |
| [`oe.txt`](https://download.bls.gov/pub/time.series/oe/oe.txt), [`oe.footnote`](https://download.bls.gov/pub/time.series/oe/oe.footnote) | `time.series` layout and footnote texts |
| [Research estimates](https://www.bls.gov/oes/oessrcres.htm) | State x industry estimates, not in the lake |
| [2018 SOC](https://www.bls.gov/soc/2018/home.htm) | Occupation classification |
