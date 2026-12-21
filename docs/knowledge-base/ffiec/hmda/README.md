# HMDA: Home Mortgage Disclosure Act public LAR and Transmittal Sheet, 2018+ (knowledge base)

What the HMDA rows in the lake mean. How the files are fetched, their wire format and their release schedule are in the [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md). Field definitions and code lists are in the data dictionaries listed under [Files](#files-in-this-directory): two for the raw tables, one for the clean tables. "Observed" means seen in the files or the lake (first on 2026-11-09); "unverified" means it could not be checked.

## What the dataset contains

| Aspect | Value |
|---|---|
| Producer | Covered lenders file under Regulation C ([12 CFR part 1003](https://www.ecfr.gov/current/title-12/chapter-X/part-1003)); the CFPB publishes the data on behalf of the FFIEC ([CFPB HMDA page](https://www.consumerfinance.gov/data-research/hmda/)) |
| Tables | `duckdata.raw.ffiec.hmda.lar`: the public Loan/Application Register (99 source columns). `duckdata.raw.ffiec.hmda.ts`: the public Transmittal Sheet (10 source columns). Clean tables, typed and labelled: the eight tables of `duckdata.data.ffiec.hmda`, six joined on `loan_id` (`loans`, `applicants`, `underwriting`, `repayment_terms`, `origination_fees`, `subject_properties`) and two at their own grain (`census_tracts` on (`activity_year`, `census_tract`), `filers` on (`activity_year`, `lei`)), built from the snapshot files of 2018-2025 (137,678,531 records; [hmda_clean_data_dictionary.md](hmda_clean_data_dictionary.md), [clean_tables.md](clean_tables.md)); in raw every column but `activity_year` and `lar_count` is text. The published catalog attaches as `duckdata` (`duckdata.raw.ffiec.hmda.lar`) |
| Unit of observation, LAR | One record of a covered-loan application, origination, purchased loan or preapproval request on which the filer took final action in the year. A record is not a loan: `action_taken` says which kind it is |
| Unit of observation, TS | One filing institution per year and product |
| Universe | Closed-end mortgage loans and open-end lines of credit secured by a dwelling, reported by institutions that meet the Regulation C coverage tests. Not a census of mortgage lending ([coverage_and_universe.md](coverage_and_universe.md)) |
| Reference period | Calendar year `activity_year` = the year of final action. Filed by March 1 of the following year |
| Time span | 2018-2025 (the 2018+ schema). 2017 and earlier use a different schema and filer key and are not in the lake |
| Size | 11.5 million (2023) to 26.1 million (2021) LAR records and about 4,300 to 5,700 filers per year in the snapshot ([per-year table](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#sizes-and-row-counts)) |
| Geography | Property location: state, county (5-digit FIPS), census tract (11-digit GEOID), and a CFPB-derived MSA/Metropolitan Division code. 50 states, DC, PR and territories. The filer's own address is in the TS only |
| Classifications | HMDA-specific code lists only. No industry (NAICS) or occupation (SOC) classification |
| Products in the lake | `snapshot` and `dynamic`, two captures of the same filings, both loaded for 2018-2025 (observed 2026-12-03) and separated only by `filename` ([Captures](coverage_and_universe.md#captures-snapshot-and-dynamic)) |

## Identifiers

- **`lei` + `activity_year`** identify the filer-year. Filer attributes beyond the TS (RSSD id, parent, assets) are not in the lake ([relationships_and_crosswalks.md](relationships_and_crosswalks.md#filer-reference-data)).
- **There is no loan or application identifier** ([84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm)). The LAR has no primary key: records cannot be followed across years, matched between an originator and a purchaser, or matched between the snapshot and dynamic products. The clean tables' `loan_id` is the raw row's id in the lake, not a loan number: it joins the clean tables to each other and to the raw row, and changes when raw is loaded again ([The loan key](clean_tables.md#the-loan-key)).
- **`filename`** (`hmda.<snapshot|dynamic>_<year>_<lar|ts>`) is the partition and the product selector. Every query must fix it, otherwise each filing is counted twice.
- **LAR to TS**: join on (`activity_year`, `upper(lei)`) within the same product: the 2018 and 2020 snapshot TS hold some LEIs in lowercase ([recipe](relationships_and_crosswalks.md#lar-to-ts)).

## Querying

In the clean tables (snapshot filings only) codes are labels, numbers are typed and each exemptable number has a `_status` that keeps "not applicable" and "exempt" apart. Fix `activity_year`, filter `action_taken`, and join on `loan_id` ([Using the tables](clean_tables.md#using-the-tables); every column: [hmda_clean_data_dictionary.md](hmda_clean_data_dictionary.md)):

```sql
select l.loan_type, l.lien_status,
       count(*) filter (where l.action_taken = 'originated') as originations,
       count(*) filter (where l.action_taken = 'denied') / count(*) as denial_rate,
       median(t.interest_rate) filter (where l.action_taken = 'originated') as median_rate
from duckdata.data.ffiec.hmda.loans l
join duckdata.data.ffiec.hmda.repayment_terms t using (activity_year, loan_id)
where l.activity_year = 2025
  and l.action_taken in ('originated', 'approved_not_accepted', 'denied', 'withdrawn', 'closed_incomplete')
group by all;
```

The same from raw, which also holds the dynamic product and the columns the clean tables leave out: fix `filename`, filter `action_taken`, and `try_cast` numeric text (non-values such as `NA` and `Exempt` then become null, which merges "not applicable" with "exempt"). The 2018 and 2019 dynamic files also hold placeholder rows with an empty `lei` and `action_taken = '-1'`; the filter on `action_taken` removes them ([limitations.md](limitations.md#data-quality-and-edits)). A raw partition keeps every upload of its file fetched, so the query also keeps only its current upload ([how](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#lineage-columns)). Both queries return the same eight rows (run 2026-12-09: 3,766,901 conventional first-lien originations at a median rate of 6.625, 15.1% of such applications denied):

```sql
select derived_loan_product_type,
       count(*) filter (where action_taken = '1') as originations,
       count(*) filter (where action_taken = '3') / count(*) as denial_rate,
       median(try_cast(interest_rate as double)) filter (where action_taken = '1') as median_rate
from duckdata.raw.ffiec.hmda.lar
where filename = 'hmda.snapshot_2025_lar'
  and action_taken in ('1', '2', '3', '4', '5')
  and dd_sourced_at = (
      select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
      from (select dd_sourced_at, max(dd_as_at_date) as dd_as_at_date
            from duckdata.raw.ffiec.hmda.lar where filename = 'hmda.snapshot_2025_lar' group by all))
group by all;
```

## Coverage

Institutions above the Regulation C asset, location and loan-volume tests report; the volume thresholds changed several times between 2018 and 2023, so the filer population is not constant. The CFPB estimates that HMDA covered 93-97% of first-lien closed-end originations in 2015-2019 and about 80% of home-equity lines from 2018 ([CFPB voluntary review, 2023](https://files.consumerfinance.gov/f/documents/cfpb_hmda-voluntary-review_2023-03.pdf)); coverage is lower in rural areas. Details, citations and the threshold table: [coverage_and_universe.md](coverage_and_universe.md).

## Measures and how to count

The LAR has no pre-aggregated measures; every statistic is a count or a sum over records of one product and one `activity_year`.

| Quantity | Definition over `duckdata.raw.ffiec.hmda.lar` |
|---|---|
| Records | All rows |
| Originations | `action_taken = '1'` |
| Applications | `action_taken in ('1','2','3','4','5')`. Excludes purchased loans (6) and preapproval requests that did not become applications (7, 8) |
| Denial rate | `count(action_taken = '3') / count(action_taken in ('1','2','3','4','5'))`. Conventions differ on whether withdrawn (4) and incomplete (5) files stay in the denominator; state the choice. The CFPB's own rate leaves them out: denied / (denied + approved not accepted + originated) ([CFPB voluntary review, 2023](https://files.consumerfinance.gov/f/documents/cfpb_hmda-voluntary-review_2023-03.pdf)) |
| Purchased loans | `action_taken = '6'`. Purchases can duplicate originations reported by another filer in the same or an earlier year, so originations + purchases double counts loans |
| Dollar volume | `sum(loan_amount)` over the chosen records, cast to a number. Each term is the midpoint of a $10,000 interval, and the amount is a note amount, a credit limit, a principal limit, a purchased balance or a requested amount depending on the record ([limitations.md](limitations.md#unit-of-observation)) |

For scale, the CFPB's breakdown of the 2022 data: 16.1 million records = 14.3 million applications + 1.6 million purchased loans + about 201,000 preapproval requests; 8.4 million originations ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).

## Quirks that are not apparent from the data

- **Rows are records, not loans.** Filter on `action_taken` before counting ([What a record is](coverage_and_universe.md#what-a-record-is)).
- **Two products per year share each table** and differ by tens of thousands of rows. The snapshot is the stable, citable figure; the dynamic file is the most current ([Captures](coverage_and_universe.md#captures-snapshot-and-dynamic)).
- **The public file is deliberately coarsened.** Amounts are interval midpoints, age and DTI are text bins, dates and credit scores are removed ([public_file_modifications_and_sentinels.md](public_file_modifications_and_sentinels.md)).
- **"No value" is an in-band token, never a SQL null**, and the tokens (`NA`, `Exempt`, `1111`, `8888`, `9999`, `99999`, `0`, `-1`, empty string) mean different things ([Non-value tokens](public_file_modifications_and_sentinels.md#non-value-tokens)). An empty `discount_points` or `lender_credits` means zero.
- **`Exempt` is not random missingness.** Only small insured banks and credit unions may use it, so dropping those rows removes small community lenders selectively. It is chosen per data point, so a row can be exempt in one column and reported in another ([Partial exemption](coverage_and_universe.md#partial-exemption-exempt-1111)).
- **Tract, county and MSA/MD codes change vintage** (tracts at 2022, MSA/MD at 2019 and 2024, Connecticut counties at 2024), and the `tract_*` columns describe the census vintage, not the activity year ([geography_and_comparability.md](geography_and_comparability.md)).
- **The reporting population changes between years** with the volume thresholds, so changes in filer and record counts are partly regulatory ([Threshold history](coverage_and_universe.md#threshold-history)).
- **Values are not validated to plausible ranges.** Trim or winsorize before averaging ([Plausibility](public_file_modifications_and_sentinels.md#plausibility-is-not-enforced)).
- **Co-applicant presence has no single flag.** The "no co-applicant" codes of ethnicity, race, sex, age and credit score type disagree on 0.4% to 1.9% of rows a year, and the credit score code on 13-15% ([limitations.md](limitations.md#unit-of-observation)).
- **`derived_race`, `derived_ethnicity`, `derived_sex` describe the application, not a person**: they combine applicant and co-applicant ([derived_fields.md](derived_fields.md)).
- **HMDA alone does not establish discrimination.** The public file lacks credit scores and other underwriting inputs; the CFPB states that HMDA data "are generally not used alone to determine whether a lender is complying with fair lending laws" ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).

## Files in this directory

| File | Content |
|---|---|
| [hmda_lar_data_dictionary.md](hmda_lar_data_dictionary.md) | Every `lar` column: type, presence, codes, observed oddities |
| [hmda_ts_data_dictionary.md](hmda_ts_data_dictionary.md) | Every `ts` column |
| [hmda_clean_data_dictionary.md](hmda_clean_data_dictionary.md) | Every column of the eight `duckdata.data.ffiec.hmda` tables: type, presence with counts measured on the built tables, labels with their raw codes, traps |
| [coverage_and_universe.md](coverage_and_universe.md) | What a record is, who reports, thresholds, partial exemption, snapshot vs dynamic |
| [public_file_modifications_and_sentinels.md](public_file_modifications_and_sentinels.md) | What the public file removes or bins; every non-value token |
| [derived_fields.md](derived_fields.md) | Decision rules for the CFPB-derived columns |
| [geography_and_comparability.md](geography_and_comparability.md) | Tract, county and MSA/MD vintages; breaks over time |
| [relationships_and_crosswalks.md](relationships_and_crosswalks.md) | Joins to the TS, to external reference data and to the BLS datasets |
| [limitations.md](limitations.md) | Verified limits of the dataset as a whole, and for every raw column its non-value tokens, public-file modification, applicability, changes over 2018-2025, quality limits and what a cleaned table must do |
| [clean_tables.md](clean_tables.md) | How the `duckdata.data.ffiec.hmda` tables are derived (`dd-clean ffiec build`): the eight tables, the loan key, the snapshot-only rule, the rule deriving every column from raw, how to query them and what is left in raw |

## Relationship to other datasets

HMDA shares no industry or occupation classification with the BLS datasets in the lake; the only common keys are geography (county FIPS, CBSA code, state) and year, so any combination is an aggregate join by area and year. County-level joins to QCEW work; CBSA-code joins are fragile, and `income` is not a wage. Recipes and caveats: [relationships_and_crosswalks.md](relationships_and_crosswalks.md#bls-datasets-in-this-lake).

## References

| Document | What it covers |
|---|---|
| [Public LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields) | Description and allowed values of each public LAR field, including derived and appended fields |
| [Public LAR schema](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/public-lar-schema) | Order, documented type and maximum length of the 99 columns |
| [Public TS data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/ts-data-fields) | The 10 transmittal sheet fields, agency codes, `calendar_quarter` |
| [Filing Instructions Guide, 2025](https://ffiec.cfpb.gov/documentation/fig/2025/overview) | As-filed definition of every data field, valid values and edits. One guide per collection year (replace the year in the URL) |
| [Regulation C, 12 CFR part 1003](https://www.consumerfinance.gov/rules-policy/regulations/1003/) | The rule with official interpretations inline: definitions (1003.2), exclusions and partial exemptions (1003.3), data points (1003.4), reporting (1003.5). Also on [eCFR](https://www.ecfr.gov/current/title-12/chapter-X/part-1003) |
| [Regulation C final rules list](https://www.consumerfinance.gov/policy-compliance/rulemaking/final-rules/regulation-c-home-mortgage-disclosure-act/) | Chronology of the rule changes, including the threshold changes |
| [Disclosure of Loan-Level HMDA Data, 84 FR 649](https://www.govinfo.gov/content/pkg/FR-2019-01-31/html/2018-28404.htm) | CFPB policy guidance defining which fields are removed or modified in the public file |
| [Derived Fields Categorization 2018 Onward](https://github.com/cfpb/hmda-platform/wiki/Derived-Fields-Categorization-2018-Onward) | Decision rules for derived ethnicity, race, sex and the conforming loan limit flag |
| [Static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq) | Snapshot, One Year and Three Year capture times; which product the Data Browser uses |
| [HMDA change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md) | Dated releases and corrections of the published datasets |
| [CFPB summary of 2022 data on mortgage lending](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/) | Record breakdown, partial exemption counts, geography vintage and comparability caveats |
| [cfpb/hmda-census](https://github.com/cfpb/hmda-census) | How census tract and MSA/MD data are prepared and appended to the LAR |
| [cfpb/hmda-platform](https://github.com/cfpb/hmda-platform) | Source code of the filing and publication platform: the binning of the public file, the derived fields and the census lookup |
| [A Guide to HMDA Reporting: Getting It Right (2024)](https://www.federalreserve.gov/supervisionreg/caletters/CA%2024-3%20attachment.pdf) | FFIEC reporting guide: coverage tests, action taken rules, which data points are exempt |
| [Introducing New and Revised Data Points in HMDA (CFPB, 2019)](https://files.consumerfinance.gov/f/documents/cfpb_new-revised-data-points-in-hmda_report.pdf) | The CFPB's description and first analysis of each data point added in 2018 |
| [Philadelphia Fed HMDA Lender File methodology](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/hmda-lender-methodology) | Known defects of the published LAR and TS by year |
