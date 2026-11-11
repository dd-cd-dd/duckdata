# QCEW: Quarterly Census of Employment and Wages (knowledge base)

What the QCEW numbers in the lake mean. How the files are fetched, parsed and refreshed is in the [sourcing file](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md). Field-by-field definitions are in the [data dictionary](qcew_data_dictionary.md). External facts were checked against the linked BLS pages on 2026-11-09; row counts come from project profiling of the BLS files (2026-11-07 and 2026-11-09). Statements marked "measured" were run on 2026-11-10 against the 2024 and 2025 files in `lake.bls.raw` (both final vintages); the numbers behind them are in [qcew-clean-notes.md](../../../dev/qcew-clean-notes.md).

## What the dataset contains

| Aspect | Value |
|---|---|
| Producer | U.S. Bureau of Labor Statistics with the state workforce agencies ([overview](https://www.bls.gov/cew/overview.htm)) |
| Nature | Tabulation of administrative records: employers' quarterly unemployment-insurance (UI) tax reports plus federal agency reports. A census, not a sample; no sampling error. Formerly called ES-202 |
| Unit of observation | One aggregate cell: area x ownership x industry, per quarter (`qcew_qtrly_singlefile`) or per year (`qcew_annual_singlefile`). No establishment- or employer-level records |
| Measures | Establishment count, employment for each month, total wages, taxable wages, UI contributions, average weekly wage; annual averages and average annual pay; a location quotient and an over-the-year change for every measure |
| Universe | Jobs covered by state UI laws or the federal UCFE program: more than 95% of U.S. jobs. Excludes proprietors, the unincorporated self-employed, unpaid family workers, railroad workers, the armed forces, most elected officials, and some farm and domestic workers |
| Time span in the lake | 1990 to 2026 Q1 quarterly; 1990 to 2025 annual. 1990-2000 are reconstructed from SIC-coded data |
| Frequency and lag | Quarterly release, about 5-6 months after the quarter; employment is monthly within it |
| Geography | U.S., 50 states, DC, Puerto Rico, Virgin Islands, every county or county equivalent, metropolitan and micropolitan statistical areas, combined statistical areas. U.S. totals exclude Puerto Rico and the Virgin Islands |
| Industry | NAICS to six digits, plus BLS rollups (total, 2 domains, supersectors). The NAICS vintage is that of the data year |
| Ownership | Private, federal, state and local government, and rollups |
| Size | About 14.6 million quarterly rows and 3.1 million annual rows per recent year; roughly 509 million rows in all |
| Seasonal adjustment | None |

## Key semantics

### Identifiers

Details: [identifiers_and_classifications.md](identifiers_and_classifications.md).

- There is no series ID. The row key is (`area_fips`, `own_code`, `industry_code`, `agglvl_code`, `size_code`, `year`, `qtr`). `size_code` is always `0` in the lake and `agglvl_code` is implied by the others, so (`year`, `qtr`, `area_fips`, `own_code`, `industry_code`) is already unique (measured).
- `area_fips` is five characters and not always numeric: `US000`; `SS000` state; `SSCCC` county; `SS999` unknown location within a state; `C` + the first four digits of the CBSA code for metropolitan and micropolitan areas (`C3310` = CBSA 33100); `CS` + three digits for combined areas; `USMSA`, `USCMS`, `USNMS` for all-MSA, all-CSA and non-MSA totals. No Metropolitan Divisions.
- `own_code`: `1` federal, `2` state, `3` local, `5` private are the leaves; `0` (all), `8` (government) and `9` (all except federal) are rollups.
- `industry_code` mixes BLS rollups (`10` total, `101`/`102` domains, `1011`-`1029` supersectors) with NAICS: hyphenated sectors (`31-33`, `44-45`, `48-49`) and 3- to 6-digit codes. QCEW-only codes: `999999` unclassified and the `238xx1`/`238xx2` residential/nonresidential splits.
- `agglvl_code` names the level: first digit = area type (1 national, 3 CSA, 4 MSA, 5 state, 7 county, 8 MicroSA, 9 special totals), second digit = industry depth (0 total, 1 total by ownership, 2 domain, 3 supersector, 4 sector, 5-8 NAICS 3-6 digit). Rows at different levels overlap; fix this column before summing or joining.
- Government is an ownership, not an industry. Total government is `own_code` 8, not `industry_code` 1028 (NAICS 92, public administration only).
- The `qcew_*_titles` tables hold current code lists only; older codes in the data can lack a title, so left-join.

### Coverage and concepts

Details: [coverage_and_measures.md](coverage_and_measures.md).

- **Employment** is a count of filled jobs, not people: covered workers who worked or received pay in the pay period including the 12th of the month, full- or part-time, counted at the place of work. Multiple jobholders are counted once per employer.
- **Establishment** is a single location with one predominant activity, not a firm.
- **Total wages** are everything paid in the calendar quarter regardless of when earned: bonuses, stock options, severance, tips, and in some states employer 401(k) contributions. Employer-paid social insurance and benefits are excluded.
- **Taxable wages and contributions** are state UI tax quantities. They depend on each state's wage base and tax schedule and are not comparable across states (inference, unverified). Both are 0 on every federal (`own_code` 1) row (measured).
- All money columns are nominal whole dollars. Nothing is seasonally adjusted.
- Late or missing employer reports are imputed without any marker: recently about 3-4% of employment and wages and 8-11% of establishments ([reporting rates](https://www.bls.gov/cew/reporting-rates/), as read by the project). The imputation method changed in 2020.

### Derived measures

| Columns | Definition |
|---|---|
| `avg_wkly_wage` | `total_qtrly_wages / mean(month1_emplvl, month2_emplvl, month3_emplvl) / 13`, rounded to whole dollars; written as `0` when the three months sum to 0, even if wages were paid (measured: exact on every disclosed row) |
| `annual_avg_emplvl` | Sum of the 12 monthly employment levels / 12, ties rounded to even. The divisor is 12 even when the cell existed for only part of the year (measured) |
| `annual_avg_estabs` | Sum of the 4 quarterly establishment counts / 4, ties rounded to even; can round to 0 (measured) |
| `total_annual_wages`, `taxable_annual_wages`, `annual_contributions` | Sum of the 4 quarters |
| `annual_avg_wkly_wage` | `total_annual_wages / annual_avg_emplvl / 52` |
| `avg_annual_pay` | `total_annual_wages / annual_avg_emplvl` (per job, not per worker), computed on the unrounded average: it cannot be reproduced from the published rounded `annual_avg_emplvl`, and is non-zero on some rows whose `annual_avg_emplvl` is 0 (measured) |
| `lq_<m>` | `(cell / area all-industry, all-ownership total) / (U.S. same industry and ownership / U.S. all-industry, all-ownership total)`, two decimals in the file. The U.S. is always the reference. BLS does not document the ratio measures (weekly wage, annual pay); the same ratio of ratios applied to the weekly wage reproduces `lq_avg_wkly_wage` (measured) |
| `oty_<m>_chg` | Value minus the same cell one year earlier (same quarter), from the published rounded values |
| `oty_<m>_pct_chg` | `100 * (current - prior) / prior`, rounded to tenths; `100.0` when the prior value is 0 and the current one is not, `0.0` when both are 0 (measured) |

Sources: [field definitions](https://www.bls.gov/help/def/ew.htm), [location quotients explained](https://www.bls.gov/cew/about-data/location-quotients-explained.htm), [over-the-year calculations](https://www.bls.gov/cew/about-data/over-the-year-calculations.htm).

### Quirks that are not apparent from the data

1. **A zero is often a placeholder.** Suppressed cells are rows with `disclosure_code` = `N` and every employment and wage measure written as `0` (57% of 2026 Q1 rows; about 60% of the most detailed cells per [BLS](https://www.bls.gov/cew/questions-and-answers.htm)). From 2004 the establishment count is still real on those rows. Cells that do not exist for a quarter are `-` rows, all zeros. Filter on `disclosure_code is null` for real values. `lq_*` and `oty_*` have their own flags. See [disclosure_and_suppression.md](disclosure_and_suppression.md).
2. **Nothing sums.** Published totals include suppressed cells, so the sum of disclosed children undercounts the parent. Levels and rollup ownerships overlap. Read totals from the row at the level wanted.
3. **Not a time series.** BLS: "QCEW data are not designed as a time series" ([Q&A 17](https://www.bls.gov/cew/questions-and-answers.htm)). Each year uses the NAICS version and area definitions of its time, and history is not recoded. See [comparability_over_time.md](comparability_over_time.md).
4. **NAICS vintage by year.** NAICS 2002 for 1990-2006, 2007 for 2007-2010, 2012 for 2011-2016, 2017 for 2017-2021, 2022 from 2022. Detailed industry series break at each switch.
5. **MSA codes are not stable.** December 2003 delineations for 1990-2012, February 2013 for 2013-2023, July 2023 from 2024. The same `Cxxxx` code can cover different counties.
6. **MSA industry detail ended in 2025.** Only MSA totals (`agglvl_code` 40) are published from 2025 Q3; levels 41-48 are `-` placeholders in 2025 Q3-Q4, absent from the 2025 annual file (measured) and absent in 2026. BLS pages disagree on whether the change began with Q2 or Q3; the file shows Q3.
7. **Connecticut breaks in 2024.** Planning regions `09110`-`09190` replace counties `09001`-`09015` with no direct mapping.
8. **1990-2000 are different.** NAICS data are reconstructed from SIC, most suppressed cells are missing rather than flagged, and files are a third the size. Absence of a row is not absence of activity. In 1990 nearly all `oty_*` values are flagged `N`.
9. **Q4-to-Q1 steps.** Industry, ownership and location reclassifications take effect in the first quarter, so Q1 changes in detailed cells mix real and administrative change ([Q&A 11](https://www.bls.gov/cew/questions-and-answers.htm)).
10. **`oty_*` is unadjusted and differs from the news release.** The County Employment and Wages release uses an adjusted prior-year base that removes administrative changes; the file columns do not ([technical note](https://www.bls.gov/cew/news-release-technical-note.htm)).
11. **Average weekly wage is not a wage rate.** It moves with bonuses, the number of paydays in the quarter and the full-/part-time mix ([fact sheet](https://www.bls.gov/cew/publications/factsheets/fluctuations-in-average-weekly-wages.htm)).
12. **Recent data are preliminary with no marker.** Each quarter is revised at every release until the next year's Q1 release (Q1 published five times, Q4 twice). The lake holds only the latest vintage; `dd_as_at_date` dates it (`dd_effective_date` is the month the quarter was first scheduled for and does not move with revisions). As of 2026-11-09, 2026 Q1 is preliminary and 2025 is final.
13. **Use the annual table for annual figures.** Annual cells have their own disclosure decisions; rebuilding from quarterly rows fails wherever a quarter is flagged.
14. **Government detail widened in 2022.** State and local government cells that were suppressed became public for many states from 2022 Q1: a disclosure change, not growth.
15. **`US000` excludes Puerto Rico and the Virgin Islands**, although both have state-level rows (`72000`, `78000`) ([agglvl titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm)).
16. **`SS999` and `999999` are real.** Establishments with unknown county or industry are in the state and all-industry totals, so counties do not sum to the state even without suppression.
17. **BLS layout pages name one column differently.** The annual layout lists `annual_avg_estabs_count`; the file and the lake use `annual_avg_estabs`.
18. **The LQ and OTY flags do not cover establishments.** `lq_disclosure_code` / `oty_disclosure_code` = `N` zero the employment, wage, contribution and weekly-wage columns only; `lq_qtrly_estabs`, `oty_qtrly_estabs_chg` and `oty_qtrly_estabs_pct_chg` (and the annual equivalents) stay real, because establishment counts are disclosed ([Q&A](https://www.bls.gov/cew/questions-and-answers.htm); measured).
19. **The annual table is suppressed more than the quarterly one.** A disclosed annual cell never has a suppressed quarter, but about 220,000 annual cells flagged `N` in 2024 have at least one disclosed quarter (measured).
20. **MSA rows include Puerto Rico; `USMSA` does not.** The 393 MSA total rows sum to more than `USMSA` by the 6 Puerto Rico MSAs. `USMSA` + `USNMS` = `US000` exactly (measured).
21. **What does sum.** With no suppression in the way, the files are additive to the unit: ownerships 1 + 2 + 3 + 5 = 0, the 50 states + DC = `US000`, counties including `SS999` = their state, and national private industry levels each sum to the private total (measured, 2025 Q4).
22. **A disclosed row can be all zeros.** Real zero employment occurs on about 0.6% of disclosed quarterly rows, sometimes with wages. In 2025 Q1 only, 2,060 MSA industry rows are disclosed with zero establishments: cells that do not exist and were `-` in other years (measured).
18. **The LQ and OTY flags do not cover establishments.** `lq_disclosure_code` / `oty_disclosure_code` = `N` zero the employment, wage, contribution and weekly-wage columns only; `lq_qtrly_estabs`, `oty_qtrly_estabs_chg` and `oty_qtrly_estabs_pct_chg` (and the annual equivalents) stay real, because establishment counts are disclosed ([Q&A](https://www.bls.gov/cew/questions-and-answers.htm); measured).
19. **The annual table is suppressed more than the quarterly one.** A disclosed annual cell never has a suppressed quarter, but about 220,000 annual cells flagged `N` in 2024 have at least one disclosed quarter (measured).
20. **MSA rows include Puerto Rico; `USMSA` does not.** The 393 MSA total rows sum to more than `USMSA` by the 6 Puerto Rico MSAs. `USMSA` + `USNMS` = `US000` exactly (measured).
21. **What does sum.** With no suppression in the way, the files are additive to the unit: ownerships 1 + 2 + 3 + 5 = 0, the 50 states + DC = `US000`, counties including `SS999` = their state, and national private industry levels each sum to the private total (measured, 2025 Q4).
22. **A disclosed row can be all zeros.** Real zero employment occurs on about 0.6% of disclosed quarterly rows, sometimes with wages. In 2025 Q1 only, 2,060 MSA industry rows are disclosed with zero establishments: cells that do not exist and were `-` in other years (measured).

## Files in this directory

| File | Contents |
|---|---|
| [README.md](README.md) | This summary |
| [qcew_data_dictionary.md](qcew_data_dictionary.md) | Every field of `lake.bls.raw.qcew_qtrly_singlefile`, `qcew_annual_singlefile` and the five `qcew_*_titles` tables: type, presence, semantics |
| [qcew_clean_data_dictionary.md](qcew_clean_data_dictionary.md) | Every column of the analysis-ready `lake.bls.data.qcew_quarterly` and `qcew_annual`: type, when it is null, semantics. Their design is in [qcew-clean-schema.md](../../../dev/qcew-clean-schema.md) |
| [identifiers_and_classifications.md](identifiers_and_classifications.md) | Row key, area code construction, ownership, industry rollups and supersector mapping, all 56 aggregation levels, size classes, title-table caveats, LABSTAT `EN` series ID anatomy |
| [coverage_and_measures.md](coverage_and_measures.md) | Data sources, coverage and exclusions, concept definitions, reference periods, formulas for every derived measure, imputation |
| [disclosure_and_suppression.md](disclosure_and_suppression.md) | `N` and `-` flags, zero-fill rules by era, observed counts, government disclosure change, effect on aggregation |
| [comparability_over_time.md](comparability_over_time.md) | NAICS and geography vintages, reclassifications, method changes, revision cycle, guidance for building series |
| [relationships_to_other_datasets.md](relationships_to_other_datasets.md) | Benchmark role for CES, SAE and OEWS, area and industry crosswalk rules, HMDA joins, external comparisons, safe and unsafe joins |

## Relationship to other datasets

Details: [relationships_to_other_datasets.md](relationships_to_other_datasets.md).

- [CES national](../ces/README.md): QCEW is the sampling frame and the source of the annual March benchmark (about 97% of CES-scope employment). Same reference pay period, but CES is a sample, is in thousands, excludes agriculture and private households and includes non-covered workers. The benchmark month corresponds to `qtr` 1, `month3_emplvl`.
- [SAE (CES state and metro)](../sae/README.md): benchmarked to QCEW each year. States map to `SS000`; an SAE MSA code maps to `'C' || substr(area_code, 1, 4)`; metropolitan divisions have no QCEW row. Delineations match only for 2024 on.
- [OEWS](../oews/README.md): employment is benchmarked to QCEW May and November levels. QCEW has no occupations; OEWS has no counties. Shared grain is state and metro totals and national industry.
- [HMDA](../../ffiec/hmda/README.md): no program link. Joinable on county FIPS (`county_code` to `area_fips` at county levels) for local economic context; nothing joins to `lei`, since QCEW has no employer identifiers.

## References

| Document | What it covers |
|---|---|
| [QCEW program home](https://www.bls.gov/cew/) | Entry point |
| [QCEW overview](https://www.bls.gov/cew/overview.htm) | Coverage, exclusions, sources, confidentiality, uses |
| [QCEW questions and answers](https://www.bls.gov/cew/questions-and-answers.htm) | Suppression rules by era, totals versus sums, NAICS versions, revisions, time-series caveats |
| [Handbook of Methods: QCEW](https://www.bls.gov/opub/hom/cew/home.htm) | Concepts, data sources, design, calculation, presentation, history |
| [QCEW field definitions](https://www.bls.gov/help/def/ew.htm) | Definitions of employment, wages, establishments; weekly wage and annual pay formulas |
| [Quarterly file layout](https://www.bls.gov/cew/about-data/downloadable-file-layouts/quarterly/naics-based-quarterly-layout.htm) | Fields of the quarterly CSV |
| [Annual file layout](https://www.bls.gov/cew/about-data/downloadable-file-layouts/annual/naics-based-annual-layout.htm) | Fields of the annual CSV |
| [Location quotients explained](https://www.bls.gov/cew/about-data/location-quotients-explained.htm) | LQ formula |
| [Over-the-year calculations](https://www.bls.gov/cew/about-data/over-the-year-calculations.htm) | OTY formulas and rounding |
| [Classifications index](https://www.bls.gov/cew/classifications/) | Area, industry, ownership, size and aggregation-level code lists and crosswalks |
| [QCEW area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm) | Area code structure and delineation vintages |
| [Aggregation level titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm) | `agglvl_code` list |
| [High-level industries and crosswalk](https://www.bls.gov/cew/classifications/industry/high-level-industries.htm) | Domains and supersectors |
| [News release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm) | Dated log of changes and anomalies |
| [QCEW revisions](https://www.bls.gov/cew/revisions/) | Revision schedule and magnitudes; its [CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv) lists every published vintage of the U.S. and state totals from 2017 |
| [Data availability](https://www.bls.gov/cew/about-data/data-availability.htm) | Years available per product |
| [Release calendar](https://www.bls.gov/cew/release-calendar.htm) | Release dates |
| [Imputation methodology](https://www.bls.gov/cew/additional-resources/imputation-methodology.htm) | Imputation and the 2020 change |
| [Improved usability of state and local government data](https://www.bls.gov/cew/additional-resources/improved-usability-of-state-and-local-government-data.htm) | 2022 government disclosure change |
| [Researchers guide to QCEW](https://www.bls.gov/cew/publications/researchers-guide/home.htm) | BLS guidance on analytical pitfalls |
| [Employment and Wages, Annual Averages](https://www.bls.gov/cew/publications/employment-and-wages-annual-averages/current/) | Annual bulletin with headline totals |
