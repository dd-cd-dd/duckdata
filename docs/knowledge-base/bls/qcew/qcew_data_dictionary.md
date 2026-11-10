# QCEW data dictionary

## Shared keys: `qcew_qtrly_singlefile` and `qcew_annual_singlefile`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `area_fips` | varchar | Always. Code set changes over time: MSA delineations are Dec 2003 for 1990-2012, Feb 2013 for 2013-2023 and July 2023 from 2024, and history is not re-tabulated. Connecticut planning regions `09110`-`09190` replace counties `09001`-`09015` from 2024. ([area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm)) | 5-character area code with leading zeros kept. `US000` nation (excludes PR and VI), `USCMS`/`USMSA`/`USNMS` all-CSA/all-MSA/non-MSA totals, `SS000` state, `SSCCC` county or county equivalent, `SS999` unknown location in state, `C` + first 4 CBSA digits for MSA or MicroSA (exceptions `C257A`, `C368A`), `CS` + 3 digits for CSA. Metropolitan Divisions are not published. Join key to `qcew_area_titles`. |
| `own_code` | varchar | Always. `4` has no NAICS-based data ([ownership titles](https://www.bls.gov/cew/classifications/ownerships/ownership-titles.htm)). | Ownership: `0` total covered, `1` federal, `2` state, `3` local, `4` international government, `5` private, `8` total government, `9` total UI-covered (excludes federal). `0`, `8` and `9` are rollups, so summing across own_code double counts. |
| `industry_code` | varchar | Always. NAICS vintage depends on the data year: 2002 for 1990-2006 (1990-2000 reconstructed from SIC), 2007 for 2007-2010, 2012 for 2011-2016, 2017 for 2017-2021, 2022 from 2022 ([industry titles](https://www.bls.gov/cew/classifications/industry/industry-titles.htm)). | Up to 6 characters. `10` all industries, `101`/`102` goods-producing/service-providing domains, `1011`-`1029` BLS supersectors ([crosswalk](https://www.bls.gov/cew/classifications/industry/high-level-industries.htm)), hyphenated sectors `31-33`, `44-45`, `48-49`, then 3-6 digit NAICS. QCEW-specific: `238xx1`/`238xx2` residential/nonresidential splits and `999999` unclassified ([differences](https://www.bls.gov/cew/additional-resources/bls-and-qcew-naics-differences.htm)). |
| `agglvl_code` | varchar | Always. MSA industry levels `41`-`48` are present but all `-` from 2025 Q3; sources disagree on whether the change started in Q2 or Q3 2025 ([notice](https://www.bls.gov/cew/notices/2025/change-in-the-presentation-of-metropolitan-statistical-area-data-in-qcew.htm)). | 2-digit aggregation level that the row's area, ownership and industry imply. `10`-`18` national, `30` CSA, `40`-`48` MSA (industry detail private only), `50`-`58` state, `70`-`78` county, `80` MicroSA, `91`-`96` special US/state totals. Within each block, the codes run from total through domain, supersector and sector to NAICS 3-6 ([agglvl titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm)). Filter on this column to avoid fan-out between overlapping levels. |
| `size_code` | varchar | Always `0` in singlefiles. Size classes `1`-`9` exist only in the uncollected Q1 `by_size` file. | Establishment size class. `0` means all sizes. |
| `year` | smallint | Always. Equals the file year: 1990 onward, and the annual file only once Q4 is published. | Reference year. |
| `qtr` | varchar | Always. `1`-`4` in qtrly (the current year holds only the published quarters) and `A` in annual. | Reference quarter, or `A` for an annual average or total. Together with the six fields above it forms the unique row key in a file. |
| `disclosure_code` | varchar | Nullable. NULL (an empty string in the file) when disclosed. `N` when suppressed: about 57% of 2026 Q1 rows. `-` for a non-existent cell, in the quarterly table only (1.4% of 2024 rows, 9.0% of 2025 rows including all MSA industry rows in Q3-Q4); absent from the 2024 and 2025 annual files and from 2026 Q1. 1990-2000: most suppressed cells are absent rather than flagged ([Q&A](https://www.bls.gov/cew/questions-and-answers.htm)). | Confidentiality flag for the level measures. When it is `N` or `-`, the measures are written as `0`, not NULL. They are zero-filled placeholders, not zero activity. Higher-level totals still include suppressed cells, so summing disclosed children undercounts the parent. |
| `filename` | varchar | Always. Partition column. | Source file the row came from: `qcew.<YYYY>_qtrly_singlefile` or `qcew.<YYYY>_annual_singlefile`. The project's name, not a BLS name. Re-fetching replaces the whole partition. |
| `dd_extracted_at` | timestamptz | Always. | Start of the `dd-scrape` run that loaded the partition (UTC, to the second). Pipeline lineage only. |
| `dd_src_modified_at` | timestamptz | Always. | HTTP `Last-Modified` of the BLS zip. The scraper compares it to decide whether to re-download. Files for the last two years are overwritten in place on each release while the quarters are revised ([revisions](https://www.bls.gov/cew/revisions/)), so this column dates the vintage you hold. |

## Quarterly measures: `qcew_qtrly_singlefile`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `qtrly_estabs` | bigint | Always. Still published on `N` rows from 2004. `0` on `-` rows, and on `N` rows in 2001-2003. | Count of establishments for the quarter: single locations with one predominant activity, not firms. |
| `month1_emplvl` | bigint | Always. `0` when `disclosure_code` is `N` or `-`. | Covered employment (filled jobs, full- or part-time, by place of work) for the pay period including the 12th of the quarter's first month. Multiple jobholders are counted at each employer ([concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)). |
| `month2_emplvl` | bigint | Same as `month1_emplvl`. | Same for the quarter's second month. Q2 `month2` (May) and the prior year's Q4 `month2` (November) are the months OEWS benchmarks to. |
| `month3_emplvl` | bigint | Same as `month1_emplvl`. | Same for the quarter's third month. Q1 `month3` is March, the CES benchmark month. |
| `total_qtrly_wages` | bigint | Always. `0` when `N` or `-`. | Total wages paid in the quarter, in whole dollars, regardless of when earned. Includes bonuses, stock options, severance, tips and the cash value of meals and lodging. Excludes employer contributions to social insurance and pensions ([concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)). |
| `taxable_qtrly_wages` | bigint | Always. `0` when `N` or `-`. Always `0` on federal (`own_code` `1`) rows, since UCFE carries no state UI tax (measured on 2024-2025: 948,504 disclosed rows). | Wages subject to state UI tax, in dollars, as reported by the state UI agency. The taxable wage base differs by state (federal minimum $7,000 per worker per year), so the field is not comparable across states (inference, unverified). Of limited analytic use. |
| `qtrly_contributions` | bigint | Same as `taxable_qtrly_wages`. | Employer UI contributions (tax) paid for the quarter, in dollars. Of limited analytic use. |
| `avg_wkly_wage` | bigint | Always. `0` when `N` or `-`, and `0` on disclosed rows whose three months of employment sum to 0. | `total_qtrly_wages / mean(month1..3_emplvl) / 13`, computed on unrounded values and published in whole dollars ([definitions](https://www.bls.gov/help/def/ew.htm)). It is not a pay rate: it moves with bonuses, the number of pay periods and the full/part-time mix ([fact sheet](https://www.bls.gov/cew/publications/factsheets/fluctuations-in-average-weekly-wages.htm)). |
| `lq_disclosure_code` | varchar | Nullable. NULL when disclosed, `N` when any component of the LQ is unavailable or suppressed: always on `N` and `-` rows, and on disclosed rows whose `US000` reference cell is suppressed. | Disclosure flag for the `lq_*` columns except `lq_qtrly_estabs`: the other seven are `0` when the flag is `N`, while the establishment LQ stays published on `N` rows ([Q&A](https://www.bls.gov/cew/questions-and-answers.htm); measured on 2024-2025). |
| `lq_qtrly_estabs` | double | Always. `0` on `-` rows; real on `N` rows whatever `lq_disclosure_code` says. BLS says the 1990 and 2001 files carry no LQs ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)), yet the 1990 annual file is populated; the 1990 and 2001 quarterly files were not profiled (unverified). | Location quotient: (row value / local all-industry, all-ownership total) / (US industry value / US all-industry, all-ownership total). The US is always the reference. Two decimals in the file. 1 means the same concentration as the nation, and >1 more concentrated ([LQ explained](https://www.bls.gov/cew/about-data/location-quotients-explained.htm)). |
| `lq_month1_emplvl` | double | Always, `0` when `lq_disclosure_code` is `N`. | Employment LQ for month 1, by the same formula. This is the LQ BLS documents explicitly and the one analysts mostly use. |
| `lq_month2_emplvl` | double | Same as `lq_month1_emplvl`. | Employment LQ for month 2. |
| `lq_month3_emplvl` | double | Same as `lq_month1_emplvl`. | Employment LQ for month 3. |
| `lq_total_qtrly_wages` | double | Same as `lq_month1_emplvl`. | Total-wages LQ. BLS says the calculation is the same as for employment. |
| `lq_taxable_qtrly_wages` | double | Same as `lq_month1_emplvl`. | Taxable-wages LQ, by the same formula. |
| `lq_qtrly_contributions` | double | Same as `lq_month1_emplvl`. | Contributions LQ, by the same formula. |
| `lq_avg_wkly_wage` | double | Same as `lq_month1_emplvl`. | Average-weekly-wage LQ. BLS does not document it; measured on 2025 Q4, it is (row AWW / the area's all-industry, all-ownership AWW) / (US AWW of the same industry and ownership / US all-industry, all-ownership AWW). |
| `oty_disclosure_code` | varchar | Nullable. NULL when disclosed, `N` when the year-earlier or current value is unavailable or suppressed (the prior-year row is `N` or missing; a prior-year `-` row counts as zeros and leaves the flag NULL). BLS says the 1990 and 2001 files carry no OTY values (no NAICS-basis prior year, [Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)); quarterly files of those years were not profiled (unverified). | Disclosure flag for the `oty_*` columns except the establishment pair: the other 14 are `0` when the flag is `N`, while `oty_qtrly_estabs_chg` and `oty_qtrly_estabs_pct_chg` stay published (measured on 2024-2025). |
| `oty_qtrly_estabs_chg` | bigint | Always. Published whatever `oty_disclosure_code` says, when a prior-year row exists. | Over-the-year change: the current value minus the same cell in the same quarter of the prior year, computed from published (rounded) values and unadjusted. The news release instead uses an adjusted base, so its figures differ ([OTY calculations](https://www.bls.gov/cew/about-data/over-the-year-calculations.htm)). Code and NAICS changes across years break comparability. |
| `oty_qtrly_estabs_pct_chg` | double | Same as `oty_qtrly_estabs_chg`. | `100 * (current - prior) / prior`, rounded to tenths. Negative values are allowed. Every `oty_*_pct_chg` is `100.0` when the prior value is 0 and the current one is not, and `0.0` when both are 0. |
| `oty_month1_emplvl_chg` | bigint | Always, `0` when `oty_disclosure_code` is `N`. | OTY level change in month-1 employment. |
| `oty_month1_emplvl_pct_chg` | double | Same as `oty_month1_emplvl_chg`. | OTY percent change in month-1 employment. |
| `oty_month2_emplvl_chg` | bigint | Same as `oty_month1_emplvl_chg`. | OTY level change in month-2 employment. |
| `oty_month2_emplvl_pct_chg` | double | Same as `oty_month1_emplvl_chg`. | OTY percent change in month-2 employment. |
| `oty_month3_emplvl_chg` | bigint | Same as `oty_month1_emplvl_chg`. | OTY level change in month-3 employment. |
| `oty_month3_emplvl_pct_chg` | double | Same as `oty_month1_emplvl_chg`. | OTY percent change in month-3 employment. |
| `oty_total_qtrly_wages_chg` | bigint | Same as `oty_month1_emplvl_chg`. | OTY change in total quarterly wages, in dollars. |
| `oty_total_qtrly_wages_pct_chg` | double | Same as `oty_month1_emplvl_chg`. | OTY percent change in total quarterly wages. |
| `oty_taxable_qtrly_wages_chg` | bigint | Same as `oty_month1_emplvl_chg`. | OTY change in taxable wages, in dollars. |
| `oty_taxable_qtrly_wages_pct_chg` | double | Same as `oty_month1_emplvl_chg`. | OTY percent change in taxable wages. |
| `oty_qtrly_contributions_chg` | bigint | Same as `oty_month1_emplvl_chg`. | OTY change in UI contributions, in dollars. |
| `oty_qtrly_contributions_pct_chg` | double | Same as `oty_month1_emplvl_chg`. | OTY percent change in UI contributions. |
| `oty_avg_wkly_wage_chg` | bigint | Same as `oty_month1_emplvl_chg`. | The difference of the two published AWWs, in dollars, not a recomputation from components. |
| `oty_avg_wkly_wage_pct_chg` | double | Same as `oty_month1_emplvl_chg`. | OTY percent change in the published AWW. |

## Annual measures: `qcew_annual_singlefile`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `annual_avg_estabs` | bigint | Always. Still published on `N` rows from 2004. A file for year Y exists only after Q4 of Y is released. | Sum of the four quarterly establishment counts / 4, ties rounded to even, so it is `0` for a cell with one establishment in one or two quarters (measured on 2024-2025). BLS's layout page calls it `annual_avg_estabs_count`, but the file header and the lake use `annual_avg_estabs` ([annual layout](https://www.bls.gov/cew/about-data/downloadable-file-layouts/annual/naics-based-annual-layout.htm)). |
| `annual_avg_emplvl` | bigint | Always. `0` when `disclosure_code` is `N` or `-`. | Sum of the 12 monthly employment levels / 12, ties rounded to even; months of a quarter in which the cell did not exist count as 0 (measured on 2024-2025). Annual files are published separately, so use them rather than rebuilding annual figures from quarterly rows, whose suppression differs. |
| `total_annual_wages` | bigint | Always. `0` when `N` or `-`. | Sum of the four quarterly total wages, in dollars. |
| `taxable_annual_wages` | bigint | Same as `total_annual_wages`. | Sum of the four quarterly taxable wages, in dollars. Not comparable across states (see `taxable_qtrly_wages`). |
| `annual_contributions` | bigint | Same as `total_annual_wages`. | Sum of the four quarterly UI contributions, in dollars. |
| `annual_avg_wkly_wage` | bigint | Same as `total_annual_wages`. | `total_annual_wages / annual_avg_emplvl / 52`, in whole dollars ([definitions](https://www.bls.gov/help/def/ew.htm)). |
| `avg_annual_pay` | bigint | Same as `total_annual_wages`. | `total_annual_wages / annual_avg_emplvl`, in whole dollars per job (not per person), computed on the unrounded average employment: dividing the two published columns gives a different number on most rows, and the pay is non-zero on some disclosed rows whose `annual_avg_emplvl` rounds to 0 (measured on 2024-2025). This is the headline annual pay measure. |
| `lq_disclosure_code` | varchar | Nullable. NULL when disclosed, `N` when unavailable. In 1990 it is `N` on only about 200 rows. | Disclosure flag for the annual `lq_*` columns except `lq_annual_avg_estabs`: the other six are `0` when it is `N`. |
| `lq_annual_avg_estabs` | double | Always. Real on `N` rows whatever `lq_disclosure_code` says. | LQ of average establishments, by the same formula as `lq_qtrly_estabs`. Two decimals in the file. |
| `lq_annual_avg_emplvl` | double | Always, `0` when `lq_disclosure_code` is `N`. | Employment LQ relative to the US. This is the standard industry-concentration measure. |
| `lq_total_annual_wages` | double | Same as `lq_annual_avg_emplvl`. | Total-wages LQ. |
| `lq_taxable_annual_wages` | double | Same as `lq_annual_avg_emplvl`. | Taxable-wages LQ. |
| `lq_annual_contributions` | double | Same as `lq_annual_avg_emplvl`. | Contributions LQ. |
| `lq_annual_avg_wkly_wage` | double | Same as `lq_annual_avg_emplvl`. | AWW LQ, a ratio of ratios (see `lq_avg_wkly_wage`; the annual columns themselves were not recomputed, unverified). |
| `lq_avg_annual_pay` | double | Same as `lq_annual_avg_emplvl`. | Average-annual-pay LQ; presumably the same ratio of ratios as `lq_avg_wkly_wage` (unverified). |
| `oty_disclosure_code` | varchar | Nullable. NULL when disclosed, `N` when unavailable. `N` on about 98% of 1990 rows. | Disclosure flag for the annual `oty_*` columns except the establishment pair: the other 12 are `0` when it is `N`. |
| `oty_annual_avg_estabs_chg` | bigint | Always. Published whatever `oty_disclosure_code` says. | The current annual value minus the prior year's, from published values and unadjusted ([OTY calculations](https://www.bls.gov/cew/about-data/over-the-year-calculations.htm)). |
| `oty_annual_avg_estabs_pct_chg` | double | Same as `oty_annual_avg_estabs_chg`. | `100 * (current - prior) / prior`, rounded to tenths. |
| `oty_annual_avg_emplvl_chg` | bigint | Always, `0` when `oty_disclosure_code` is `N`. | OTY change in annual average employment. |
| `oty_annual_avg_emplvl_pct_chg` | double | Same as `oty_annual_avg_emplvl_chg`. | OTY percent change in annual average employment. |
| `oty_total_annual_wages_chg` | bigint | Same as `oty_annual_avg_emplvl_chg`. | OTY change in total annual wages, in dollars. |
| `oty_total_annual_wages_pct_chg` | double | Same as `oty_annual_avg_emplvl_chg`. | OTY percent change in total annual wages. |
| `oty_taxable_annual_wages_chg` | bigint | Same as `oty_annual_avg_emplvl_chg`. | OTY change in taxable annual wages, in dollars. |
| `oty_taxable_annual_wages_pct_chg` | double | Same as `oty_annual_avg_emplvl_chg`. | OTY percent change in taxable annual wages. |
| `oty_annual_contributions_chg` | bigint | Same as `oty_annual_avg_emplvl_chg`. | OTY change in annual UI contributions, in dollars. |
| `oty_annual_contributions_pct_chg` | double | Same as `oty_annual_avg_emplvl_chg`. | OTY percent change in annual UI contributions. |
| `oty_annual_avg_wkly_wage_chg` | bigint | Same as `oty_annual_avg_emplvl_chg`. | The difference of the two published annual AWWs, in dollars. |
| `oty_annual_avg_wkly_wage_pct_chg` | double | Same as `oty_annual_avg_emplvl_chg`. | OTY percent change in the annual AWW. |
| `oty_avg_annual_pay_chg` | bigint | Same as `oty_annual_avg_emplvl_chg`. | The difference of the two published average annual pays, in dollars. |
| `oty_avg_annual_pay_pct_chg` | double | Same as `oty_annual_avg_emplvl_chg`. | OTY percent change in average annual pay. |

## Title tables: `qcew_area_titles`, `qcew_industry_titles`, `qcew_ownership_titles`, `qcew_size_titles`, `qcew_agglevel_titles`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `area_fips` | varchar | Always (`qcew_area_titles`). Current vintage only, so historic codes in the data (pre-2013 MSAs, pre-2024 Connecticut counties) may have no match; older codes are on separate BLS pages ([area titles](https://www.bls.gov/cew/classifications/areas/qcew-area-titles.htm)). | Area code, the join key to `area_fips` in the data tables. 4,649 rows on 2026-11-09. Some legacy codes are kept (for example both Dade `12025` and Miami-Dade `12086`). |
| `area_title` | varchar | Always. | Area name, for example `Autauga County, Alabama`. |
| `industry_code` | varchar | Always (`qcew_industry_titles`). Current list, which also keeps some codes of older NAICS vintages. | Industry code, the join key to `industry_code`. 2,678 rows on 2026-11-10 (2,677 on 2026-11-09). |
| `industry_title` | varchar | Always. Whitespace stripped on load. | Industry name. The title repeats the code, for example `10 Total, all industries` for the BLS rollups and `NAICS 445 Food and beverage retailers` for NAICS codes. Codes that exist only in an older NAICS vintage are prefixed with it, for example `NAICS12 21111 Oil and gas extraction` (519 rows with a `NAICS02`, `NAICS07`, `NAICS12` or `NAICS17` prefix on 2026-11-09). |
| `own_code` | varchar | Always (`qcew_ownership_titles`). | Ownership code (`0`-`5`, `8`, `9`). 8 rows. |
| `own_title` | varchar | Always. | Ownership name, for example `Private`. |
| `size_code` | varchar | Always (`qcew_size_titles`). | Size class `0`-`9`. 10 rows. Only `0` occurs in the singlefiles. |
| `size_title` | varchar | Always. | Size-class label: `0` all sizes, then `1` <5, `2` 5-9, `3` 10-19, `4` 20-49, `5` 50-99, `6` 100-249, `7` 250-499, `8` 500-999, `9` 1000+ employees, measured by March employment ([size titles](https://www.bls.gov/cew/classifications/size/size-titles.htm)). |
| `agglvl_code` | varchar | Always (`qcew_agglevel_titles`). | Aggregation-level code. 56 rows, more than occur in any one singlefile (36 in 2026 Q1). |
| `agglvl_title` | varchar | Always. | Description of the aggregation level: its geography, its industry depth and whether it is by ownership or by size ([agglvl titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm)). |
| `filename` | varchar | Always. Partition column. | `qcew.area_titles`, `qcew.industry_titles`, `qcew.ownership_titles`, `qcew.size_titles` or `qcew.agglevel_titles`. |
| `dd_extracted_at` | timestamptz | Always. | Start of the `dd-scrape` run that loaded the table (UTC). |
| `dd_src_modified_at` | timestamptz | Always. | HTTP `Last-Modified` of the title CSV on www.bls.gov. |
