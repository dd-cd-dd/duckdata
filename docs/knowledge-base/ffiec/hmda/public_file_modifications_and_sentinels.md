# HMDA public-file modifications and non-value tokens

How the public LAR differs from the LAR that institutions file, and what each in-band "no value" token means. Summary and index: [README](README.md). Per-column details: [LAR data dictionary](hmda_lar_data_dictionary.md).

## Why the public file differs from the filed LAR

The filed LAR has 110 data fields ([Filing Instructions Guide](https://ffiec.cfpb.gov/documentation/fig/2025/overview)); the public LAR has 99 columns, of which several are added by the CFPB. The difference is set by the CFPB's policy guidance "Disclosure of Loan-Level HMDA Data" ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm), published 2019-01-31), which applies a balancing test between public benefit and re-identification risk to data compiled in or after 2018. The guidance is non-binding and the CFPB announced an intention to revisit it by rulemaking; no replacement was found as of 2026-11-09 (unverified).

HMDA has no cell suppression: no record is withheld and no value is blanked for disclosure reasons. Protection is by removing and coarsening fields.

### Removed

| Filed data | Public file |
|---|---|
| Universal Loan Identifier (ULI) or non-universal loan identifier | Removed. No record key remains |
| Application date; action-taken date | Removed. Only `activity_year` remains |
| Property address | Removed. State, county and census tract are kept unmodified |
| Credit score(s) relied on | Removed. Only the scoring model (`applicant_credit_score_type`, `co_applicant_credit_score_type`) is kept |
| NMLS identifier of the loan originator | Removed |
| Automated underwriting system result | Removed. The system name code (`aus_1`-`aus_5`) is kept |
| Free-form text: race and ethnicity write-ins, name of "other" credit model, "other" denial reason, "other" AUS | Removed. A record whose only answer was free-form shows an empty `applicant_race_1` / `applicant_ethnicity_1` and `Free Form Text Only` in the derived field |

### Modified

| Column | Transformation | Reading the result |
|---|---|---|
| `loan_amount`, `property_value` | Midpoint of the $10,000 interval containing the reported value: `floor(x / 10000) * 10000 + 5000`. For example, 117,834 becomes 115,000 | Values end in `5000`. The reported value lies in [v - 5,000, v + 5,000). No top-coding. `NA` and `Exempt` pass through for `property_value` |
| `applicant_age`, `co_applicant_age` | Binned: `<25`, `25-34`, `35-44`, `45-54`, `55-64`, `65-74`, `>74` | Text. `8888` and `9999` pass through |
| `applicant_age_above_62`, `co_applicant_age_above_62` | Added flag: age 62 or older. The field documentation is inconsistent about whether exactly 62 is `Yes` (unverified) | Splits the `55-64` bin |
| `debt_to_income_ratio` | Binned to `<20%`, `20%-<30%`, `30%-<36%`, `50%-60%`, `>60%`; reported as a whole number from `36` to `49` | Mixed text bins and integers in one column |
| `total_units` | Exact for 1-4; binned `5-24`, `25-49`, `50-99`, `100-149`, `>149` | Text |
| `multifamily_affordable_units` | Reported count converted to a whole-number percentage of total units | 0-100, not a count |

### Unmodified

`income` (already rounded to the nearest $1,000 when filed), `combined_loan_to_value_ratio`, `interest_rate`, `rate_spread`, `total_loan_costs`, `total_points_and_fees`, `origination_charges`, `discount_points`, `lender_credits`, `loan_term`, `prepayment_penalty_term`, `intro_rate_period`, state, county, census tract, and all coded fields.

### Added

| Columns | Source |
|---|---|
| `derived_msa_md`, `derived_loan_product_type`, `derived_dwelling_category`, `derived_ethnicity`, `derived_race`, `derived_sex`, `conforming_loan_limit` | Computed by the CFPB from other fields; see [derived_fields.md](derived_fields.md) |
| `tract_population`, `tract_minority_population_percent`, `ffiec_msa_md_median_family_income`, `tract_to_msa_income_percentage`, `tract_owner_occupied_units`, `tract_one_to_four_family_homes`, `tract_median_age_of_housing_units` | FFIEC census data joined on the reported tract ([cfpb/hmda-census](https://github.com/cfpb/hmda-census)); see [geography_and_comparability.md](geography_and_comparability.md#appended-tract-columns) |

### Relation to the Modified LAR

The "Modified LAR" is a different publication: one file per institution, released by March 31 after the collection year, with its own column layout and the same privacy transformations ([Modified LAR schema](https://ffiec.cfpb.gov/documentation/publications/modified-lar/modified-lar-schema)). The national public LAR in the lake is released later (late June to July), has the derived and tract columns, and is the one to use for analysis.

## Non-value tokens

Every raw column is `NOT NULL` text. "No value" is always an in-band token, and the tokens are not interchangeable.

| Token | Meaning | Where |
|---|---|---|
| `NA` | The reporting requirement does not apply to this record (a property of the transaction, not of the filer) | Free-value columns: geography (`state_code`, `county_code`, `census_tract`), pricing and terms, `property_value`, `income`, `debt_to_income_ratio`, `multifamily_affordable_units`, age-above-62 flags. Also a category of `conforming_loan_limit` (5+ units) |
| `Exempt` | The filer used a partial exemption for this data point ([coverage_and_universe.md](coverage_and_universe.md#partial-exemption-exempt-1111)) | Free-value columns: `combined_loan_to_value_ratio`, `interest_rate`, `rate_spread`, `total_loan_costs`, `total_points_and_fees`, `origination_charges`, `discount_points`, `lender_credits`, `loan_term`, `prepayment_penalty_term`, `intro_rate_period`, `property_value`, `multifamily_affordable_units`, `debt_to_income_ratio` |
| `1111` | Same as `Exempt`, in coded columns | `reverse_mortgage`, `open_end_line_of_credit`, `business_or_commercial_purpose`, `negative_amortization`, `interest_only_payment`, `balloon_payment`, `other_nonamortizing_features`, `manufactured_home_secured_property_type`, `manufactured_home_land_property_interest`, `submission_of_application`, `initially_payable_to_institution`, `aus_1`, `applicant_credit_score_type`, `co_applicant_credit_score_type`, `denial_reason_1` |
| Dedicated "not applicable" code | Not applicable, in coded columns | `purchaser_type` 0, `loan_purpose` 5, `hoepa_status` 3, `manufactured_home_secured_property_type` 3, `manufactured_home_land_property_interest` 5, `submission_of_application` 3, `initially_payable_to_institution` 3, credit score type 9, `aus_1` 6, `denial_reason_1` 10, ethnicity 4, race 7, sex 4, `*_observed` 3 |
| "No co-applicant" code | There is no co-applicant. The code differs by column | `co_applicant_ethnicity_1` 5, `co_applicant_race_1` 8, `co_applicant_sex` 5, `co_applicant_credit_score_type` 10, `co_applicant_*_observed` 4, `co_applicant_age` `9999` |
| "Not provided" code | Applicant did not provide the information in a mail, internet or telephone application | Ethnicity 3, race 6, sex 3 |
| `8888` | Age not applicable (e.g. applicant is not a natural person, or a purchased loan where the filer chose not to report) | `applicant_age`, `co_applicant_age` |
| `9999` | No co-applicant | `co_applicant_age` (about 1,000 `applicant_age` rows also hold it; undocumented) |
| `99999` | Property not in any MSA/MD | `derived_msa_md` (not documented officially; see [derived_fields.md](derived_fields.md#derived_msa_md)) |
| Empty string | (a) Unused repeat slot: `*_ethnicity_2`-`5`, `*_race_2`-`5`, `aus_2`-`5`, `denial_reason_2`-`4`. (b) First slot empty: only a free-form answer was given. (c) `discount_points`, `lender_credits`: a third state next to `NA` and `Exempt`; meaning undocumented, plausibly "nothing reported / none" (unverified) | As listed |
| `0` | Tract unknown in the appended `tract_*` columns and `ffiec_msa_md_median_family_income`; legacy "no MSA" in `derived_msa_md` for 2018-2022 | Not distinguishable from a true zero in the `tract_*` columns except through `census_tract = 'NA'` |
| `-1` | Undocumented | `tract_median_age_of_housing_units` (a few rows per year; 24,000 in 2018) |

Source for codes: [public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields). Row counts: observed in the lake, see the data dictionary.

### When `NA` is forced

`NA` is mostly determined by other columns of the same record through the platform's validity edits ([FIG](https://ffiec.cfpb.gov/documentation/fig/2025/overview), edit tables), so it is predictable rather than missing at random:

| Column | `NA` (or `Exempt`) is required when |
|---|---|
| `rate_spread` | `action_taken` is 3, 4, 5, 6 or 7, or the loan is a reverse mortgage (edit V657; Regulation C also excludes assumptions and purchased loans, [1003.4(a)(12)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)) |
| `interest_rate`, `total_loan_costs`, `origination_charges`, `discount_points`, `lender_credits` | The application was not approved, or (fee fields) the loan is not subject to the TILA-RESPA Closing Disclosure: reverse mortgages, open-end lines, business-purpose loans |
| `total_points_and_fees` | A `total_loan_costs` value is reported (the two are alternatives), or the loan is not covered by the points-and-fees rule |
| `income` | `multifamily_affordable_units` is a number (edit V654); also applicants that are not natural persons, loans to the filer's employees, and purchased loans where the filer chooses not to report |
| `hoepa_status` = 3 | `action_taken` is 2, 3, 4, 5, 7 or 8 |
| `census_tract` | County population is 30,000 or less (tract optional, [1003.4(a)(9)(ii)(C)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)), or the property location was not known before the application was denied, withdrawn or closed |
| `denial_reason_1` = 10 | The record is not a denial (`action_taken` not 3 or 7) |

The edit numbers were taken from the 2025 FIG by a scout and not re-read line by line; treat individual edit ids as unverified.

### Plausibility is not enforced

The platform has syntactic and validity edits, which block a filing, and quality and macro-quality edits, which only require the filer to confirm the data ([FIG](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Quality edits indicate what the regulators consider normal (for example a rate spread of at most 10, a combined LTV below 150, income below $10 million) but values outside those ranges are published as filed. Observed in the lake: `income` from large negatives to 999,999,999 ($ thousands), `loan_amount` up to 999,000,005,000, `combined_loan_to_value_ratio` up to 1e11 and in scientific notation (`1.4E8`). The documented maximum lengths and types of the [public LAR schema](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/public-lar-schema) are likewise not enforced (`purchaser_type` is Numeric(1) and holds `71`).
