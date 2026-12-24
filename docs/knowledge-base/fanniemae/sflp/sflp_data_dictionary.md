# SFLP data dictionary: `duckdata.raw.fanniemae.sflp.performance`

Positions 1-110 from the [Glossary and File Layout](https://capitalmarkets.fanniemae.com/media/6931/display) (5/15/2025); 111-113 from a search excerpt of Fannie Mae's credit score notice (unverified); 114 unnamed. Every column is `varchar not null`, the field as written (empty is `''`). Format is the glossary's: `X(n)` text of at most n characters, `9(n).99` a decimal, `MMYYYY` a month. SF LP: ✓ populated in this dataset (from when, if not always), NA always empty here (a CAS/CIRT-only field).

| Pos | Column | Meaning | Format | SF LP |
|---|---|---|---|---|
| 1 | `reference_pool_id` | Reference Pool ID: the CAS/CIRT deal reference pool | X(4) | NA |
| 2 | `loan_identifier` | Loan Identifier: unique per loan; keep as text, leading zeros possible | X(12) | ✓ |
| 3 | `monthly_reporting_period` | Monthly Reporting Period: the month the row describes | MMYYYY | ✓ |
| 4 | `channel` | Channel: R retail, C correspondent, B broker | X(1) | ✓ |
| 5 | `seller_name` | Seller Name; `Other` when under 1% of the quarter | X(50) | ✓ |
| 6 | `servicer_name` | Servicer Name; `Other` when under 1% | X(50) | ✓ from Dec 2001 (blank before) |
| 7 | `master_servicer` | Master Servicer | X(10) | NA |
| 8 | `original_interest_rate` | Original Interest Rate | 9(2).999 | ✓ |
| 9 | `current_interest_rate` | Current Interest Rate | 9(2).999 | ✓ |
| 10 | `original_upb` | Original UPB, rounded | 9(10).99 | ✓ |
| 11 | `upb_at_issuance` | UPB at Issuance | 9(10).99 | NA |
| 12 | `current_actual_upb` | Current Actual UPB; `0.00` for the first 6 months (masked), 0 at liquidation | 9(10).99 | ✓ |
| 13 | `original_loan_term` | Original Loan Term, months | 9(3) | ✓ |
| 14 | `origination_date` | Origination Date | MMYYYY | ✓ |
| 15 | `first_payment_date` | First Payment Date | MMYYYY | ✓ |
| 16 | `loan_age` | Loan Age, months; can be `-1` | 9(3) | ✓ |
| 17 | `remaining_months_to_legal_maturity` | Remaining Months to Legal Maturity | 9(3) | ✓ |
| 18 | `remaining_months_to_maturity` | Remaining Months To Maturity; blank if modified | 9(3) | ✓ |
| 19 | `maturity_date` | Maturity Date | MMYYYY | ✓ |
| 20 | `original_loan_to_value_ratio` | Original Loan-to-Value Ratio; blank if over 97 or unknown | 9(3) | ✓ |
| 21 | `original_combined_loan_to_value_ratio` | Original Combined Loan-to-Value Ratio | 9(3) | ✓ |
| 22 | `number_of_borrowers` | Number of Borrowers | 9(2) | ✓ |
| 23 | `debt_to_income` | Debt-to-Income ratio; blank if out of range or unknown | 9(2) | ✓ |
| 24 | `borrower_credit_score_at_origination` | Borrower Credit Score at Origination; blank if unknown | 9(3) | ✓ |
| 25 | `co_borrower_credit_score_at_origination` | Co-Borrower Credit Score at Origination | 9(3) | ✓ |
| 26 | `first_time_home_buyer_indicator` | First Time Home Buyer Indicator: Y, N, blank unknown | X(1) | ✓ |
| 27 | `loan_purpose` | Loan Purpose: C cash-out refi, R refi, P purchase, U unknown | X(1) | ✓ |
| 28 | `property_type` | Property Type: CO, CP, PU, MH, SF | X(2) | ✓ |
| 29 | `number_of_units` | Number of Units | 9(1) | ✓ |
| 30 | `occupancy_status` | Occupancy Status: P, S, I, U | X(1) | ✓ |
| 31 | `property_state` | Property State | X(2) | ✓ |
| 32 | `metropolitan_statistical_area` | Metropolitan Statistical Area; `00000` not in an MSA; revised over time | X(5) | ✓ |
| 33 | `zip_code_short` | Zip Code Short: first three digits | X(3) | ✓ |
| 34 | `mortgage_insurance_percentage` | Mortgage Insurance Percentage; blank for most loans | 9(3).99 | ✓ |
| 35 | `amortization_type` | Amortization Type: FRM, ARM | X(3) | ✓ |
| 36 | `prepayment_penalty_indicator` | Prepayment Penalty Indicator | X(1) | ✓ |
| 37 | `interest_only_loan_indicator` | Interest Only Loan Indicator | X(1) | ✓ |
| 38 | `interest_only_first_principal_and_interest_payment_date` | Interest Only First Principal and Interest Payment Date | MMYYYY | ✓ |
| 39 | `months_to_amortization` | Months to Amortization | 9(3) | ✓ |
| 40 | `current_loan_delinquency_status` | Current Loan Delinquency Status: `00`-`98` months, `99` 99 or more, `XX` unknown, blank after removal | X(2) | ✓ |
| 41 | `loan_payment_history` | Loan Payment History: 24 two-character codes, most recent on the right | X(48) | ✓ from April 2020 |
| 42 | `modification_flag` | Modification Flag | X(1) | ✓ |
| 43 | `mortgage_insurance_cancellation_indicator` | Mortgage Insurance Cancellation Indicator | X(2) | NA |
| 44 | `zero_balance_code` | Zero Balance Code: 01, 02, 03, 06, 09, 15, 16, 96, 97, 98 | X(3) | ✓ |
| 45 | `zero_balance_effective_date` | Zero Balance Effective Date | MMYYYY | ✓ |
| 46 | `upb_at_the_time_of_removal` | UPB at the Time of Removal | 9(10).99 | ✓ |
| 47 | `repurchase_date` | Repurchase Date | MMYYYY | NA |
| 48 | `scheduled_principal_current` | Scheduled Principal Current | 9(10).99 | NA |
| 49 | `total_principal_current` | Total Principal Current | 9(10).99 | ✓ from April 2020 |
| 50 | `unscheduled_principal_current` | Unscheduled Principal Current | 9(10).99 | NA |
| 51 | `last_paid_installment_date` | Last Paid Installment Date; zero balance codes 02, 03, 09, 15 only | MMYYYY | ✓ |
| 52 | `foreclosure_date` | Foreclosure Date | MMYYYY | ✓ |
| 53 | `disposition_date` | Disposition Date; about a 90-day lag | MMYYYY | ✓ |
| 54 | `foreclosure_costs` | Foreclosure Costs; blank means 0 (FAQ Q46) | 9(10).99 | ✓ |
| 55 | `property_preservation_and_repair_costs` | Property Preservation and Repair Costs | 9(10).99 | ✓ |
| 56 | `asset_recovery_costs` | Asset Recovery Costs | 9(10).99 | ✓ |
| 57 | `miscellaneous_holding_expenses_and_credits` | Miscellaneous Holding Expenses and Credits | 9(10).99 | ✓ |
| 58 | `associated_taxes_for_holding_property` | Associated Taxes for Holding Property | 9(10).99 | ✓ |
| 59 | `net_sales_proceeds` | Net Sales Proceeds | 9(10).99 | ✓ |
| 60 | `credit_enhancement_proceeds` | Credit Enhancement Proceeds | 9(10).99 | ✓ |
| 61 | `repurchase_make_whole_proceeds` | Repurchase Make Whole Proceeds | 9(10).99 | ✓ |
| 62 | `other_foreclosure_proceeds` | Other Foreclosure Proceeds | 9(10).99 | ✓ |
| 63 | `modification_related_non_interest_bearing_upb` | Modification-Related Non-Interest Bearing UPB | 9(10).99 | ✓ |
| 64 | `principal_forgiveness_amount` | Principal Forgiveness Amount | 9(10).99 | ✓ |
| 65 | `original_list_start_date` | Original List Start Date | MMYYYY | NA |
| 66 | `original_list_price` | Original List Price | 9(10).99 | NA |
| 67 | `current_list_start_date` | Current List Start Date | MMYYYY | NA |
| 68 | `current_list_price` | Current List Price | 9(10).99 | NA |
| 69 | `borrower_credit_score_at_issuance` | Borrower Credit Score at Issuance | 9(3) | NA |
| 70 | `co_borrower_credit_score_at_issuance` | Co-Borrower Credit Score at Issuance | 9(3) | NA |
| 71 | `borrower_credit_score_current` | Borrower Credit Score Current | 9(3) | NA |
| 72 | `co_borrower_credit_score_current` | Co-Borrower Credit Score Current | 9(3) | NA |
| 73 | `mortgage_insurance_type` | Mortgage Insurance Type: 1, 2, 3, blank no MI | X(1) | ✓ |
| 74 | `servicing_activity_indicator` | Servicing Activity Indicator | X(1) | ✓ |
| 75 | `current_period_modification_loss_amount` | Current Period Modification Loss Amount | 9(10).99 | NA |
| 76 | `cumulative_modification_loss_amount` | Cumulative Modification Loss Amount | 9(10).99 | NA |
| 77 | `current_period_credit_event_net_gain_or_loss` | Current Period Credit Event Net Gain or Loss | 9(10).99 | NA |
| 78 | `cumulative_credit_event_net_gain_or_loss` | Cumulative Credit Event Net Gain or Loss | 9(10).99 | NA |
| 79 | `special_eligibility_program` | Special Eligibility Program: F, H, R, O, 7 not applicable, 9 not available (HomeReady indicator until the Jan 2023 release) | X(1) | ✓ |
| 80 | `foreclosure_principal_write_off_amount` | Foreclosure Principal Write-off Amount | 9(10).99 | ✓ |
| 81 | `relocation_mortgage_indicator` | Relocation Mortgage Indicator | X(1) | ✓ |
| 82 | `zero_balance_code_change_date` | Zero Balance Code Change Date | MMYYYY | NA |
| 83 | `loan_holdback_indicator` | Loan Holdback Indicator | X(1) | NA |
| 84 | `loan_holdback_effective_date` | Loan Holdback Effective Date | MMYYYY | NA |
| 85 | `delinquent_accrued_interest` | Delinquent Accrued Interest | 9(10).99 | NA |
| 86 | `property_valuation_method` | Property Valuation Method: A, C, P, R, W, O | X(1) | ✓ blank for acquisitions before 2017 |
| 87 | `high_balance_loan_indicator` | High Balance Loan Indicator | X(1) | ✓ |
| 88 | `arm_initial_fixed_rate_period_le_5_yr_indicator` | ARM Initial Fixed-Rate Period ≤ 5 YR Indicator | X(1) | NA |
| 89 | `arm_product_type` | ARM Product Type |  | NA |
| 90 | `initial_fixed_rate_period` | Initial Fixed-Rate Period |  | NA |
| 91 | `interest_rate_adjustment_frequency` | Interest Rate Adjustment Frequency |  | NA |
| 92 | `next_interest_rate_adjustment_date` | Next Interest Rate Adjustment Date | MMYYYY | NA |
| 93 | `next_payment_change_date` | Next Payment Change Date | MMYYYY | NA |
| 94 | `arm_index` | Index (the ARM index; renamed: `index` is a DuckDB keyword) |  | NA |
| 95 | `arm_cap_structure` | ARM Cap Structure |  | NA |
| 96 | `initial_interest_rate_cap_up_percent` | Initial Interest Rate Cap Up Percent |  | NA |
| 97 | `periodic_interest_rate_cap_up_percent` | Periodic Interest Rate Cap Up Percent |  | NA |
| 98 | `lifetime_interest_rate_cap_up_percent` | Lifetime Interest Rate Cap Up Percent |  | NA |
| 99 | `mortgage_margin` | Mortgage Margin |  | NA |
| 100 | `arm_balloon_indicator` | ARM Balloon Indicator | X(1) | NA |
| 101 | `arm_plan_number` | ARM Plan Number |  | NA |
| 102 | `borrower_assistance_plan` | Borrower Assistance Plan: F, R, T, O, N, 7, 9 | X(1) | ✓ from April 2020 (glossary; values also seen Jan-Mar 2020) |
| 103 | `hltv_refinance_option_indicator` | HLTV Refinance Option Indicator | X(1) | ✓ |
| 104 | `deal_name` | Deal Name | X(200) | NA |
| 105 | `repurchase_make_whole_proceeds_flag` | Repurchase Make Whole Proceeds Flag | X(1) | ✓ |
| 106 | `alternative_delinquency_resolution` | Alternative Delinquency Resolution: P, C, D, 7, 9 | X(1) | ✓ from July 2020 |
| 107 | `alternative_delinquency_resolution_count` | Alternative Delinquency Resolution Count | 9(3) | ✓ |
| 108 | `total_deferral_amount` | Total Deferral Amount | 9(10).99 | ✓ |
| 109 | `payment_deferral_modification_event_indicator` | Payment Deferral Modification Event Indicator; always `7` in SF LP | X(1) | ✓ from October 2023 |
| 110 | `interest_bearing_upb` | Interest Bearing UPB | 9(10).99 | NA |
| 111 | `origination_classic_fico` | Origination Classic FICO (name unverified) | 9(3) | ✓ from December 2025 activity (April 2026 release) |
| 112 | `issuance_classic_fico` | Issuance Classic FICO (name unverified) |  | NA |
| 113 | `current_classic_fico` | Current Classic FICO (name unverified) |  | NA |
| 114 | `position_114` | Unknown: added by late 2026, name not yet read |  | Empty but on 723 rows of `2026Q2` (periods `052026`, `062026`): a three-digit number, 560 to 850 |

Columns the sink adds:

| Column | Meaning |
|---|---|
| `filename` | The acquisition-quarter file the row came from, `YYYYQn`; the table's partition |
| `dd_effective_date` | First day of the fourth month after the reporting period's quarter: the release that first carries the row ([sourcing](../../../sourcing/fanniemae/SFLP_single_family_loan_performance.md#lineage-columns)) |
| `dd_as_at_date` | The zip's `Last-Modified`: the upload the row came from. A partition keeps every landing; the current one is the last `dd_sourced_at` holding the latest `dd_as_at_date` ([landings](../../../dev/ARCHITECTURE.md#landings)) |
| `dd_sourced_at` | The start of the run that downloaded it |
