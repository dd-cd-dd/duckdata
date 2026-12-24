# HMDA public LAR data dictionary (`duckdata.raw.ffiec.hmda.lar`)

## Keys and lineage

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `activity_year` | smallint | Always. | Calendar year in which the application, origination or purchase was acted on; filed the following spring. The only LAR column cast from text in raw. |
| `lei` | varchar | Always; 20 uppercase characters on every row in the lake, except the placeholder rows of the 2018 (1,961) and 2019 (21) dynamic files, where it is empty ([limitations.md](limitations.md#data-quality-and-edits)). | The filing institution's [Legal Entity Identifier](https://www.gleif.org/en/about-lei/iso-17442-the-lei-code-structure). It identifies the lender, not the loan: the public file has no loan id ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). With `activity_year` it [joins to the TS](relationships_and_crosswalks.md#lar-to-ts). |
| `filename` | varchar | Always; partition column. | `hmda.<snapshot\|dynamic>_<year>_lar`. A year's snapshot and dynamic rows coexist, so fix `filename`, not only `activity_year`, or rows are double counted ([Captures](coverage_and_universe.md#captures-snapshot-and-dynamic)). |
| `dd_effective_date` | date | Always; one value per `filename`. | Lineage: March 1 of `activity_year` + 1, the filing deadline ([Lineage columns](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#lineage-columns)). |
| `dd_as_at_date` | timestamptz | Always; one value per upload of a `filename`. | Lineage: the source zip's `Last-Modified`, an upload time, not a publication date ([Lineage columns](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#lineage-columns)). |
| `dd_sourced_at` | timestamptz | Always; one value per landing of a file. | Lineage: start of the `dd-scrape` run that downloaded the file ([Lineage columns](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#lineage-columns)). |

## Geography

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `derived_msa_md` | varchar | Always. `99999` = not in an MSA/MD, and in files built after March 2024 also "no census record"; `0` = no census record, in the 2018-2022 snapshots and 2018-2019 dynamic files only ([Non-value tokens](public_file_modifications_and_sentinels.md#non-value-tokens)). | 5-digit MSA code, or the Metropolitan Division code where the MSA is divided, looked up by the CFPB from the reported tract, or from the county when the tract is missing. Counties change code with 2019 and 2024 data: do not compare codes across those breaks ([MSA/MD delineations](geography_and_comparability.md#msamd-delineations)). |
| `state_code` | varchar | `NA` when the property state is not reported (about 1.5M rows over 2018-2025). | 2-letter USPS state abbreviation of the property: 50 states, DC, PR, VI and GU, plus a handful of AS/FM/MH/MP/PW rows. |
| `county_code` | varchar | `NA` when not reported. 56 rows in the 2019 snapshot (OH) are empty; 2018 has 15 `na` and 5 `N/AN/` rows. | 5-digit state+county FIPS of the property, with leading zeros. Connecticut codes change at 2023/2024 and Alaska `02261` at 2021/2022 ([Counties](geography_and_comparability.md#counties)). |
| `census_tract` | varchar | `NA` on about 340k-395k rows per year, concentrated in preapproval requests and other applications that ended before a property was identified, and where reporting the location is optional. Also a few `na`/`Na` rows (source quirk) and the 56 empty 2019 rows. | 11-digit tract GEOID (state 2 + county 3 + tract 6), not generalized. 2010 Census tracts for 2018-2021, 2020 tracts from 2022: not comparable across the break without a crosswalk ([Census tracts](geography_and_comparability.md#census-tracts)). |

## Derived fields

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `conforming_loan_limit` | varchar | Always. `NA` for 5+ unit dwellings (about 45k-75k rows/yr). `U` when it cannot be determined because the county is not reported (about 8k-13k/yr). | Unrounded loan amount against the FHFA conforming loan limit of the activity year: `C` = conforming, `NC` = nonconforming, `U` = undetermined, `NA` = not applicable ([rules](derived_fields.md#conforming_loan_limit)). |
| `derived_loan_product_type` | varchar | Always. | `loan_type` x `lien_status` as `{Conventional\|FHA\|VA\|FSA/RHS}:{First Lien\|Subordinate Lien}` ([rules](derived_fields.md#derived_loan_product_type)). |
| `derived_dwelling_category` | varchar | Always. | `Single Family (1-4 Units):Site-Built`, `Single Family (1-4 Units):Manufactured`, `Multifamily:Site-Built`, `Multifamily:Manufactured` ([rules](derived_fields.md#derived_dwelling_category)). |
| `derived_ethnicity` | varchar | Always. | Applicant and co-applicant combined: `Hispanic or Latino`, `Not Hispanic or Latino`, `Joint`, `Ethnicity Not Available`, `Free Form Text Only` ([rules](derived_fields.md#derived_ethnicity)). |
| `derived_race` | varchar | Always. | Applicant and co-applicant combined: `American Indian or Alaska Native`, `Asian`, `Black or African American`, `Native Hawaiian or Other Pacific Islander`, `White`, `2 or more minority races`, `Joint`, `Free Form Text Only`, `Race Not Available` ([rules](derived_fields.md#derived_race)). |
| `derived_sex` | varchar | Always. | Applicant and co-applicant combined: `Male`, `Female`, `Joint`, `Sex Not Available` ([rules](derived_fields.md#derived_sex)). |

## Action and loan

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `action_taken` | varchar | Always. | Outcome of the record: 1 = Loan originated; 2 = Application approved but not accepted; 3 = Application denied; 4 = Application withdrawn by applicant; 5 = File closed for incompleteness; 6 = Purchased loan; 7 = Preapproval request denied; 8 = Preapproval request approved but not accepted ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). Rows are records, not loans: filter on this column first (originations = 1, applications = 1-5). `-1` on the placeholder rows of the 2018 and 2019 dynamic files. |
| `purchaser_type` | varchar | Always. `0` when the loan was not sold in the same calendar year or was not originated. | Entity that bought the loan in the same calendar year: 0 = Not applicable; 1 = Fannie Mae; 2 = Ginnie Mae; 3 = Freddie Mac; 4 = Farmer Mac; 5 = Private securitizer; 6 = Commercial or savings bank or savings association; 71 = Credit union, mortgage company or finance company; 72 = Life insurance company; 8 = Affiliate institution; 9 = Other type of purchaser. Sales in a later calendar year are not recorded ([12 CFR 1003.4(a)(11)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)), so it understates secondary-market sales. Codes do not sort: compare by explicit list. |
| `preapproval` | varchar | Always. | 1 = Preapproval requested; 2 = Preapproval not requested. |
| `loan_type` | varchar | Always. | 1 = Conventional (not insured or guaranteed by FHA, VA, RHS or FSA); 2 = FHA insured; 3 = VA guaranteed; 4 = USDA RHS or FSA guaranteed. |
| `loan_purpose` | varchar | Always. | 1 = Home purchase; 2 = Home improvement; 31 = Refinancing; 32 = Cash-out refinancing; 4 = Other purpose; 5 = Not applicable, allowed only for purchased loans originated before 2018 ([comment 4(a)(3)-6](https://www.consumerfinance.gov/rules-policy/regulations/1003/interp-4/)); observed mostly on purchased loans (233,639 of 247,446 rows in 2018) but also on a few thousand originations a year. One purpose per record by fixed precedence; 31 against 32 follows each lender's own definition of cash-out. |
| `lien_status` | varchar | Always. | 1 = Secured by a first lien; 2 = Secured by a subordinate lien. |
| `reverse_mortgage` | varchar | Always. `1111` = exempt (partially exempt filer, [12 CFR 1003.3(d)](https://www.consumerfinance.gov/rules-policy/regulations/1003/3/#d-partial-exemptions)). | 1 = Reverse mortgage; 2 = Not a reverse mortgage. Reverse mortgages force `NA` on many pricing fields. |
| `open_end_line_of_credit` | varchar | Always. `1111` = exempt (about 280k-580k rows/yr). | 1 = Open-end line of credit (e.g. HELOC); 2 = Not open-end. Not comparable across 2021/2022 ([Threshold history](coverage_and_universe.md#threshold-history)). |
| `business_or_commercial_purpose` | varchar | Always. `1111` = exempt. | 1 = Primarily for a business or commercial purpose; 2 = Not primarily business/commercial. |
| `loan_amount` | varchar | Always; never `NA`. The 2020 snapshot writes it as `275000.0` (with `.0`); other years write integers. | Amount of the loan or the amount applied for, in dollars: the note amount for a closed-end loan, the credit limit for an open-end line, the initial principal limit for a reverse mortgage, the unpaid balance for a purchased loan ([comments 4(a)(7)](https://www.consumerfinance.gov/rules-policy/regulations/1003/interp-4/)). Public-file modification: midpoint of the $10,000 interval (117,834 becomes 115,000), so values end in 5000 ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). No top-code: outliers up to 999,000,005,000 occur. Overflow artifacts: `2147483647` once in the 2018 snapshot and negative values in a few 2018-2020 rows. |
| `hoepa_status` | varchar | Always. | 1 = High-cost mortgage under HOEPA; 2 = Not a high-cost mortgage; 3 = Not applicable (required for `action_taken` 2-5, 7, 8; on originated and purchased loans it means the loan is not subject to HOEPA). Never exempt. |

## Pricing and terms

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `combined_loan_to_value_ratio` | varchar | `NA` (required for withdrawn, incomplete and purchased records, `action_taken` 4, 5, 6; also when no CLTV was relied on); `Exempt` for partially exempt filers. Denied and approved-not-accepted applications carry values. The 2018 snapshot file names this column `loan_to_value_ratio`; the sink renames it. | Combined LTV relied on in the credit decision, in percent (e.g. `80.05`): total debt secured by the property divided by property value ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Not modified in the public file. Number formatting varies by year (`78.81999999`, `1.4E8`), and outliers up to 1e11 occur. |
| `interest_rate` | varchar | `NA` for denied, withdrawn and incomplete files (`action_taken` 3, 4, 5, 7); `Exempt`. Originated, approved-not-accepted (2, 8) and purchased records carry a rate. | Interest rate on the note or approved, in percent; the fully indexed rate when an adjustable rate is not yet known. Not modified in the public file. `0` is a real value from 2019 (about 47k-82k rows a year, many of them small second liens); it was not a valid entry for 2018 data. |
| `rate_spread` | varchar | `NA` (required for `action_taken` 3-7 and reverse mortgages); `Exempt`. | APR minus the average prime offer rate (APOR) for a comparable transaction on the rate-set date, in percentage points. It can be negative (about 19M rows across 2018-2025) ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Key pricing field. |
| `total_loan_costs` | varchar | `NA` when not a loan subject to the Closing Disclosure (reverse, open-end, business-purpose, not originated); `Exempt`. Purchased loans carry it (1.2M-1.9M rows a year). | Borrower-paid total loan costs from the Closing Disclosure, in dollars; seller-paid and third-party-paid costs are excluded. `0` is a real value. A record carries this or `total_points_and_fees`, not both. |
| `total_points_and_fees` | varchar | `NA` on almost every row (about 95%); `Exempt`. | Total points and fees under 12 CFR 1026.32(b), in dollars, reported only for loans not subject to the Closing Disclosure ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Rarely useful. |
| `origination_charges` | varchar | `NA` when not applicable; `Exempt`. | Total borrower-paid origination charges from the Closing Disclosure, in dollars. `0` is a real and common value. |
| `discount_points` | varchar | Three non-value states: `NA`, `Exempt`, and empty `''`. Empty is the most frequent non-value (2.2M-9.4M rows/yr) and is distinct from `NA`. The 2018/2019 snapshot sources wrote empty as `""`, which loads as `''`. | Points paid to reduce the interest rate, in dollars, from the Closing Disclosure, by any party (seller-paid points included). Empty means no points were paid: the FIG tells filers to leave the field blank and rejects `0` ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). |
| `lender_credits` | varchar | Same three states as `discount_points` (`NA`, `Exempt`, empty `''`; about 42.7M empty rows over 2018-2025). | General lender credits from the Closing Disclosure, in dollars; credits applied to specific closing items are not included. Empty means no lender credits were provided ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). |
| `loan_term` | varchar | `NA` when the loan has no definite term, e.g. reverse mortgages (about 1.8M rows); `Exempt`. | Number of months until the legal obligation matures, not the amortization period: a five-year balloon is 60. Stray `1111`, `8888` and `999` values in 2018-2021. |
| `prepayment_penalty_term` | varchar | Mostly `NA`, which covers both "not applicable" and "no prepayment penalty"; `Exempt`. | Months the prepayment penalty applies. `0` (1k-9k rows a year) is outside the filing specification. |
| `intro_rate_period` | varchar | Mostly `NA` (fixed rate or not applicable); `Exempt`. | Months until the first date the rate may change: 60 for a 5/1 ARM. `1` on an open-end line means variable from the first month. Values above `loan_term` are not blocked. |
| `negative_amortization` | varchar | Always. `1111` = exempt. | 1 = Negative amortization feature; 2 = No negative amortization. |
| `interest_only_payment` | varchar | Always. `1111` = exempt. | 1 = Interest-only payments; 2 = No interest-only payments. |
| `balloon_payment` | varchar | Always. `1111` = exempt. | 1 = Balloon payment; 2 = No balloon payment. |
| `other_nonamortizing_features` | varchar | Always. `1111` = exempt. | 1 = Other non-fully-amortizing features; 2 = None. |

## Property

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `property_value` | varchar | `NA` (about 28M rows over 2018-2025: withdrawn and incomplete files, or no value relied on); `Exempt`. `2147483647` on 2 to 9 rows a year is an overflow artifact. | Value of the property relied on (appraisal, other valuation or purchase price), in dollars. Public modification: midpoint of the $10,000 interval, same as `loan_amount` ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). |
| `construction_method` | varchar | Always. | 1 = Site-built; 2 = Manufactured home. |
| `occupancy_type` | varchar | Always. | 1 = Principal residence; 2 = Second residence; 3 = Investment property. |
| `manufactured_home_secured_property_type` | varchar | Always. `3` = not applicable (non-manufactured); `1111` = exempt. | 1 = Manufactured home and land; 2 = Manufactured home and not land; 3 = Not applicable. |
| `manufactured_home_land_property_interest` | varchar | Always. `5` = not applicable (most rows); `1111` = exempt. | 1 = Direct ownership; 2 = Indirect ownership; 3 = Paid leasehold; 4 = Unpaid leasehold; 5 = Not applicable. |
| `total_units` | varchar | Always (one stray `0` row in 2019, plus the placeholder rows). Never exempt. | Dwelling units securing the loan. Exact for `1`-`4`, then binned in the public file: `5-24`, `25-49`, `50-99`, `100-149`, `>149` ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). |
| `multifamily_affordable_units` | varchar | `NA` unless the dwelling has 5+ units (some 5+ rows are also `NA`); `Exempt`. | Income-restricted units as a whole-number percent of `total_units` (public modification of the reported count). `0` and `100` are the most common values. |

## Applicant financials

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `income` | varchar | `NA` on about 14% of rows (e.g. non-natural persons, multifamily, employee or purchased loans, credit decisions that did not consider income). Never `Exempt`. | Gross annual income relied on in the credit decision, in thousands of dollars, rounded to the nearest thousand with $500 rounding up ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Not modified in the public file. Negative values are accepted (about 68k rows), and there is no upper limit (up to 999,999,999). It is one figure for the record, may cover several applicants, leaves out income the lender did not rely on, and is not a wage measure. `0` (83k-367k rows a year) cannot be told from a placeholder. |
| `debt_to_income_ratio` | varchar | `NA` (about one third of rows); `Exempt`. | DTI relied on, binned in the public file: `<20%`, `20%-<30%`, `30%-<36%`, whole numbers `36`-`49` (truncated: `42` is 42 to under 43), `50%-60%` (50 to 60 inclusive), `>60%` (61 and above) ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). Text, not numeric. |
| `applicant_credit_score_type` | varchar | Always. `9` = not applicable; `1111` = exempt. | Scoring model only (the score itself is removed from the public file): 1 = Equifax Beacon 5.0; 2 = Experian Fair Isaac; 3 = FICO Risk Score Classic 04; 4 = FICO Risk Score Classic 98; 5 = VantageScore 2.0; 6 = VantageScore 3.0; 7 = More than one model; 8 = Other; 9 = Not applicable; 11 = FICO 9; 12 = FICO 8; 13 = FICO 10; 14 = FICO 10T; 15 = VantageScore 4.0 ([FIG 2024](https://ffiec.cfpb.gov/documentation/fig/2024/overview)). Code 11 was added in the 2022 FIG and 12-15 in the 2024 FIG; in the lake, 11 appears from 2022 and 12-15 from 2024. `9` also when a single score was reported on the co-applicant instead. |
| `co_applicant_credit_score_type` | varchar | Always. `10` = no co-applicant; `9` = not applicable; `1111` = exempt. | Same codes as `applicant_credit_score_type`, plus 10 = No co-applicant. Not a reliable co-applicant flag: `9` is required on withdrawn, incomplete and purchased records whether or not there is a co-applicant ([limitations.md](limitations.md#unit-of-observation)). |

## Applicant demographics

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `applicant_ethnicity_1` | varchar | Always populated except about 52k empty rows (free-form text only, which is removed from the public file; a lower bound, because a filer may enter code 14 instead). | 1 = Hispanic or Latino; 11 = Mexican; 12 = Puerto Rican; 13 = Cuban; 14 = Other Hispanic or Latino; 2 = Not Hispanic or Latino; 3 = Not provided by applicant in mail, internet or telephone application; 4 = Not applicable ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). Single stray `24` and `5` values occur. Subgroup codes do not sort as text or numbers: compare by explicit list, never by range. |
| `applicant_ethnicity_2` | varchar | Empty `''` when the slot is unused (about 95% of rows). | Additional ethnicity selection: codes 1, 11-14, 2 (3 and 4 are not allowed). |
| `applicant_ethnicity_3` | varchar | Empty when unused (nearly all rows). | As `applicant_ethnicity_2`. |
| `applicant_ethnicity_4` | varchar | Empty when unused (nearly all rows). | As `applicant_ethnicity_2`. |
| `applicant_ethnicity_5` | varchar | Empty when unused (nearly all rows). | As `applicant_ethnicity_2`. |
| `co_applicant_ethnicity_1` | varchar | Always populated except about 17k empty rows (free-form only: a co-applicant exists); `5` = no co-applicant (about 53% of rows). | As `applicant_ethnicity_1`, plus 5 = No co-applicant. A stray `8` appears 8 times. Only the first co-applicant is described. |
| `co_applicant_ethnicity_2` | varchar | Empty when unused. | As `applicant_ethnicity_2`. |
| `co_applicant_ethnicity_3` | varchar | Empty when unused. | As `applicant_ethnicity_2`. |
| `co_applicant_ethnicity_4` | varchar | Empty when unused. | As `applicant_ethnicity_2`. |
| `co_applicant_ethnicity_5` | varchar | Empty when unused. | As `applicant_ethnicity_2`. |
| `applicant_ethnicity_observed` | varchar | Always. | Whether ethnicity was collected on the basis of visual observation or surname: 1 = Yes; 2 = No; 3 = Not applicable. |
| `co_applicant_ethnicity_observed` | varchar | Always. `4` = no co-applicant. | As `applicant_ethnicity_observed`, plus 4 = No co-applicant. |
| `applicant_race_1` | varchar | Always populated except about 24k empty rows (free-form text only). | 1 = American Indian or Alaska Native; 2 = Asian; 21 = Asian Indian; 22 = Chinese; 23 = Filipino; 24 = Japanese; 25 = Korean; 26 = Vietnamese; 27 = Other Asian; 3 = Black or African American; 4 = Native Hawaiian or Other Pacific Islander; 41 = Native Hawaiian; 42 = Guamanian or Chamorro; 43 = Samoan; 44 = Other Pacific Islander; 5 = White; 6 = Not provided by applicant in mail, internet or telephone application; 7 = Not applicable ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). A single stray `-1` occurs. Compare by explicit list, never by range. |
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
| `applicant_age` | varchar | Always. `8888` = not applicable (e.g. non-natural person, purchased loan); about 1k rows of 2018-2021 hold `9999`, which is invalid for the applicant and was rejected at filing from 2022. | Age at application, binned in the public file: `<25`, `25-34`, `35-44`, `45-54`, `55-64`, `65-74`, `>74` ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). Text bins, not numeric. |
| `co_applicant_age` | varchar | Always. `9999` = no co-applicant (about 53% of rows); `8888` = not applicable. | Same bins as `applicant_age`. |
| `applicant_age_above_62` | varchar | `NA` when `applicant_age` is `8888`/`9999`. | `Yes` / `No`: whether the unbinned age is 62 or above (exactly 62 is `Yes`). It splits the `55-64` bin into 55-61 and 62-64 and is the only age information finer than the bins. |
| `co_applicant_age_above_62` | varchar | `NA` when `co_applicant_age` is `8888`/`9999`. | As `applicant_age_above_62`, for the co-applicant. |

## Channel, underwriting and denial

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `submission_of_application` | varchar | Always. `3` = not applicable (e.g. purchased loans); `1111` = exempt. | 1 = Submitted directly to the institution; 2 = Not submitted directly (broker/correspondent channel); 3 = Not applicable. |
| `initially_payable_to_institution` | varchar | Always. `3` = not applicable; `1111` = exempt. | 1 = Initially payable to the reporting institution; 2 = Not initially payable to it; 3 = Not applicable. |
| `aus_1` | varchar | Always. `6` = not applicable (about 43% of rows); `1111` = exempt. | Automated underwriting system used: 1 = Desktop Underwriter (DU); 2 = Loan Prospector (LP) or Loan Product Advisor; 3 = Technology Open to Approved Lenders (TOTAL) Scorecard; 4 = Guaranteed Underwriting System (GUS); 5 = Other; 6 = Not applicable; 7 = Internal proprietary system (from 2021 data, [FIG 2021](https://files.ffiec.cfpb.gov/documentation/2021-hmda-fig.pdf); coded 5 before). The AUS result and the "other" free text are removed from the public file. |
| `aus_2` | varchar | Empty when unused (about 94% of rows). | Additional AUS: codes 1-5 and 7. The slots carry no rank and can repeat a code. |
| `aus_3` | varchar | Empty when unused (nearly all rows). | As `aus_2`. |
| `aus_4` | varchar | Empty when unused (nearly all rows). | As `aus_2`. |
| `aus_5` | varchar | Empty when unused (nearly all rows). | As `aus_2`. |
| `denial_reason_1` | varchar | Always. `10` = not applicable (not denied); `1111` = exempt, on denials and non-denials alike. A denial never holds `10`. | 1 = Debt-to-income ratio; 2 = Employment history; 3 = Credit history; 4 = Collateral; 5 = Insufficient cash (downpayment, closing costs); 6 = Unverifiable information; 7 = Credit application incomplete; 8 = Mortgage insurance denied; 9 = Other; 10 = Not applicable. Meaningful for `action_taken` 3 and 7. |
| `denial_reason_2` | varchar | Empty when unused (about 97% of rows). | Additional denial reason: codes 1-9. |
| `denial_reason_3` | varchar | Empty when unused (nearly all rows). | As `denial_reason_2`. |
| `denial_reason_4` | varchar | Empty when unused (nearly all rows). | As `denial_reason_2`. |

## Census tract context (appended by FFIEC/Census, not reported by the lender)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `tract_population` | varchar | Always. `0` when `census_tract` is `NA`, and also for a few hundred geocoded rows per year (real zero-population tracts). | Tract population. Like every `tract_*` column it describes the census vintage, not the activity year, and is repeated on every record of the tract ([Appended tract columns](geography_and_comparability.md#appended-tract-columns)). |
| `tract_minority_population_percent` | varchar | Always. `0` when the tract is unknown. | Percent of tract population that is a minority (everyone other than non-Hispanic White), rounded to 2 decimals ([field page](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). The 2018 file has float noise (`0.760000000000000009`). |
| `ffiec_msa_md_median_family_income` | varchar | Always. `0` when neither tract nor county gave a census record (about 280k-395k/yr). Non-MSA rows (`99999`) carry the statewide non-metropolitan income ([FFIEC data dictionary](https://www.ffiec.gov/data/census/data-dictionary)). | FFIEC estimated median family income of the MSA/MD, in dollars, updated annually. |
| `tract_to_msa_income_percentage` | varchar | Always. `0` or `0.0` = unknown: no valid tract, or no tract income available ([FFIEC data dictionary](https://www.ffiec.gov/data/census/data-dictionary)). Rounded to a whole percent (`337`, `337.0`) in most files; two decimals (`105.64`) only in the 2023 snapshot and the 2020-2023 dynamic files. | Tract median family income as a percent of the MSA/MD (outside MSAs: statewide non-metropolitan) median family income, both from the 5-year ACS. Basis of the low/moderate/middle/upper tract income levels. Not recomputable from `ffiec_msa_md_median_family_income`. |
| `tract_owner_occupied_units` | varchar | Always. `0` when the tract is unknown. | Number of owner-occupied dwellings in the tract. |
| `tract_one_to_four_family_homes` | varchar | Always. `0` when the tract is unknown. | Number of 1-4 family dwellings in the tract. |
| `tract_median_age_of_housing_units` | varchar | Always. `0` when the tract is unknown. `-1` on a few rows each year (24k in 2018): the FFIEC file had no value ([CensusRecords.scala](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/census/records/CensusRecords.scala)). | Median age in years of the tract's housing units at the ACS reference year (2015 for 2018-2021 data, 2020 from 2022), not in the activity year. Censored: `76` = 76 or more (2018-2021); from 2022 `0` on a populated tract is mostly "built 1939 or earlier" and `6` mostly "built 2014 or later" ([limitations.md](limitations.md#census-tract-context-appended)). |
