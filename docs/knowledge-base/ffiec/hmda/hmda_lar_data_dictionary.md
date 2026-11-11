# HMDA public LAR data dictionary (`lake.raw.ffiec.hmda.lar`)

## Keys and lineage

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `activity_year` | smallint | Always. | Calendar year in which the application, origination or purchase was acted on. The institution files this data the following spring. Together with `lei` it identifies the filer-year, which joins to `lake.raw.ffiec.hmda.ts`. This is the only LAR column cast from text in raw. |
| `lei` | varchar | Always; 20 characters on every row in the lake. | The filing institution's [Legal Entity Identifier](https://www.gleif.org/en/about-lei/iso-17442-the-lei-code-structure) (ISO 17442, 20 characters). It identifies the lender, not the loan. The public file has no loan id: the ULI is removed under the [disclosure policy](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm), so rows cannot be linked across years or products. LEIs change at mergers. |
| `filename` | varchar | Always. | Lake partition key: `hmda.<snapshot\|dynamic>_<year>_lar`. A year's snapshot and dynamic rows coexist, so filter on `filename`, not only `activity_year`, or rows are double counted. Observed 2026-11-09: only the snapshots for 2018-2025 are loaded. |
| `dd_effective_date` | date | Always; one value per `filename`. | Lineage: when, according to the source, the row was meant to be available. March 1 of `activity_year` + 1, the annual filing deadline ([12 CFR 1003.5(a)](https://www.consumerfinance.gov/rules-policy/regulations/1003/5/)): `2026-03-01` for `hmda.snapshot_2025_lar` and for `hmda.dynamic_2025_lar` alike. Nominal: the actual release (late June or later) and later re-uploads never move it. |
| `dd_as_at_date` | timestamptz | Always; one value per `filename`. | Lineage: when, according to the source, the data was last modified. The server's `Last-Modified` for the source zip, used for change detection. An upper bound on when a row last changed, not a revision or publication date: the Nov 2025 bulk re-upload set it to 2025-11-21 18:27 UTC for every 2018-2024 snapshot, and the 2025 snapshot shows 2026-06-23. A year's snapshot and dynamic rows differ in it. |
| `dd_sourced_at` | timestamptz | Always; one value per download of a file. | Lineage: start (UTC, whole seconds) of the `dd-scrape ffiec hmda fetch` run that downloaded the file. A file later skipped as unchanged keeps it. Not a property of the data. |

## Geography

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `derived_msa_md` | varchar | Always populated. `99999` = property not in an MSA/MD. `0` appears only in 2018-2022 and almost only on ungeocoded rows (`census_tract` = `NA`). From 2023 those rows carry `99999`. Observed in the lake; neither sentinel is documented officially. | 5-digit MSA code, or the Metropolitan Division code where the MSA is divided. The CFPB derives it from the property location (since 2018; [hmda-census](https://github.com/cfpb/hmda-census)). The delineation vintage is the one in effect on Dec 31 of the prior year: OMB 2020 delineations from 2021, OMB Bulletin 23-01 from 2024 ([CFPB 2022 summary](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)). Do not compare codes across vintages. `99999` pools micropolitan and rural areas. |
| `state_code` | varchar | `NA` when the property state is not reported (about 1.5M rows over 2018-2025). | 2-letter USPS state abbreviation of the property: 50 states, DC, PR, VI and GU, plus a handful of AS/FM/MH/MP/PW rows. |
| `county_code` | varchar | `NA` when not reported. 56 rows in the 2019 snapshot (OH) are empty. | 5-digit state+county FIPS of the property, with leading zeros. Connecticut switches from counties `090xx` (through 2023) to planning regions `091xx` (from 2024; observed in the lake, consistent with the [Census change](https://www.bls.gov/cew/classifications/areas/new-2024-connecticut-counties.htm)), so CT county series break at 2023/2024. |
| `census_tract` | varchar | `NA` on about 340k-395k rows per year. Reg C requires the tract only where county population exceeds 30,000 ([12 CFR 1003.4(a)(9)(ii)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)). There are also a few `na`/`Na` rows (source quirk) and the 56 empty 2019 rows. | 11-digit tract GEOID (state 2 + county 3 + tract 6), not generalized in the public file. Boundaries: 2010 Census tracts for 2018-2021, 2020 Census tracts from 2022 ([CFPB 2022 summary](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)). Tract series are not comparable across the 2021/2022 break without a crosswalk. |

## Derived fields

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `conforming_loan_limit` | varchar | Always. `NA` for 5+ unit dwellings (about 45k-75k rows/yr). `U` when it cannot be determined (about 8k-13k/yr). | CFPB-derived comparison of the loan amount with the FHFA conforming loan limit for the county and unit count (half the limit for subordinate liens): `C` = conforming, `NC` = nonconforming, `U` = undetermined, `NA` = not applicable ([derivation](https://github.com/cfpb/hmda-platform/wiki/Derived-Fields-Categorization-2018-Onward)). The 2024 snapshot and dynamic values were corrected and republished on 2025-08-14 ([change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md)). |
| `derived_loan_product_type` | varchar | Always. | `loan_type` x `lien_status` as `{Conventional\|FHA\|VA\|FSA/RHS}:{First Lien\|Subordinate Lien}` ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). Convenience label. |
| `derived_dwelling_category` | varchar | Always. | `construction_method` x `total_units`: `Single Family (1-4 Units):Site-Built`, `Single Family (1-4 Units):Manufactured`, `Multifamily:Site-Built`, `Multifamily:Manufactured`. The docs add a `(5+ Units)` suffix that the data does not carry. |
| `derived_ethnicity` | varchar | Always. | Combines applicant and co-applicant ethnicity: `Hispanic or Latino`, `Not Hispanic or Latino`, `Joint` (mixed between or within parties), `Ethnicity Not Available` (applicant code 3 or 4), `Free Form Text Only` (`applicant_ethnicity_1` empty) ([rules](https://github.com/cfpb/hmda-platform/wiki/Derived-Fields-Categorization-2018-Onward)). This is the usual field for fair-lending cuts. |
| `derived_race` | varchar | Always. | `American Indian or Alaska Native`, `Asian`, `Black or African American`, `Native Hawaiian or Other Pacific Islander`, `White`, `2 or more minority races`, `Joint` (minority race and White across applicant/co-applicant), `Free Form Text Only`, `Race Not Available` (race_1 code 6 or 7). Subcodes 21-27 roll up to Asian and 41-44 to NHOPI ([rules](https://github.com/cfpb/hmda-platform/wiki/Derived-Fields-Categorization-2018-Onward)). |
| `derived_sex` | varchar | Always. | `Male`, `Female`, `Joint` (male and female across applicant/co-applicant, or either selected both), `Sex Not Available` (applicant code 3 or 4) ([rules](https://github.com/cfpb/hmda-platform/wiki/Derived-Fields-Categorization-2018-Onward)). |

## Action and loan

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `action_taken` | varchar | Always. | Outcome of the record: 1 = Loan originated; 2 = Application approved but not accepted; 3 = Application denied; 4 = Application withdrawn by applicant; 5 = File closed for incompleteness; 6 = Purchased loan; 7 = Preapproval request denied; 8 = Preapproval request approved but not accepted ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). Rows are records, not loans: filter on this column first (originations = 1, applications = 1-5). |
| `purchaser_type` | varchar | Always. `0` when the loan was not sold in the same calendar year or was not originated. | Entity that bought the loan in the same calendar year: 0 = Not applicable; 1 = Fannie Mae; 2 = Ginnie Mae; 3 = Freddie Mac; 4 = Farmer Mac; 5 = Private securitizer; 6 = Commercial or savings bank or savings association; 71 = Credit union, mortgage company or finance company; 72 = Life insurance company; 8 = Affiliate institution; 9 = Other type of purchaser. |
| `preapproval` | varchar | Always. | 1 = Preapproval requested; 2 = Preapproval not requested. |
| `loan_type` | varchar | Always. | 1 = Conventional (not insured or guaranteed by FHA, VA, RHS or FSA); 2 = FHA insured; 3 = VA guaranteed; 4 = USDA RHS or FSA guaranteed. |
| `loan_purpose` | varchar | Always. | 1 = Home purchase; 2 = Home improvement; 31 = Refinancing; 32 = Cash-out refinancing; 4 = Other purpose; 5 = Not applicable (mostly purchased loans originated before 2018 per the FIG; unverified for the public file). |
| `lien_status` | varchar | Always. | 1 = Secured by a first lien; 2 = Secured by a subordinate lien. |
| `reverse_mortgage` | varchar | Always. `1111` = exempt (partially exempt filer, [12 CFR 1003.3(d)](https://www.consumerfinance.gov/rules-policy/regulations/1003/3/#d-partial-exemptions)). | 1 = Reverse mortgage; 2 = Not a reverse mortgage. Reverse mortgages force `NA` on many pricing fields. |
| `open_end_line_of_credit` | varchar | Always. `1111` = exempt (about 280k-580k rows/yr). | 1 = Open-end line of credit (e.g. HELOC); 2 = Not open-end. Open-end reporting thresholds changed over 2018-2022, so open-end volume is not comparable across years. |
| `business_or_commercial_purpose` | varchar | Always. `1111` = exempt. | 1 = Primarily for a business or commercial purpose; 2 = Not primarily business/commercial. |
| `loan_amount` | varchar | Always; never `NA`. The 2020 snapshot writes it as `275000.0` (with `.0`); other years write integers. | Amount of the loan or the amount applied for, in dollars. Public-file modification: midpoint of the $10,000 interval (117,834 becomes 115,000), so values end in 5000 ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). No top-code: outliers up to 999,000,005,000 occur. |
| `hoepa_status` | varchar | Always. | 1 = High-cost mortgage under HOEPA; 2 = Not a high-cost mortgage; 3 = Not applicable (required for `action_taken` 2-5, 7, 8; also used on some originations). |

## Pricing and terms

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `combined_loan_to_value_ratio` | varchar | `NA` (e.g. not originated, purchased, or no property value relied on); `Exempt` for partially exempt filers. The 2018 snapshot file names this column `loan_to_value_ratio`; the sink renames it. | Combined LTV relied on in the credit decision, in percent (e.g. `80.05`): total debt secured by the property divided by property value ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Not modified in the public file. Number formatting varies by year (`78.81999999`, `1.4E8`), and outliers up to 1e11 occur. |
| `interest_rate` | varchar | `NA` when not originated or not applicable; `Exempt`. | Interest rate on the note or approved, in percent. Not modified in the public file. |
| `rate_spread` | varchar | `NA` (required for `action_taken` 3-7 and reverse mortgages); `Exempt`. | APR minus the average prime offer rate (APOR) for a comparable transaction on the rate-set date, in percentage points. It can be negative (about 19M rows across 2018-2025) ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Key pricing field. |
| `total_loan_costs` | varchar | `NA` when not an origination subject to the Closing Disclosure (reverse, open-end, business-purpose, not originated); `Exempt`. | Total loan costs from the Closing Disclosure, in dollars. A record carries this or `total_points_and_fees`, not both. |
| `total_points_and_fees` | varchar | `NA` on almost every row (about 95%); `Exempt`. | Total points and fees under 12 CFR 1026.32(b), in dollars, reported only for loans not subject to the Closing Disclosure ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Rarely useful. |
| `origination_charges` | varchar | `NA` when not applicable; `Exempt`. | Total borrower-paid origination charges from the Closing Disclosure, in dollars. |
| `discount_points` | varchar | Three non-value states: `NA`, `Exempt`, and empty `''`. Empty is the most frequent non-value (2.2M-9.4M rows/yr) and is distinct from `NA`. The 2018/2019 snapshot sources wrote empty as `""`, which loads as `''`. | Points paid to reduce the interest rate, in dollars, from the Closing Disclosure. Reading empty as "none reported" is unverified. |
| `lender_credits` | varchar | Same three states as `discount_points` (`NA`, `Exempt`, empty `''`; about 42.7M empty rows over 2018-2025). | Lender credits from the Closing Disclosure, in dollars. Reading empty as "none reported" is unverified. |
| `loan_term` | varchar | `NA` when not applicable (about 1.8M rows); `Exempt`. | Number of months until the legal obligation matures. |
| `prepayment_penalty_term` | varchar | Mostly `NA`; `Exempt`. | Months the prepayment penalty applies. |
| `intro_rate_period` | varchar | Mostly `NA` (fixed rate or not applicable); `Exempt`. | Months until the first rate change on an adjustable-rate loan. |
| `negative_amortization` | varchar | Always. `1111` = exempt. | 1 = Negative amortization feature; 2 = No negative amortization. |
| `interest_only_payment` | varchar | Always. `1111` = exempt. | 1 = Interest-only payments; 2 = No interest-only payments. |
| `balloon_payment` | varchar | Always. `1111` = exempt. | 1 = Balloon payment; 2 = No balloon payment. |
| `other_nonamortizing_features` | varchar | Always. `1111` = exempt. | 1 = Other non-fully-amortizing features; 2 = None. |

## Property

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `property_value` | varchar | `NA` (about 28M rows over 2018-2025, e.g. not relied on or not applicable); `Exempt`. | Value of the property relied on, in dollars. Public modification: midpoint of the $10,000 interval, same as `loan_amount` ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). |
| `construction_method` | varchar | Always. | 1 = Site-built; 2 = Manufactured home. |
| `occupancy_type` | varchar | Always. | 1 = Principal residence; 2 = Second residence; 3 = Investment property. |
| `manufactured_home_secured_property_type` | varchar | Always. `3` = not applicable (non-manufactured); `1111` = exempt. | 1 = Manufactured home and land; 2 = Manufactured home and not land; 3 = Not applicable. |
| `manufactured_home_land_property_interest` | varchar | Always. `5` = not applicable (most rows); `1111` = exempt. | 1 = Direct ownership; 2 = Indirect ownership; 3 = Paid leasehold; 4 = Unpaid leasehold; 5 = Not applicable. |
| `total_units` | varchar | Always (one stray `0` row). | Dwelling units securing the loan. Exact for `1`-`4`, then binned in the public file: `5-24`, `25-49`, `50-99`, `100-149`, `>149` ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). |
| `multifamily_affordable_units` | varchar | `NA` unless the dwelling has 5+ units (some 5+ rows are also `NA`); `Exempt`. | Income-restricted units as a whole-number percent of `total_units` (public modification of the reported count). `0` and `100` are the most common values. |

## Applicant financials

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `income` | varchar | `NA` on about 14% of rows (e.g. non-natural persons, multifamily, employee or purchased loans). Never `Exempt`. | Gross annual income relied on in the credit decision, in thousands of dollars, rounded to the nearest thousand ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Not modified in the public file. Negative values are accepted (about 68k rows), and there is no upper limit (up to 999,999,999). It may cover several applicants and is not a wage measure. |
| `debt_to_income_ratio` | varchar | `NA` (about one third of rows); `Exempt`. | DTI relied on, binned in the public file: `<20%`, `20%-<30%`, `30%-<36%`, exact integers `36`-`49`, `50%-60%`, `>60%` ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). Text, not numeric. |
| `applicant_credit_score_type` | varchar | Always. `9` = not applicable; `1111` = exempt. | Scoring model only (the score itself is removed from the public file): 1 = Equifax Beacon 5.0; 2 = Experian Fair Isaac; 3 = FICO Risk Score Classic 04; 4 = FICO Risk Score Classic 98; 5 = VantageScore 2.0; 6 = VantageScore 3.0; 7 = More than one model; 8 = Other; 9 = Not applicable; 11 = FICO 9; 12 = FICO 8; 13 = FICO 10; 14 = FICO 10T; 15 = VantageScore 4.0 ([FIG 2024](https://ffiec.cfpb.gov/documentation/fig/2024/overview)). In the lake, 11 appears from 2022 (the 2022 FIG lists only 1-9) and 12-15 from 2024. |
| `co_applicant_credit_score_type` | varchar | Always. `10` = no co-applicant; `9` = not applicable; `1111` = exempt. | Same codes as `applicant_credit_score_type`, plus 10 = No co-applicant. |

## Applicant demographics

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `applicant_ethnicity_1` | varchar | Always populated except about 52k empty rows (free-form text only, which is removed from the public file). | 1 = Hispanic or Latino; 11 = Mexican; 12 = Puerto Rican; 13 = Cuban; 14 = Other Hispanic or Latino; 2 = Not Hispanic or Latino; 3 = Not provided by applicant in mail, internet or telephone application; 4 = Not applicable ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). Single stray `24` and `5` values occur. |
| `applicant_ethnicity_2` | varchar | Empty `''` when the slot is unused (about 95% of rows). | Additional ethnicity selection: codes 1, 11-14, 2 (3 and 4 are not allowed). |
| `applicant_ethnicity_3` | varchar | Empty when unused (nearly all rows). | As `applicant_ethnicity_2`. |
| `applicant_ethnicity_4` | varchar | Empty when unused (nearly all rows). | As `applicant_ethnicity_2`. |
| `applicant_ethnicity_5` | varchar | Empty when unused (nearly all rows). | As `applicant_ethnicity_2`. |
| `co_applicant_ethnicity_1` | varchar | Always populated except about 17k empty rows; `5` = no co-applicant (about 53% of rows). | As `applicant_ethnicity_1`, plus 5 = No co-applicant. A stray `8` appears 8 times. |
| `co_applicant_ethnicity_2` | varchar | Empty when unused. | As `applicant_ethnicity_2`. |
| `co_applicant_ethnicity_3` | varchar | Empty when unused. | As `applicant_ethnicity_2`. |
| `co_applicant_ethnicity_4` | varchar | Empty when unused. | As `applicant_ethnicity_2`. |
| `co_applicant_ethnicity_5` | varchar | Empty when unused. | As `applicant_ethnicity_2`. |
| `applicant_ethnicity_observed` | varchar | Always. | Whether ethnicity was collected on the basis of visual observation or surname: 1 = Yes; 2 = No; 3 = Not applicable. |
| `co_applicant_ethnicity_observed` | varchar | Always. `4` = no co-applicant. | As `applicant_ethnicity_observed`, plus 4 = No co-applicant. |
| `applicant_race_1` | varchar | Always populated except about 24k empty rows (free-form text only). | 1 = American Indian or Alaska Native; 2 = Asian; 21 = Asian Indian; 22 = Chinese; 23 = Filipino; 24 = Japanese; 25 = Korean; 26 = Vietnamese; 27 = Other Asian; 3 = Black or African American; 4 = Native Hawaiian or Other Pacific Islander; 41 = Native Hawaiian; 42 = Guamanian or Chamorro; 43 = Samoan; 44 = Other Pacific Islander; 5 = White; 6 = Not provided by applicant in mail, internet or telephone application; 7 = Not applicable ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). A single stray `-1` occurs. |
| `applicant_race_2` | varchar | Empty when unused (about 95% of rows). | Additional race selection: same codes as `applicant_race_1` except 6 and 7. |
| `applicant_race_3` | varchar | Empty when unused (nearly all rows). | As `applicant_race_2`. |
| `applicant_race_4` | varchar | Empty when unused (nearly all rows). | As `applicant_race_2`. |
| `applicant_race_5` | varchar | Empty when unused (nearly all rows). | As `applicant_race_2`. |
| `co_applicant_race_1` | varchar | Always populated except about 8k empty rows; `8` = no co-applicant. | As `applicant_race_1`, plus 8 = No co-applicant. |
| `co_applicant_race_2` | varchar | Empty when unused. | As `applicant_race_2`. |
| `co_applicant_race_3` | varchar | Empty when unused. | As `applicant_race_2`. |
| `co_applicant_race_4` | varchar | Empty when unused. | As `applicant_race_2`. |
| `co_applicant_race_5` | varchar | Empty when unused. | As `applicant_race_2`. |
| `applicant_race_observed` | varchar | Always. | Race collected on the basis of visual observation or surname: 1 = Yes; 2 = No; 3 = Not applicable. |
| `co_applicant_race_observed` | varchar | Always. `4` = no co-applicant. | As `applicant_race_observed`, plus 4 = No co-applicant. |
| `applicant_sex` | varchar | Always. | 1 = Male; 2 = Female; 3 = Not provided by applicant in mail, internet or telephone application; 4 = Not applicable; 6 = Applicant selected both male and female. |
| `co_applicant_sex` | varchar | Always. `5` = no co-applicant. | As `applicant_sex`, plus 5 = No co-applicant. |
| `applicant_sex_observed` | varchar | Always. | Sex collected on the basis of visual observation or surname: 1 = Yes; 2 = No; 3 = Not applicable. |
| `co_applicant_sex_observed` | varchar | Always. `4` = no co-applicant. | As `applicant_sex_observed`, plus 4 = No co-applicant. |
| `applicant_age` | varchar | Always. `8888` = not applicable (e.g. non-natural person, purchased loan); about 1k rows hold `9999`, which is undocumented for the applicant. | Age at application, binned in the public file: `<25`, `25-34`, `35-44`, `45-54`, `55-64`, `65-74`, `>74` ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). Text bins, not numeric. |
| `co_applicant_age` | varchar | Always. `9999` = no co-applicant (about 53% of rows); `8888` = not applicable. | Same bins as `applicant_age`. |
| `applicant_age_above_62` | varchar | `NA` when `applicant_age` is `8888`/`9999`. | `Yes` / `No`: whether the unbinned age is 62 or above. It splits the `55-64` bin and is the only exact age information in the public file. |
| `co_applicant_age_above_62` | varchar | `NA` when `co_applicant_age` is `8888`/`9999`. | As `applicant_age_above_62`, for the co-applicant. |

## Channel, underwriting and denial

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `submission_of_application` | varchar | Always. `3` = not applicable (e.g. purchased loans); `1111` = exempt. | 1 = Submitted directly to the institution; 2 = Not submitted directly (broker/correspondent channel); 3 = Not applicable. |
| `initially_payable_to_institution` | varchar | Always. `3` = not applicable; `1111` = exempt. | 1 = Initially payable to the reporting institution; 2 = Not initially payable to it; 3 = Not applicable. |
| `aus_1` | varchar | Always. `6` = not applicable (about 43% of rows); `1111` = exempt. | Automated underwriting system used: 1 = Desktop Underwriter (DU); 2 = Loan Prospector (LP) or Loan Product Advisor; 3 = Technology Open to Approved Lenders (TOTAL) Scorecard; 4 = Guaranteed Underwriting System (GUS); 5 = Other; 6 = Not applicable; 7 = Internal proprietary system. The AUS result and the "other" free text are removed from the public file. |
| `aus_2` | varchar | Empty when unused (about 94% of rows). | Additional AUS: codes 1-5 and 7. |
| `aus_3` | varchar | Empty when unused (nearly all rows). | As `aus_2`. |
| `aus_4` | varchar | Empty when unused (nearly all rows). | As `aus_2`. |
| `aus_5` | varchar | Empty when unused (nearly all rows). | As `aus_2`. |
| `denial_reason_1` | varchar | Always. `10` = not applicable (not denied, or institution not required to report); `1111` = exempt. | 1 = Debt-to-income ratio; 2 = Employment history; 3 = Credit history; 4 = Collateral; 5 = Insufficient cash (downpayment, closing costs); 6 = Unverifiable information; 7 = Credit application incomplete; 8 = Mortgage insurance denied; 9 = Other; 10 = Not applicable. Meaningful for `action_taken` 3 and 7. |
| `denial_reason_2` | varchar | Empty when unused (about 97% of rows). | Additional denial reason: codes 1-9. |
| `denial_reason_3` | varchar | Empty when unused (nearly all rows). | As `denial_reason_2`. |
| `denial_reason_4` | varchar | Empty when unused (nearly all rows). | As `denial_reason_2`. |

## Census tract context (appended by FFIEC/Census, not reported by the lender)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `tract_population` | varchar | Always. `0` when `census_tract` is `NA`, and also for a few hundred geocoded rows per year. | Tract population from the census vintage the FFIEC uses for the year: 2010 tracts and ACS 2011-2015 for 2018-2021; 2020 tracts and ACS 2016-2020 for 2022-2024 ([Philadelphia Fed](https://www.philadelphiafed.org/surveys-and-data/community-development-data/home-mortgage-explorer-methodology); 2025 vintage unverified). It reflects the census vintage, not the activity year. |
| `tract_minority_population_percent` | varchar | Always. `0` when the tract is unknown. | Percent of tract population that is a minority (everyone other than non-Hispanic White), rounded to 2 decimals ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). The 2018 file has float noise (`0.760000000000000009`). |
| `ffiec_msa_md_median_family_income` | varchar | Always. `0` on ungeocoded rows (about 280k-395k/yr). Non-MSA rows (`99999`) carry a nonzero value, presumably the state non-metro income (unverified). | FFIEC estimated median family income of the MSA/MD, in dollars, updated annually. |
| `tract_to_msa_income_percentage` | varchar | Always. `0` or `0.0` when the tract is unknown. Written with a decimal (`105.64`, `337.0`) from 2020; integer-looking in 2018-2019. | Tract median family income as a percent of the MSA/MD median family income. Basis of the low/moderate/middle/upper tract income levels. |
| `tract_owner_occupied_units` | varchar | Always. `0` when the tract is unknown. | Number of owner-occupied dwellings in the tract. |
| `tract_one_to_four_family_homes` | varchar | Always. `0` when the tract is unknown. | Number of 1-4 family dwellings in the tract. |
| `tract_median_age_of_housing_units` | varchar | Always. `0` when the tract is unknown. `-1` on a few rows each year (24k in 2018), meaning undocumented. | Median age in years of the tract's housing units. |
