# QCEW data dictionary (`duckdata.raw.bls.qcew`)

Presence notes are measured on every yearly file of 1990-2026 (2026-08-28 release). Codes are decoded in [identifiers](identifiers_and_crosswalks.md), suppression and formulas in [methodology](methodology_and_comparability.md), lineage in the [sourcing file](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md#lineage-columns).

## Shared keys: `qtrly_singlefile` and `annual_singlefile`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `area_fips` | varchar | Always. Metro codes follow the delineation of the data year, and Connecticut planning regions replace its counties from 2024 ([comparability](methodology_and_comparability.md#comparability-over-time)). | 5-character area code, leading zeros kept: `US000` nation (without PR and VI), `USMSA`/`USCMS`/`USNMS`, `SS000` state, `SSCCC` county, `SS999` unknown location in a state, `Cxxxx` MSA or MicroSA, `CSxxx` CSA ([areas](identifiers_and_crosswalks.md#areas-area_fips)). Join key to `area_titles`. |
| `own_code` | varchar | Always. `4` never occurs. | Ownership: `0` total covered, `1` federal, `2` state, `3` local, `5` private, `8` total government, `9` total excluding federal. `0`, `8` and `9` are rollups: summing across `own_code` double counts ([ownership](identifiers_and_crosswalks.md#ownership-own_code)). |
| `industry_code` | varchar | Always. On the NAICS version of the data year ([comparability](methodology_and_comparability.md#comparability-over-time)). | Up to 6 characters: `10` all industries, `101`/`102` domains, `1011`-`1029` supersectors, sectors (`31-33`, `44-45`, `48-49` hyphenated), 3- to 6-digit NAICS with QCEW's own departures ([industry](identifiers_and_crosswalks.md#industry-industry_code)). |
| `agglvl_code` | varchar | Always. MSA industry levels `41`-`48` are all `-` from 2025 Q3 and absent from 2026. | 2-digit aggregation level implied by the row's area, ownership and industry ([codes](identifiers_and_crosswalks.md#aggregation-level-agglvl_code)). Filter on it: levels overlap. |
| `size_code` | varchar | Always `0`. | Establishment size class; `0` is all sizes. Size classes `1`-`9` are a separate product, not collected. |
| `year` | smallint | Always. 1990 onward; equals the file's year. | Reference year. |
| `qtr` | varchar | Always. `1`-`4` in the quarterly table (the current year holds only the published quarters), `A` in the annual table. | Reference quarter, or `A` for an annual average or total. `(year, qtr, area_fips, own_code, industry_code)` is the unique row key within one upload. |
| `disclosure_code` | varchar | Nullable: null when published, `N` when suppressed (57% of 2026 Q1 rows), `-` for a cell that does not exist that quarter (quarterly table only; 1.4% of 2024 rows, 9.0% of 2025 rows). Before 2001 most suppressed cells are absent or `-` ([suppression](methodology_and_comparability.md#disclosure-and-suppression)). | Confidentiality flag for the level measures. On `N` and `-` rows the measures are `0`, not null: placeholders, not zero activity. Higher-level totals still include suppressed cells. |
| `filename` | varchar | Always. Partition column. | Source file: `qcew.<YYYY>_qtrly_singlefile` or `qcew.<YYYY>_annual_singlefile` (the project's name, not BLS's). One file is one landing, all its quarters together. Raw keeps every landing: read the current one, per `filename` the last `dd_sourced_at` holding the latest `dd_as_at_date` ([landings](../../../dev/ARCHITECTURE.md#landings)); a quarter that a newer upload lacks is not current. |
| `dd_effective_date` | date | Always (NOT NULL). Varies per row. | Lineage: first day of the month the period's first release is scheduled in, from (`year`, `qtr`) ([rule](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md#lineage-columns)). Nominal: a late release or a revision never moves it. |
| `dd_as_at_date` | timestamptz | Always (NOT NULL). One value per landing of a file. | Lineage: HTTP `Last-Modified` of the zip that delivered the row. Dates the vintage held, about a week before the release itself; not a per-row revision date. |
| `dd_sourced_at` | timestamptz | Always (NOT NULL). | Lineage: UTC start of the `dd-scrape` run that downloaded the row. |

## Quarterly measures: `qtrly_singlefile`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `qtrly_estabs` | bigint | Always. Real on `N` rows from 2004; `0` on `-` rows and on `N` rows of 2001-2003. | Establishments in the quarter: single locations, not firms. |
| `month1_emplvl` | bigint | Always. `0` when `disclosure_code` is `N` or `-`. | Covered jobs in the pay period including the 12th of the quarter's first month ([concepts](methodology_and_comparability.md#concepts)). |
| `month2_emplvl` | bigint | As `month1_emplvl`. | The second month. Q2 `month2` (May) and Q4 `month2` (November) are the months OEWS benchmarks to. |
| `month3_emplvl` | bigint | As `month1_emplvl`. | The third month. Q1 `month3` is March, the CES benchmark month. |
| `total_qtrly_wages` | bigint | Always. `0` when `N` or `-`. | Total wages paid in the quarter, whole nominal dollars, regardless of when earned. |
| `taxable_qtrly_wages` | bigint | Always. `0` when `N` or `-`, on every published federal row and on most state-government rows. | Wages subject to state UI tax, in dollars. The wage base differs by state, so not comparable across states (inference, unverified). |
| `qtrly_contributions` | bigint | As `taxable_qtrly_wages`. | Employer UI contributions for the quarter, in dollars. |
| `avg_wkly_wage` | bigint | Always. `0` when `N` or `-`, and on published rows whose three months of employment sum to 0. | `total_qtrly_wages / mean(month1..3_emplvl) / 13`, whole dollars, half up. Not a pay rate ([derived measures](methodology_and_comparability.md#derived-measures)). |
| `lq_disclosure_code` | varchar | Nullable: null when published, `N` when any input of the LQ is unavailable (always on `N` and `-` rows; also where the `US000` comparator is suppressed). | Flag for the `lq_*` columns except `lq_qtrly_estabs`: the other seven are `0` when it is `N`. |
| `lq_qtrly_estabs` | double | Always. `0` on `-` rows; real on `N` rows whatever `lq_disclosure_code` says. Populated in the 1990 and 2001 files, which BLS's [Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm) says carry no LQs. | Location quotient of establishments against the U.S., 2 decimals ([formula](methodology_and_comparability.md#derived-measures)). |
| `lq_month1_emplvl` | double | Always; `0` when `lq_disclosure_code` is `N`. | Employment LQ, month 1. |
| `lq_month2_emplvl` | double | As `lq_month1_emplvl`. | Employment LQ, month 2. |
| `lq_month3_emplvl` | double | As `lq_month1_emplvl`. | Employment LQ, month 3. |
| `lq_total_qtrly_wages` | double | As `lq_month1_emplvl`. | Total-wages LQ. |
| `lq_taxable_qtrly_wages` | double | As `lq_month1_emplvl`. | Taxable-wages LQ. |
| `lq_qtrly_contributions` | double | As `lq_month1_emplvl`. | Contributions LQ. |
| `lq_avg_wkly_wage` | double | As `lq_month1_emplvl`. | Average-weekly-wage LQ: a ratio of ratios, (row / the area's total) / (U.S. same industry and ownership / U.S. total), not documented by BLS (measured on 2025 Q4). |
| `oty_disclosure_code` | varchar | Nullable: null when published, `N` when the current or year-earlier value is suppressed or missing (a year-earlier `-` row counts as zeros). `N` on every 2001 row and 98% of 1990 rows: no NAICS-basis prior year. | Flag for the `oty_*` columns except the establishment pair: the other 14 are `0` when it is `N`. |
| `oty_qtrly_estabs_chg` | bigint | Always. Published whatever `oty_disclosure_code` says, when a prior-year row exists. | Over-the-year change: current minus the same cell a year earlier, from published values, unadjusted; not the news release's figure ([derived measures](methodology_and_comparability.md#derived-measures)). |
| `oty_qtrly_estabs_pct_chg` | double | As `oty_qtrly_estabs_chg`. | `100 * (current - prior) / prior`, to tenths. Every `oty_*_pct_chg` is `100.0` when the prior value is 0 and the current is not, `0.0` when both are 0. |
| `oty_month1_emplvl_chg` | bigint | Always; `0` when `oty_disclosure_code` is `N`. | Month-1 employment, change. |
| `oty_month1_emplvl_pct_chg` | double | As `oty_month1_emplvl_chg`. | Month-1 employment, percent change. |
| `oty_month2_emplvl_chg` | bigint | As `oty_month1_emplvl_chg`. | Month-2 employment, change. |
| `oty_month2_emplvl_pct_chg` | double | As `oty_month1_emplvl_chg`. | Month-2 employment, percent change. |
| `oty_month3_emplvl_chg` | bigint | As `oty_month1_emplvl_chg`. | Month-3 employment, change. |
| `oty_month3_emplvl_pct_chg` | double | As `oty_month1_emplvl_chg`. | Month-3 employment, percent change. |
| `oty_total_qtrly_wages_chg` | bigint | As `oty_month1_emplvl_chg`. | Total wages, change. |
| `oty_total_qtrly_wages_pct_chg` | double | As `oty_month1_emplvl_chg`. | Total wages, percent change. |
| `oty_taxable_qtrly_wages_chg` | bigint | As `oty_month1_emplvl_chg`. | Taxable wages, change. |
| `oty_taxable_qtrly_wages_pct_chg` | double | As `oty_month1_emplvl_chg`. | Taxable wages, percent change. |
| `oty_qtrly_contributions_chg` | bigint | As `oty_month1_emplvl_chg`. | UI contributions, change. |
| `oty_qtrly_contributions_pct_chg` | double | As `oty_month1_emplvl_chg`. | UI contributions, percent change. |
| `oty_avg_wkly_wage_chg` | bigint | As `oty_month1_emplvl_chg`. | Published average weekly wage (a difference of the two published values, not recomputed), change. |
| `oty_avg_wkly_wage_pct_chg` | double | As `oty_month1_emplvl_chg`. | Published average weekly wage (a difference of the two published values, not recomputed), percent change. |

## Annual measures: `annual_singlefile`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `annual_avg_estabs` | bigint | Always. Real on `N` rows from 2004. | Mean of the four quarterly establishment counts, ties to even; can round to 0. BLS's [annual layout](https://www.bls.gov/cew/about-data/downloadable-file-layouts/annual/naics-based-annual-layout.htm) calls it `annual_avg_estabs_count`. |
| `annual_avg_emplvl` | bigint | Always. `0` when `disclosure_code` is `N`. | Mean of the 12 monthly employment levels, ties to even; months in which the cell did not exist count as 0. |
| `total_annual_wages` | bigint | Always. `0` when `N`. | Sum of the four quarters' total wages, in dollars. |
| `taxable_annual_wages` | bigint | As `total_annual_wages`. | Sum of the four quarters' taxable wages. Not comparable across states (see `taxable_qtrly_wages`). |
| `annual_contributions` | bigint | As `total_annual_wages`. | Sum of the four quarters' UI contributions. |
| `annual_avg_wkly_wage` | bigint | As `total_annual_wages`. | `total_annual_wages / annual_avg_emplvl / 52`, whole dollars. |
| `avg_annual_pay` | bigint | As `total_annual_wages`. | `total_annual_wages` / the unrounded average employment, whole dollars per job: not reproducible from the published columns ([derived measures](methodology_and_comparability.md#derived-measures)). |
| `lq_disclosure_code` | varchar | Nullable: null when published, `N` when unavailable. `N` on about 200 rows of 1990. | Flag for the annual `lq_*` columns except `lq_annual_avg_estabs`: the other six are `0` when it is `N`. |
| `lq_annual_avg_estabs` | double | Always. Real on `N` rows whatever `lq_disclosure_code` says. | LQ of average establishments, 2 decimals. |
| `lq_annual_avg_emplvl` | double | Always; `0` when `lq_disclosure_code` is `N`. | Employment LQ against the U.S. |
| `lq_total_annual_wages` | double | As `lq_annual_avg_emplvl`. | Total-wages LQ. |
| `lq_taxable_annual_wages` | double | As `lq_annual_avg_emplvl`. | Taxable-wages LQ. |
| `lq_annual_contributions` | double | As `lq_annual_avg_emplvl`. | Contributions LQ. |
| `lq_annual_avg_wkly_wage` | double | As `lq_annual_avg_emplvl`. | Average-weekly-wage LQ; presumably the ratio of ratios of `lq_avg_wkly_wage` (unverified). |
| `lq_avg_annual_pay` | double | As `lq_annual_avg_emplvl`. | Average-annual-pay LQ; presumably the same ratio of ratios (unverified). |
| `oty_disclosure_code` | varchar | Nullable: null when published, `N` when unavailable. `N` on every 2001 row and about 98% of 1990 rows. | Flag for the annual `oty_*` columns except the establishment pair: the other 12 are `0` when it is `N`. |
| `oty_annual_avg_estabs_chg` | bigint | Always. Published whatever `oty_disclosure_code` says. | Current annual value minus the prior year's, from published values, unadjusted. |
| `oty_annual_avg_estabs_pct_chg` | double | As `oty_annual_avg_estabs_chg`. | `100 * (current - prior) / prior`, to tenths. |
| `oty_annual_avg_emplvl_chg` | bigint | Always; `0` when `oty_disclosure_code` is `N`. | Average employment, change. |
| `oty_annual_avg_emplvl_pct_chg` | double | As `oty_annual_avg_emplvl_chg`. | Average employment, percent change. |
| `oty_total_annual_wages_chg` | bigint | As `oty_annual_avg_emplvl_chg`. | Total wages, change. |
| `oty_total_annual_wages_pct_chg` | double | As `oty_annual_avg_emplvl_chg`. | Total wages, percent change. |
| `oty_taxable_annual_wages_chg` | bigint | As `oty_annual_avg_emplvl_chg`. | Taxable wages, change. |
| `oty_taxable_annual_wages_pct_chg` | double | As `oty_annual_avg_emplvl_chg`. | Taxable wages, percent change. |
| `oty_annual_contributions_chg` | bigint | As `oty_annual_avg_emplvl_chg`. | UI contributions, change. |
| `oty_annual_contributions_pct_chg` | double | As `oty_annual_avg_emplvl_chg`. | UI contributions, percent change. |
| `oty_annual_avg_wkly_wage_chg` | bigint | As `oty_annual_avg_emplvl_chg`. | Published annual average weekly wage, change. |
| `oty_annual_avg_wkly_wage_pct_chg` | double | As `oty_annual_avg_emplvl_chg`. | Published annual average weekly wage, percent change. |
| `oty_avg_annual_pay_chg` | bigint | As `oty_annual_avg_emplvl_chg`. | Published average annual pay, change. |
| `oty_avg_annual_pay_pct_chg` | double | As `oty_annual_avg_emplvl_chg`. | Published average annual pay, percent change. |

## Title tables: `area_titles`, `industry_titles`, `ownership_titles`, `size_titles`, `agglevel_titles`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `area_fips` | varchar | Always (`area_titles`). One row per code, with its current or last title: every area code of the 1990-2026 data has a row. | Join key to `area_fips` in the data tables. 4,649 rows; legacy codes are kept (Dade `12025` beside Miami-Dade `12086`). |
| `area_title` | varchar | Always. | Area name with its type (`Autauga County, Alabama`, `Abilene, TX MSA`, `Connecticut -- Statewide`). Not unique: `Park County, Montana` is `30067` and `30901`. |
| `industry_code` | varchar | Always (`industry_titles`). Every industry code of the 1990-2026 data has a row. | Join key to `industry_code`. 2,678 rows. |
| `industry_title` | varchar | Always. Whitespace stripped on load. | Industry name, prefixed with the code: `10 Total, all industries`, `NAICS 445 Food and beverage retailers`. Codes of an older NAICS version only carry it: `NAICS12 21111 Oil and gas extraction` (519 rows with a `NAICS02`, `NAICS07`, `NAICS12` or `NAICS17` prefix). |
| `own_code` | varchar | Always (`ownership_titles`). | Ownership code (`0`-`5`, `8`, `9`). 8 rows. |
| `own_title` | varchar | Always. | Ownership name, for example `Private`. |
| `size_code` | varchar | Always (`size_titles`). | Size class `0`-`9`. 10 rows; only `0` occurs in the single files. |
| `size_title` | varchar | Always. | Size-class label: `0` all sizes, `1` <5, `2` 5-9, `3` 10-19, `4` 20-49, `5` 50-99, `6` 100-249, `7` 250-499, `8` 500-999, `9` 1000+ employees, by March employment ([size titles](https://www.bls.gov/cew/classifications/size/size-titles.htm)). |
| `agglvl_code` | varchar | Always (`agglevel_titles`). | Aggregation-level code. 56 rows; 44 at most occur in a single file. |
| `agglvl_title` | varchar | Always. | The level's geography, industry depth and whether it is by ownership or by size ([agglvl titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm)). |
| `filename` | varchar | Always. Partition column. | `qcew.area_titles`, `qcew.industry_titles`, `qcew.ownership_titles`, `qcew.size_titles` or `qcew.agglevel_titles`. |
| `dd_effective_date` | date | Always (NOT NULL). | Lineage: a title row has no period, so the UTC date of its own `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always (NOT NULL). One value per upload. | Lineage: HTTP `Last-Modified` of the title CSV. Raw keeps every landing: read the current one, the last `dd_sourced_at` holding the latest `dd_as_at_date` ([landings](../../../dev/ARCHITECTURE.md#landings)). |
| `dd_sourced_at` | timestamptz | Always (NOT NULL). | Lineage: UTC start of the `dd-scrape` run that downloaded the table. |
