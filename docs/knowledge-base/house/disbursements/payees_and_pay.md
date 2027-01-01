# Payees and pay

Who `vendor_name` is, and how to read pay. Counts are of `DETAIL` rows landed 2026-12-31.

## Kinds of payee

| Payee | How to tell | Notes |
|---|---|---|
| A company or public body | `data_source` `AP`, `vendor_id` filled (from 2022 Q4) | 10,046 vendor IDs from 2022 Q4 |
| A card company | `vendor_id` `33707`, or `CITIBANK` or `CITI PCARD` at the start | [Below](#card-payments) |
| A Member, reimbursed | `HON.` or `HON` at the start; `vendor_id` like `MEMTX17SEP` from 2022 Q4 | [Below](#members-as-payees) |
| Staff, paid | `sort_subtotal_description` `PERSONNEL COMPENSATION` | No ID; surname first, no comma |
| Staff, reimbursed | `AP`, a personal name, no ID | 393,446 `AP` lines have no ID since 2022 Q4 |
| Nobody | Blank `vendor_name`, 11% of lines | A charge between House accounts (`GL`): telephones, office store, mail, flags, benefits |
| `WITNESS` | The word itself | [Withheld](law_and_rules.md#names-withheld-for-a-quarter) |

A name can stand in the data in several ways. In the CSVs commas become spaces, so `SMITH JANE A.` is `SMITH, JANE A.` in the book: the clean `payee_name` has the first form in all years, `payee_printed` the book's. `vendor_name` is cut to fit.

## Vendor ID

`vendor_id` starts in 2022 Q4. It is the number of the vendor's record in the House's finance system ([slides](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx)), with no published list.

- Blank on 46% of lines: employees and transfers never get one, by design.
- Members have one of their own kind, `MEM` with state, district and letters of the name: [the best key to a Member](offices_and_members.md#joining-a-member-to-other-datasets).
- Padded to ten digits with zeros in 2024 Q4 only. Cut leading zeros: `ltrim(vendor_id, '0')`.
- **Better than the name, not perfect:** 636 IDs carry more than one name (the card's 33707 carries 117,519), and 278 names other than the card's have more than one ID.

Largest vendors, 2022 Q4 to 2026 Q3, $ million: Citibank 152.3; US Postal Service 84.5; Leidos Digital Solutions 60.3; Novitex 40.6; Insight Public Sector 36.5; Verizon 31.9; Amplify 29.3; Tetrad Digital Integrity 25.2.

## Card payments

Offices hold a purchase card and staff a travel card; the House pays the bank, so the bank is the payee of every card purchase, under one vendor ID, without an ID for the merchant ([slides](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx)).

| Year | Card lines | Share of lines | $ million | Year | Card lines | Share of lines | $ million |
|---|---:|---:|---:|---|---:|---:|---:|
| 2016 | 38,995 | 10% | 16.1 | 2022 | 112,363 | 25% | 30.8 |
| 2017 | 44,362 | 11% | 19.1 | 2023 | 132,701 | 27% | 37.0 |
| 2018 | 50,355 | 13% | 20.3 | 2024 | 142,656 | 28% | 40.3 |
| 2019 | 88,497 | 20% | 21.8 | 2025 | 130,576 | 28% | 35.1 |
| 2020 | 82,264 | 23% | 17.6 | 2026, to Q3 | 109,147 | 29% | 31.8 |
| 2021 | 94,300 | 24% | 20.1 | | | | |

| Form of `vendor_name` | Quarters | Merchant |
|---|---|---|
| `CITIBANK GOV CARD SERVICE`, `CITIBANK` | all | Unknown. Mostly travel: about 15,000 to 18,000 lines a quarter since 2023 |
| `CITI PCARD-AMAZON MKTPLACE PMTS` | all | After the hyphen, as the card network prints it, cut short |
| `CITIBANK -AMAZON.COM` | from 2022 Q2 | The same, on purchases that had no merchant before |

- So the merchant of more purchases is known since 2022 Q2, and a count of "Amazon" jumps then for that reason alone.
- One merchant has many spellings: `AMAZON`, `AMZN MKTP US ...`, `Amazon.com`. Order codes hang on the name, hence 117,519 names.
- `CNDTL CR` after `CITI PCARD-` marks a credit while a charge is disputed (reading of the abbreviation; unverified). All eight [shifted rows](../../../sourcing/house/SOD_statement_of_disbursements.md#difficulties) are of this kind.
- The House itself warns that a line can combine several purchases and travellers ([details](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details)).

## Members as payees

**No Member's salary is here.** No payee starting with `HON` has a line of personnel compensation. Members are paid from a separate permanent appropriation, not from the accounts reported ([CRS R40962](https://www.everycrsreport.com/reports/R40962.html)). A line to `HON. ...` is an expense claimed back: 106,662 lines of travel, $43.8 million, and some of supplies, rent and printing.

Since 2023 Members may also claim lodging and meals **in Washington**, on days the House sits or when on duty there, up to the federal per diem (Members' handbook, Member travel; adopted by CHA in resolution 117-25 of December 2022, quoted in [CRS R40962](https://www.everycrsreport.com/reports/R40962.html), and [118-15](https://cha.house.gov/committee-resolutions) of March 2023). Object codes `2107` and `2109` start that quarter. Lines and payees per quarter since: 1,086 to 1,912 lines, $1.1 million to $2.3 million, 246 to 380 Members. So travel spending before and after 2023 Q2 does not compare. That the codes mean this rule is an inference.

## Staff pay

A line is a person, a title, a period and an amount: **what was paid for that period, not a yearly salary.**

- Gross pay before tax. The employer's share of benefits is [elsewhere](#benefits).
- **Period:** 60% of lines of 2026 Q3 cover the whole quarter. A new job, title or rate starts a new line. To annualise, divide by the days between `perform_start_dt` and `perform_end_dt`, and expect lump sums to spoil it. Pay counts a month as 30 days and is paid on its last business day (Members' handbook, Payroll).
- **First quarter of the year:** Members' offices begin on January 3, so a quarter can have a line of January 1 to 2 under the old budget year and one from January 3.
- **Lump sums** have `(OTHER COMPENSATION)` after the title, code `1100`: 45,806 lines, $163 million since 2016. It can be a bonus, unused leave, severance or an adjustment: the House [masks which](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx). At most a month's pay, and all pay of a month stays under a twelfth of the [yearly maximum](law_and_rules.md#the-speakers-pay-order).
- **Top and bottom:** nobody may earn more than $228,000 a year in 2026, and nobody in a full-time job less than $45,000 ([rule](law_and_rules.md#the-speakers-pay-order)). In 2026 Q3, 152 lines of a whole quarter are of exactly $57,000.00, a quarter of the maximum.
- **Overtime** has `(OVERTIME)`, code `1103`.
- **Negative lines** take back pay charged in error, or move it to another account (`FUND CHANGE`, `CHANGE TO CARES FUNDING`).
- **Titles** are the office's own words: 7,702 spellings, cut at 30 characters (`LEGISLATIVE AIDE/LEGISLATIVE C`). Compare them by pattern.

| Third quarter of | Names | Lines | $ million |
|---|---:|---:|---:|
| 2016 | 10,071 | 11,837 | 165.0 |
| 2018 | 10,085 | 11,950 | 172.1 |
| 2019 | 12,070 | 14,123 | 181.3 |
| 2020 | 11,379 | 13,495 | 191.4 |
| 2022 | 13,000 | 15,900 | 228.7 |
| 2024 | 13,974 | 16,530 | 253.4 |
| 2026 | 14,130 | 16,594 | 259.3 |

The jump of 2019 is mostly [paid interns](member_allowances.md#interns). Third quarters are summer: interns make counts of people higher than in other quarters.

## Names

Nothing identifies a person but the name. Two people can share one, and one person has several: 68,393 spellings of staff names since 2016 become 64,625 once spaces and punctuation are ignored. A marriage, a middle initial or a suffix makes a new one. Before saying that somebody left or moved, check the title, the office and the dates on both sides. The book's [index](printed_book.md#what-only-the-book-has) lists staff by name with pages, and groups nothing either.

## Shared employees

An employee may be paid by several offices at once ([FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions)): mostly financial and IT administrators, under `SHARED EMPLOYEE`, `FINANCIAL ADMINISTRATOR` and similar titles. In 2026 Q3, 545 names were paid by more than one office, 24 of them by ten or more, 20 at most.

- To get a person's pay, add up all offices; to count people, count names, not lines.
- The limit on monthly pay covers all offices together (Members' handbook).
- A background check is asked of anybody employed by three offices or more ([Shared Employee Manual](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/5E9ACF76CA21FE1AB043A5A50A12E4A89B57EB905D5DBEE978CB1FF36D25E7BE.shared-employee-manual-november-2025-.pdf), November 2025).

## Benefits

Retirement, health and life insurance, payroll tax, transit and student loans of all House staff are one House-wide account, `GOVERNMENT CONTRIBUTIONS`, program `AE400`: $1,532.5 million from 2022 Q4 to 2026 Q3. Members' allowances [do not pay them](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/members-congressional-handbook-6.25.26_0.pdf).

- Most are totals without a payee: one line can be $20.6 million, the largest in the data.
- **An office's cost is understated** by roughly the 37% that benefits add to pay House-wide (1,539.8 over 4,129.3).
- By plan: `1201`, `1202` and `1203` are the three tiers of [FERS](https://www.opm.gov/retirement-center/fers-information/), in the order they were opened to new hires (the last is the largest, $445 million); `1220` and `1221` are the older CSRS.

## Student loans and education

`STUDENT LOANS`, code `1280`: 75,476 lines and $55.0 million since 2022 Q4, $13 million to $15 million a year. All are under the House-wide account `GOVERNMENT CONTRIBUTIONS`, and **name neither the employee nor the office**: the payee is the servicer that gets the money, above all `DEPT OF EDUCATION/NELNET`, `/MOHELA`, `/AIDVANTAGE` and `/EDFINANCIAL`. `STUDENT LOAN PAYMT`, in `AR`, is money paid back: an employee who leaves early owes it.

The rule since 2025 is the House Retention through Educational Advancement Program (REAP), by [resolution 119-7](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/5C33401434B7596297DDAB3EBEB1422A12D620A6C86017314266222C211759E8.cmte-res-119-7-promulgate-regulations-governing-reap.pdf), amended by [119-22](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/FAB0D3A3590EF4C2568E6CB317F42A30628CDAD0566910DF62ED08284D11830B.cmte-res-119-22-amend-regulations-governing-reap.pdf). It replaced the House Student Loan Repayment Program:

- An employee and an office agree for one year, and the CAO pays 12 months from a central account, not from the office's budget.
- At most $833 a month and $80,000 in all for one person; for an office 3.5% of the average Member's allowance, or of a committee's budget.
- It also pays back tuition, professional training, licences and certificates.

## Sample queries

Pay by title in one quarter, whole-quarter lines only, so the amounts compare:

```sql
select trim(description) as title,
       count(*) as people,
       median(trim(amount)::decimal(18, 2))::decimal(18, 2) as median_usd
from duckdata.raw.house.disbursements.detail
where quarter = '2026Q3'
  and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.disbursements.detail where quarter = '2026Q3')
  and sort_sequence = 'DETAIL'
  and trim(budget_object_code) = '1101'
  and trim(perform_start_dt) = '1-Jul-26'
  and trim(perform_end_dt) = '30-Sep-26'
group by all
having people >= 50
order by people desc;
```

Merchants behind card payments:

```sql
select upper(regexp_extract(trim(vendor_name), '^(?:CITIBANK|CITI PCARD) ?-(.{1,8})', 1)) as merchant_start,
       count(*) as lines,
       sum(trim(amount)::decimal(18, 2)) as usd
from duckdata.raw.house.disbursements.detail
where quarter = '2026Q3'
  and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.disbursements.detail where quarter = '2026Q3')
  and sort_sequence = 'DETAIL'
  and ltrim(trim(vendor_id), '0') = '33707'
group by all
order by usd desc
limit 20;
```

One person's pay by quarter, over the change from books to CSVs at the end of 2015. The name alone can be two people, so the offices are listed:

```sql
select quarter,
       list(distinct office_name) as offices,
       list(distinct description) as titles,
       sum(amount_usd) as paid_usd
from duckdata.data.house.disbursements.transactions
where payee_name = 'HAAS KAREN L.'
  and object_class = 'PERSONNEL COMPENSATION'
  and quarter between '2015Q1' and '2017Q4'
group by quarter
order by quarter;
```
