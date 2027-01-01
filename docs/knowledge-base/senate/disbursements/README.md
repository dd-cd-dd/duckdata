# Report of the Secretary of the Senate (`senate/disbursements`)

What the US Senate spends on itself: for each half-year, the budget and spending of every Senator's office, committee, leader and officer, staff pay by name and title, and travel, contracts and purchases payment by payment. With scans of the older reports, back to 1823. How it is fetched: [sourcing](../../../sourcing/senate/RSS_report_of_the_secretary_of_the_senate.md). Counts are of the landing of 2027-01-01.

| Aspect | Value |
|---|---|
| Unit | A report: one PDF a half-year, April to September or October to March. Inside it a balance sheet per office and funding year, and a line per employee and payment |
| Producer | The [Secretary of the Senate](https://www.senate.gov/legislative/common/generic/report_secsen.htm), its chief disbursing officer, under [2 U.S.C. 4108](https://uscode.house.gov/us/usc/t2/s4108/); published by the [Government Publishing Office](https://www.govinfo.gov/) |
| Tables | Clean, in `duckdata.data.senate.disbursements`: see [clean_tables.md](clean_tables.md). Raw, in `duckdata.raw.senate.disbursements`: `report_files`, `senate_documents`, `packages`, `package_files`, `documents` |
| **How the lines got here** | The Senate publishes PDFs only. `lines`, `salaries`, `accounts`, `appropriations` and `mail_allocations` are read off the pages of the 31 reports since April 2011, and [checked against the printed sums](clean_tables.md#how-the-reading-is-checked). Of the scans there is the text only |
| Time span | April 2011 to September 2026, 31 reports without a gap. 191 scans of 1823 to 1994 with gaps. Nothing of 1995 to March 2011 |
| Size | 1,528 to 3,142 pages a report; the last has 45,913 payments and 11,030 payroll lines. Scans: 57,280 pages |
| Frequency and lag | Twice a year, by law within 60 days; 36 to 60 days for 28 of 31 reports, 207 at worst |
| Revised | No. Corrections are negative lines in a later report |
| Not in it | Who was behind a card payment; rent, telephones, postage and supplies by payee; employer's contributions by office; party and state; any identifier, but the clean tables find the Bioguide ID of a Senator |

Net expenditures by fiscal year, October to September:

| Year | $ million | Year | $ million | Year | $ million |
|---|---:|---|---:|---|---:|
| 2012 | 899.2 | 2017 | 885.8 | 2022 | 1,084.7 |
| 2013 | 858.9 | 2018 | 900.6 | 2023 | 1,180.7 |
| 2014 | 822.7 | 2019 | 944.7 | 2024 | 1,227.7 |
| 2015 | 861.7 | 2020 | 990.4 | 2025 | 1,314.6 |
| 2016 | 884.8 | 2021 | 1,012.8 | 2026 | 1,339.9 |

By account, April to September 2026, $712.9 million: Senators' offices 45%, salaries of officers and employees 20%, Sergeant at Arms 14%, committees 14%, all else 7%. [All accounts](accounts_and_categories.md#appropriations).

## Quirks

1. **A report is there three times:** whole, and in two parts; seven have a second edition besides. Count one. [Editions](coverage_and_comparability.md#two-editions-of-seven-reports).
2. **The offices do not add up to the total.** A fifth of the spending, nearly all of it the employer's share of benefits, is only in the summary, `appropriations`. [Agency contributions](accounts_and_categories.md#agency-contributions).
3. **Only four kinds of expense have lines:** pay, travel, other contractual services, acquisition of assets. The rest is one figure an office. [Why](law_and_rules.md#the-report-itself-2-usc-4108).
4. **Three budget years run side by side.** Bills are paid for two years after a year ends, so each office has up to three balance sheets. What an office spent of a year is known two years later. [Funding years](accounts_and_categories.md#funding-years).
5. **A report goes by the date posted,** not by when the service was given or the journey made. [Dates](reading_the_report.md#dates).
6. **Pay lines are amounts for a half-year, not salaries.** 45% cover part of it; bonuses and final pay are in them. [Staff pay](payees_and_pay.md#staff-pay).
7. **The reports print no identifiers.** Staff, firms, Senators and offices are names, spelled more than one way. Senators have a Bioguide ID in the clean tables. [Payees](payees_and_pay.md#payees), [Senators](offices_and_senators.md#how-an-office-is-named).
8. **The labels of payments changed in April 2021 and in April 2022,** and `&` became `AND` in October 2025. Few run through. [The lists side by side](accounts_and_categories.md#descriptions).
9. **Cards hide the payee.** A bank stands for the airline or shop, and the traveller is not named. [Cards](payees_and_pay.md#cards).
10. **The Sergeant at Arms pays for much of every office:** computers, telephones, home state offices. A Senator's account is less than the office costs. [Who pays what](law_and_rules.md#a-senators-budget).
11. **Spending has a minus sign in the summaries, none in the lines.** [Signs](accounts_and_categories.md#signs).
12. **In six reports the summary is pictures, or in a broken font.** In `appropriations` those pages were typed by a person; `pages` lacks them. [Which](reading_the_report.md#the-text-of-the-pdfs).
13. **Party offices change name with the majority:** `MAJORITY LEADER (D)` and `MAJORITY LEADER (R)` stand in one report. [Names](offices_and_senators.md#how-an-office-is-named).
14. **A committee's year is two or three funding resolutions.** [Committees](offices_and_senators.md#committees).
15. **Protection of Members is a total without payees,** $9.6 million in the last half-year. [Protection](law_and_rules.md#protection-of-members).
16. **The mail table gives a yearly allocation each quarter.** Never add it up over quarters. [Mail](mail_allocations.md), table `mail_allocations`.
17. **The scans' text is machine-read,** and that of 1983 to 1992 is poor. [How good](older_reports.md#how-good-the-text-is).
18. **Until December 2000 everything was itemised,** so old and new totals by payee do not compare. [Older reports](older_reports.md#what-a-page-looks-like).

## Files in this directory

| File | Covers |
|---|---|
| [law_and_rules.md](law_and_rules.md) | The statutes, what the report must contain and since when, how long money lasts, a Senator's budget, pay limits, committees, mail, protection, the notes printed in the reports |
| [reading_the_report.md](reading_the_report.md) | Sections, the balance sheet, dates, where the PDFs' text fails, misprints |
| [accounts_and_categories.md](accounts_and_categories.md) | Every appropriation number with its size, funding years, kinds of expense over time, agency contributions, the three lists of labels, document numbers |
| [offices_and_senators.md](offices_and_senators.md) | How offices are named, the Senators' account by year and by state, a Senator's state from the allotment, each committee's money for 2026, joining other datasets |
| [payees_and_pay.md](payees_and_pay.md) | Largest payees, travel, cards, blank payees, staff pay and titles in 2011 and 2026 |
| [mail_allocations.md](mail_allocations.md) | Mail allocations and mass mailings by quarter |
| [coverage_and_comparability.md](coverage_and_comparability.md) | The 31 reports with dates, pages and dollars, breaks, second editions, against the House |
| [older_reports.md](older_reports.md) | 1823 to 1994: kinds of report, layouts, codes, years split between officers, quality of the text |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [disbursements_clean_data_dictionary.md](disbursements_clean_data_dictionary.md) | Every column of the clean tables |
| [disbursements_data_dictionary.md](disbursements_data_dictionary.md) | Every column of the five raw tables |

## Sample queries

The offices that spent most on travel in the last half-year, from the clean tables ([more, and what to beware of](clean_tables.md#how-to-query-it-safely)):

```sql
select a.office_name, sum(l.amount_usd) as travel_usd, count(*) as payments
from duckdata.data.senate.disbursements.lines as l
inner join duckdata.data.senate.disbursements.accounts as a using (document_id, account_no)
where a.period_end = date '2026-09-30'
  and l.object_class = 'Travel and Transportation of Persons'
group by a.office_name
order by travel_usd desc
limit 10;
```

The others read raw, the current landing only.

The five reports that took longest:

```sql
select r.period,
       p.dd_effective_date as issued,
       p.dd_effective_date - strptime(split_part(r.period, ' to ', 2), '%B %d, %Y')::date as days_after,
       r.url
from duckdata.raw.senate.disbursements.report_files as r
join duckdata.raw.senate.disbursements.packages as p using (package_id)
where r.file_label = 'Full Report'
  and r.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.disbursements.report_files)
  and p.dd_sourced_at = (select max(q.dd_sourced_at)
                         from duckdata.raw.senate.disbursements.packages as q
                         where q.package_id = p.package_id)
order by days_after desc
limit 5;
```

The reports before 1845 on the contingent fund, by title:

```sql
select dd_effective_date as issued,
       split_part(title, ';U.S. Congressional Serial Set', 1) as title,
       'https://www.govinfo.gov/content/pkg/' || pdf_file as pdf
from duckdata.raw.senate.disbursements.senate_documents
where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.disbursements.senate_documents)
  and package_id in (select package_id from duckdata.raw.senate.disbursements.packages)
  and title ilike '%contingent fund%'
  and dd_effective_date < date '1845-02-01'
order by issued;
```

The words of 1844's scan, out of the machine-read text:

```sql
select word, count(*) as times
from (
  select unnest(regexp_extract_all(decode(content), ' CONTENT="([^"]*)"', 1)) as word
  from duckdata.raw.senate.disbursements.documents
  where document_id like 'SERIALSET-00450_00_00-017-0026-0000-%.xml'
    and dd_sourced_at = (select max(dd_sourced_at)
                         from duckdata.raw.senate.disbursements.documents
                         where document_id like 'SERIALSET-00450_00_00-017-0026-0000-%.xml')
)
where length(word) > 6
group by all
order by times desc, word
limit 8;
```

## References

| Document | What it covers |
|---|---|
| [Report of the Secretary of the Senate](https://www.senate.gov/legislative/common/generic/report_secsen.htm) | The reports since April 2011 |
| [General Index, 1823 to 1900](https://www.govinfo.gov/app/details/SERIALSET-03843_00_00-003-0290-0000) | The reports of the 19th century |
| [2 U.S.C. 4108](https://uscode.house.gov/us/usc/t2/s4108/), [4107](https://uscode.house.gov/us/usc/t2/s4107/), [4109](https://uscode.house.gov/us/usc/t2/s4109/) | The report, lapsed money, the act of 1870 |
| [2 U.S.C. 6313](https://uscode.house.gov/us/usc/t2/s6313/), [6314](https://uscode.house.gov/us/usc/t2/s6314/), [4575](https://uscode.house.gov/us/usc/t2/s4575/), [4571](https://uscode.house.gov/us/usc/t2/s4571/) | A Senator's budget, pay limits |
| [2 U.S.C. 503](https://uscode.house.gov/us/usc/t2/s503/), [504](https://uscode.house.gov/us/usc/t2/s504/), [505](https://uscode.house.gov/us/usc/t2/s505/) | Official mail |
| [CRS R44399](https://www.everycrsreport.com/reports/R44399.html) | The Senators' account: history, amounts, spending, from these reports |
| [CRS R44324](https://www.everycrsreport.com/reports/R44324.html) | Pay by title in Senators' offices since 2001, from these reports |
| [CRS R43160](https://www.everycrsreport.com/reports/R43160.html), [S.Res. 94](https://www.govinfo.gov/content/pkg/BILLS-119sres94ats/html/BILLS-119sres94ats.htm) | Committee funding |
| [CRS RL30064](https://www.everycrsreport.com/reports/RL30064.html) | Salaries and allowances of Members |
| [CRS RS22771](https://www.everycrsreport.com/reports/RS22771.html), [RL34188](https://www.everycrsreport.com/reports/RL34188.html) | Mass mailings, cost of official mail |
| [CRS R43532](https://www.everycrsreport.com/reports/R43532.html) | The office of the Secretary |
| [Pub. L. 119-37](https://www.govinfo.gov/content/pkg/PLAW-119publ37/html/PLAW-119publ37.htm), [S. Rept. 119-38](https://www.govinfo.gov/content/pkg/CRPT-119srpt38/html/CRPT-119srpt38.htm), [CRS R48612](https://www.everycrsreport.com/reports/R48612.html) | Legislative Branch appropriations for fiscal 2026: the act, the committee's explanation with allowances by state, a summary |
| [OMB Circular A-11, section 83](https://www.whitehouse.gov/wp-content/uploads/2025/08/s83.pdf) | The federal object classes |
| [MODS](https://www.loc.gov/standards/mods/), [ALTO](https://www.loc.gov/standards/alto/) | The formats of GPO's record and of a scan's text |
