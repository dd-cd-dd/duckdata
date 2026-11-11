# HMDA: Home Mortgage Disclosure Act public LAR and Transmittal Sheet, 2018+ (knowledge base)

What the HMDA rows in the lake mean. How the files are fetched, their wire format and their release schedule are in the [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md). Field-by-field definitions and code lists are in the two data dictionaries listed under [Files](#files-in-this-directory). External facts were checked against the linked pages on 2026-11-09; statements marked "observed" come from the files or the lake on that date, and anything that could not be checked is marked "unverified".

## What the dataset contains

| Aspect | Value |
|---|---|
| Producer | Filed by covered lenders under Regulation C ([12 CFR part 1003](https://www.ecfr.gov/current/title-12/chapter-X/part-1003)). The CFPB runs the filing platform and publishes the data on behalf of the FFIEC ([CFPB HMDA page](https://www.consumerfinance.gov/data-research/hmda/)) |
| Tables | `lake.raw.ffiec.hmda.lar`: the public Loan/Application Register (99 source columns). `lake.raw.ffiec.hmda.ts`: the public Transmittal Sheet (10 source columns) |
| Unit of observation, LAR | One record of a covered-loan application, origination, purchased loan or preapproval request on which the filer took final action in the year. A record is not a loan: `action_taken` says which kind it is |
| Unit of observation, TS | One filing institution per year and product |
| Universe | Closed-end mortgage loans and open-end lines of credit secured by a dwelling, reported by institutions that meet the Regulation C coverage tests. Not a census of mortgage lending: small lenders and several transaction types are excluded. See [coverage_and_universe.md](coverage_and_universe.md) |
| Reference period | Calendar year `activity_year` = the year of final action. Filed by March 1 of the following year |
| Time span | 2018-2025 (the 2018+ schema). 2017 and earlier use a different schema and filer key and are not in the lake |
| Size | 11.5 million (2023) to 26.1 million (2021) LAR records and about 4,300 to 5,700 filers per year (snapshot product; per-year table in the sourcing file) |
| Geography | Property location: state, county (5-digit FIPS), census tract (11-digit GEOID), and a CFPB-derived MSA/Metropolitan Division code. 50 states, DC, PR and territories. The filer's own address is in the TS only |
| Classifications | HMDA-specific code lists (action, loan type, purpose, purchaser, race, ethnicity, sex, AUS, denial reason, credit score model). No industry (NAICS) or occupation (SOC) classification |
| Products in the lake | Two captures of the same filings: `snapshot` (frozen shortly after the filing deadline) and `dynamic` (rebuilt weekly with late filings and resubmissions). They coexist in each table and are separated only by `filename`. On 2026-11-09 only the 2018-2025 snapshot partitions were loaded |

## Identifiers

- **`lei` + `activity_year`** identify the filer-year. `lei` is the filer's 20-character Legal Entity Identifier (ISO 17442: 4-character issuer prefix, 2 reserved, 12 entity-specific, 2 check digits; [GLEIF](https://www.gleif.org/en/about-lei/iso-17442-the-lei-code-structure)). It has been the HMDA filer key since 2018, replacing agency code + respondent ID ([identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq)).
- **There is no loan or application identifier.** The Universal Loan Identifier is removed from the public file ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)), so the LAR has no primary key, records cannot be followed across years, an application cannot be matched to the purchase of the same loan by another filer, and a row cannot be matched between the snapshot and dynamic products.
- **`filename`** (`hmda.<snapshot|dynamic>_<year>_<lar|ts>`) is the lake partition and the product selector. Every query must fix the product, otherwise each filing is counted twice.
- **Lineage**: both tables end with `dd_effective_date` (March 1 of `activity_year` + 1, the filing deadline: when the year was meant to be available), `dd_as_at_date` (the source zip's `Last-Modified`, which tells a snapshot from a dynamic capture and one weekly rebuild from the next) and `dd_sourced_at` (the start of our download run). Definitions in the [data dictionary](hmda_lar_data_dictionary.md).
- **LAR to TS**: join on (`activity_year`, `lei`) within the same product (the LAR `filename` with `_lar` replaced by `_ts`). The TS adds the filer's name, tax id, supervising `agency_code` and `lar_count`.
- **Geography codes**: `county_code` is state + county FIPS; `census_tract` is state (2) + county (3) + tract (6); `derived_msa_md` is a 5-digit CBSA code of a Metropolitan Statistical Area, or of the Metropolitan Division where the MSA is divided, with `99999` for everything else. All three depend on a vintage that changes over the years; see [geography_and_comparability.md](geography_and_comparability.md).
- Filer attributes beyond the TS (RSSD id, parent, assets, institution type) are not in the lake. See [relationships_and_crosswalks.md](relationships_and_crosswalks.md).

## Coverage

Details, rule citations and the threshold history: [coverage_and_universe.md](coverage_and_universe.md).

- **Who reports**: depository institutions above an annually adjusted asset threshold with an office in an MSA, and for-profit nondepository mortgage lenders with an MSA presence, that originated at least 25 closed-end mortgage loans or at least 200 open-end lines of credit in each of the two preceding calendar years ([12 CFR 1003.2(g)](https://www.consumerfinance.gov/rules-policy/regulations/1003/2/)). The volume thresholds changed several times between 2018 and 2023, so the filer population is not constant.
- **What is reported**: applications, originations and purchases of closed-end mortgage loans and open-end lines of credit secured by a dwelling, minus 13 excluded transaction types such as temporary financing, loans on unimproved land, agricultural loans and most business-purpose loans ([12 CFR 1003.3(c)](https://www.consumerfinance.gov/rules-policy/regulations/1003/3/)).
- **Share of the market**: about 92% of originations nationally (CFPB estimate on 2017 data); above 90% in metropolitan counties and about 80% in remote nonmetropolitan counties (Minneapolis Fed working paper on 2015 data). Both as cited by the [Philadelphia Fed](https://www.philadelphiafed.org/surveys-and-data/community-development-data/home-mortgage-explorer-data-source); the estimates predate the 2018 rule. Rural lending is under-covered by construction.
- **Partial exemption**: small insured banks and credit unions may omit 26 data points; those cells read `Exempt` or `1111`, not a value.

## Measures and how to count

The LAR has no pre-aggregated measures; every statistic is a count or a sum over records. The record type decides what a count means.

| Quantity | Definition over `lake.raw.ffiec.hmda.lar` (one product, one `activity_year`) |
|---|---|
| Records | All rows. Equals `sum(lar_count)` of the matching TS for the 2019-2025 snapshots; the 2018 snapshot LAR has 562 fewer rows than its TS sum (observed) |
| Originations | `action_taken = '1'` |
| Applications | `action_taken in ('1','2','3','4','5')`. Excludes purchased loans (6) and preapproval requests that did not become applications (7, 8) |
| Denial rate | `count(action_taken = '3') / count(action_taken in ('1','2','3','4','5'))`. Conventions differ on whether withdrawn (4) and incomplete (5) files stay in the denominator; state the choice |
| Purchased loans | `action_taken = '6'`. Purchases can duplicate originations reported by another filer in the same or an earlier year, so originations + purchases double counts loans |
| Dollar volume | `sum(loan_amount)` over the chosen records. `loan_amount` is the midpoint of a $10,000 interval, so each term is within $5,000 of the reported amount. Cast with care: the 2020 snapshot writes `275000.0` |
| `rate_spread` | APR minus the average prime offer rate (APOR) for a comparable transaction as of the date the rate is set, in percentage points ([12 CFR 1003.4(a)(12)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)). Negative when the APR is below APOR |
| `combined_loan_to_value_ratio` | 100 x total debt secured by the property / property value relied on ([FIG](https://ffiec.cfpb.gov/documentation/fig/2025/overview)) |
| `income` | Gross annual income relied on in the credit decision, in $ thousands, rounded to the nearest thousand with $500 rounding up (35,500 is reported as 36) ([Regulation C comment 4(a)(10)(iii)-10](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)) |
| `tract_to_msa_income_percentage` | 100 x tract median family income / median family income of the MSA/MD (unverified: of the state's nonmetropolitan area outside MSAs) |
| `multifamily_affordable_units` | 100 x income-restricted units / total units, whole number (public-file transformation of the reported count) |
| `conforming_loan_limit`, `derived_*` | Derived by the CFPB from other columns; rules in [derived_fields.md](derived_fields.md) |

For context, the CFPB's own breakdown of the 2022 data: 16.1 million records = 14.3 million applications + 1.6 million purchased loans + about 201,000 preapproval requests; 8.4 million originations ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).

## Quirks that are not apparent from the data

1. **Rows are records, not loans.** Filter on `action_taken` before counting anything. Purchased loans and preapprovals share the table with applications.
2. **Two products per year share each table.** `snapshot` and `dynamic` are different captures of the same filings and differ by tens of thousands of rows per year. Filter on `filename`. The snapshot is the citable, stable figure; the dynamic file is the most current. Details: [coverage_and_universe.md](coverage_and_universe.md#captures-snapshot-and-dynamic).
3. **The public file is deliberately coarsened.** `loan_amount` and `property_value` are interval midpoints; `applicant_age`, `debt_to_income_ratio` and `total_units` are text bins mixed with exact values; dates, credit scores, addresses and the loan id are removed. Details: [public_file_modifications_and_sentinels.md](public_file_modifications_and_sentinels.md).
4. **Several in-band tokens mean different kinds of "no value".** `NA` (requirement not applicable to this record), `Exempt` and `1111` (filer exercised a partial exemption), `8888`/`9999` (age not applicable / no co-applicant), dedicated "no co-applicant" codes that differ by field (5, 8, 10, 4), `99999` (not in an MSA/MD), and the empty string (unused repeat slot, or free-form-only answer). None are SQL nulls; every raw column is `NOT NULL` text. Full table in the same file.
5. **`Exempt` is not random missingness.** It appears only for small insured depositories and credit unions (under 500 loans of the type in each of the two prior years), so dropping `Exempt` rows from a pricing analysis removes small community lenders selectively.
6. **Tract and metro geography changes vintage.** 2018-2021 use 2010 Census tracts, 2022 onward 2020 tracts; MSA/MD delineations change with 2021 and 2024 data; Connecticut county codes change with 2024 data. The appended `tract_*` columns describe the census vintage, not the activity year. Details: [geography_and_comparability.md](geography_and_comparability.md).
7. **The reporting population changes between years.** The closed-end threshold was 25, then 100 from mid-2020, then 25 again after a 2022 court decision; open-end reporting had a temporary 500 threshold through 2021 and 200 from 2022. Year-over-year changes in filer and record counts are partly regulatory.
8. **Values are not validated to plausible ranges.** The filing platform's quality edits are warnings a filer can confirm, not rejections ([FIG](https://ffiec.cfpb.gov/documentation/fig/2025/overview)). The lake holds negative `income`, `loan_amount` up to 999,000,005,000 and combined LTV up to 1e11. The CFPB warns that loan amount and income "do not have an upper limit and may contain outliers" (snapshot page text, in the [frontend source](https://github.com/cfpb/hmda-frontend/blob/master/src/data-publication/reports/snapshot/SnapshotDataset.jsx)). Trim or winsorize before averaging.
9. **`purchaser_type` only records sales in the same calendar year.** A loan originated in December and sold in January is `0` ([12 CFR 1003.4(a)(11)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)). It understates secondary-market sales.
10. **`derived_race`, `derived_ethnicity`, `derived_sex` describe the application, not a person.** They combine applicant and co-applicant; `Joint` means the two differ (or, for sex and ethnicity, one party selected both). Rules: [derived_fields.md](derived_fields.md).
11. **Disaggregated race and ethnicity codes sort badly as text and as numbers.** `21`-`27` are Asian subgroups, `41`-`44` Pacific Islander subgroups, `11`-`14` Hispanic subgroups; `loan_purpose` `31`/`32` are refinance types; `purchaser_type` `71`/`72` are subtypes of the pre-2018 code 7. Compare by leading digit or by explicit list, never by range.
12. **`income` is not a wage.** It can combine several applicants, includes non-wage income, is whatever the lender relied on, and is `NA` for about 14% of rows.
13. **Credit score model codes grow over time.** Codes 11-15 of `applicant_credit_score_type` do not exist in the early years. See [geography_and_comparability.md](geography_and_comparability.md#code-list-changes).
14. **TS `calendar_quarter` is always the annual filing.** The documented value is `4` only; the 2022 files contain a few other values, which should be read as `4`. Quarterly filings by large lenders ([filing FAQ](https://ffiec.cfpb.gov/documentation/faq/filing-faq)) are not published.
15. **HMDA alone does not establish discrimination.** The public file lacks credit scores and other underwriting inputs; the CFPB states that HMDA data "are generally not used alone to determine whether a lender is complying with fair lending laws" ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).
16. **Licence: unverified.** No licence or terms-of-use statement for the data was found (see the sourcing file, "Access").

## Files in this directory

| File | Content |
|---|---|
| [hmda_lar_data_dictionary.md](hmda_lar_data_dictionary.md) | Every column of `lake.raw.ffiec.hmda.lar`: type, presence, code lists, observed oddities |
| [hmda_ts_data_dictionary.md](hmda_ts_data_dictionary.md) | Every column of `lake.raw.ffiec.hmda.ts` |
| [coverage_and_universe.md](coverage_and_universe.md) | Which institutions and transactions are reported, what a record is, the threshold history, partial exemptions, filing calendar, and how the snapshot and dynamic captures differ |
| [public_file_modifications_and_sentinels.md](public_file_modifications_and_sentinels.md) | What the public LAR removes, rounds and bins relative to the filed LAR; the full table of in-band non-value tokens and when each is forced |
| [derived_fields.md](derived_fields.md) | Decision rules for `derived_ethnicity`, `derived_race`, `derived_sex`, `derived_loan_product_type`, `derived_dwelling_category`, `conforming_loan_limit` and `derived_msa_md` |
| [geography_and_comparability.md](geography_and_comparability.md) | Census tract, MSA/MD and county vintages by year; appended tract columns; code-list and schema breaks over time, including the 2017/2018 break |
| [relationships_and_crosswalks.md](relationships_and_crosswalks.md) | Joining LAR to TS, to filer reference data (GLEIF, Philadelphia Fed Lender File), to census and FHFA data, and to the BLS datasets in this lake |

## Relationship to other datasets

Details and join recipes: [relationships_and_crosswalks.md](relationships_and_crosswalks.md).

- HMDA is the only dataset in the lake that is not an employment or wage series. It shares no industry or occupation classification with the BLS datasets; the only common keys are geography (county FIPS, CBSA code, state) and year. Any combination is an aggregate join by area and year, never a record join.
- [QCEW](../../bls/qcew/README.md): county-level employment and wages. The natural partner at county level (`county_code` = QCEW `area_fips`), except Connecticut across 2023/2024. HMDA locates the property; QCEW locates the workplace.
- [SAE](../../bls/sae/README.md) (CES State and Metro Area): state and metropolitan employment. Joins on state, or on CBSA / Metropolitan Division code only where both use the same OMB delineation.
- [OEWS](../../bls/oews/README.md): occupational wages by state and metro area. Same CBSA caveat; OEWS nonmetropolitan areas have no HMDA counterpart (`99999` pools all non-MSA territory).
- [CES](../../bls/ces/README.md) (national): no geographic key. Usable only as a national time-series context for annual HMDA totals.
- `income` in HMDA is not comparable with QCEW or OEWS wages (see quirk 12).

## References

| Document | What it covers |
|---|---|
| [HMDA Data Publication](https://ffiec.cfpb.gov/data-publication/) | Landing page for all published products by year (JavaScript app) |
| [Public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields) | Description and allowed values of each public LAR field, including derived and appended fields |
| [Public LAR schema](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/public-lar-schema) | Order, documented type and maximum length of the 99 columns |
| [Public TS data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/ts-data-fields) | The 10 transmittal sheet fields, agency codes, `calendar_quarter` |
| [Filing Instructions Guide, 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview) | As-filed definition of every data field, valid values, and the validity/quality edits. One guide per collection year (replace the year in the URL) |
| [12 CFR part 1003 (Regulation C), eCFR](https://www.ecfr.gov/current/title-12/chapter-X/part-1003) | The rule: definitions (1003.2), exclusions and partial exemptions (1003.3), data points (1003.4), reporting and disclosure (1003.5), official interpretations |
| [Regulation C, CFPB interactive edition](https://www.consumerfinance.gov/rules-policy/regulations/1003/) | Same text with the official interpretations inline |
| [Regulation C final rules list](https://www.consumerfinance.gov/policy-compliance/rulemaking/final-rules/regulation-c-home-mortgage-disclosure-act/) | Chronology of the rule changes, including the threshold changes |
| [Disclosure of Loan-Level HMDA Data, 84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm) | CFPB policy guidance defining which fields are removed or modified in the public file |
| [Derived Fields Categorization 2018 Onward](https://github.com/cfpb/hmda-platform/wiki/Derived-Fields-Categorization-2018-Onward) | Decision rules for derived ethnicity, race, sex and the conforming loan limit flag |
| [Static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq) | Snapshot, One Year and Three Year capture times; which product the Data Browser uses |
| [Filing FAQ](https://ffiec.cfpb.gov/documentation/faq/filing-faq) | Deadlines, late filing, resubmission, quarterly filing |
| [Institution identifiers FAQ](https://ffiec.cfpb.gov/documentation/faq/identifiers-faq) | LEI as filer key, the 2017 respondent-id to LEI table |
| [HMDA change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md) | Dated releases and corrections of the published datasets (rendered at <https://ffiec.cfpb.gov/updates-notes>) |
| [CFPB summary of 2022 data on mortgage lending](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/) | Record breakdown, partial exemption counts, geography vintage and comparability caveats |
| [Beginner's guide to accessing and using HMDA data](https://files.consumerfinance.gov/f/documents/cfpb_beginners-guide-accessing-using-hmda-data_guide_2022-06.pdf) | CFPB introduction for analysts: who reports, how to filter records |
| [cfpb/hmda-census](https://github.com/cfpb/hmda-census) | How census tract and MSA/MD data are prepared and appended to the LAR |
| [Philadelphia Fed HMDA Lender File](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/home-mortgage-disclosure-act-lender-file) | LEI-keyed filer reference data (RSSD, parent, institution type), the practical successor to the discontinued Reporter Panel |
| [GLEIF: LEI code structure](https://www.gleif.org/en/about-lei/iso-17442-the-lei-code-structure) | Anatomy of the 20-character LEI |
