# SFLP: Fannie Mae Single-Family Loan Performance

The monthly performance history of the fixed-rate, fully amortizing, full-documentation single-family mortgages Fannie Mae acquired from 2000 on: one row per loan per monthly reporting period, from the loan's first reporting month until it leaves the book (paid off, repurchased, sold short, foreclosed, or still active at the latest period). Origination attributes (rate, balance, term, LTV, DTI, credit scores, purpose, property, state, 3-digit ZIP) repeat on every row; performance fields (current balance, delinquency status, modification, zero-balance code and date, foreclosure costs and proceeds) change by month. One file per acquisition quarter, so a loan's whole history sits in one `filename` partition. Raw only: `duckdata.raw.fanniemae.sflp.performance`, every field text as published ([data dictionary](sflp_data_dictionary.md)). Extraction: [sourcing file](../../../sourcing/fanniemae/SFLP_single_family_loan_performance.md).

## What is in it, and what is not

- **The population** (FAQ Q2): fixed-rate, fully amortizing, full-documentation, 5 to under 35 years, acquired 2000-01-01 on. Excluded: ARMs, balloon, interest-only, prepayment-penalty, government-insured, HARP and Refi Plus, LTV over 97, Alt-A, negotiated bulk and recourse loans. It is not every loan Fannie Mae holds.
- **HARP** loans leave this dataset with zero balance code `01` at their HARP refinance; their later history is in the separate HARP dataset, which the lake does not hold (FAQ Q67).
- **Restated every quarter.** Each release replaces every file: acquisition data is corrected, loans can be added or removed (FAQ Q22), MSA codes are revised (FAQ Q36). A partition keeps every landing of its file, and readers take the current one (the last `dd_sourced_at` holding the latest `dd_as_at_date`); `dd_as_at_date` says which upload a row came from.
- **Four-month lag.** The October 2026 release carries reporting periods through June 2026.

## Quirks

- **No null token.** An empty field is `''`. Some empties are meaningful: blank expenses and proceeds mean 0 (FAQ Q46); a blank LTV means over 97 or unknown; a blank DTI is out of range or unknown.
- **Sentinels in band:** `XX` delinquency unknown, `99` for 99 or more months delinquent, `7` and `9` not applicable and not available, `00000` not in an MSA, loan age `-1`.
- **Six-month UPB mask:** `current_actual_upb` is `0.00` for a loan's first six periods; `original_upb` is the balance to use there.
- **Liquidation rows** carry servicing activity, loan age, remaining months, modification flag and current rate only in the last active period (FAQ Q57); expense and proceeds fields are updated in place after disposition (FAQ Q47), so a later release can change a disposed loan's last row.
- **Fields added over time:** 108 fields from October 2020, 110 from the October 2023 activity period, 114 now. Positions present only in later activity periods are empty on earlier rows (the dictionary says from when).
- **Always empty here:** the CAS/CIRT-only positions (marked NA in the dictionary).
- `seller_name` and `servicer_name` are `Other` for parties under 1% of a quarter's volume.
- **Typing:** dates are `MMYYYY` text; parse with `strptime(x, '%m%Y')`. Numbers are fixed-point text: `try_cast(x as decimal(12, 2))`.

## References

| Document | What it covers |
|---|---|
| [Single-Family Loan Performance Data](https://capitalmarkets.fanniemae.com/credit-risk-transfer/single-family-credit-risk-transfer/fannie-mae-single-family-loan-performance-data) | Landing page and release notes |
| [Glossary and File Layout (5/15/2025)](https://capitalmarkets.fanniemae.com/media/6931/display) | Every position, its format and availability |
| [Loan Performance FAQs](https://capitalmarkets.fanniemae.com/sites/g/files/koqyhd216/files/2024-02/sf-loan-performance-dataset-faqs.pdf) | Population, timing, field conventions, HARP |
| [Loan Performance Data Tutorial (Feb 2021)](https://capitalmarkets.fanniemae.com/media/9066/display) | File organisation and the advice to re-download every quarter |
| [CRT disclosure updates: credit score changes](https://capitalmarkets.fanniemae.com/credit-risk-transfer/single-family-credit-risk-transfer/crt-disclosure-updates-credit-score-changes) | Positions 111-113 (read only as a search excerpt) |
