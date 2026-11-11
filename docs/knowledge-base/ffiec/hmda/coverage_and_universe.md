# HMDA coverage and universe

Which institutions and transactions end up in `lake.raw.ffiec.hmda.lar`, what one record represents, how the rules changed over 2018-2025, and how the two captures in the lake differ. Summary and index: [README](README.md).

Regulation C text below was checked on 2026-11-09 against the eCFR edition of [12 CFR part 1003](https://www.ecfr.gov/current/title-12/chapter-X/part-1003); the section links go to the CFPB's interactive edition of the same text.

## What a record is

A LAR record is one covered-loan application, origination or purchase on which the institution took final action during the calendar year ([12 CFR 1003.4(a)](https://www.consumerfinance.gov/rules-policy/regulations/1003/4/)). `action_taken` gives the kind:

| `action_taken` | Kind | Reported by |
|---|---|---|
| 1 | Originated loan | The institution that made the credit decision |
| 2-5 | Application that did not become a loan (approved not accepted, denied, withdrawn, closed incomplete) | The institution that received it |
| 6 | Purchased loan | The purchaser. The same loan may also appear as an origination by its originator, in the same or an earlier year |
| 7-8 | Preapproval request that was denied, or approved but not accepted | Institutions with a preapproval program; home purchase only |

Consequences:

- The year is the year of final action, not of application. The exact application and action dates are removed from the public file.
- A loan sold between two HMDA filers appears twice (codes 1 and 6) with no shared key.
- One borrower applying to three lenders is three records.
- A covered loan is a closed-end mortgage loan or an open-end line of credit that is secured by a lien on a dwelling and is not an excluded transaction ([12 CFR 1003.2(d), (e), (o)](https://www.consumerfinance.gov/rules-policy/regulations/1003/2/)). A dwelling is any residential structure, attached to real property or not, including condominium and cooperative units, manufactured homes and multifamily buildings ([1003.2(f)](https://www.consumerfinance.gov/rules-policy/regulations/1003/2/)). Since the 2018 rule the test is the dwelling lien, not the loan purpose; `reverse_mortgage`, `open_end_line_of_credit` and `business_or_commercial_purpose` flag the subtypes.

## Excluded transactions

[12 CFR 1003.3(c)](https://www.consumerfinance.gov/rules-policy/regulations/1003/3/) excludes:

| # | Exclusion |
|---|---|
| 1 | Loans originated or purchased in a fiduciary capacity |
| 2 | Loans secured by a lien on unimproved land |
| 3 | Temporary financing (e.g. bridge and construction-only loans) |
| 4 | Purchase of an interest in a pool of loans |
| 5 | Purchase solely of servicing rights |
| 6 | Loans acquired in a merger, acquisition or branch acquisition |
| 7 | Loans or applications under $500 |
| 8 | Purchase of a partial interest in a loan |
| 9 | Loans used primarily for agricultural purposes |
| 10 | Loans primarily for a business or commercial purpose, unless they are a home purchase loan, home improvement loan or refinancing |
| 11 | Closed-end loans, if the institution originated fewer than 25 in either of the two preceding years |
| 12 | Open-end lines of credit, if the institution originated fewer than 200 in either of the two preceding years |
| 13 | New-funds transactions consolidated in a New York consolidation, extension and modification agreement (CEMA) in the same year |

Items 11 and 12 mean a filer can report only its closed-end loans or only its open-end lines.

## Which institutions report

[12 CFR 1003.2(g)](https://www.consumerfinance.gov/rules-policy/regulations/1003/2/), current text:

| Test | Depository (bank, savings association, credit union) | Nondepository (for-profit mortgage lender) |
|---|---|---|
| Size | Assets on the preceding December 31 above a threshold the CFPB adjusts annually for inflation ($59 million for 2026 data collection, comment 2(g)-2) | None |
| Location | Home or branch office in an MSA on the preceding December 31 | Home or branch office in an MSA on the preceding December 31 (a lender is deemed to have a branch in an MSA where it took 5 or more applications, originations or purchases in the prior year) |
| Activity | Originated at least one first-lien home purchase loan or refinancing on a 1-4 unit dwelling in the prior year | n/a |
| Federal nexus | Federally insured or regulated, or the loan was federally insured/guaranteed or intended for sale to Fannie Mae or Freddie Mac | n/a |
| Volume | At least 25 closed-end mortgage loans, or at least 200 open-end lines of credit, in each of the two preceding calendar years | Same |

Effects on the data:

- Lenders with no office or lending in any MSA do not report, so rural lending is under-covered: about 80% of mortgage activity in remote nonmetropolitan counties (Minneapolis Fed, 2015 data) versus about 92% of originations nationally (CFPB, 2017 data), both as cited by the [Philadelphia Fed](https://www.philadelphiafed.org/surveys-and-data/community-development-data/home-mortgage-explorer-data-source).
- The filer count moves with the thresholds as much as with the market. Observed TS filers in the snapshot: 5,683 (2018), 5,508 (2019), 4,475 (2020), 4,333 (2021), 4,460 (2022), 5,113 (2023), 4,908 (2024), 4,782 (2025).
- TS `agency_code` is the filer's supervising federal agency and a coarse type proxy: 1 OCC, 2 Federal Reserve, 3 FDIC (banks and thrifts), 5 NCUA (credit unions), 7 HUD (nondepository mortgage companies), 9 CFPB (large institutions and their affiliates).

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

- 2020 and 2021 show about 1,000 fewer filers than 2019, and 2023 about 650 more than 2022 (observed, table above). That pattern is consistent with the 100 threshold applying to 2020-2022 data and 25 again from 2023 data; the exact first data year affected by the vacatur is unverified.
- Open-end lines of credit were reported at the 500 threshold for 2018-2021 and at 200 from 2022. Do not compare `open_end_line_of_credit = '1'` volumes across the 2021/2022 boundary. The CFPB's 2022 summary excludes open-end lines from its multi-year comparisons for this reason ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)).

## Partial exemption (`Exempt`, `1111`)

Created by the Economic Growth, Regulatory Relief, and Consumer Protection Act of 2018 and applicable from 2018 data; codified at [12 CFR 1003.3(d)](https://www.consumerfinance.gov/rules-policy/regulations/1003/3/#d-partial-exemptions).

| Aspect | Rule |
|---|---|
| Who | Insured depository institutions and insured credit unions only. Nondepository lenders are not eligible |
| Closed-end | Eligible if the institution originated fewer than 500 closed-end mortgage loans in each of the two preceding calendar years |
| Open-end | Eligible, separately, if it originated fewer than 500 open-end lines of credit in each of the two preceding years |
| Disqualification | A CRA rating of "needs to improve" at each of the two most recent examinations, or "substantial noncompliance" at the most recent one (1003.3(d)(6)) |
| What may be omitted | The "optional data": 1003.4(a)(1)(i) (universal loan identifier), (a)(9)(i) (property address), (a)(12) (rate spread), (a)(15)-(30) and (a)(32)-(38) (credit score, denial reasons, loan costs and fees, interest rate, prepayment penalty, DTI, CLTV, loan term, introductory rate period, non-amortizing features, property value, manufactured home details, multifamily affordable units, application channel, NMLS id, AUS, reverse mortgage, open-end and business-purpose flags) |
| Choice | Per data point: an eligible filer may still report any of them, but then must report everything that paragraph requires (1003.3(d)(4)) |
| In the file | Free-value columns read `Exempt`; coded columns read `1111`. Column lists: [public_file_modifications_and_sentinels.md](public_file_modifications_and_sentinels.md#non-value-tokens) |

State, county, census tract, loan amount, action taken, loan type and purpose, lien status, occupancy, income, and applicant race, ethnicity, sex and age are never exempt.

Scale: in 2022, 1,406 of 4,460 reporters used at least one of the 26 partial exemptions, on about 300,000 records ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)). Because the exempt rows come only from low-volume banks and credit unions, pricing and underwriting statistics computed on non-exempt rows under-represent those lenders. When `open_end_line_of_credit` or `reverse_mortgage` is `1111` the loan's product type is unknown.

## Filing calendar

| Step | Rule |
|---|---|
| Annual filing | LAR for calendar year Y due by March 1 of Y+1 ([12 CFR 1003.5(a)(1)(i)](https://www.consumerfinance.gov/rules-policy/regulations/1003/5/)); when March 1 falls on a weekend the platform's timely deadline is the following Monday (2024 data: 2025-03-03; 2025 data: 2026-03-02, per `timedGuards` in [`prod-config.json`](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/common/constants/prod-config.json)) |
| Quarterly filing | Institutions that reported at least 60,000 covered loans and applications (excluding purchases) for the preceding year also file Q1-Q3 within 60 days of each quarter end (1003.5(a)(1)(ii), in effect from 2020). Quarterly data are not published; the annual LAR covers the full year |
| Late filing and resubmission | The platform keeps accepting late filings and corrected resubmissions after the deadline, until December 31 of Y+3 (same `timedGuards`). A resubmission replaces the filer's whole LAR ([filing FAQ](https://ffiec.cfpb.gov/documentation/faq/filing-faq)) |

## Captures: snapshot and dynamic

The CFPB publishes four national captures of the same filings ([static dataset FAQ](https://ffiec.cfpb.gov/documentation/faq/static-dataset-faq)); the lake holds the first and the last.

| Product | State of the filings it holds | In the lake |
|---|---|---|
| Snapshot | Fixed date "typically one month after" the timely deadline. Excludes later resubmissions and late filers | Yes (`hmda.snapshot_<Y>_*`) |
| One Year | At least 12 months after the deadline | No |
| Three Year | At least 34 months after the deadline; "the final dataset published for any given collection year" | No |
| Dynamic | Rebuilt weekly from the platform while the year is open for resubmission, then left as last built | Yes (`hmda.dynamic_<Y>_*`) |

- Dynamic has slightly more records and filers than the snapshot of the same year (2018, from the two TS files: `sum(lar_count)` 15,139,059 vs 15,120,213; 5,735 vs 5,683 filers; observed), because it includes late filers and reflects corrections.
- For a closed year (Y+3 passed) the dynamic file should approximate the Three Year dataset; equality is unverified.
- The CFPB's published summaries are computed from the snapshot and state that later data may differ ([CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/)). The CFPB Data Browser uses the latest static product for each year (FAQ), so its counts match neither lake product exactly for years that have a One Year or Three Year dataset.
- A snapshot can still be regenerated in place to fix a processing error: `conforming_loan_limit` in the 2024 snapshot and dynamic files was corrected on 2025-08-14 ([change log](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md)).
- Capture dates per year and how the lake detects a changed file: [sourcing file](../../../sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md#update-frequency-and-revisions).
