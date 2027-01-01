# Statement of Disbursements of the House (`house/disbursements`)

What the US House of Representatives spends on itself, line by line: staff pay by name and title, travel, rent, mail, equipment and contracts of every Member, committee, leadership and officer's office. How it is fetched: [sourcing](../../../sourcing/house/SOD_statement_of_disbursements.md). Counts are of the landing of 2026-12-31 and of current rows only.

| Aspect | Value |
|---|---|
| Unit | A line: one payment, payroll entry, internal charge or adjustment of one office in one quarter |
| Producer | The [Chief Administrative Officer of the House](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements) (CAO), under [2 U.S.C. 5535](https://uscode.house.gov/us/usc/t2/s5535/) and the direction of the Committee on House Administration |
| Tables | Clean, in `duckdata.data.house.disbursements`: see [clean_tables.md](clean_tables.md). Raw, in `duckdata.raw.house.disbursements`: `files`, `detail`, `summary`, `documents` |
| Time span | 2009 Q3 to 2026 Q3, 69 quarters, each with its book (PDF). Lines of 2016 Q1 on are from CSVs, earlier ones [read from the books](clean_tables.md#books-read-for-their-lines) |
| Size | 7,412,465 lines worth $24.7 billion net, 4,661,539 of them from CSVs, 94,000 to 138,000 a quarter since 2023; books of 2,400 to 3,900 pages |
| Frequency and lag | Quarterly, within 60 days of the quarter's end ([details](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details)) |
| Revised | Errors are corrected by new lines in a later quarter; a few files were replaced in place |
| Not in it | Members' own salaries; who was behind a card payment; what was bought beyond a coded label; the Senate, which reports [separately](../../senate/disbursements/README.md); anything before 2009 Q3: there are [scanned reports of 1824 to 1994](../disbursement_scans/README.md) |

Spending by calendar year, all offices:

| Year | Lines | $ million | Year | Lines | $ million |
|---|---:|---:|---|---:|---:|
| 2009, from Q3 | 250,004 | 680.6 | 2013 | 388,956 | 1,162.0 |
| 2010 | 500,855 | 1,371.8 | 2014 | 378,213 | 1,159.2 |
| 2011 | 441,661 | 1,300.0 | 2015 | 385,836 | 1,163.4 |
| 2012 | 405,401 | 1,253.6 | | | |
| 2016 | 385,613 | 1,191.8 | 2022 | 447,874 | 1,685.9 |
| 2017 | 393,578 | 1,207.5 | 2023 | 492,229 | 1,794.6 |
| 2018 | 395,184 | 1,276.8 | 2024 | 503,012 | 1,919.7 |
| 2019 | 445,253 | 1,317.8 | 2025 | 472,546 | 1,878.7 |
| 2020 | 361,604 | 1,432.3 | 2026, to Q3 | 376,739 | 1,458.6 |
| 2021 | 387,907 | 1,449.4 | | | |

Until 2010 Q3 each computer bought has a line of its own, so lines fall after. Counts and shares below and in the other files are of the CSVs, 2016 on, unless they name an earlier quarter.

## Quirks

1. **Totals sit among the lines.** In raw `detail`, only `sort_sequence = 'DETAIL'` is spending; 380,100 rows are totals of it. [Which rows to add](coverage_and_comparability.md#which-rows-to-add).
2. **Three calendars overlap.** A file is a calendar quarter, a Member's budget runs January 3 to January 2, other offices' October to September. Late bills are charged to the year they belong to, up to twelve years back. [Budget years](coverage_and_comparability.md#three-calendars).
3. **A quarter is not a period of service.** It holds what was posted in it: 26% of lines are for service that ended before the quarter began. [Dates](coverage_and_comparability.md#dates).
4. **Members' salaries are absent.** A payee `HON. ...` is a Member being reimbursed. [Members](payees_and_pay.md#members-as-payees).
5. **The card company is the payee** on 28% of lines since 2024. The merchant shows only as a cut-off suffix, and only since 2022 Q2. [Card payments](payees_and_pay.md#card-payments).
6. **Payroll lines are amounts for a period, not salaries,** and bonuses and payouts are masked as "other compensation". [Staff pay](payees_and_pay.md#staff-pay).
7. **Staff have no identifier,** and a title is cut at 30 characters. [Names](payees_and_pay.md#names).
8. **Labels changed in 2010 Q4, when 63% of lines got a new `description`, and in 2021 Q4, to split only in 2022 Q1.** 2021 Q4 compares with neither side: all printing is "frankable", all taxis, parking and tolls are "taxi/ride share". [Label breaks](codes_and_categories.md#labels-that-changed).
9. **Budget year, office, program, object and vendor codes start in 2022 Q4.** Before that, read the budget year from the office name. [Codes](codes_and_categories.md).
10. **The district in a Member's office code can be wrong before 2025 Q3:** 34 to 58 codes of about 441 kept an earlier one: Pete Sessions' was that of a seat he lost in 2018. The `vendor_id` of a Member's own claims is nearly always right. To follow a Member use `bioguide_id` of `offices`. [Joining Members](offices_and_members.md#joining-a-member-to-other-datasets).
11. **Negative amounts are real.** 154,862 lines: refunds, corrections, and credits for flags and supplies sold on. Never drop them. [Negative lines](coverage_and_comparability.md#negative-lines).
12. **Government contributions are not in any office's budget.** $1.5 billion of retirement, health and payroll tax since 2022 Q4 is one House-wide account. [Benefits](payees_and_pay.md#benefits).
13. **The `summary` files leave out earlier budget years:** 3% to 30% of a quarter's spending. Add up the lines instead. [Summary](coverage_and_comparability.md#what-summary-leaves-out).
14. **The lines add up to more than the book's own statement of accountability,** by $1.4 to $12.2 million a quarter. Four fifths of it is revolving funds, which the statement shows net; some is bills entered in one quarter and paid in the next. [Why](printed_book.md#why-the-lines-add-up-to-more).
15. **Some facts are in no CSV, only in the PDFs:** each Member's budget for the year, balances by appropriation, mass mailings, names withheld a quarter earlier. They are [read into clean tables](clean_tables.md#books-read-for-their-other-tables).
16. **Closed-session witnesses are `WITNESS`.** Their names follow, without amounts, in the next book. [Withheld names](law_and_rules.md#names-withheld-for-a-quarter).
17. **The appropriation is only in the books.** Two programs of a Member, the allowance and interns' pay, are one office; `appropriation` in the clean tables tells them apart, and officers' salaries from funds without a year. [Headings](codes_and_categories.md#appropriation-appropriation).
18. **The 2016 Q4 book prints the mass mailing table of 2016 Q3.** The right one is in the 2017 Q3 book. [Errors in the books](printed_book.md#errors-in-the-books).

## Files in this directory

| File | Covers |
|---|---|
| [law_and_rules.md](law_and_rules.md) | The statutes behind the report, what it must contain, witnesses, which rules decide what an office may charge, thresholds, most and least pay, how long money lasts |
| [codes_and_categories.md](codes_and_categories.md) | Transaction codes, document prefixes, the 12 categories, every object and program code and appropriation with its size, labels that changed in 2010 and 2021 |
| [offices_and_members.md](offices_and_members.md) | Office names and codes, committees, caucuses, vacant seats, redistricting, joining to Members and to other House and Senate datasets |
| [payees_and_pay.md](payees_and_pay.md) | Payees and vendor IDs, card payments, staff pay, shared employees, interns, benefits, student loans |
| [member_allowances.md](member_allowances.md) | The yearly budget of a Member's office: formula and amounts 2009 to 2026, what is spent of it, interns, caucuses |
| [committee_funding.md](committee_funding.md) | The budget of each committee, its limit and spending 2023 to 2025, reserve fund, where hearing rooms and interns stand |
| [printed_book.md](printed_book.md) | What is only in the PDFs and where, document numbers and dates of all 69 books, the accountability statement, mass mailings |
| [coverage_and_comparability.md](coverage_and_comparability.md) | Every quarter's rows and dollars, calendars, dates, repeats, negative lines, breaks, revisions |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [disbursements_clean_data_dictionary.md](disbursements_clean_data_dictionary.md) | Every column of the clean tables |
| [disbursements_data_dictionary.md](disbursements_data_dictionary.md) | Every column of the four raw tables |

## Sample queries

The clean tables are the easier start ([clean_tables.md](clean_tables.md)). These read raw, current landing only: for each quarter, the rows last read.

What one Member's office spent in a quarter, by category:

```sql
select trim(organization) as office,
       trim(sort_subtotal_description) as category,
       sum(trim(amount)::decimal(18, 2)) as usd
from duckdata.raw.house.disbursements.detail
where quarter = '2026Q3'
  and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.disbursements.detail where quarter = '2026Q3')
  and sort_sequence = 'DETAIL'
  and organization like '% HON. LORI TRAHAN%'
group by all
order by office, usd desc;
```

Spending by kind of office and year of budget, one quarter:

```sql
select case when regexp_matches(organization_code, '^[A-Z]{2}\d{2}') or organization_code like 'AACM%'
                then 'Member offices and caucuses'
            when organization_code like '10%' or organization_code = '11AP000' then 'Committees'
            when organization_code like '21%' then 'Leadership'
            when trim(program) = 'GOVERNMENT CONTRIBUTIONS' then 'Benefits'
            else 'Officers and House-wide' end as kind,
       fiscal_year_or_legislative_year as budget_year,
       count(*) as lines,
       sum(trim(amount)::decimal(18, 2)) as usd
from duckdata.raw.house.disbursements.detail
where quarter = '2026Q3'
  and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.disbursements.detail where quarter = '2026Q3')
  and sort_sequence = 'DETAIL'
group by all
order by usd desc;
```

## References

| Document | What it covers |
|---|---|
| [Statement of Disbursements](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements) and [archive](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/archive) | The files |
| [Details](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details), [glossary](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms), [FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions), [transaction codes](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/transaction-codes) | The House's own explanations |
| [CAO slides, September 2022](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx) and [sample file](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-DETAIL-GRID-Proposed-Solution.xlsx) | The six columns added in 2022 Q4 and what is masked |
| [2 U.S.C. 5535](https://uscode.house.gov/us/usc/t2/s5535/), [5341](https://uscode.house.gov/us/usc/t2/s5341/), [506](https://uscode.house.gov/us/usc/t2/s506/), [4108](https://uscode.house.gov/us/usc/t2/s4108/) | The report, the Members' allowance, the mass mailing table, the older rule that still governs the Senate |
| [Members' Congressional Handbook](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/members-congressional-handbook-6.25.26_0.pdf), [Committees' Congressional Handbook](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/committees-congressional-handbook-6.25.26_0.pdf), [User's Guide](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/users-guide-for-member-and-committee-offices-6.25.26.pdf) (June 2026) | What an office may charge |
| [Committee resolutions](https://cha.house.gov/committee-resolutions) | Allowance formula, intern money, changes to the handbooks |
| [OMB Circular A-11, section 83](https://www.whitehouse.gov/wp-content/uploads/2025/08/s83.pdf) | The federal object classes |
| [CRS R40962](https://www.everycrsreport.com/reports/R40962.html) | History and use of the Members' allowance, from these reports |
| [Speaker's pay order](https://uscode.house.gov/us/usc/t2/s4532/) and [CRS R44323](https://www.everycrsreport.com/reports/R44323.html) | Most and least staff pay; median pay of 16 job titles since 2001, from these reports |
| [H.Res. 198](https://www.govinfo.gov/content/pkg/BILLS-119hres198eh/html/BILLS-119hres198eh.htm) | Each committee's money for 2025 and 2026 |
