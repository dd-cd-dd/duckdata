# HMDA derived fields

Seven LAR columns are computed by the CFPB, not reported by the lender. This file gives the published decision rules. Summary and index: [README](README.md).

The only published rules for ethnicity, race, sex and the conforming loan limit are in the hmda-platform wiki page [Derived Fields Categorization 2018 Onward](https://github.com/cfpb/hmda-platform/wiki/Derived-Fields-Categorization-2018-Onward). The wiki is informal: rules overlap, leave some combinations unassigned and do not state an evaluation order. The tables below restate it. The platform source code ([EthnicityCategorization](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/parser/derivedFields/EthnicityCategorization.scala), [RaceCategorization](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/parser/derivedFields/RaceCategorization.scala), [SexCategorization](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/parser/derivedFields/SexCategorization.scala), [ConformingLoanLimit](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/parser/derivedFields/ConformingLoanLimit.scala)) fixes the order and adds a fallback for every combination that matches no rule: `Ethnicity Not Available`, `Joint` for race, `Sex Not Available`. The code was read at its current version; that the 2018-2021 files were built with the same logic is unverified. The 2024 snapshot agrees with these rules (observed).

Notation: "applicant fields" means the five slots `applicant_<x>_1` to `_5`; "co-applicant fields" the five `co_applicant_<x>_1` to `_5`. "Blank" is the empty string in the lake.

## `derived_ethnicity`

Pre-step: codes 11, 12, 13, 14 are treated as 1 (Hispanic or Latino). Several Hispanic subcodes on one party count once.

| Value | Condition |
|---|---|
| `Free Form Text Only` | `applicant_ethnicity_1` is blank |
| `Ethnicity Not Available` | Applicant ethnicity is 3 (not provided) or 4 (not applicable) |
| `Hispanic or Latino` | Applicant fields contain only Hispanic codes, and no co-applicant field is 2 |
| `Not Hispanic or Latino` | `applicant_ethnicity_1` = 2, applicant slots 2-5 blank, and no co-applicant field is Hispanic |
| `Joint` | Applicant Hispanic and co-applicant Not Hispanic, or the reverse; or either party lists both a Hispanic code and 2 |

Notes: the classification follows the applicant. A co-applicant coded 3, 4 or 5 (no co-applicant) does not change the applicant's category. A Hispanic applicant with a co-applicant whose ethnicity is not provided is `Hispanic or Latino`. When the applicant is 3 or 4 the co-applicant is ignored. `Ethnicity Not Available` is also the fallback: one 2024 row with all five applicant slots filled gets it although the applicant is Hispanic (observed). The label does not show whether a co-applicant exists.

## `derived_race`

Pre-step: codes 21-27 are treated as 2 (Asian); codes 41-44 as 4 (Native Hawaiian or Other Pacific Islander). "Minority race" means 1, 2, 3 or 4 after roll-up; White is 5.

| Value | Condition |
|---|---|
| `Free Form Text Only` | `applicant_race_1` is blank |
| `Race Not Available` | `applicant_race_1` is 6 (not provided) or 7 (not applicable) |
| `American Indian or Alaska Native`, `Asian`, `Black or African American`, `Native Hawaiian or Other Pacific Islander` | The applicant reports exactly one minority race, alone or together with White, and no co-applicant field is White (5). Several Asian subcodes still count as one race (likewise Pacific Islander subcodes) |
| `2 or more minority races` | The applicant reports more than one minority race, and no co-applicant field is White |
| `White` | `applicant_race_1` = 5 with slots 2-5 blank, and `co_applicant_race_1` is 5, 6, 7 or 8 with slots 2-5 blank |
| `Joint` | The applicant has one or more minority races and a co-applicant field is White; or the applicant is White only and the co-applicant has one or more minority races |

Notes:

- An applicant who selects one minority race and White is classified to the minority race, not to a multiracial category.
- `Joint` means minority/White across the two parties. Two parties of different minority races are not `Joint` under these rules (the applicant's race is used).
- `Joint` is also the code's fallback for combinations no rule covers: 210 rows of the 2024 snapshot with a White applicant and a co-applicant who gave only a free-form race are `Joint` (observed). The code looks for White in co-applicant race slots 1, 2, 3 and 5 but not 4.
- When `applicant_race_1` is 6 or 7 the co-applicant is ignored: a co-applicant of any race leaves the record `Race Not Available`.
- The derived label reflects the application. Counting "Black borrowers" by `derived_race` omits Black applicants with a White co-applicant (`Joint`).

## `derived_sex`

| Value | Condition |
|---|---|
| `Sex Not Available` | `applicant_sex` is 3 (not provided) or 4 (not applicable) |
| `Male` | `applicant_sex` = 1 and `co_applicant_sex` is not 2 or 6 |
| `Female` | `applicant_sex` = 2 and `co_applicant_sex` is not 1 or 6 |
| `Joint` | Applicant 1 and co-applicant 2 or 6; applicant 2 and co-applicant 1 or 6; or either party is 6 (selected both) |

`Male` and `Female` therefore include single applicants and same-sex pairs; `Joint` is a male/female pair or any party who selected both. `Joint` is large (30.5% of the 2024 snapshot) and occurs without a co-applicant (2,525 rows where the applicant selected both; observed). `Sex Not Available` is also the fallback for unmatched combinations.

## `derived_loan_product_type`

`loan_type` x `lien_status`, written `<type>:<lien>` ([public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)):

| `loan_type` | Label | `lien_status` | Label |
|---|---|---|---|
| 1 | `Conventional` | 1 | `First Lien` |
| 2 | `FHA` | 2 | `Subordinate Lien` |
| 3 | `VA` | | |
| 4 | `FSA/RHS` | | |

Eight values, e.g. `FHA:First Lien`.

## `derived_dwelling_category`

`construction_method` x `total_units` ([public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)):

| | `construction_method` = 1 | `construction_method` = 2 |
|---|---|---|
| `total_units` 1-4 | `Single Family (1-4 Units):Site-Built` | `Single Family (1-4 Units):Manufactured` |
| `total_units` 5 or more (any bin) | `Multifamily:Site-Built` | `Multifamily:Manufactured` |

The documentation writes the multifamily labels with a `(5+ Units)` suffix; the files do not carry it (observed). `Multifamily` here means only "5 or more units": a loan on 5 or more units that does not cover the whole building is not a multifamily dwelling under Regulation C ([comment 2(n)-3](https://www.consumerfinance.gov/rules-policy/regulations/1003/2/)) but gets the label. Both this column and `derived_loan_product_type` match their inputs on every row checked (observed, 2018 and 2024).

## `conforming_loan_limit`

Whether the loan amount is within the conforming loan limit that the Federal Housing Finance Agency sets for loans eligible for purchase by Fannie Mae and Freddie Mac. The limit varies by county (higher in high-cost areas), by number of units (1-4) and by year ([FHFA conforming loan limit values](https://www.fhfa.gov/data/conforming-loan-limit)). The flag partly offsets the rounding of `loan_amount`: the disclosure guidance provides that the public file indicates whether the loan amount exceeds the applicable limit ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)).

Values: `C` conforming, `NC` nonconforming, `U` undetermined, `NA` not applicable. Rules from the wiki, applied in order; L(units) denotes a one-to-four-unit limit and subordinate liens (`lien_status` = 2) are compared with half the limit:

| Step | Condition | Result |
|---|---|---|
| A1 | `total_units` >= 5 | `NA` |
| A2 | No lookup needed: amount <= the national baseline limit for the unit count | `C` |
| A3 | No lookup needed: amount > the national maximum (highest-cost) limit for the unit count | `NC` |
| B | County reported: compare with the county's limit for the unit count. amount <= L: `C`; amount > L: `NC` | `C` / `NC` |
| C | County `NA`, state reported: let Lmin and Lmax be the lowest and highest county limits in the state. amount <= Lmin: `C`; amount > Lmax: `NC`; otherwise `U` | `C` / `NC` / `U` |
| D | Neither county nor state | `U` |

Caveats:

- The comparison is made on the unrounded reported amount ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm); [ConformingLoanLimit](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/parser/derivedFields/ConformingLoanLimit.scala)), so the flag cannot be reproduced from the public `loan_amount`: inside the $10,000 band that straddles the 2024 one-unit baseline ($766,550), 61,810 first-lien rows are `C` and 1,903 `NC` (observed).
- The dollar figures hardcoded in the wiki's step A are the 2018 limits (baseline $453,100; highest county limit $721,050, which the wiki writes as 721,150), and its list for subordinate liens mislabels the 4-unit step as 2 units ([FHFA 2018 addendum](https://www.fhfa.gov/sites/default/files/2023-10/CLLAddendum_CY2018_final.pdf)). The files use the FHFA limits of the activity year: the flag flips at that year's baseline in 2018 and in 2023-2025 (observed). Which year applies when application and action fall in different years is unverified.
- `U` occurs only when the county is not reported and the amount lies between the lowest and highest applicable limit: all 8,486 `U` rows of the 2024 snapshot have `county_code` = `NA` (observed).
- The values in the 2024 snapshot and dynamic files were wrong when first published and were corrected in place on 2025-08-14 ([change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md)).
- `C` says nothing about whether the loan was sold to Fannie Mae or Freddie Mac (`purchaser_type`), or about loan type: FHA and VA loans also get `C`/`NC`.

## `derived_msa_md`

The 5-digit code of the Metropolitan Statistical Area containing the property or, where the MSA is subdivided, of the Metropolitan Division ([public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). The CFPB looks it up in the FFIEC census file of the activity year: by the reported tract; if the tract gives no record, by the reported county (a step added to the code on 2021-03-10, so absent from the 2018 and 2019 snapshots); otherwise it writes a default, `0` in files built before 2024-03-26 and `99999` after ([CensusRecords.scala](https://github.com/cfpb/hmda-platform/blob/master/common/src/main/scala/hmda/census/records/CensusRecords.scala)). Where county and tract disagree the tract wins (observed, 2020).

Delineation vintages by year: [geography_and_comparability.md](geography_and_comparability.md#msamd-delineations). The `99999` and `0` tokens: [Non-value tokens](public_file_modifications_and_sentinels.md#non-value-tokens).
