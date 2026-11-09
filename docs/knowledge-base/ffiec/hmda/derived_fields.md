# HMDA derived fields

Seven LAR columns are computed by the CFPB, not reported by the lender. This file gives the published decision rules. Summary and index: [README](README.md).

The only published rules for ethnicity, race, sex and the conforming loan limit are in the hmda-platform wiki page [Derived Fields Categorization 2018 Onward](https://github.com/cfpb/hmda-platform/wiki/Derived-Fields-Categorization-2018-Onward) (read 2026-11-09). The wiki is informal: rules overlap, leave some combinations unassigned and do not state an evaluation order. The tables below restate it without resolving those gaps; the platform source code ([cfpb/hmda-platform](https://github.com/cfpb/hmda-platform)) is the final authority and was not read (unverified).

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

Notes: the classification follows the applicant. A co-applicant coded 3, 4 or 5 (no co-applicant) does not change the applicant's category. A Hispanic applicant with a co-applicant whose ethnicity is not provided is `Hispanic or Latino`.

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
- The derived label reflects the application. Counting "Black borrowers" by `derived_race` omits Black applicants with a White co-applicant (`Joint`).

## `derived_sex`

| Value | Condition |
|---|---|
| `Sex Not Available` | `applicant_sex` is 3 (not provided) or 4 (not applicable) |
| `Male` | `applicant_sex` = 1 and `co_applicant_sex` is not 2 or 6 |
| `Female` | `applicant_sex` = 2 and `co_applicant_sex` is not 1 or 6 |
| `Joint` | Applicant 1 and co-applicant 2 or 6; applicant 2 and co-applicant 1 or 6; or either party is 6 (selected both) |

`Male` and `Female` therefore include single applicants and same-sex pairs; `Joint` is a male/female pair or any party who selected both.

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

The documentation writes the multifamily labels with a `(5+ Units)` suffix; the files do not carry it (observed).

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

- The comparison is presumably made on the unrounded reported amount, so the flag cannot always be reproduced from the public `loan_amount` (unverified).
- The dollar figures hardcoded in the wiki's step A (e.g. $453,100 for a one-unit first lien, the 2018 baseline) are for one year, and its list for subordinate liens contains an apparent typo (two different thresholds for 2 units, none for 4). Which limit table each activity year's file was derived with is unverified; the wiki itself notes the logic "will need to be updated in future years".
- The values in the 2024 snapshot and dynamic files were wrong when first published and were corrected in place on 2025-08-14 ([change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md)).
- `C` says nothing about whether the loan was sold to Fannie Mae or Freddie Mac (`purchaser_type`), or about loan type: FHA and VA loans also get `C`/`NC`.

## `derived_msa_md`

The 5-digit code of the Metropolitan Statistical Area containing the property or, where the MSA is subdivided, of the Metropolitan Division ([public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). Derived by the CFPB from the reported county and tract since 2018; before 2018 lenders reported it ([cfpb/hmda-census](https://github.com/cfpb/hmda-census)).

- No derivation algorithm is published. From hmda-census: the MSA/MD definitions used are those in effect on December 31 of the year preceding the collection year. Vintages by year: [geography_and_comparability.md](geography_and_comparability.md#msamd-delineations).
- Rows in a divided MSA carry the division code, not the MSA code. Aggregating to the MSA requires the OMB delineation file of the matching vintage.
- `99999`: property outside every MSA/MD. This pools micropolitan areas and rural counties. The token is not explained on any official page (observed; its meaning follows from the rows' counties).
- `0`: appears in 2018-2022 files, almost only on rows with `census_tract = 'NA'`; from 2023 such rows carry `99999` (observed in the lake; undocumented). Treat both as "no MSA/MD assigned", but note that `0` rows are mostly ungeocoded, not known to be rural.
