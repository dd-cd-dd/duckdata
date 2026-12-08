# HMDA geography vintages and comparability over time

Which census-tract, county and MSA/MD definitions each activity year uses, what the appended tract columns measure, and the other breaks that limit comparisons across years. Summary and index: [README](README.md).

The CFPB's own caution: comparisons between 2022 and earlier years are limited by changes in census tracts and MSA boundaries, and multi-year comparisons generally by changes in definitions, values and thresholds ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).

## Break calendar

| Activity year | Break |
|---|---|
| 2018 | New schema; first year in the lake |
| 2019 | MSA/MD codes move to OMB Bulletin 18-04: 105 counties change code ([below](#msamd-delineations)). An `interest_rate` of 0 becomes a valid entry |
| 2020 | Closed-end reporting threshold raised mid-year ([coverage](coverage_and_universe.md#threshold-history)) |
| 2021 | The OMB 2020 delineations take effect for HMDA, but no county changes its code ([below](#msamd-delineations)). AUS code 7 (internal proprietary system) is added |
| 2022 | Census tracts move from 2010 to 2020 boundaries and the `tract_*` columns to the next ACS vintage ([below](#census-tracts)); Alaska `02261` split. Open-end threshold lowered ([coverage](coverage_and_universe.md#threshold-history)). Credit score model code 11 appears |
| 2023 | Closed-end threshold lowered again ([coverage](coverage_and_universe.md#threshold-history)). In the snapshot, rows with no census record carry `derived_msa_md` `99999` instead of `0` (in the dynamic files from 2020): the publisher's default changed on 2024-03-26, so the token depends on when each file was built ([hmda-platform commit](https://github.com/cfpb/hmda-platform/commit/905400ad0e)). The data source of the average prime offer rate behind `rate_spread` changes in April 2023 ([CFPB notice](https://files.consumerfinance.gov/f/documents/cfpb_notice-revised-methodology-determining-average-prime-offer-rates_2023-04.pdf)) |
| 2024 | MSA/MD codes move to OMB Bulletin 23-01. Connecticut county codes move to planning regions ([below](#counties)). Credit score model codes 12-15 appear |

2017 and earlier are not in the lake and are not comparable column-for-column: 45 fields with different code lists ([2017 LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields-v1)), coverage by loan purpose with optional home-equity lines, loan amount in $ thousands, a lender-reported MSA/MD, and a filer key of agency code + respondent id, bridged to the LEI by a CFPB table ([identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq)).

## Census tracts

- Rule: the lender reports the tract using "the boundaries and codes in effect on January 1 of the calendar year covered by the loan/application register" (Regulation C comment 4(a)(9)(ii)(C)-1, [12 CFR 1003.4](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)).
- 2018-2021 data: 2010 Census tracts. 2022 onward: 2020 Census tracts ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).
- The 11-digit code has the same shape in both vintages, and many codes exist in both with different boundaries. A tract-level series across 2021/2022 needs a crosswalk: the Census Bureau's [2020-to-2010 tract relationship file](https://www.census.gov/geographies/reference-files/time-series/geo/relationship-files.2020.html) (overlap by area, no population weights) or the [NHGIS crosswalks](https://www.nhgis.org/geographic-crosswalks) (with interpolation weights; unverified).
- State, county and tract are required only for property in an MSA or MD where the filer has an office (everywhere for banks that report CRA data, 1003.4(e)), and the tract only where the county has more than 30,000 inhabitants at the latest decennial census ([1003.4(a)(9)(ii)(C)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)). Elsewhere the filer may report `NA` or the location. `census_tract = 'NA'` is therefore not random, and it does not mean rural: it covers 87-97% of denied preapproval requests, 2-4% of denied, withdrawn and incomplete applications and under 0.5% of originations (observed).
- The tract is published unmodified (no generalization for privacy).

## Counties

- `county_code` is the state + county FIPS code as reported by the lender, of the vintage in force for the year.
- Connecticut: the Census Bureau replaced the 8 counties (`09001`-`09015`) with 9 planning regions (`09110`-`09190`) as county equivalents (87 FR 34235, June 2022). HMDA rows carry the old codes through 2023 and the new ones from 2024 (observed). BLS, which made the same switch in QCEW at 2024 Q1, states there is "no direct mapping between old and new counties" ([BLS](https://www.bls.gov/cew/classifications/areas/new-2024-connecticut-counties.htm)). Tract boundaries did not change, only the county part of the tract GEOID, so Connecticut 2022-2023 tracts can be re-coded to planning regions through a tract list ([CTData resources](https://www.ctdata.org/blog/geographic-resources-for-connecticuts-new-county-equivalent-geography)).
- Alaska: the Valdez-Cordova Census Area (`02261`) was split into Chugach (`02063`) and Copper River (`02066`). HMDA rows carry `02261` through 2021 and the new codes from 2022 (observed; [FFIEC census updates](https://www.ffiec.gov/data/census/latest-updates)).

## MSA/MD delineations

`derived_msa_md` follows the Office of Management and Budget delineation in effect on December 31 of the year before collection ([cfpb/hmda-census](https://github.com/cfpb/hmda-census)).

| Activity years | OMB delineation | Source |
|---|---|---|
| 2018 | Bulletin 17-01 (August 2017) | [FFIEC census updates](https://www.ffiec.gov/data/census/latest-updates); FFIEC release for 2018 data |
| 2019-2020 | Bulletin 18-04 (September 2018) | [FFIEC census updates](https://www.ffiec.gov/data/census/latest-updates); [FFIEC release for 2020 data](https://www.consumerfinance.gov/archive/newsroom/ffiec-announces-availability-of-2020-data-on-mortgage-lending/) |
| 2021-2023 | March 2020 delineations ([Bulletin 20-01](https://www.bls.gov/bls/omb-bulletin-20-01-revised-delineations-of-metropolitan-statistical-areas.pdf): 392 MSAs, 11 of them split into 31 Metropolitan Divisions). Same codes and counties as 2019-2020 in the files (observed) | CFPB: the 2020 OMB definitions took effect for HMDA in 2021 ([summary of 2021 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2021-data-on-mortgage-lending/), [2022](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)); the summary of 2023 data says 2022 |
| 2024-2025 | [Bulletin 23-01](https://www.whitehouse.gov/wp-content/uploads/2023/07/OMB-Bulletin-23-01.pdf) (July 2023: 393 MSAs, 37 Metropolitan Divisions) | The FFIEC adopts an OMB change in the following calendar year ([FFIEC census overview](https://www.ffiec.gov/data/census/overview)); [Rata Associates](https://rataassociates.com/news/msamd-and-county-changes-for-the-2024-reporting-year/). 2025 has the same code set as 2024 (observed) |

- Observed breaks: 105 counties change code between 2018 and 2019 and 194 between 2023 and 2024 (25 new and 20 retired codes); none between 2019 and 2023. The code is therefore comparable within 2018, 2019-2023 and 2024-2025.
- A code that exists in two vintages may cover different counties; codes are also retired and created. Do not build MSA time series from `derived_msa_md` across a vintage change. Aggregate from `county_code` with one fixed county-to-CBSA table instead ([Census delineation files](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html)).
- Rows in a divided MSA carry the Metropolitan Division code, not the MSA code.
- Micropolitan areas are not MSAs and fall under `99999` with rural counties ([Non-value tokens](public_file_modifications_and_sentinels.md#non-value-tokens)). `99999` is not an urban/rural flag, and in some files it also marks rows with no census record at all.
- The code is looked up from the tract, or from the county when the tract is missing; the 2018 and 2019 snapshots lack the county step, so about 37,000-40,000 rows a year with a county but no tract show `0` there ([derived_fields.md](derived_fields.md#derived_msa_md)).
- The yearly code-to-name list is the CFPB's MSA/MD description file ([not loaded](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#not-collected)).

## Appended tract columns

`tract_population`, `tract_minority_population_percent`, `ffiec_msa_md_median_family_income`, `tract_to_msa_income_percentage`, `tract_owner_occupied_units`, `tract_one_to_four_family_homes`, `tract_median_age_of_housing_units` are joined by the CFPB from the FFIEC census file on the reported tract ([cfpb/hmda-census](https://github.com/cfpb/hmda-census); [public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)).

- They are constant for a tract within a file and describe the census vintage, not the activity year: 2011-2015 ACS for 2018-2021 data, and 2016-2020 ACS with 2020 Census population for 2022-2025 data ([Philadelphia Fed methodology](https://www.philadelphiafed.org/surveys-and-data/community-development-data/home-mortgage-explorer-methodology); [FFIEC census overview](https://www.ffiec.gov/data/census/overview)). The FFIEC refreshes them every five years; the next refresh is 2027. Changes in these columns between 2021 and 2022 are a vintage change, not a trend. Each file matches the FFIEC census file of its own activity year on every geocoded row (observed).
- `ffiec_msa_md_median_family_income` is the exception: the FFIEC re-estimates the area median family income every year ([FFIEC data dictionary](https://www.ffiec.gov/data/census/data-dictionary)). Outside MSAs it is the statewide non-metropolitan figure: one value per state on `99999` rows (observed).
- `tract_to_msa_income_percentage` = 100 x tract median family income / area median family income, both taken from the 5-year ACS and not from the annual FFIEC estimate, so it cannot be recomputed from `ffiec_msa_md_median_family_income`; outside MSAs the denominator is the statewide non-metropolitan income ([FFIEC data dictionary](https://www.ffiec.gov/data/census/data-dictionary)). It is the basis of the regulators' tract income levels: low (< 50), moderate (50 to < 80), middle (80 to < 120), upper (>= 120) ([12 CFR 228.12](https://www.law.cornell.edu/cfr/text/12/228.12)). `0` means unknown, never 0%. Because the denominator belongs to the MSA/MD, a delineation change can move a tract between levels without any change in the tract. Most files publish it rounded to a whole percent; only the 2023 snapshot and the 2020-2023 dynamic files keep two decimals (observed).
- `tract_median_age_of_housing_units` is the ACS reference year (2015, then 2020) minus the ACS median year built, not an age in the activity year, and it is censored: `76` means 76 or more in 2018-2021; in 2022-2025 `0` on a populated tract mostly means "built 1939 or earlier" and `6` mostly "built 2014 or later"; `-1` means no value ([FFIEC census file definitions](https://web.archive.org/web/20260111134251/https://www.ffiec.gov/sites/default/files/data/census/FFIEC_Census_File_Definitions_26AUG22.xlsx); [limitations.md](limitations.md#census-tract-context-appended)).
- They are per-tract constants repeated on every record. Summing them over records is meaningless; deduplicate by (`activity_year`, `census_tract`) first.
- `0` is the publisher's default on every row without a valid tract ([CensusRecords.scala](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/census/records/CensusRecords.scala)). On a valid tract, `0` in `tract_population` and the unit counts is a real count (water, park and institutional tracts).

## Code-list changes

| Column | Change |
|---|---|
| `applicant_credit_score_type`, `co_applicant_credit_score_type` | Codes 1-9 (and 10, `1111`) through the 2021 FIG. Code 11 (FICO Score 9) is added in the [2022 FIG](https://ffiec.cfpb.gov/documentation/fig/2022/overview); codes 12-15 (FICO Score 8, FICO Score 10, FICO Score 10T, VantageScore 4.0) in the [2024 FIG](https://ffiec.cfpb.gov/documentation/fig/2024/overview). The lake agrees: 11 from 2022 data, 12-15 from 2024 (observed). Before a code existed those models were reported as 8 (other): the CFPB found that the free text of code-8 records in 2018 mostly named FICO 9 ([CFPB, New and Revised Data Points](https://files.consumerfinance.gov/f/documents/cfpb_new-revised-data-points-in-hmda_report.pdf)), and code 8 falls from 1.14 million rows (2021) to 413,000 (2025) (observed). Model shares are not comparable across 2021/2022 and 2023/2024 |
| `aus_1`-`aus_5` | Code 7 (internal proprietary system) exists from 2021 data ([FIG 2021](https://files.ffiec.cfpb.gov/documentation/2021-hmda-fig.pdf)); before, such systems were coded 5 (other). `aus_1` = 5 falls from 836,812 rows (2020) to 234,352 (2021) (observed) |
| `interest_rate` | A value of 0 was rejected for 2018 data and is valid from 2019 (edit V677): 0 rows in 2018, 47,180 in 2019 (observed) |
| Column 23 name | `loan_to_value_ratio` in the 2018 snapshot file only; the lake uses `combined_loan_to_value_ratio` throughout. Same content |

No other change to the 99-column layout or to the code lists of the 2018+ public LAR was found between 2018 and 2025 (observed); each FIG from 2021 to 2025 states that the required data fields are unchanged from the year before. The filing edits did grow (range checks from 2020, sentinel checks from 2021-2022), so early years hold more implausible values ([limitations.md](limitations.md#data-quality-and-edits)). Number formatting does vary by year and product: compare numerically after casting ([sourcing Quirks](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#quirks)).
