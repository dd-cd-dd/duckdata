# HMDA geography vintages and comparability over time

Which census-tract, county and MSA/MD definitions each activity year uses, what the appended tract columns measure, and the other breaks that limit comparisons across years. Summary and index: [README](README.md).

The CFPB's own caution: comparisons between 2022 and earlier years are limited by changes in census tracts and MSA boundaries, and multi-year comparisons generally by changes in definitions, values and thresholds ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).

## Break calendar

| Activity year | Break |
|---|---|
| 2018 | New schema (2015 HMDA rule in effect 2018-01-01): LEI replaces respondent id, many new and changed data points, privacy-modified public file, CFPB-derived MSA/MD. Not comparable column-for-column with 2017 and earlier (not in the lake) |
| 2018-2021 | Open-end lines of credit reported only by lenders above a temporary 500-line threshold |
| 2020 | Closed-end reporting threshold raised from 25 to 100 on 2020-07-01; filer count drops by about 1,000 |
| 2021 | MSA/MD codes move to the OMB 2020 delineations |
| 2022 | Census tracts move from 2010 to 2020 boundaries; `tract_*` columns move to the next ACS vintage. Open-end threshold 200. A new credit score model code (11) is present |
| 2023 | Closed-end threshold back to 25 after the 2022 court decision (first affected data year unverified); filer count rises by about 650. Ungeocoded rows carry `derived_msa_md` `99999` instead of `0` |
| 2024 | MSA/MD codes move to OMB Bulletin 23-01. Connecticut county codes move from counties to planning regions. Credit score model codes 12-15 present |

Threshold details: [coverage_and_universe.md](coverage_and_universe.md#threshold-history).

## Census tracts

- Rule: the lender reports the tract using "the boundaries and codes in effect on January 1 of the calendar year covered by the loan/application register" (Regulation C comment 4(a)(9)(ii)(C)-1, [12 CFR 1003.4](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)).
- 2018-2021 data: 2010 Census tracts. 2022 onward: 2020 Census tracts ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).
- The 11-digit code has the same shape in both vintages, and many codes exist in both with different boundaries. A tract-level series across 2021/2022 needs a crosswalk: the Census Bureau's [2020-to-2010 tract relationship file](https://www.census.gov/geographies/reference-files/time-series/geo/relationship-files.2020.html) (overlap by area, no population weights) or the [NHGIS crosswalks](https://www.nhgis.org/geographic-crosswalks) (with interpolation weights; page not fetched, unverified).
- The tract is required only where the county has more than 30,000 inhabitants at the latest decennial census ([1003.4(a)(9)(ii)(C)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)). `census_tract = 'NA'` is therefore concentrated in small counties and in applications that ended before a property was identified; it is not random.
- The tract is published unmodified (no generalization for privacy).

## Counties

- `county_code` is the state + county FIPS code as reported by the lender, of the vintage in force for the year.
- Connecticut: the Census Bureau replaced the 8 counties (`09001`-`09015`) with 9 planning regions (`09110`-`09190`) as county equivalents (87 FR 34235, June 2022). HMDA rows carry the old codes through 2023 and the new ones from 2024 (observed in the lake). BLS, which made the same switch in QCEW at 2024 Q1, states there is "no direct mapping between old and new counties" ([BLS](https://www.bls.gov/cew/classifications/areas/new-2024-connecticut-counties.htm)). Tract boundaries did not change, only the county part of the tract GEOID, so Connecticut 2022-2023 tracts can be re-coded to planning regions through a tract list ([CTData resources](https://www.ctdata.org/blog/geographic-resources-for-connecticuts-new-county-equivalent-geography)).
- Alaska: the Valdez-Cordova Census Area (`02261`) was split into Chugach (`02063`) and Copper River (`02066`). HMDA rows carry `02261` through 2021 and the new codes from 2022 (observed in the lake).

## MSA/MD delineations

`derived_msa_md` follows the Office of Management and Budget delineation the FFIEC had adopted for the year. HMDA uses the definitions in effect on December 31 of the year before collection ([cfpb/hmda-census](https://github.com/cfpb/hmda-census)).

| Activity years | OMB delineation | Source |
|---|---|---|
| 2018 | Bulletin 17-01 (August 2017) | Scout reading of FFIEC census notes; unverified |
| 2019-2020 | Bulletin 18-03 / 18-04 (2018) | Inferred from the "preceding December 31" rule; unverified |
| 2021-2023 | March 2020 delineations ([Bulletin 20-01](https://www.bls.gov/bls/omb-bulletin-20-01-revised-delineations-of-metropolitan-statistical-areas.pdf): 392 MSAs, 11 of them split into 31 Metropolitan Divisions) | CFPB: the 2020 OMB definitions took effect for HMDA in 2021 ([summary of 2021 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2021-data-on-mortgage-lending/), [2022](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)) |
| 2024-2025 | Bulletin 23-01 (July 2023) | FFIEC/CFPB announcement of 2024-01-10 as reported by a secondary source ([Rata Associates](https://rataassociates.com/news/msamd-and-county-changes-for-the-2024-reporting-year/)); 2025 unverified |

- A code that exists in two vintages may cover different counties; codes are also retired and created. Do not build MSA time series from `derived_msa_md` across a vintage change. Aggregate from `county_code` with one fixed county-to-CBSA table instead ([Census delineation files](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html)).
- An MSA here is a CBSA built around an urban area of at least 50,000 population. Micropolitan areas are not MSAs and fall under `99999`.
- The yearly code-to-name list is the CFPB's MSA/MD description file (not loaded; location in the sourcing file, "Not collected").

## Appended tract columns

`tract_population`, `tract_minority_population_percent`, `ffiec_msa_md_median_family_income`, `tract_to_msa_income_percentage`, `tract_owner_occupied_units`, `tract_one_to_four_family_homes`, `tract_median_age_of_housing_units` are joined by the CFPB from the FFIEC census file on the reported tract ([cfpb/hmda-census](https://github.com/cfpb/hmda-census); [public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)).

- They are constant for a tract within a file and describe the census vintage, not the activity year: 2011-2015 ACS for 2018-2021 data and 2016-2020 ACS for 2022-2024 data ([Philadelphia Fed methodology](https://www.philadelphiafed.org/surveys-and-data/community-development-data/home-mortgage-explorer-methodology)). The 2025 vintage is unverified. Year-over-year changes in these columns between 2021 and 2022 are a vintage change, not a trend.
- `ffiec_msa_md_median_family_income` is the exception: the FFIEC re-estimates the area median family income every year ([FFIEC census data](https://www.ffiec.gov/data/census/overview); page blocks automated access, statement unverified).
- `tract_to_msa_income_percentage` = 100 x tract median family income / area median family income. It is the basis of the regulators' tract income levels: low (< 50), moderate (50 to < 80), middle (80 to < 120), upper (>= 120) (FFIEC definition; unverified against the FFIEC page). Because the denominator belongs to the MSA/MD, a delineation change can move a tract between levels without any change in the tract.
- They are per-tract constants repeated on every record. Summing them over records is meaningless; deduplicate by (`activity_year`, `census_tract`) first.
- `0` means "tract unknown" on rows with `census_tract = 'NA'`.

## Code-list changes

| Column | Change |
|---|---|
| `applicant_credit_score_type`, `co_applicant_credit_score_type` | Codes 1-9 (and 10, `1111`) through the [2022 FIG](https://ffiec.cfpb.gov/documentation/fig/2022/overview). Code 11 (FICO Score 9) is listed in the [2023 FIG](https://ffiec.cfpb.gov/documentation/fig/2023/overview); codes 12-15 (FICO Score 8, FICO Score 10, FICO Score 10T, VantageScore 4.0) in the [2024 FIG](https://ffiec.cfpb.gov/documentation/fig/2024/overview). In the lake, 11 already appears in 2022 data and 12-15 from 2024 (observed). Before a code existed those models were presumably reported as 8 (other) (unverified) |
| `derived_msa_md` | `0` used in 2018-2022, replaced by `99999` from 2023 (observed) |
| Column 23 name | `loan_to_value_ratio` in the 2018 snapshot file only; `combined_loan_to_value_ratio` everywhere else. Same content. The lake uses the latter name |
| Number formatting | Varies by year and product (`275000.0`, `10.50000`, `1.4E8`). Compare numerically after casting, never as text; see the sourcing file, "Quirks" |

No other change to the 99-column layout or to the code lists of the 2018+ public LAR was found between 2018 and 2025 (header identical apart from the rename above; observed).

## The 2017/2018 break

The lake starts at 2018 because the earlier data is a different dataset in practice:

- Different schema (45 fields in the 2017 public file, [2017 LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields-v1)) with different code lists, e.g. purchaser code 7 later split into 71/72, one refinancing purpose later split into 31/32, no disaggregated race or ethnicity, no open-end or reverse-mortgage flags.
- Different coverage rules: before 2018, home-equity lines of credit were optional and coverage depended on loan purpose, not on a dwelling lien ([final rules list](https://www.consumerfinance.gov/policy-compliance/rulemaking/final-rules/regulation-c-home-mortgage-disclosure-act/)).
- Different filer key (agency code + respondent id), bridged to the LEI by a CFPB table ([identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq)).
- Different disclosure treatment: before 2018 loan amount was published in $ thousands without midpoint rounding, and the MSA/MD was lender-reported.
