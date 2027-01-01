# Senate financial disclosure reports (`senate/financial_disclosures`)

The reports in which US Senators and candidates for the Senate state their assets, income, debts, outside posts and trades, as published by the Secretary of the Senate since 2012. How they are fetched: [sourcing](../../../sourcing/senate/EFD_financial_disclosure_reports.md). Counts are of the list read on 2026-12-31; counts from inside reports are of the 3,910 pages held on 2027-01-01 at 02:48 UTC, with 1,645 reports still to be asked for.

| Aspect | Value |
|---|---|
| Unit | A report: one filer, one period or one batch of trades, one version |
| Producer | The filers state; the Secretary of the Senate's [Office of Public Records](https://www.senate.gov/legislative/Public_Disclosure/financial-disclosure.htm) publishes; the [Select Committee on Ethics](https://www.ethics.senate.gov/ethicsrules/financialdisclosure/) sets the form and reviews, under [5 U.S.C. 13101 to 13111](https://www.law.cornell.edu/uscode/text/5/13101) and Senate Rule 34 |
| Tables | Clean: `duckdata.data.senate.financial_disclosures`, start with `reports`, for trades with `ptr_transactions`, for assets with `assets`, for the other Parts of annual reports with [the table of each](clean_tables.md#shape); [dictionary](financial_disclosures_clean_data_dictionary.md). Raw: 5 in `duckdata.raw.senate.financial_disclosures`, [dictionary](financial_disclosures_data_dictionary.md) |
| Time span | Filed 2012-01-13 to 2026-12-30. Every Senator in office on 15 May of a year has a report filed that year from 2019 on, not before |
| Size | 5,745 reports: 2,476 annual and the like, 2,448 of trades, 793 extension notices, 28 others. 1,115 are scans |
| Frequency and lag | Annual reports by 15 May, or by 13 August with an extension; trades within 45 days |
| Revised | Never in place; an amendment is a further report |
| Not in it | Staff, House members, exact values, who decided a trade, whether a report was late, reports filed before 2012 and those that have expired |

## Quirks

1. **Senators who left more than six years ago are missing.** Of the 100 in office, 56 have a report filed in 2012 and all from 2019 on. Trends over earlier years are not trends. [Coverage](coverage_and_comparability.md#senators-who-have-left).
2. **An amendment repeats the whole report.** Keep the last version, or trades and assets count two or three times. [How](coverage_and_comparability.md#count-one-version-of-a-report).
3. **Values are bands.** A net worth has a lower and an upper bound. What a spouse or child owns alone stops at "over $1,000,000", and a spouse's earnings are always "> $1,000". [Bands](what_a_report_contains.md#bands).
4. **Every fifth report is a scan**, and all of 2012 and 2013. Some of the busiest traders file trades on paper only. [Paper](periodic_transactions.md#who-files-on-paper).
5. **The filer type is today's**, on reports of any age. [Filer type](coverage_and_comparability.md#filer-type-is-todays).
6. **The date in the title of a trade report is the day it was filed**, in UTC, not the day of the trade. [Dates](periodic_transactions.md#dates-in-the-title).
7. **Trades stand in two places**: on the PTR, and copied into Part 4a of the annual report. [4a and 4b](what_a_report_contains.md#parts-4a-and-4b-trades).
8. **An account and its holdings are separate lines.** The account's line has `--` for its value, or a total that the lines below repeat. [Accounts](what_a_report_contains.md#accounts-and-their-holdings).
9. **Funds are not on PTRs**, candidates file none, and US Treasuries are exempt. [What is left out](periodic_transactions.md#what-must-be-reported).
10. **Reports of different kinds cover different periods.** A candidate's income is of one to two years. [Periods](what_a_report_contains.md#which-report-holds-which-part).
11. **No person has an id, and names vary.** Join by surname and state. [Names](names_and_joins.md#one-person-several-names).
12. **Staff file but are not here**: eFD shows about a tenth of the reports the Senate receives. [Who files](who_files_and_when.md#who-files).
13. **Some listed reports do not open**: 190, of them 173 under *candidate*, which is a third of those, and most of 2024. [Expiry](coverage_and_comparability.md#reports-that-should-have-gone).
14. **The page's questions are today's wording**, thresholds included, on old reports too. [Thresholds by year](history_of_the_rules.md#gift-and-travel-thresholds).

## Files in this directory

| File | Covers |
|---|---|
| [who_files_and_when.md](who_files_and_when.md) | The law, filers, deadlines, extensions, penalties, amendments, public access, retention |
| [what_a_report_contains.md](what_a_report_contains.md) | Parts 1 to 10 field by field, the period each covers, value bands, types of asset and income, paper forms, blind trusts |
| [periodic_transactions.md](periodic_transactions.md) | Trades: what must be reported and when, columns, delays, amendments, paper |
| [coverage_and_comparability.md](coverage_and_comparability.md) | Missing Senators, expiry, candidates, counts by year, choosing one version, breaks between years |
| [names_and_joins.md](names_and_joins.md) | Report ids, names, states, offices; joins to Bioguide ids and to other House and Senate datasets |
| [history_of_the_rules.md](history_of_the_rules.md) | The STOCK Act and after, online filing, forms, thresholds by year |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [financial_disclosures_clean_data_dictionary.md](financial_disclosures_clean_data_dictionary.md) | Every column of the clean tables |
| [financial_disclosures_data_dictionary.md](financial_disclosures_data_dictionary.md) | Every column of the 5 raw tables |

## Use

It is unlawful to use the reports for a commercial purpose other than news, to set a credit rating, or to solicit money ([5 U.S.C. 13107(c)](https://www.law.cornell.edu/uscode/text/5/13107)). Filers leave home addresses and children's names out on advice, but some are in comments and scans.

## Sample queries on the raw tables

Reports by year and kind of page:

```sql
select
    year(date_filed) as filed_in,
    split_part(path, '/', 4) as kind,
    count(*) as reports
from duckdata.raw.senate.financial_disclosures.reports
where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.financial_disclosures.reports)
group by all
order by all;
```

The extension a filer was given, read from the notice:

```sql
select
    r.last_name, r.title, r.date_filed,
    try_cast(regexp_extract(p.html, 'a (\d+)-day extension', 1) as integer) as days,
    regexp_extract(p.html, 'no later than ([A-Z][a-z]+ \d+, \d{4})', 1) as due
from duckdata.raw.senate.financial_disclosures.reports r
join duckdata.raw.senate.financial_disclosures.report_pages p using (report_id)
where r.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.financial_disclosures.reports)
  and r.path like '%/extension-notice/%'
order by r.date_filed desc;
```

Reports on paper and the size of their scans:

```sql
select r.report_id, r.last_name, r.title, r.date_filed, count(*) as pages, sum(d.bytes) as bytes
from duckdata.raw.senate.financial_disclosures.reports r
join duckdata.raw.senate.financial_disclosures.documents d
    on split_part(d.document_id, '/', 2) = r.report_id and d.part_no = 1
where r.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.senate.financial_disclosures.reports)
  and d.document_id like 'paper/%'
group by all
order by pages desc;
```

One version of each report: [query](coverage_and_comparability.md#count-one-version-of-a-report).

## References

| Document | What it covers |
|---|---|
| [5 U.S.C. 13103](https://www.law.cornell.edu/uscode/text/5/13103), [13104](https://www.law.cornell.edu/uscode/text/5/13104), [13105](https://www.law.cornell.edu/uscode/text/5/13105), [13106](https://www.law.cornell.edu/uscode/text/5/13106), [13107](https://www.law.cornell.edu/uscode/text/5/13107) | Who files and when; contents and bands; receipt and PTRs; penalties; public access, prohibited use, retention |
| [Instructions for calendar year 2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf) | The Ethics Committee's guide to every Part and to PTRs, March 2026 |
| [Quick reference chart](https://www.ethics.senate.gov/wp-content/uploads/2026/07/a4beb414-f851-46f2-9206-3aa113a70fd5-financial-disclosure-quick-reference-chart.pdf), [FAQ](https://www.ethics.senate.gov/publications-resources/ethics-faqs/), [financial disclosure page](https://www.ethics.senate.gov/ethicsrules/financialdisclosure/) | The same in short; thresholds and deadlines |
| Instructions for [2011](https://web.archive.org/web/20111226172942/http://ethics.senate.gov/downloads/pdffiles/fdinstruct11.pdf), [2017](https://web.archive.org/web/20211103125007/https://www.ethics.senate.gov/public/_cache/files/a7df33c2-4b72-40d0-a3c9-25fad4b04760/financial-disclosure-instructions-for-cy2017.pdf), [2021](https://web.archive.org/web/20221216192952/https://www.ethics.senate.gov/public/_cache/files/d8a43eb3-cf5b-479a-81f6-0c9ce4e2f03f/cy-2021-financial-disclosure-instructions.pdf), [2022 with the paper forms](https://web.archive.org/web/20231231150006/https://www.ethics.senate.gov/public/_cache/files/02ccce18-df8d-48cb-bea4-ed14b155cba6/2023-financial-disclosure-report-booklet-for-cy2022.pdf); [PTR instructions of 2020](https://web.archive.org/web/20210306010230/https://www.ethics.senate.gov/public/_cache/files/df29d914-0b9c-4431-b09e-bdea62dc7e56/2020-periodic-transaction-report-instructions.pdf) | Earlier rules and forms, as archived |
| [Periodic transaction requirements](https://www.ethics.senate.gov/wp-content/uploads/2026/07/a8248c5c-d4cc-490a-bce4-5362a0f207f3-periodic-transaction-requirements.pdf) and [notice to staff](https://www.ethics.senate.gov/wp-content/uploads/2026/07/e63d0a27-19b2-4bf3-b26e-9073ff179e3e-stock-act-requirements-for-senate-staff-1.pdf), June 2012 | How PTRs were introduced |
| [Qualified blind trusts](https://www.ethics.senate.gov/wp-content/uploads/2026/07/286a4cf9-5aab-40ef-9a6c-bf2278e79e38-qualified-blind-trusts-guide-february-2025.pdf), February 2025 | Approval and papers of a blind trust |
| [Code of Official Conduct](https://www.ethics.senate.gov/wp-content/uploads/2026/07/3507e6ae-2525-40ac-9ec8-7c6dbfe35933-2021-red-book-the-senate-code-of-official-conduct.pdf), 2021; [Ethics Manual](https://www.ethics.senate.gov/wp-content/uploads/2026/07/f2eb14e3-1123-48eb-9334-8c4717102a6e-2003-senate-ethics-manual.pdf), 2003 | Rules 34, 35, 36 and 37; chapter 5 and interpretative rulings |
| [Annual reports of the Ethics Committee](https://www.ethics.senate.gov/news/annualreports/) | Numbers of reports received, 2022 to 2025 |
| [STOCK Act](https://www.govinfo.gov/content/pkg/PLAW-112publ105/html/PLAW-112publ105.htm), [P.L. 113-7](https://www.govinfo.gov/content/pkg/PLAW-113publ7/html/PLAW-113publ7.htm), [its passage in the Senate](https://www.govinfo.gov/content/pkg/CREC-2013-04-11/html/CREC-2013-04-11-pt1-PgS2583.htm) | The laws of 2012 and 2013 |
| CRS on [the STOCK Act](https://www.everycrsreport.com/files/20130412_R42495_dc9a274cf7a8d9f6533ec414abd17300248957a7.html) (2013), [Members' trading and disclosure](https://www.everycrsreport.com/files/2025-11-19_TE10119_4081f18eb01fae8802263608d766a98e3d198658.html) (2025), [proposals to restrict it](https://www.everycrsreport.com/files/2026-12-22_R48641_aa3c0a91f3067e71c6ab0aa2185875988a499f9d.html) (2026) | Neutral summaries of law and bills |
| [eFD](https://efdsearch.senate.gov/search/home/) | The search itself |
| [Senators, XML](https://www.senate.gov/general/contact_information/senators_cfm.xml), [congress-legislators](https://github.com/unitedstates/congress-legislators) | Who is and was in office, with ids |

The Ethics Committee's and the Senate's pages open only from US addresses for programs ([access](../../../sourcing/senate/EFD_financial_disclosure_reports.md#access)).
