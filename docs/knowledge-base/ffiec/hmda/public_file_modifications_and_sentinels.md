# HMDA public-file modifications and non-value tokens

How the public LAR differs from the LAR that institutions file, and what each in-band "no value" token means. Summary and index: [README](README.md). Per-column details: [LAR data dictionary](hmda_lar_data_dictionary.md).

## Why the public file differs from the filed LAR

The CFPB's policy guidance "Disclosure of Loan-Level HMDA Data" ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)) removes or coarsens fields of the filed LAR (110 data fields, [Filing Instructions Guide](https://ffiec.cfpb.gov/documentation/fig/2025/overview)) to limit re-identification. There is no cell suppression: no record is withheld and no value is blanked for disclosure reasons.

### Removed

| Filed data | Public file |
|---|---|
| Universal Loan Identifier (ULI) or non-universal loan identifier | Removed. No record key remains |
| Application date; action-taken date | Removed. Only `activity_year` remains |
| Property address | Removed. State, county and census tract are kept unmodified |
| Credit score(s) relied on | Removed. Only the scoring model (`applicant_credit_score_type`, `co_applicant_credit_score_type`) is kept |
| NMLS identifier of the loan originator | Removed |
| Automated underwriting system result | Removed. The system name code (`aus_1`-`aus_5`) is kept |
| Free-form text: race and ethnicity write-ins, name of "other" credit model, "other" denial reason, "other" AUS | Removed. A record whose only answer was free-form shows an empty `applicant_race_1` / `applicant_ethnicity_1` and `Free Form Text Only` in the derived field, but only when the filer left the code blank: it may instead enter the "other" code (ethnicity 14; race 1, 27 or 44), which is then indistinguishable from an ordinary selection ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). Empty first slots undercount free-form answers |

### Modified

| Column | Transformation | Reading the result |
|---|---|---|
| `loan_amount`, `property_value` | Midpoint of the $10,000 interval containing the reported value: `floor(x / 10000) * 10000 + 5000`. For example, 117,834 becomes 115,000 | Values end in `5000`. The reported value lies in [v - 5,000, v + 5,000). No top-coding by policy, but 32-bit arithmetic in the publisher leaves artifacts: `property_value` saturates at `2147483647` (2 to 9 rows a year, all years), and `loan_amount` holds `2147483647` once in 2018 and negative values in a few 2018-2020 rows ([ModifiedLarCsvParser](https://github.com/cfpb/hmda-platform/blob/master/modified-lar/src/main/scala/hmda/publication/lar/parser/ModifiedLarCsvParser.scala); observed) |
| `applicant_age`, `co_applicant_age`, `debt_to_income_ratio`, `total_units` | Binned to text ranges; bins in the [dictionary](hmda_lar_data_dictionary.md) | `debt_to_income_ratio` mixes text bins with whole numbers `36`-`49`. The filed ratio is truncated before binning, so `42` means 42 to under 43; `50%-60%` covers 50 to 60 inclusive and `>60%` starts at 61, although the guidance says 60 or higher is top-coded; negative ratios fall in `<20%` ([ModifiedLarCsvParser](https://github.com/cfpb/hmda-platform/blob/master/modified-lar/src/main/scala/hmda/publication/lar/parser/ModifiedLarCsvParser.scala)). `total_units` is exact for 1-4 |
| `multifamily_affordable_units` | Reported count converted to a whole-number percentage of the exact reported total units | 0-100, not a count; the count cannot be rebuilt because `total_units` is binned |

Every other reported column, including `income` and the pricing and term columns, is published as filed.

### Added

`applicant_age_above_62` and `co_applicant_age_above_62` (`Yes` for an age of 62 or more, so exactly 62 is `Yes`: the documentation text is inconsistent but the [publisher's code](https://github.com/cfpb/hmda-platform/blob/master/modified-lar/src/main/scala/hmda/publication/lar/parser/ModifiedLarCsvParser.scala) is not), the seven derived columns ([derived_fields.md](derived_fields.md)) and the seven tract columns ([geography_and_comparability.md](geography_and_comparability.md#appended-tract-columns)) are added by the CFPB, not reported by the lender.

## Non-value tokens

Every raw column is `NOT NULL` text. "No value" is always an in-band token, and the tokens are not interchangeable.

| Token | Meaning | Where |
|---|---|---|
| `NA` | The reporting requirement does not apply to this record (a property of the transaction, not of the filer). A few rows spell it `na` or `Na` | Free-value columns: geography (`state_code`, `county_code`, `census_tract`), pricing and terms, `property_value`, `income`, `debt_to_income_ratio`, `multifamily_affordable_units`, age-above-62 flags. Also a category of `conforming_loan_limit` (5+ units) |
| `Exempt` | The filer used a partial exemption for this data point ([coverage_and_universe.md](coverage_and_universe.md#partial-exemption-exempt-1111)). It can hide a "not applicable": a partially exempt filer may write either token where the field also does not apply | Free-value columns: `combined_loan_to_value_ratio`, `interest_rate`, `rate_spread`, `total_loan_costs`, `total_points_and_fees`, `origination_charges`, `discount_points`, `lender_credits`, `loan_term`, `prepayment_penalty_term`, `intro_rate_period`, `property_value`, `multifamily_affordable_units`, `debt_to_income_ratio` |
| `1111` | Same as `Exempt`, in coded columns. Also typed by mistake into free-value columns (`loan_term`, `intro_rate_period`, `prepayment_penalty_term`, `interest_rate`), mostly in 2018-2021, before edits Q656 and Q659 warned about it ([FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)); and a legitimate number in `income`, the fee columns and the `tract_*` columns, so it must be replaced per column | `reverse_mortgage`, `open_end_line_of_credit`, `business_or_commercial_purpose`, `negative_amortization`, `interest_only_payment`, `balloon_payment`, `other_nonamortizing_features`, `manufactured_home_secured_property_type`, `manufactured_home_land_property_interest`, `submission_of_application`, `initially_payable_to_institution`, `aus_1`, `applicant_credit_score_type`, `co_applicant_credit_score_type`, `denial_reason_1` |
| Dedicated "not applicable" code | Not applicable, in coded columns. Two of them carry a second meaning on originated and purchased loans: `purchaser_type` 0 = not sold in the same calendar year, `hoepa_status` 3 = not subject to HOEPA | `purchaser_type` 0, `loan_purpose` 5, `hoepa_status` 3, `manufactured_home_secured_property_type` 3, `manufactured_home_land_property_interest` 5, `submission_of_application` 3, `initially_payable_to_institution` 3, credit score type 9, `aus_1` 6, `denial_reason_1` 10, ethnicity 4, race 7, sex 4, `*_observed` 3 |
| "No co-applicant" code | There is no co-applicant. The code differs by column, and no filing edit makes the columns agree: they disagree on 0.4% to 1.9% of rows a year, and credit score type 10 on 13-15%, because `9` is required there on withdrawn, incomplete and purchased records ([limitations.md](limitations.md#unit-of-observation)) | `co_applicant_ethnicity_1` 5, `co_applicant_race_1` 8, `co_applicant_sex` 5, `co_applicant_credit_score_type` 10, `co_applicant_*_observed` 4, `co_applicant_age` `9999` |
| "Not provided" code | Applicant did not provide the information in a mail, internet or telephone application | Ethnicity 3, race 6, sex 3 |
| `8888` | Age not applicable (e.g. applicant is not a natural person, or a purchased loan where the filer chose not to report) | `applicant_age`, `co_applicant_age` |
| `9999` | No co-applicant | `co_applicant_age`. Also on 82 (2018), 916 (2019), 42 (2020) and 57 (2021) `applicant_age` rows, where it is invalid; none from 2022, when edit V721 began to reject it ([FIG 2022](https://ffiec.cfpb.gov/documentation/fig/2022/overview); observed) |
| `99999` | Property not in any MSA/MD: micropolitan areas and rural counties pooled nationwide. It is the value the FFIEC census file itself uses. In files built after 2024-03-26 it is also the default when neither tract nor county gave a census record ([hmda-platform commit](https://github.com/cfpb/hmda-platform/commit/905400ad0e)); those rows have `ffiec_msa_md_median_family_income` = `0`. No CFPB page documents it | `derived_msa_md` |
| Empty string | (a) Unused repeat slot: `*_ethnicity_2`-`5`, `*_race_2`-`5`, `aus_2`-`5`, `denial_reason_2`-`4`. (b) First slot empty: only a free-form answer was given. (c) `discount_points`, `lender_credits`: no points were paid, or no lender credits were provided. The FIG tells filers to leave the field blank and rejects `0` (edits V675, V676, [FIG 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview)), so empty is zero there, a third state next to `NA` and `Exempt` | As listed |
| `0` | The publisher's default when no census record is found: in the appended `tract_*` columns on every row without a valid tract, and in `ffiec_msa_md_median_family_income` and `derived_msa_md` when the county gave no record either ([Census.scala](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/model/census/Census.scala); [CensusRecords.scala](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/census/records/CensusRecords.scala)). In `derived_msa_md` the default was `0` until 2024-03-26 and `99999` after, so `0` occurs in the snapshots of 2018-2022 and the dynamic files of 2018-2019 only ([hmda-platform commit](https://github.com/cfpb/hmda-platform/commit/905400ad0e); observed). In `tract_to_msa_income_percentage` `0` always means unknown ([FFIEC data dictionary](https://www.ffiec.gov/data/census/data-dictionary)) | In `tract_population` and the unit counts `0` is also a real count for a valid tract. `0` is a real value in `interest_rate` (from 2019), `total_loan_costs`, `origination_charges` and `multifamily_affordable_units` |
| `2147483647` | 32-bit overflow in the publisher; the filed value was about $2.1 billion or more | `property_value` (2 to 9 rows a year), `loan_amount` (one row, 2018) |
| `-1` | The FFIEC census file had no median age for the tract: Puerto Rico in 2018, island areas since ([CensusRecords.scala](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/census/records/CensusRecords.scala)). Separately, every coded column reads `-1` on the placeholder rows of the 2018 and 2019 dynamic files, which stand for filed lines the publisher could not parse | `tract_median_age_of_housing_units` (a few rows per year; 24,000 in 2018) |

Source for codes: [public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields). Row counts: observed in the lake, see the data dictionary.

### When `NA` is forced

`NA` is mostly determined by other columns of the same record through the platform's validity edits ([FIG](https://ffiec.cfpb.gov/documentation/fig/2025/overview)), so it is predictable, not missing at random:

| Column | `NA` (or `Exempt`) is required when |
|---|---|
| `rate_spread` | `action_taken` is 3, 4, 5, 6 or 7, or the loan is a reverse mortgage (Regulation C also excludes assumptions and purchased loans, [1003.4(a)(12)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)) |
| `interest_rate` | `action_taken` is 3, 4, 5 or 7 (edit V677). Originated, approved-not-accepted (2, 8) and purchased records carry a rate, as do reverse mortgages and open-end lines |
| `total_loan_costs`, `origination_charges`, `discount_points`, `lender_credits` | `action_taken` is 2, 3, 4, 5, 7 or 8, or the loan is not subject to the TILA-RESPA Closing Disclosure: reverse mortgages, open-end lines, business-purpose loans (edits V672-V676). Purchased loans carry them when the application dates from October 2015 or later |
| `debt_to_income_ratio`, `combined_loan_to_value_ratio` | `action_taken` is 4, 5 or 6 (edits V679, V681); also when the lender did not rely on one |
| `property_value` | `action_taken` is 4 or 5 (edit V688). Purchased loans carry a value |
| `loan_term` | The loan has no definite term; forced on reverse mortgages (edit V682) |
| `prepayment_penalty_term` | Purchased, reverse or business-purpose record (edit V678); also any loan without a prepayment penalty, so `NA` does not separate "no penalty" from "not covered" ([comment 4(a)(22)-2](https://www.consumerfinance.gov/rules-policy/regulations/1003/interp-4/)) |
| Credit score type = 9 | `action_taken` is 4, 5 or 6; also when one score was reported on the other party |
| `total_points_and_fees` | A `total_loan_costs` value is reported (the two are alternatives), the loan was purchased, or the loan is not covered by the points-and-fees rule |
| `income` | `multifamily_affordable_units` is a number; also applicants that are not natural persons, loans to the filer's employees, and purchased loans where the filer chooses not to report |
| `hoepa_status` = 3 | `action_taken` is 2, 3, 4, 5, 7 or 8 |
| `census_tract` | Never forced. Optional when the county population is 30,000 or less ([1003.4(a)(9)(ii)(C)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)) and when the property is outside the MSAs where the filer has an office; `NA` also when the property location was not known before the application was denied, withdrawn or closed |
| `denial_reason_1` = 10 | The record is not a denial (`action_taken` not 3 or 7). An exempt filer may write `1111` instead; a denial never holds 10 |

### Plausibility is not enforced

Only syntactic and validity edits block a filing; quality edits only ask the filer to confirm ([FIG](https://ffiec.cfpb.gov/documentation/fig/2025/overview)), so values outside their ranges are published as filed. The ranges also arrived late: income below $10 million (Q606; $3 million in 2018-2019), interest rate between 0.5 and 20 (Q650, from 2020), combined LTV within 0-250 (Q653, from 2020) and below 150 (Q651, from 2025), loan term up to 600 months (Q658, from 2022). A rate spread of at most 10 is expected only for loans sold to Fannie Mae, Ginnie Mae, Freddie Mac or Farmer Mac (Q609); there is no general limit ([FIG 2024](https://files.ffiec.cfpb.gov/documentation/2024-hmda-fig.pdf)). The CFPB warns that loan amount and income "do not have an upper limit and may contain outliers" ([snapshot page source](https://github.com/cfpb/hmda-frontend/blob/master/src/data-publication/reports/snapshot/SnapshotDataset.jsx)).
Observed extremes are in the dictionary rows for `income`, `loan_amount` and `combined_loan_to_value_ratio`; trim or winsorize before averaging.
