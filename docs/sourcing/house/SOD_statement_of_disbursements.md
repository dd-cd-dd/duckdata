# Statement of Disbursements of the House

Found through the [Statement of Disbursements page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements).

Raw lake tables: `files`, `detail`, `summary` and `documents` in `duckdata.raw.house.disbursements`, each ending with the three [lineage columns](#lineage-columns) ([Raw tables](#raw-tables), `incubator/V58__raw_house_disbursements.sql`). `just scrape --from-scratch house disbursements` lands every CSV and PDF the House links, and one PDF it does not ([Landing](#landing)). Cleaned tables: `duckdata.data.house.disbursements` ([clean_tables.md](../../knowledge-base/house/disbursements/clean_tables.md)). What the columns, codes and figures mean: [knowledge base](../../knowledge-base/house/disbursements/README.md).

**Modes:** `--from-scratch` and `--if-changed`, both with `--resume`; scraped whole, no subset ([what each mode does](../../dev/ARCHITECTURE.md#change-detection)).

One detail row is one payment, payroll entry or adjustment charged to a House office. The Chief Administrative Officer (CAO) compiles it under [2 U.S.C. 5535](https://uscode.house.gov/us/usc/t2/s5535/) each calendar quarter. On house.gov as PDF from 2009 Q3 and as CSV from 2016 Q1. Older reports that GPO has scanned are [a dataset of their own](SDS_disbursement_scans.md).

Researched 2026-12-20; sizes, counts and status codes observed that day. Links rechecked, and scans, budgets and codes added, 2026-12-31.

## Coverage and limitations

- **In:** Members, committees, leadership, officers and other House offices, without a threshold. Members' own salaries are not ([payees and pay](../../knowledge-base/house/disbursements/payees_and_pay.md#members-as-payees)).
- **Withheld:** names of witnesses heard in closed session, until the next quarter's PDF lists them ([rule](../../knowledge-base/house/disbursements/law_and_rules.md#names-withheld-for-a-quarter)).
- **PDF only:** each Member's authorized allowance, with state and district; balances by appropriation; mass mail and mass communication tables; names left out of the previous report; an index of officers and employees. All but the list of names (from 2013 Q2) are in every book from 2009 Q3 ([where](../../knowledge-base/house/disbursements/printed_book.md#what-only-the-book-has)). For 2026 Q3 they are in [volume 3](https://www.house.gov/sites/default/files/2026-11/books/2026q3_vol3_signed.pdf), but for the balances, which every volume has.
- **Summary CSV is partial:** it leaves out offices of earlier budget years, 3% to 30% of a quarter's spending ([each quarter](../../knowledge-base/house/disbursements/coverage_and_comparability.md#every-quarter)). Offices in both files match to the cent, except 15 over all 43 quarters, at most 5 in one (2020 Q4). The scrape logs them.
- **Before 2009 Q3:** govinfo has annual reports printed 1824 to 1931, fiscal 1962 to December 1969, January to June of 1971 and of 1972, and 47 of the 51 quarters from 1982 Q1 to 1994 Q3 (not found: 1984 Q1, 1987 Q4, 1988 Q1, 1993 Q2). They are a dataset of their own: [scanned disbursement reports](SDS_disbursement_scans.md). For the rest, the House points to printed sets in federal depository libraries and microfiche at the Legislative Resource Center ([details](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details)).
- **Three calendars:** files follow calendar quarters, Members' budgets January 3 to January 2, other offices' the fiscal year. Late bills appear under the older budget year ([calendars](../../knowledge-base/house/disbursements/coverage_and_comparability.md#three-calendars)).
- **Breaks:** transaction codes in 2010 Q4, labels in 2021 Q4, six more columns in 2022 Q4 ([all breaks](../../knowledge-base/house/disbursements/coverage_and_comparability.md#breaks-over-time)).
- **Identifiers:** office, program, object and vendor codes from 2022 Q4 only. No Bioguide ID, and no ID of any kind for staff. The district in a Member's `ORGANIZATION CODE` can be out of date before 2025 Q3 ([joining Members](../../knowledge-base/house/disbursements/offices_and_members.md#joining-a-member-to-other-datasets)).
- **Payees:** card purchases are 28% of lines and name the bank; the merchant is at most a suffix ([card payments](../../knowledge-base/house/disbursements/payees_and_pay.md#card-payments)).
- **Codes:** the House publishes its transaction codes but not its object, program or office codes. The [lists in the knowledge base](../../knowledge-base/house/disbursements/codes_and_categories.md) are read from the data.

## Links

| Link | Why |
|---|---|
| [Statement of Disbursements](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements) | Official landing page: current quarter, volume contents, March 2023 column note |
| [Details](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details) | How a voucher becomes a row; calendar, fiscal and legislative years; warns that one row can combine several purchases or travelers |
| [Glossary of Terms](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms) | Closest thing to field definitions, written for the PDF. Transaction Date is when the entry was made in the House system; Service Dates (`PERFORM START DT` and `PERFORM END DT`, judging by the names) are when goods or services were provided; Description is generated from the object code. Its allowance formula is for 2016 |
| [FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions) | Negative amounts, prior-year expenses, corrections, shared employees |
| [Transaction Codes](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/transaction-codes) | AP, AR and GL, mapped to the codes used before 2010 Q4. Also the first three characters of `DOCUMENT` that say what a GL charge is for: `EMS` telecommunications, `FLG` flags, `RMS` office supplies, `MNT` equipment, `PAY` payroll |
| [2 U.S.C. 5535](https://uscode.house.gov/us/usc/t2/s5535/) | Current law (1996): required contents, the witness exclusion, printing as a House document (2026 Q3 is H. Doc. 119-198). It asks for semiannual reports; the CAO reports quarterly at the direction of the Committee on House Administration ([letter in volume 3](https://www.house.gov/sites/default/files/2026-11/books/2026q3_vol3_signed.pdf)) |
| [2 U.S.C. 4108](https://uscode.house.gov/us/usc/t2/s4108/) | The older rule the House FAQ still cites as 104a; 5535 ended its use for the House |
| [2 U.S.C. 506](https://uscode.house.gov/us/usc/t2/s506/) | Defines the PDF's mass mail table: pieces and cost per Member, and both divided by the district's addresses |
| [House handbooks and rules](https://cha.house.gov/handbooks-and-rules) | Committee on House Administration index. The [Members' handbook](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/members-congressional-handbook-6.25.26_0.pdf) and [committees' handbook](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/committees-congressional-handbook-6.25.26_0.pdf) (June 2026) say what an office may charge, prepay or pay as a lump sum |
| [Committee resolutions](https://cha.house.gov/committee-resolutions) | Dates rule changes since 2023: handbook amendments (latest 119-25 and 119-26) and the revised allowance formula (118-13) |
| [OMB Circular A-11, section 83](https://www.whitehouse.gov/wp-content/uploads/2025/08/s83.pdf) | Federal definitions behind the two-digit `BUDGET OBJECT CLASS`; the four-digit codes are the House's own |
| [Legislative Resource Center](https://clerk.house.gov/about/viewLRCDetails) | Address, phone and hours for reading older volumes on microfiche; which years it holds is not stated |
| [CAO slides, September 2022](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx) | What each added ID column means, which payees get no ID, which codes are masked |
| [CAO sample file](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-DETAIL-GRID-Proposed-Solution.xlsx) | The proposed layout with the new columns |
| [Congressional Data Coalition, 2022](https://congressionaldata.org/improving-the-house-statement-of-disbursements-feedback-requested/) | Review of the new IDs; staff still cannot be told apart |
| [Sunlight, 2015](https://sunlightfoundation.com/2015/04/02/travel-in-the-shadows-house-reports-omit-key-spending-details/) | Card payments and lump-sum travel hide the final payee |
| [CRS R40962](https://www.everycrsreport.com/reports/R40962.html) | Member allowances 1996 to 2026, calculated from these reports |
| [House Expenditures](https://thescoop.org/house-expenditures/) | Third-party cleaned CSVs, 2016 Q1 on, with Bioguide ID, party, state and district ([announcement](https://buttondown.com/dwillis/archive/return-to-the-office-expenditures/)) |
| [overrides.json](https://raw.githubusercontent.com/dwillis/house-expenditures/main/overrides.json) | Office names that need a manual Bioguide match |
| [url_index.py](https://raw.githubusercontent.com/dwillis/house-expenditures/main/src/house_expenditures/url_index.py) | URLs of all 86 CSVs keyed by year, quarter and file type; the same set as the two House pages on 2026-12-31 |
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Member names, states, districts and Bioguide IDs for joins |
| Crosschecks only, never a source | [ProPublica](https://www.propublica.org/datastore/dataset/house-office-expenditures) CSVs parsed from the PDFs, 2009 Q3 to 2018 Q1 (browser only), and its [parser](https://github.com/propublica/disbursements); a [Boston Public Library guide](https://guides.bpl.org/Congress/Disbursements) to Internet Archive scans of printed volumes, July 1970 to March 2008 |

## Access

Best route: read the links off the [current](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements) and [archive](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/archive) pages and download one detail CSV per quarter. Easy for 2016 Q1 to 2026 Q3: 43 files, 87 MB gzipped, 920 MB unpacked. 2009 Q3 to 2015 Q4 is PDF only and needs a layout parser. For Member budgets add volume 3 of the PDF. Reports before 1995 are large scans on govinfo.

| Channel | Result | Notes |
|---|---|---|
| [Current quarter page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements) | 200, HTML | Links 2026 Q3: one PDF, the same report in three volumes, detail CSV, summary CSV |
| [Archive page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/archive) | 200, HTML | 2009 Q3 to 2026 Q2 on one page. All 86 CSV and 72 PDF links on the two pages returned 200 to HEAD. The archive links no separate volumes, but most are still served ([Not collected](#not-collected)) |
| All 43 detail CSVs | 200; 5,041,639 rows, 4,661,539 of them `DETAIL` | 20 to 30 MB each since 2022 Q4; before that 15 to 22 MB, except 2019 Q1 at 35.6 MB |
| Detail CSV, [latest](https://www.house.gov/sites/default/files/2026-11/grids/JULY-SEPT-2026-SOD-DETAIL-GRID-FINAL.csv) | 200, 25.0 MB, 127,163 rows, 18 columns | 118,534 `DETAIL` rows |
| Detail CSV, [oldest: 2016 Q1](https://www.house.gov/sites/default/files/uploads/documents/JAN-MAR-2016-SOD-DETAIL-GRID_REVISED_9_26_16.csv) | 200, 18.7 MB, 113,129 rows, 12 columns | 103,132 `DETAIL` rows |
| Summary CSV, [latest](https://www.house.gov/sites/default/files/2026-11/grids/JULY-SEPT-2026-SOD-SUMMARY-GRID-FINAL.csv) | 200, 0.6 MB, 6,952 rows | `ORGANIZATION`, `PROGRAM`, `DESCRIPTION`, `YTD AMOUNT`, `QTD AMOUNT`; same five columns in all 43 quarters. 2,168 rows are totals (`... TOTALS:` in `DESCRIPTION`) |
| PDF, [latest](https://www.house.gov/sites/default/files/2026-11/books/2026q3_singlevolume_signed.pdf) | 200, 11.1 MB, 3,320 pages | Text layer |
| PDF, [latest, volume 3](https://www.house.gov/sites/default/files/2026-11/books/2026q3_vol3_signed.pdf) | 200, 4.0 MB, 1,005 pages | Text layer. The PDF-only tables without the full volume; the 2026 allowances run from $1,104,183 to $2,484,447 |
| PDF, [oldest: 2009 Q3](https://www.house.gov/sites/default/files/uploads/documents/2009q3-singlevolume.pdf) | 200, 10.0 MB, 3,404 pages | Text layer; `pdftotext -layout` keeps the columns |
| API or search export | None found on house.gov | The House pages link only files |
| govinfo scans, 1971 to 1994 ([example](https://www.govinfo.gov/app/details/SERIALSET-14250_00_00-013-0337-0000)) | 200, PDF, 49 volumes | Titled "Report of the Clerk of the House", in the Congressional Serial Set. About 1 GB per quarter (1994 Q3 has 1,863 pages); range requests work. Collected: [SDS](SDS_disbursement_scans.md). Text quality varies: [reading the volumes](../../knowledge-base/house/disbursement_scans/reading_the_volumes.md). File: `https://www.govinfo.gov/content/pkg/{packageId}/pdf/{packageId}.pdf` |
| govinfo scans, fiscal 1962 to December 1969 ([example](https://www.govinfo.gov/content/pkg/CPRT-91HPRT32075/pdf/CPRT-91HPRT32075.pdf)) | 200, PDF, 14 prints | "Detailed Statement of Disbursements", committee prints. January to June 1969 is 69 MB and 192 pages, with a noisy OCR text layer: date, voucher number, payee, purpose, amount. Collected: [SDS](SDS_disbursement_scans.md) |
| [govinfo search API](https://github.com/usgpo/api) | 200, JSON | One way to list both sets of scans, by the queries below. Needs a key; the [browse listing](SDS_disbursement_scans.md#access) needs none |
| govinfo metadata ([example](https://www.govinfo.gov/metadata/pkg/SERIALSET-14250_00_00-013-0337-0000/mods.xml)) | 200, XML | One MODS file per volume, no key: title with the period, House Document and Serial Set numbers, issue date, pages. Path: `/metadata/pkg/{packageId}/mods.xml` |
| govinfo [Serial Set sitemaps](https://www.govinfo.gov/sitemap/SERIALSET_sitemap_index.xml) and [RSS](https://www.govinfo.gov/rss/serialset.xml) | 200, XML | No key. One sitemap per publication year, with IDs and dates but no titles; the RSS feed has the newest 100 items. Scans are still being added, so missing volumes may appear |
| [disbursements.house.gov](https://disbursements.house.gov/) | 301 | Former host; deep links also land on the current quarter page |
| [dwillis/house-expenditures](https://github.com/dwillis/house-expenditures) | 200 | Code and data behind House Expenditures: `output/YYYYQn-detail.csv` for all 43 quarters, 1.06 GB; last push 2026-12-09. A daily job opens a GitHub issue when a new quarter appears (2026 Q3: 2026-12-09) |

No rate limit or bot check met at one request per second. Range requests for CSVs return 200 and the whole file, despite `Accept-Ranges: bytes`; for PDFs they work (206). `Accept-Encoding: gzip` cuts a detail CSV to about a tenth.

govinfo search, as a POST to `https://api.govinfo.gov/search` with the key in an `X-Api-Key` header (68 hits on 2026-12-31, 49 of them with "Report of the Clerk of the House" or "Report of Clerk of House" in the title):

```json
{"query": "collection:SERIALSET title:(report clerk house) publishdate:range(1970-01-01,1998-12-31)",
 "pageSize": 100, "offsetMark": "*", "historical": true,
 "sorts": [{"field": "publishdate", "sortOrder": "DESC"}]}
```

`collection:CPRT title:("detailed statement of disbursements")` returns the 14 prints. Searches of the same API found no House report from 1995 on.

File names on house.gov cannot be generated; [url_index.py](https://raw.githubusercontent.com/dwillis/house-expenditures/main/src/house_expenditures/url_index.py) lists them all. The pattern and its breaks:

| Part | Usual form | Breaks |
|---|---|---|
| Folder | `/sites/default/files/YYYY-MM/` (publication month) since the 2021 Q4 PDF and 2022 Q1 CSVs | 2025 Q3, 2026 Q1 and later add `books/` and `grids/`. Earlier: `uploads/documents/`, `uploads/documents/SODs/` or `uploads/documents/SODs/YYYYqN/` |
| PDF | `YYYYqN_singlevolume.pdf` | `_signed` since 2023 Q4, also 2018 Q4 and 2021 Q4; `2009Q4_`; `2009q3-` |
| CSV | `JAN-MAR-YYYY-SOD-DETAIL-GRID-FINAL.csv` | `JAN`/`JANUARY`, `MAR`/`MARCH`, `APR`/`APRIL`, `JUN`/`JUNE`, `JUL`/`JULY`, `SEPT`/`SEPTEMBER`, `OCT`/`OCTOBER`, `DEC`/`DECEMBER`; hyphen, underscore or `%20`; `SUMM`/`SUMMARY`; `.CSV`; `FINAL` or `SOD` missing |
| Quarter in name | Both months and the year | 2021 Q3 detail is `JULY-2021`; 2023 Q3 summary has no year; 2016 Q1 and Q2 detail end in a revision date |

Detail header by period:

| Quarters | Columns |
|---|---|
| 2016 Q1 to 2022 Q3 | 12: `ORGANIZATION`, `PROGRAM`, `SORT SUBTOTAL DESCRIPTION`, `SORT SEQUENCE`, `TRANSACTION DATE`, `DATA SOURCE`, `DOCUMENT`, `VENDOR NAME`, `PERFORM START DT`, `PERFORM END DT`, `DESCRIPTION`, `AMOUNT` |
| 2022 Q4 to 2026 Q3 | 18: adds `FISCAL YEAR OR LEGISLATIVE YEAR`, `ORGANIZATION CODE`, `PROGRAM CODE`, `BUDGET OBJECT CLASS`, `VENDOR ID`, `BUDGET OBJECT CODE`, placed among the others |

### Policy

[house.gov terms](https://www.house.gov/terms-of-use): not copyrighted; no conditions.

### Keys and accounts

None for house.gov or for govinfo files, metadata, sitemaps and RSS. The govinfo API needs a free api.data.gov key ([signup](https://www.govinfo.gov/api-signup)); `DEMO_KEY` worked for these queries. Its [default limits](https://github.com/usgpo/api#keys) are 36,000 requests an hour, 1,200 a minute and 40 a second.

### Difficulties

- **Totals among the rows:** `SORT SEQUENCE` is `DETAIL`, `SUBTOTAL` or `GRAND TOTAL FOR ORGANIZATION`. In all 43 files, once the shifted rows below are repaired, each office's `DETAIL` amounts add up to its grand total and its `SUBTOTAL` amounts to twice that. In the summary file, lines add up to program totals and those to office totals for `QTD AMOUNT`; `YTD AMOUNT` does not in 25 offices.
- **PDF accountability statement is net:** `DETAIL` rows sum to more than the disbursements in the PDF's Statement of Accountability, by $1.4 to $12.2 million in each quarter. In 2026 Q3 it is $493,976,895.02 against $483,868,499.87, a difference of $10,108,395.15. It is no error of the scrape: all 1,507 office totals of the CSV are printed in the PDF. Over all quarters four fifths of the difference is revolving funds, which the statement shows net of what offices pay into them; of the rest, bills entered in one quarter and paid in the next are a part, and some is unexplained ([analysis](../../knowledge-base/house/disbursements/printed_book.md#why-the-lines-add-up-to-more)).
- **Accountability statement of another quarter:** the whole 2017 Q4 book reprints the statement and the Summary of Transactions of 2017 Q3. Its own (disbursements of $315,364,987.12, against $325,510,451.21 of `DETAIL` rows) are in [volume 1](https://www.house.gov/sites/default/files/uploads/documents/SODs/2017q4_vol1.pdf), pages 6 to 8, which no page links: the scrape lands it as `2017Q4/volume_1`. The 2011 Q1 PDF also has an amended one for 2010 Q4. Other slips of the books: [errors](../../knowledge-base/house/disbursements/printed_book.md#errors-in-the-books).
- **No commas:** the CSVs replace commas inside fields with spaces (`RENT  COMMUNICATION  UTILITIES`), the PDF keeps them (2016 Q1 and 2026 Q3 CSVs). Normalise both before matching.
- **Shifted rows:** eight files have an extra unnamed last column (2020 Q3, 2021 Q1, 2021 Q4 to 2022 Q3, 2023 Q3, 2025 Q3). In each, one row uses it: a comma split `VENDOR NAME`, so later fields sit one column right. [repair.py](https://raw.githubusercontent.com/dwillis/house-expenditures/main/src/house_expenditures/parsers/repair.py) shows one way to merge it back.
- **Encoding:** seven files are not UTF-8 (2016 Q1, 2016 Q2, 2017 Q2, 2018 Q1, 2019 Q1, 2019 Q4, 2020 Q1), by 1 to 54 bytes each. All decode as Windows-1252.
- **Quotes:** 2016 Q2 summary and 2019 Q1 have quotation marks inside unquoted fields, which polars' `read_csv` refuses. Python's `csv` reads all 86 files.
- **`Last-Modified` wobbles:** some responses, mostly to HEAD, have it one second early, with `:dtagent` added to the `ETag`. The `ETag` holds the size and the exact time in hexadecimal (`"<bytes>-<microseconds>"`), so the scrape dates and sizes files from that.
- **Padding:** the `AMOUNT` header has trailing spaces. Some blank fields hold spaces, others are empty.
- **Dates** are `1-Jul-26`. 2019 Q1 alone uses `28-MAR-2019`, LF line ends and space-padded amounts.
- **Payroll rows:** nearly all lack `DOCUMENT` and `TRANSACTION DATE`; `DATA SOURCE` is blank before 2022 Q4 and `GL` after.
- **`VENDOR ID`** is zero-padded to 10 digits in 2024 Q4 only, and blank on 46% of 2026 Q3 `DETAIL` rows.
- **No row key:** each file has 6 to 79 fully repeated `DETAIL` rows.
- **PDF only, 2009 Q3 to 2015 Q4:** 26 files, 225 MB. All books have a text layer, so no OCR; the clean build [reads their lines](../../knowledge-base/house/disbursements/clean_tables.md#books-read-for-their-lines) from the text pypdf gives in its plain mode.

### Not collected

- **Separate volumes of earlier quarters:** no page links them, but all three are served for every quarter except 2025 Q3 (404), under the book's address with `vol1`, `vol2` or `vol3` for `singlevolume`. The text of all 201 was compared with the books on 2026-12-31. Only those of 2017 Q4 have figures the book lacks, on the pages above, alike in all three; so volume 1 of 2017 Q4 is landed and the other 200 are not.
- **Explanatory pages:** details, glossary, FAQ and transaction codes ([Links](#links)).
- **govinfo scans before 1995:** another publisher and another format ([a dataset of its own](SDS_disbursement_scans.md)).

## Raw tables

Every field is text as sent, blanks and padding included; the header row is not kept. Rows as landed 2026-12-31.

| Table | One row per | Columns | Rows |
|---|---|---|---:|
| `files` | link on the two pages, in page order, then the unlinked file | `row_no`, `page` (`current`, `archive` or `unlinked`), `quarter`, `kind`, `title` and `note` (the text around the link), `url`, `media_type`, `bytes`, `last_modified` | 159 |
| `detail` | CSV row, totals included | `quarter`, `row_no`, the 18 columns, `unnamed`, `url` | 5,041,639 |
| `summary` | CSV row, totals included | `quarter`, `row_no`, the 5 columns, `url` | 264,801 |
| `documents` | part of a PDF | `document_id` is `<quarter>/<kind>`: `2026Q3/single_volume`, `2026Q3/volume_1` | 194, of 73 PDFs |

- The six columns added in 2022 Q4 are null before it. `unnamed` is the extra last column of eight files, null in the others: the shifted rows are landed shifted.
- A quarter, not a file name, is the unit of `detail` and `summary`: a revised file has another name and stands in for the one before it.
- The PDFs hardly compress: 675 MB take 598 MB with zstd level 3, and 586 MB with level 19 at 46 times the time. The CSVs, 946 MB, take 78 MB.

The rows of one quarter, current landing only, which is the one last read. For all quarters, take the greatest `dd_sourced_at` of each `quarter`:

```sql
select trim(organization) as office, trim(vendor_name) as payee, trim(description) as what, trim(amount)::decimal(18, 2) as usd
from duckdata.raw.house.disbursements.detail
where quarter = '2026Q3'
  and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.disbursements.detail where quarter = '2026Q3')
  and sort_sequence = 'DETAIL'
order by usd desc
limit 10;
```

Every column: [data dictionary](../../knowledge-base/house/disbursements/disbursements_data_dictionary.md).

### Landing

1. Both pages and a HEAD of every file: about 160 requests. A link that is not a known file, a quarter without its book or its two CSVs, or a gap between quarters ends the run.
2. `files`, if the listing changed or any file in it is still to land.
3. Each quarter's `detail` and `summary` together, newest first, if either changed. They must have a known header and nine in ten dates in the quarter. Offices that do not add up as above, or differ between the two files, are logged; more than 5% of them end the run.
4. The PDFs, if changed. One stamped anew with the same bytes lands nothing, but is asked for again, and `files` landed, by every later `--if-changed`.

A CSV or PDF that is no longer the version listed, by size and `ETag` time, ends the run before it lands: start a new one. A run that was stopped goes on with `--resume`, under the same `dd_sourced_at`, without asking again for what its cache holds. Everything takes about 320 requests and 8 minutes; `--if-changed` with nothing new took 160 requests and 3 minutes, and landed nothing.

### Lineage columns

| Column | Value |
|---|---|
| `dd_effective_date` | Quarter end plus 60 days, by when the House says it publishes: 2026-11-29 for 2026 Q3. The files do not state a release date, and those up to 2016 Q4 are stamped 2017 |
| `dd_as_at_date` | The file's modification time; for `files`, the page's `Last-Modified`, or the file's own if unlinked |
| `dd_sourced_at` | Start of the run, the same in all four tables |

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Quarterly, by calendar quarter |
| Publication lag | Within 60 days of quarter end ([details page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details)). The letter to the Speaker in each book is dated weeks before, 2026-10-06 for 2026 Q3: that is submission, not release. 2026 Q3 files are stamped 2026-11-23, 54 days after. Some are stamped later: the 2018 Q1 detail CSV after 124 days, the 2019 Q4 PDF after 150. The CSV can come first: 2019 Q4 detail is stamped 2020-02-25, its PDF 2020-05-29. Files up to 2016 Q4 are stamped May or June 2017, whatever their first release |
| Revised in place | Seen rarely; what changed is unverified. The archive page marks the 2016 Q1 and Q2 detail and summary CSVs as revised 2016-09-27. Three sets are stamped long after their PDFs: both 2017 Q1 CSVs (2017-12-21, 7 months), 2017 Q3 detail (2019-06-24, 19 months) and 2019 Q1 summary (2019-08-26, 3 months) |
| Revised in a later report | Most books reprint mass mail or message tables of earlier quarters as "Amended", for some Members ([amended tables](../../knowledge-base/house/disbursements/printed_book.md#amended-tables)) |
| Late entries | Corrections post as new rows in the quarter they are made ([FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions)). 2026 Q3 has 3 rows with a `TRANSACTION DATE` before the quarter |
| Removed | None seen: every quarter from 2009 Q3 is listed and served |
| Vintages | None published: one file per quarter |
| Change detection | New links on the two pages, then size and modification time per file, by HEAD |
