# OEWS: Occupational Employment and Wage Statistics (knowledge base)

What the OEWS numbers in the lake mean. How the files are fetched and parsed is in the [sourcing file](../../../sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md). Field-by-field definitions are in the two data dictionaries listed under [Files](#files-in-this-directory). External facts were checked against the linked BLS pages on 2026-11-09; counts are for May 2025 unless a year is given. The clean tables hold May 2011 to May 2025, built from the yearly all-data workbooks; the raw `time.series` tables hold May 2025 only.

Tables are named `oews.<table>` for short throughout this directory: the raw ones are `lake.raw.bls.oews.<table>` (`oews.series`, `oews.oesm<YY>all`), the two clean ones `lake.data.bls.oews.national` and `lake.data.bls.oews.geo`. Source files keep BLS's own code (`oe.series`).

## What the dataset contains

| Aspect | Value |
|---|---|
| Producer | U.S. Bureau of Labor Statistics with the state workforce agencies, which collect most of the data ([technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)) |
| Unit of observation | One estimate for an occupation in an area (cross-industry) or an occupation in an industry (national only). Raw: one workbook row per area x industry x ownership x occupation with the measures as columns (`oews.oesm<YY>all`), and for the current release one `series_id` = area x industry x occupation x measure (`oews.series`, `oews.data_1_alldata`). Clean: one row per (`year`, `industry_code`, `occupation_code`) in `oews.national` and per (`year`, `geo_area`, `occupation_code`) in `oews.geo` |
| Measures | Employment (jobs), hourly and annual mean wage, hourly and annual 10th/25th/50th/75th/90th percentile wage, relative standard errors of employment and of the mean wage; for states and areas also employment per 1,000 jobs and location quotient |
| Universe | Wage-and-salary jobs in nonfarm establishments. Excludes the self-employed, owners and partners of unincorporated firms, private households (NAICS 814), unpaid family workers, most of agriculture, the military, and the federal legislative and judicial branches ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)) |
| Reference period | May of `year`. Each estimate pools six semiannual survey panels over three years (May 2025 uses November 2022 to May 2025) |
| Time span in the lake | May 2011 to May 2025 in the clean tables and the workbook tables, one more year per release. `time.series` (the `lake.raw.bls.oews` tables other than `oews.oesm<YY>all`) holds the current release only. BLS publishes estimates back to 1997 in per-level files that are not collected (see the sourcing file, "Not collected") |
| Geography | Nation; 50 states, DC, Guam, Puerto Rico, U.S. Virgin Islands; 393 metropolitan statistical areas (OMB Bulletin 23-01); 137 OEWS-defined nonmetropolitan areas (135 in `time.series`, which leaves out Guam's and the Virgin Islands'). Through May 2017 also 34 to 38 metropolitan divisions. No county level. Area counts by year: [clean_tables.md, section 2](clean_tables.md) |
| Occupations | 2018 SOC from May 2021 (hybrid 2010/2018 in 2019-2020, 2010 SOC 2012-2018, hybrid 2000/2010 in 2011), 22 of 23 major groups (no 55 Military Specific). May 2025: 830 published "detailed" codes, of which some are SOC broad occupations or OEWS-specific combinations; 1,394 codes including group levels (1,104 in `time.series`, which omits a broad or minor group that holds one detailed occupation) |
| Industries | National only: 444 codes on 2022 NAICS (from May 2022; 450 on 2017 NAICS 2017-2021, 490 to 500 before) at sector, 3-digit, most 4-digit and selected 5/6-digit level, plus OEWS-specific government and ownership codes |

## Identifiers

Details and code lists: [identifiers_and_classifications.md](identifiers_and_classifications.md).

- `series_id` (25 chars) = `OE` + seasonal `U` + `areatype_code` (1) + `area_code` (7) + `industry_code` (6) + `occupation_code` (6) + `datatype_code` (2). The id fully determines the estimate; `state_code` and `sector_code` in `oews.series` are attributes, not key parts.
- `area_code` / `geo_area`: `0000000` nation; state FIPS + `00000`; `00` + 5-digit CBSA code for a metro; state FIPS + 5-digit OEWS number for a nonmetro area. Areatype `M` covers both metro and nonmetro; only the `00` prefix separates them. A nonmetro area is an OEWS grouping of a state's counties outside every metro, not an OMB area.
- `industry_code` is not plain NAICS. Sectors are range strings (`31--34`), NAICS codes are zero-padded to six characters (`113300` = NAICS 1133), government is by ownership under `999xxx` (OEWS does not use NAICS 92), and a last digit of `2`/`3`/`5` on `611xxx`/`622xxx` codes marks a state/local/private ownership split.
- `occupation_code` is the SOC code without its hyphen (`151252` = 15-1252). Codes may be OEWS-specific aggregates that exist in no SOC list.
- `industry_level` and `occupation_level` are BLS display levels. Levels overlap, and most are partial; summing rules are in the identifiers file.
- Measures are identified by `datatype_code` `01`-`17` in raw and by column name in the clean tables (mapping in the [clean data dictionary](oews_clean_data_dictionary.md)).

## Coverage

Details: [methodology_and_measures.md](methodology_and_measures.md).

- Sample: about 1.1 million establishments across six panels drawn from state unemployment-insurance files, about 55% of national employment unweighted; response 66.2% of establishments for May 2025 ([technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)).
- Agriculture: only logging (NAICS 113310; OEWS industry `113300`), support activities for crop production (1151) and for animal production (1152) are in scope.
- Federal government: executive branch, U.S. Postal Service and Tennessee Valley Authority only.
- Industry detail exists only nationally. State x industry and state x ownership estimates are a separate research product that is not in the lake ([research estimates](https://www.bls.gov/oes/oessrcres.htm)).
- Not every cell is published: of 444 x 1,394 possible national industry x occupation cells, 173,866 exist in May 2025. A cell with neither employment nor wages releasable is absent, not null (the workbooks of 2015 to 2018 still carry 79 to 107 such rows a year, every measure null).

## Measure definitions

| Measure (clean column) | Definition |
|---|---|
| `employment` | Estimated full- and part-time wage-and-salary jobs (not persons) in the occupation, rounded to the nearest 10. Group and all-occupation totals include occupations that are not published separately |
| `hourly_mean_wage` | Sum of wages / sum of employment in the estimation cell, i.e. the employment-weighted mean of straight-time gross pay ([calculation](https://www.bls.gov/opub/hom/oews/calculation.htm)) |
| `hourly_p10_wage` ... `hourly_p90_wage` | Percentiles of the modelled population wage distribution (empirical distribution function with averaging). Share of jobs in the occupation paid less than the value |
| `annual_*_wage` | Hourly value x 2,080 (52 weeks x 40 hours), not observed annual earnings. For annual-only occupations (e.g. teachers, pilots) the annual wage is reported directly and no hourly wage exists; hourly-only occupations (e.g. actors, musicians) have no annual wage |
| `employment_rse_pct`, `mean_wage_rse_pct` | 100 x standard error / estimate. Standard error = model error of the estimation method from 300 bootstrap replicates; it excludes non-model error and bias. 90% interval: estimate x (1 +/- 1.6 x RSE / 100). No RSE is published for percentiles |
| `employment_per_1000_jobs` | 1,000 x area employment in the occupation / area employment in all occupations. States and areas only |
| `location_quotient` | (area occupation employment / area total employment) / (U.S. occupation employment / U.S. total employment). Above 1 = more concentrated than nationally. States and areas only ([FAQ](https://www.bls.gov/oes/oes_ques.htm)) |

Wages are straight-time gross pay: base rate, cost-of-living allowances, guaranteed pay, hazardous-duty pay, incentive pay including commissions and production bonuses, and tips. Overtime, shift differentials, nonproduction bonuses, severance and employer benefit costs are excluded ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)).

## Quirks that are not apparent from the data

1. **Not a time series.** "The Bureau of Labor Statistics does not encourage the use of OEWS data for time-series analysis" ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). Adjacent years share four of six panels, older wages are model-adjusted to the reference date, and classifications, areas and methods change. BLS documents no revision of published years; corrections are ad hoc. See [comparability_over_time.md](comparability_over_time.md).
2. **Model-based since May 2021.** Estimates come from the MB3 method: every establishment in the population gets reported or predicted data. RSEs measure model error only. See [methodology_and_measures.md](methodology_and_measures.md).
3. **Nothing sums.** Detailed occupations do not sum to their group or to All Occupations, because totals include unreleased occupations. Industry and occupation levels overlap. Area employment does not sum to state or national employment. Never sum across `industry_level` or `occupation_level` values.
4. **A null is a statement by BLS.** A measure is null where the workbook holds `*` (wage not available: not released, or not published in this unit), `**` (employment not released) or `#` (top-coded); in `time.series` the same cells are a null `value` with footnote 4, 8 or 5. Nothing is imputed in the clean tables. BLS does not say whether a suppression is for quality or confidentiality. See [suppression_and_top_coding.md](suppression_and_top_coding.md).
5. **The top-code wording is not a cap.** The 2025 note reads "equal to or greater than $115.00 per hour or $239,200 per year", the lower bound of the open-ended top wage interval, and the bound is a different figure in each earlier release. From May 2025 BLS publishes actual values above it for many percentiles (up to $467.53/hour), so the flags drop from several thousand rows a year to 30 national and 350 area rows.
6. **Annual wages are a convention.** `annual_* = hourly x 2,080` regardless of hours actually worked. Published annual values are multiples of $10 computed from unrounded hourly values, so they differ from published hourly x 2,080 by up to about $15 (observed, May 2025).
7. **Per-1,000 and location quotient cannot be rebuilt exactly** from the published `employment`, which is rounded to 10. Recomputed values differ by a median of 0.8% and by up to 32% for the smallest cells (observed in the lake, May 2025). Use the published columns.
8. **A metro has no single state.** `oews.area.state_code` and the workbook's `prim_state` are a primary state; 43 of 393 metros cross state lines. The clean tables carry no state for metros on purpose.
9. **Area codes are stable, areas are not.** The same CBSA code can cover different counties under different OMB delineations. May 2024 and later use Bulletin 23-01; New England used NECTAs before that; metropolitan divisions were published as areas of their own through May 2017 (`geo_type = 'metro_division'`) and overlap their metros.
10. **Government is classified by ownership.** Public schools and hospitals sit in NAICS 61 and 62 together with private ones; the Postal Service sits in NAICS 491100. Sector `99-100` therefore excludes them, while the ownership aggregates (`999001`, `999101`, `999201`, `999301`) include them.
11. **National can differ from the sum of states** by construction and by timing (e.g. Colorado's May 2024 estimates were published on 2025-07-23, the national ones on 2025-04-02 using earlier Colorado QCEW data, [notice](https://www.bls.gov/oes/notices/2025/colorado-may-2024-oews-estimates.htm)).
12. **Withdrawals happen.** BLS can remove published values without publishing replacements ([example](https://www.bls.gov/oes/notices/2026/wage-data-for-mechanical-engineers-in-columbus-ga-al-msa.htm)). BLS re-posts every year's workbook at each release, so a change to a past year reaches the lake at the next fetch and build.
13. **The two BLS files of one release are not identical.** For May 2025 the workbook has every `time.series` row with the same employment and wages, plus the single-occupation broad and minor groups and two territory nonmetro areas; names differ (`U.S.` against `National`), and `employment_per_1000_jobs` and `location_quotient` differ in the last digit on about 0.05% of rows. The clean tables follow the workbook. Details: [clean_tables.md, section 7](clean_tables.md).

## Files in this directory

| File | Content |
|---|---|
| [oews_data_dictionary.md](oews_data_dictionary.md) | Raw tables `lake.raw.bls.oews.*`, field by field |
| [oews_clean_data_dictionary.md](oews_clean_data_dictionary.md) | Clean tables `lake.data.bls.oews.national` and `lake.data.bls.oews.geo`, field by field |
| [clean_tables.md](clean_tables.md) | Why the clean tables have their shape, how workbook codes are translated, repeated rows, what was left out |
| [identifiers_and_classifications.md](identifiers_and_classifications.md) | `series_id` anatomy; area, industry, ownership and occupation code schemes; hierarchy levels and summing rules; correspondence with the BLS workbook fields |
| [methodology_and_measures.md](methodology_and_measures.md) | Scope, sample design, MB3 estimation, wage and employment concepts, formulas, precision and rounding |
| [suppression_and_top_coding.md](suppression_and_top_coding.md) | Footnote codes, how to read null patterns, top-coding and its history, non-additivity |
| [comparability_over_time.md](comparability_over_time.md) | Why OEWS is not a time series; dated breaks in occupation, industry, area classification and in method |
| [relationships_and_crosswalks.md](relationships_and_crosswalks.md) | Lineage to QCEW, concept differences against QCEW/CES, join keys and delineation vintages, SOC/NAICS crosswalks |

## Relationship to other datasets

Details and join rules: [relationships_and_crosswalks.md](relationships_and_crosswalks.md).

| Dataset | Relationship |
|---|---|
| [QCEW](../qcew/README.md) | Sampling frame and employment benchmark of OEWS: each establishment's population employment is the average of its May and preceding November QCEW employment. OEWS totals are still not QCEW totals (different scope, pooling, rounding). Joins: state FIPS; metro via `'C' || substr(geo_area, 3, 4)` for QCEW 2024 and later. OEWS wages (straight-time rates) are not comparable to QCEW average pay (total payroll including bonuses) |
| [CES national](../ces/README.md) | Same job-count concept and nonfarm scope, monthly, by industry only. Independent estimate benchmarked to QCEW; OEWS does not use CES. Industry codes need an explicit map |
| [CES state and area](../sae/README.md) | Joins on state FIPS and on the 5-digit CBSA code (`substr(geo_area, 3)`), both on Bulletin 23-01 from January 2025 data. Industry by area exists there but not in OEWS |
| [HMDA](../../ffiec/hmda/README.md) | No shared entity. Only a geographic join: HMDA county or MSA/MD to OEWS metro through a CBSA delineation of the matching vintage. HMDA reports metropolitan divisions; OEWS reports the parent MSA |

## References

| Document | What it covers |
|---|---|
| [OEWS home](https://www.bls.gov/oes/) | Program entry point, latest release, notices |
| [OEWS frequently asked questions](https://www.bls.gov/oes/oes_ques.htm) | Scope, wage definition, location quotient, suppression, time-series caveat and the history of classification, area and method changes |
| [Technical notes, May 2025](https://www.bls.gov/oes/2025/may/oes_tec.htm) | Panels, sample size, response rates, classifications and area definitions of the current release |
| [Survey methods and reliability statement, May 2025 (PDF)](https://www.bls.gov/oes/methods_25.pdf) | Full methods: wage intervals, MB3, variance, confidentiality |
| [Handbook of Methods: OEWS](https://www.bls.gov/opub/hom/oews/home.htm) | Index to the chapters below |
| [Handbook: concepts](https://www.bls.gov/opub/hom/oews/concepts.htm) | Employment and wage definitions, SOC and NAICS use, government codes 9991-9993, wage intervals, scope |
| [Handbook: calculation](https://www.bls.gov/opub/hom/oews/calculation.htm) | MB3 model, donor matching, wage adjustment, benchmarking to QCEW, mean and percentile formulas, bootstrap variance |
| [Handbook: presentation](https://www.bls.gov/opub/hom/oews/presentation.htm) | Published data elements, RSE and confidence intervals |
| [Handbook: history](https://www.bls.gov/opub/hom/oews/history.htm) | Dated list of method, classification, area, scope and sample changes |
| [About the estimates](https://www.bls.gov/oes/current/oes_abo.htm) | Plain definitions of each published column, including per-1,000 jobs and location quotient |
| [`oe.txt`](https://download.bls.gov/pub/time.series/oe/oe.txt) | BLS layout note for the `oe` database (dated 2021, partly wrong; see the sourcing file) |
| [`oe.datatype`](https://download.bls.gov/pub/time.series/oe/oe.datatype), [`oe.footnote`](https://download.bls.gov/pub/time.series/oe/oe.footnote) | Verbatim measure and footnote code lists |
| [OEWS data tables](https://www.bls.gov/oes/tables.htm) | Per-year workbooks back to 1997, including the all-data file whose "Field Descriptions" sheet defines the workbook columns |
| [Documentation](https://www.bls.gov/oes/oes_doc.htm) and [archive](https://www.bls.gov/oes/oes_doc_arch.htm) | Area, occupation and industry definition workbooks; technical notes and methods per year |
| [Area definitions](https://www.bls.gov/oes/current/msa_def.htm) | County composition of each metro and nonmetro area |
| [OEWS notices](https://www.bls.gov/oes/notices/) | Delays, suspensions, withdrawals, classification and area changes |
| [Research estimates](https://www.bls.gov/oes/oessrcres.htm) | State x industry (May 2012+) and state x ownership (May 2025+) estimates, not in the lake |
| [MB3 research estimates](https://www.bls.gov/oes/oes-mb3-methods.htm) | Earlier years recomputed under the current method, not in the lake |
| [2018 SOC](https://www.bls.gov/soc/2018/home.htm) | Occupation classification structure and definitions |
| [OMB Bulletin 23-01 (PDF)](https://www.bls.gov/bls/omb-bulletin-23-01-revised-delineations-of-metropolitan-statistical-areas.pdf) | Metropolitan area delineations used from May 2024 |
