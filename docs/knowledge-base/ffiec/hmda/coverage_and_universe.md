# HMDA coverage and universe

Which institutions and transactions end up in `duckdata.raw.ffiec.hmda.lar`, what one record represents, how the rules changed over 2018-2025, and how the two captures in the lake differ. Summary and index: [README](README.md). Rule links go to the CFPB's interactive edition of [12 CFR part 1003](https://www.consumerfinance.gov/rules-policy/regulations/1003/).

## What a record is

A LAR record is one covered-loan application, origination or purchase on which the institution took final action during the calendar year ([12 CFR 1003.4(a)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)). `action_taken` gives the kind:

| `action_taken` | Kind | Reported by |
|---|---|---|
| 1 | Originated loan | The institution that made the credit decision |
| 2-5 | Application that did not become a loan (approved not accepted, denied, withdrawn, closed incomplete) | The institution that received it |
| 6 | Purchased loan | The purchaser. The same loan may also appear as an origination by its originator, in the same or an earlier year |
| 7-8 | Preapproval request that was denied, or approved but not accepted | Institutions with a preapproval program; home purchase only. A preapproval that becomes a loan is an origination (1) with `preapproval` = 1, not a 7 or 8 |

Consequences:

- The year is the year of final action, not of application. The exact dates are removed from the public file.
- Only one institution reports each origination, the one that made the credit decision before closing ([comment 4(a)-2](https://www.consumerfinance.gov/rules-policy/regulations/1003/interp-4/)), so originations are not double counted. A loan sold between two HMDA filers appears twice (codes 1 and 6) with no shared key; a non-originated application can also be reported by more than one institution.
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

- Lenders with no office or lending in any MSA do not report, so rural lending is under-covered: about 80% of mortgage activity in remote nonmetropolitan counties (Minneapolis Fed, 2015 data) versus about 92% of originations nationally (CFPB, 2017 data), both as cited by the [Philadelphia Fed](https://www.philadelphiafed.org/surveys-and-data/community-development-data/home-mortgage-explorer-data-source). Both estimates predate the 2018 rule. A later CFPB estimate: 93-97% of first-lien closed-end originations in 2015-2019 and about 80% of home-equity lines from 2018 ([CFPB voluntary review, 2023](https://files.consumerfinance.gov/f/documents/cfpb_hmda-voluntary-review_2023-03.pdf)). No rural estimate for 2018+ data was found.
- The filer count moves with the thresholds as much as with the market. Snapshot filers per year: [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#sizes-and-row-counts).
- TS `agency_code` is the filer's supervisor, not its type. Code 7 (HUD) holds the nondepository mortgage companies and code 5 (NCUA) credit unions, but code 9 (CFPB) mixes the largest banks and credit unions with some nonbanks, so 7 + 9 is not "nonbank" (observed; codes in the [TS dictionary](hmda_ts_data_dictionary.md)). A depository or nonbank flag needs the Philadelphia Fed Lender File ([relationships_and_crosswalks.md](relationships_and_crosswalks.md#filer-reference-data)).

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

- 2020 and 2021 show about 1,000 fewer filers than 2019, and 2023 about 650 more than 2022 (observed). The 100 threshold applied in effect to 2020-2022 data and 25 again from 2023 data: the 2020 rule relieved newly excluded institutions of reporting any 2020 data, and after the vacatur the agencies said they would not act against institutions with 25-99 loans for 2020, 2021 or 2022 data ([Getting It Right, 2024](https://www.federalreserve.gov/supervisionreg/caletters/CA%2024-3%20attachment.pdf); [CFPB, December 2022](https://www.consumerfinance.gov/about-us/blog/changes-to-hmda-closed-end-loan-reporting-threshold); [FDIC FIL-6-2023](https://www.fdic.gov/news/financial-institution-letters/2023/fil23006.html)). Filers in that band could still report voluntarily: 594 (2020), 512 (2021) and 818 (2022) did, against 1,633 in 2019 and 1,711 in 2023 (observed).
- The volume tests look at each of the two preceding years and a filer below a threshold may report voluntarily, so presence in the file does not show that reporting was required ([limitations.md](limitations.md#coverage-and-thresholds-by-year), with the asset thresholds by year).
- Open-end lines of credit were reported at the 500 threshold for 2018-2021 and at 200 from 2022. Do not compare `open_end_line_of_credit = '1'` volumes across the 2021/2022 boundary; the CFPB excludes open-end lines from its multi-year comparisons for this reason ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).

## Partial exemption (`Exempt`, `1111`)

Applicable from 2018 data; [12 CFR 1003.3(d)](https://www.consumerfinance.gov/rules-policy/regulations/1003/3/#d-partial-exemptions).

| Aspect | Rule |
|---|---|
| Who | Insured depository institutions and insured credit unions only. Nondepository lenders are not eligible |
| Threshold | Fewer than 500 closed-end mortgage loans in each of the two preceding calendar years; separately, fewer than 500 open-end lines of credit |
| Disqualification | For an insured depository institution (not a credit union): a CRA rating of "needs to improve" at each of the two most recent examinations, or "substantial noncompliance" at the most recent one (1003.3(d)(6)) |
| What may be omitted | 26 data points (pricing, fees, terms, underwriting, property value, channel and product flags). Column lists: [Non-value tokens](public_file_modifications_and_sentinels.md#non-value-tokens) |
| Choice | Per data point: an eligible filer may still report any of them, and must then report every field of that data point (1003.3(d)(4)). The token counts therefore differ by column (245,570 rows for `denial_reason_1` to 289,301 for `aus_1` in the 2024 snapshot, 284,611 the fewest elsewhere; observed) |
| In the file | Free-value columns read `Exempt`; coded columns read `1111`. A partially exempt filer may write `NA` instead where the field also does not apply (comment 3(d)(4)-3). `1111` is also a legitimate number in `income`, the fee columns and the `tract_*` columns |
| Enforcement | Eligibility is checked only by confirm-only edits (Q646, Q647), and only from 2019 data ([FIG 2024](https://files.ffiec.cfpb.gov/documentation/2024-hmda-fig.pdf)). A few nondepository filers carry exempt tokens (observed) |

State, county, census tract, loan amount, action taken, loan type and purpose, lien status, occupancy, construction method, total units, HOEPA status, purchaser type, preapproval, income, and applicant race, ethnicity, sex and age are never exempt.

Scale: in 2022, 1,406 of 4,460 reporters used at least one partial exemption, on about 300,000 records ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)). Other years: 2,263 (2018), 2,494 (2019), 1,637 (2020), 1,365 (2021), 2,054 (2023); in 2018-2019 that was 40-45% of reporters but about 5% of loans ([GAO-21-350](https://www.gao.gov/assets/gao-21-350.pdf)). Because the exempt rows come only from low-volume banks and credit unions, pricing and underwriting statistics computed on non-exempt rows under-represent those lenders. When `open_end_line_of_credit` or `reverse_mortgage` is `1111` the loan's product type is unknown.

## Captures: snapshot and dynamic

The CFPB publishes four national captures of the same filings ([static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq)); the lake holds the first and the last. Filing deadlines, capture dates and the resubmission window: [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#update-frequency-and-revisions).

| Product | State of the filings it holds | In the lake |
|---|---|---|
| Snapshot | Fixed date "typically one month after" the March 1 deadline; in fact two to three months after, and five for 2018 data ([freeze dates](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/data-publication/constants/snapshot-dataset.jsx)). Excludes later resubmissions and late filers | Yes (`hmda.snapshot_<Y>_*`) |
| One Year | At least 12 months after the deadline | No |
| Three Year | At least 34 months after the deadline; "the final dataset published for any given collection year" | No |
| Dynamic | Rebuilt weekly while the year is open for resubmission (until December 31 of Y+3), then left as last built | Yes (`hmda.dynamic_<Y>_*`) |

- Dynamic has slightly more records and filers than the snapshot of the same year, because it includes late filers and corrections. Per-year counts of both: [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#sizes-and-row-counts). Neither filer set contains the other: a few snapshot filers are absent from the dynamic file (2 in 2018, 1 in 2023; observed). A resubmission replaces the filer's whole LAR, so the two products can only be compared by `lei`, never row by row.
- The dynamic files of 2018 and 2019 hold placeholder rows (empty `lei`, `action_taken = '-1'`; 1,961 and 21 rows) and one credit union's filing twice under two LEIs; the dynamic file of 2021 holds a test filer. None of these is in the snapshots ([limitations.md](limitations.md#snapshot-and-dynamic)).
- For a closed year the dynamic file should approximate the Three Year dataset; equality is unverified.
- The CFPB's published summaries are computed from the snapshot ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)). The CFPB Data Browser uses the latest static product for each year (FAQ): Three Year for 2018-2022, One Year for 2023-2024, Snapshot for 2025. Its counts therefore match neither lake product exactly for 2018-2024.
- A snapshot is not revised by design but can be regenerated in place to fix a processing error ([announced corrections](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#quirks)).
- The Modified LAR (per institution), the aggregate and disclosure reports and the pre-2018 files are other publications of the same filings and are not loaded ([Not collected](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#not-collected)).
