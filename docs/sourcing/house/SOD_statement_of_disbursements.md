# Statement of Disbursements of the House (not collected)

Found through the [Statement of Disbursements page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements). Not in the lake yet.

One detail row is one payment, payroll entry or adjustment charged to a House office. The Chief Administrative Officer (CAO) compiles it under [2 U.S.C. 5535](https://uscode.house.gov/us/usc/t2/s5535/) each calendar quarter. Online as PDF from 2009 Q3 and as CSV from 2016 Q1.

Researched 2026-12-20; sizes, counts and status codes observed that day.

## Coverage and limitations

- **In:** Members, committees, leadership, officers and other House offices. No reporting threshold is stated. Refunds and corrections appear in the quarter they post, refunds as negative amounts ([FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions)).
- **PDF only:** balances by appropriation ([glossary](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms)) and the mass mail and mass communication tables.
- **Three calendars:** files follow calendar quarters. Members and special and select committees are budgeted January 3 to January 2, other offices by fiscal year ([details](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details)). Late bills appear under the older budget year: 3,641 of 118,534 detail rows in 2026 Q3 are for 2018 to 2025.
- **Breaks:** transaction codes became AP, AR and GL in 2010 Q4 ([codes](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/transaction-codes)). The detail CSV gained six columns in 2022 Q4.
- **Identifiers:** from 2022 Q4 a Member's `ORGANIZATION CODE` is state, district and three characters (`AL03ROM`), so it should change with redistricting (inferred). No Bioguide ID. Staff have names only: the CAO gives employees no vendor ID ([slides](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx)).
- **Payees:** Citibank card rows are 28% of 2026 Q3 detail rows and share one `VENDOR ID`; the merchant is at most a suffix in `VENDOR NAME`. Another 11% have no payee, all internal `GL` charges. Bonus, severance and leave payouts are masked as "Other Compensation" ([slides](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx)).
- **Names vary:** Xavier Becerra is mostly "BECARRA" in the CSVs through 2017 Q4.

## Links

| Link | Why |
|---|---|
| [Statement of Disbursements](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements) | Official landing page: current quarter, volume contents, March 2023 column note |
| [Details](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details) | How a voucher becomes a row; calendar, fiscal and legislative years |
| [Glossary of Terms](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms) | Closest thing to field definitions; written for the PDF |
| [FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions) | Negative amounts, prior-year expenses, corrections, shared employees |
| [Transaction Codes](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/transaction-codes) | AP, AR and GL, mapped to the codes used before 2010 Q4 |
| [2 U.S.C. 5535](https://uscode.house.gov/us/usc/t2/s5535/) | Current law (1996): required contents; asks for semiannual reports |
| [2 U.S.C. 4108](https://uscode.house.gov/us/usc/t2/s4108/) | The older rule the House FAQ still cites as 104a; 5535 ended its use for the House |
| [CAO slides, September 2022](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx) | What each added ID column means, which payees get no ID, which codes are masked |
| [CAO sample file](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-DETAIL-GRID-Proposed-Solution.xlsx) | The proposed layout with the new columns |
| [Congressional Data Coalition, 2022](https://congressionaldata.org/improving-the-house-statement-of-disbursements-feedback-requested/) | Review of the new IDs; staff still cannot be told apart |
| [Sunlight, 2015](https://sunlightfoundation.com/2015/04/02/travel-in-the-shadows-house-reports-omit-key-spending-details/) | Card payments and lump-sum travel hide the final payee |
| [CRS R40962](https://www.everycrsreport.com/reports/R40962.html) | Member allowances 1996 to 2026, calculated from these reports |
| [House Expenditures](https://thescoop.org/house-expenditures/) | Third-party cleaned CSVs, 2016 Q1 on, with Bioguide ID, party, state and district ([announcement](https://buttondown.com/dwillis/archive/return-to-the-office-expenditures/)) |
| [overrides.json](https://raw.githubusercontent.com/dwillis/house-expenditures/main/overrides.json) | Office names that need a manual Bioguide match |
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Member names, states, districts and Bioguide IDs for joins |
| [Internet Archive scan](https://archive.org/details/statementofdisbu20062unit) | One scanned printed volume: January to March 2006, part 2 |

## Access

Best route: read the links off the [current](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements) and [archive](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/archive) pages and download one detail CSV per quarter. Easy for 2016 Q1 to 2026 Q3: 43 files, 87 MB gzipped, 920 MB unpacked. 2009 Q3 to 2015 Q4 is PDF only and needs a layout parser.

| Channel | Result | Notes |
|---|---|---|
| [Current quarter page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements) | 200, HTML | Links 2026 Q3: one PDF, the same report in three volumes, detail CSV, summary CSV |
| [Archive page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/archive) | 200, HTML | 2009 Q3 to 2026 Q2 on one page. All 86 CSV and 72 PDF links on the two pages returned 200 to HEAD |
| All 43 detail CSVs | 200; 5,041,639 rows, 4,661,539 of them `DETAIL` | 20 to 30 MB each since 2022 Q4; before that 15 to 22 MB, except 2019 Q1 at 35.6 MB |
| Detail CSV, [latest](https://www.house.gov/sites/default/files/2026-11/grids/JULY-SEPT-2026-SOD-DETAIL-GRID-FINAL.csv) | 200, 25.0 MB, 127,163 rows, 18 columns | 118,534 `DETAIL` rows |
| Detail CSV, [oldest: 2016 Q1](https://www.house.gov/sites/default/files/uploads/documents/JAN-MAR-2016-SOD-DETAIL-GRID_REVISED_9_26_16.csv) | 200, 18.7 MB, 113,129 rows, 12 columns | 103,132 `DETAIL` rows |
| Summary CSV, [latest](https://www.house.gov/sites/default/files/2026-11/grids/JULY-SEPT-2026-SOD-SUMMARY-GRID-FINAL.csv) | 200, 0.6 MB, 6,952 rows | `ORGANIZATION`, `PROGRAM`, `DESCRIPTION`, `YTD AMOUNT`, `QTD AMOUNT`; same five columns in all 43 quarters |
| PDF, [latest](https://www.house.gov/sites/default/files/2026-11/books/2026q3_singlevolume_signed.pdf) | 200, 11.1 MB, 3,320 pages | Text layer |
| PDF, [oldest: 2009 Q3](https://www.house.gov/sites/default/files/uploads/documents/2009q3-singlevolume.pdf) | 200, 10.0 MB, 3,404 pages | Text layer; `pdftotext -layout` keeps the columns |
| API or search export | None found | The House pages link only files |
| [disbursements.house.gov](https://disbursements.house.gov/) | 301 | Former host; deep links also land on the current quarter page |
| [ProPublica](https://www.propublica.org/datastore/dataset/house-office-expenditures) | 301 to `projects.propublica.org`, then 403 (Cloudflare) | 2009 Q3 to 2018 Q1; a detail and a summary CSV per quarter, or everything through a form ([Internet Archive copy, 2025-12-08](https://web.archive.org/web/20251208004420/https://projects.propublica.org/datastore/)) |
| [propublica/disbursements](https://github.com/propublica/disbursements) | 200 | Older Sunlight and ProPublica PDF parser; last push 2020-12-15 |
| [dwillis/house-expenditures](https://github.com/dwillis/house-expenditures) | 200 | Code and data behind House Expenditures: `output/YYYYQn-detail.csv` for all 43 quarters, 1.06 GB; last push 2026-12-09. README says CC0 |
| [NARA web harvest, 2016](https://webharvest.gov/congress114th/20161108191734/http://disbursements.house.gov/archive.shtml) | 200 | Old archive page. Its 2016 Q1 detail CSV has the same byte size as today's |

No rate limit or bot check met at one request per second. Range requests for CSVs return 200 and the whole file, despite `Accept-Ranges: bytes`. `Accept-Encoding: gzip` cuts a detail CSV to about a tenth.

File names cannot be generated. The pattern and its breaks:

| Part | Usual form | Breaks |
|---|---|---|
| Folder | `/sites/default/files/YYYY-MM/` (publication month) since the 2021 Q4 PDF and 2022 Q1 CSVs | 2025 Q3, 2026 Q1 and later add `books/` and `grids/`. Earlier: `uploads/documents/`, `uploads/documents/SODs/` or `uploads/documents/SODs/YYYYqN/` |
| PDF | `YYYYqN_singlevolume.pdf` | `_signed` since 2023 Q4, also 2018 Q4 and 2021 Q4; `2009Q4_`; `2009q3-` |
| CSV | `JAN-MAR-YYYY-SOD-DETAIL-GRID-FINAL.csv` | `JAN`/`JANUARY`, `APR`/`APRIL`, `JUN`/`JUNE`, `JUL`/`JULY`, `SEPT`/`SEPTEMBER`; hyphen, underscore or `%20`; `SUMM`/`SUMMARY`; `.CSV`; `FINAL` or `SOD` missing |
| Quarter in name | Both months and the year | 2021 Q3 detail is `JULY-2021`; 2023 Q3 summary has no year; 2016 Q1 and Q2 detail end in a revision date |

Detail header by period:

| Quarters | Columns |
|---|---|
| 2016 Q1 to 2022 Q3 | 12: `ORGANIZATION`, `PROGRAM`, `SORT SUBTOTAL DESCRIPTION`, `SORT SEQUENCE`, `TRANSACTION DATE`, `DATA SOURCE`, `DOCUMENT`, `VENDOR NAME`, `PERFORM START DT`, `PERFORM END DT`, `DESCRIPTION`, `AMOUNT` |
| 2022 Q4 to 2026 Q3 | 18: adds `FISCAL YEAR OR LEGISLATIVE YEAR`, `ORGANIZATION CODE`, `PROGRAM CODE`, `BUDGET OBJECT CLASS`, `VENDOR ID`, `BUDGET OBJECT CODE`, placed among the others |

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| `www.house.gov`: pages, CSVs, PDFs | [Allows](https://www.house.gov/robots.txt) | [Terms of Use](https://www.house.gov/terms-of-use): government-produced materials "are not copyright protected" ([17 U.S.C. 105](https://www.law.cornell.edu/uscode/text/17/105)). Nothing on scripts | Use |
| `thescoop.org/house-expenditures` | [Allows](https://thescoop.org/robots.txt) | [README](https://github.com/dwillis/house-expenditures#license): "Public domain (CC0)" | Use |
| GitHub copy of the same files | [Disallows](https://github.com/robots.txt) `/*/raw/`; none on `raw.githubusercontent.com` | CC0, plus GitHub's [Acceptable Use Policies](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) | Use, with conditions |
| ProPublica | Not requested: the host returns 403 | [Terms](https://web.archive.org/web/20260115231957/https://projects.propublica.org/datastore/terms/) (Internet Archive, 2026-01-15): no republishing the raw data in full or on its own, no resale, cite ProPublica | Not by script: the host refuses them |
| `webharvest.gov` | [Disallows](https://webharvest.gov/robots.txt) harvested pages | None found on the site, its [FAQ](https://webharvest.gov/faq) or the [National Archives page about it](https://www.archives.gov/legislative/research/about-web-harvest) | Use, with conditions |

- **GitHub:** no "excessive automated bulk activity"; information taken from the service is for archiving, or for research on non-personal information published open access. These files name staff and their pay, so prefer `thescoop.org`.
- **`webharvest.gov`:** 10 seconds between requests (its `Crawl-delay`).

### Keys and accounts

None needed.

### Difficulties

- **Totals among the rows:** `SORT SEQUENCE` is `DETAIL`, `SUBTOTAL` or `GRAND TOTAL FOR ORGANIZATION`. `DETAIL` amounts add up to every office's grand total in all 43 files once the shifted rows below are repaired.
- **Shifted rows:** eight files have an extra unnamed last column (2020 Q3, 2021 Q1, 2021 Q4 to 2022 Q3, 2023 Q3, 2025 Q3). In each, one row uses it: a comma split `VENDOR NAME`, so later fields sit one column right.
- **Encoding:** seven files are not UTF-8 (2016 Q1, 2016 Q2, 2017 Q2, 2018 Q1, 2019 Q1, 2019 Q4, 2020 Q1), by 1 to 54 bytes each. All decode as Windows-1252.
- **Padding:** the `AMOUNT` header has trailing spaces. Some blank fields hold spaces, others are empty.
- **Dates** are `1-Jul-26`. 2019 Q1 alone uses `28-MAR-2019`, LF line ends and space-padded amounts.
- **Payroll rows:** nearly all lack `DOCUMENT` and `TRANSACTION DATE`; `DATA SOURCE` is blank before 2022 Q4 and `GL` after.
- **`VENDOR ID`** is zero-padded to 10 digits in 2024 Q4 only, and blank on 46% of 2026 Q3 `DETAIL` rows.
- **No row key:** each file has 6 to 79 fully repeated `DETAIL` rows.
- **PDF years:** 26 files, 225 MB. No OCR expected (inferred from the oldest file); dot leaders, "Con." headings and printer marks in the margin need parsing.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Quarterly, by calendar quarter |
| Publication lag | Within 60 days of quarter end ([details page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details)). 2026 Q3 files are stamped 2026-11-23, 54 days after. CSV stamps can be weeks older than the PDF's |
| Revised in place | Seen rarely. 2016 Q1 and Q2 detail files are named as revised 2016-09-26. The 2017 Q3 detail CSV is stamped 2019-06-24, 19 months after its PDF; what changed is unverified |
| Late entries | Corrections post as new rows in the quarter they are made ([FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions)). 2026 Q3 has 3 rows with a `TRANSACTION DATE` before the quarter |
| Removed | None seen: every quarter from 2009 Q3 is listed and served |
| Vintages | None published: one file per quarter. NARA web harvests hold older copies |
| Change detection | New links on the two pages, then `Last-Modified` per file: `If-Modified-Since` returned 304, `If-None-Match` 200 |
