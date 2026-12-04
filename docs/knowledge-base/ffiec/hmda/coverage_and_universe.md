# HMDA coverage and universe

Which institutions and transactions end up in `duckdata.raw.ffiec.hmda.lar`, what one record represents, how the rules changed over 2018-2025, and how the two captures in the lake differ. Summary and index: [README](README.md). Rule links go to the CFPB's interactive edition of [12 CFR part 1003](https://www.consumerfinance.gov/rules-policy/regulations/1003/).

## What a record is

A LAR record is one covered-loan application, origination or purchase on which the institution took final action during the calendar year ([12 CFR 1003.4(a)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)). `action_taken` gives the kind:

| `action_taken` | Kind | Reported by |
|---|---|---|
| 1 | Originated loan | The institution that made the credit decision |
| 2-5 | Application that did not become a loan (approved not accepted, denied, withdrawn, closed incomplete) | The institution that received it |
| 6 | Purchased loan | The purchaser. The same loan may also appear as an origination by its originator, in the same or an earlier year |
| 7-8 | Preapproval request that was denied, or approved but not accepted | Institutions with a preapproval program; home purchase only |

Consequences:

- The year is the year of final action, not of application. The exact dates are removed from the public file.
- A loan sold between two HMDA filers appears twice (codes 1 and 6) with no shared key.
- One borrower applying to three lenders is three records.
- A covered loan is a closed-end mortgage loan or an open-end line of credit secured by a lien on a dwelling ([1003.2(d), (e), (o)](https://www.consumerfinance.gov/rules-policy/regulations/1003/2/)); a dwelling is any residential structure, including condominium and cooperative units, manufactured homes and multifamily buildings ([1003.2(f)](https://www.consumerfinance.gov/rules-policy/regulations/1003/2/)). The test is the dwelling lien, not the loan purpose; `reverse_mortgage`, `open_end_line_of_credit` and `business_or_commercial_purpose` flag the subtypes.

## Excluded transactions

[12 CFR 1003.3(c)](https://www.consumerfinance.gov/rules-policy/regulations/1003/3/) lists 13 exclusions. Those that shape the data:

- Temporary financing (bridge and construction-only loans), loans on unimproved land, agricultural loans, and business-purpose loans that are not a home purchase, home improvement or refinancing are absent.
- Loans acquired in a merger and purchases of pools, partial interests or servicing rights are not reported as purchases.
- A filer below the closed-end or the open-end volume threshold omits that product, so a filer can report only its closed-end loans or only its open-end lines.

## Which institutions report

[12 CFR 1003.2(g)](https://www.consumerfinance.gov/rules-policy/regulations/1003/2/):

- Depository institutions (banks, savings associations, credit unions): assets above a threshold the CFPB adjusts annually ($59 million for 2026 data collection, comment 2(g)-2), a home or branch office in an MSA, at least one first-lien home purchase loan or refinancing on a 1-4 unit dwelling in the prior year, and a federal nexus (insured, regulated, or loans federally backed or intended for sale to Fannie Mae or Freddie Mac).
- Nondepository for-profit mortgage lenders: a home or branch office in an MSA, where taking 5 or more applications, originations or purchases in an MSA in the prior year counts as a branch.
- Both: at least 25 closed-end mortgage loans, or at least 200 open-end lines of credit, in each of the two preceding calendar years ([history](#threshold-history)).

Effects on the data:

- Lenders with no office or lending in any MSA do not report, so rural lending is under-covered: about 80% of mortgage activity in remote nonmetropolitan counties (Minneapolis Fed, 2015 data) versus about 92% of originations nationally (CFPB, 2017 data), both as cited by the [Philadelphia Fed](https://www.philadelphiafed.org/surveys-and-data/community-development-data/home-mortgage-explorer-data-source). Both estimates predate the 2018 rule.
- The filer count moves with the thresholds as much as with the market. Snapshot filers per year: [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#sizes-and-row-counts).
- TS `agency_code` is a coarse filer-type proxy (bank, credit union, nonbank): codes in the [TS dictionary](hmda_ts_data_dictionary.md).

## Threshold history

From the CFPB's [list of Regulation C final rules](https://www.consumerfinance.gov/policy-compliance/rulemaking/final-rules/regulation-c-home-mortgage-disclosure-act/) and the [2020 threshold rule](https://www.federalregister.gov/documents/2020/05/12/2020-08409/home-mortgage-disclosure-regulation-c):

| Effective | Closed-end threshold (loans in each of 2 prior years) | Open-end threshold |
|---|---|---|
| 2018-01-01 (2015 rule) | 25 | 100 under the 2015 rule, but temporarily 500 for 2018-2019 under the September 2017 rule |
| 2020-01-01 (October 2019 rule) | 25 | Temporary 500 extended through 2021 |
| 2020-07-01 (April 2020 rule) | 100 | 500 (temporary) |
| 2022-01-01 | 100 | 200 (permanent) |
| After September 2022 | 25 again: the U.S. District Court for D.C. vacated the 100 threshold in *NCRC v. CFPB* ([ABA Banking Journal](https://bankingjournal.aba.com/2022/10/court-overturns-hmda-reporting-threshold-for-small-entities/)); a December 2022 technical amendment restored the regulation text | 200 (upheld) |

Reading the data:

- 2020 and 2021 show about 1,000 fewer filers than 2019, and 2023 about 650 more than 2022 (observed). That is consistent with the 100 threshold applying to 2020-2022 data and 25 again from 2023 data; the first data year affected by the vacatur is unverified.
- Open-end lines of credit were reported at the 500 threshold for 2018-2021 and at 200 from 2022. Do not compare `open_end_line_of_credit = '1'` volumes across the 2021/2022 boundary; the CFPB excludes open-end lines from its multi-year comparisons for this reason ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).

## Partial exemption (`Exempt`, `1111`)

Applicable from 2018 data; [12 CFR 1003.3(d)](https://www.consumerfinance.gov/rules-policy/regulations/1003/3/#d-partial-exemptions).

| Aspect | Rule |
|---|---|
| Who | Insured depository institutions and insured credit unions only. Nondepository lenders are not eligible |
| Threshold | Fewer than 500 closed-end mortgage loans in each of the two preceding calendar years; separately, fewer than 500 open-end lines of credit |
| Disqualification | A CRA rating of "needs to improve" at each of the two most recent examinations, or "substantial noncompliance" at the most recent one (1003.3(d)(6)) |
| What may be omitted | 26 data points (pricing, fees, terms, underwriting, property value, channel and product flags). Column lists: [Non-value tokens](public_file_modifications_and_sentinels.md#non-value-tokens) |
| Choice | Per data point: an eligible filer may still report any of them (1003.3(d)(4)) |
| In the file | Free-value columns read `Exempt`; coded columns read `1111` |

State, county, census tract, loan amount, action taken, loan type and purpose, lien status, occupancy, income, and applicant race, ethnicity, sex and age are never exempt.

Scale: in 2022, 1,406 of 4,460 reporters used at least one partial exemption, on about 300,000 records ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)). Because the exempt rows come only from low-volume banks and credit unions, pricing and underwriting statistics computed on non-exempt rows under-represent those lenders. When `open_end_line_of_credit` or `reverse_mortgage` is `1111` the loan's product type is unknown.

## Captures: snapshot and dynamic

The CFPB publishes four national captures of the same filings ([static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq)); the lake holds the first and the last. Filing deadlines, capture dates and the resubmission window: [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#update-frequency-and-revisions).

| Product | State of the filings it holds | In the lake |
|---|---|---|
| Snapshot | Fixed date "typically one month after" the March 1 deadline. Excludes later resubmissions and late filers | Yes (`hmda.snapshot_<Y>_*`) |
| One Year | At least 12 months after the deadline | No |
| Three Year | At least 34 months after the deadline; "the final dataset published for any given collection year" | No |
| Dynamic | Rebuilt weekly while the year is open for resubmission (until December 31 of Y+3), then left as last built | Yes (`hmda.dynamic_<Y>_*`) |

- Dynamic has slightly more records and filers than the snapshot of the same year, because it includes late filers and corrections. Per-year counts of both: [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#sizes-and-row-counts).
- For a closed year the dynamic file should approximate the Three Year dataset; equality is unverified.
- The CFPB's published summaries are computed from the snapshot ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)). The CFPB Data Browser uses the latest static product for each year (FAQ), so its counts match neither lake product exactly for years that have a One Year or Three Year dataset.
- A snapshot is not revised by design but can be regenerated in place to fix a processing error ([announced corrections](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#quirks)).
- The Modified LAR (per institution), the aggregate and disclosure reports and the pre-2018 files are other publications of the same filings and are not loaded ([Not collected](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#not-collected)).
